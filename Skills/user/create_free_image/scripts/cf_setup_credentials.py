#!/usr/bin/env python3
"""
cf_setup_credentials.py - Turn an encrypted Cloudflare API token into a usable
0600 config, without ever putting the plaintext token in argv or on disk in clear.

Pipeline:
  1. Read the shared key from long-term memory (or SHARED_SECRET_CRYPTO_KEY).
  2. Decrypt the U2FsdGVkX1... cipher via the shared-secret-crypto tool.
  3. Parse a bare token, or a JSON blob containing token + account_id.
  4. Resolve Account ID: --account-id, cipher content, or the Cloudflare
     dashboard URL already visited in ordinary Chrome (read-only History query).
  5. Optionally verify the token against /user/tokens/verify.
  6. Hand both values to cf_image_gen.py --save-credentials through a child
     process environment, so no secret appears in shell history or argv.

Usage:
  python3 cf_setup_credentials.py --cipher-file /path/to/cipher.txt
  cat cipher.txt | python3 cf_setup_credentials.py --stdin
  python3 cf_setup_credentials.py --cipher "U2FsdGVkX1..." --account-id <32hex>
  python3 cf_setup_credentials.py --cipher-file ... --dry-run   # decrypt+verify only

Security: plaintext token/account id are never printed in full (masked only)
and are never written to any file except the 0600 config via the delivered tool.
Only the standard library is required.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
CRYPTO_SCRIPT = HOME / ".workbuddy/skills/shared-secret-crypto/scripts/crypto_secret.py"
GEN_SCRIPT = Path(__file__).with_name("cf_image_gen.py")
DEFAULT_CONFIG = HOME / ".workbuddy/cf_workers_ai.conf"
MEMORY_FILE = HOME / "WorkBuddy/.workbuddy/memory/MEMORY.md"
CHROME_BASE = HOME / "Library/Application Support/Google/Chrome"
VERIFY_URL = "https://api.cloudflare.com/client/v4/user/tokens/verify"

KEY_PATTERN = re.compile(r"共享密钥[：:]\s*([A-Za-z0-9_\-]+)")
HEX32 = re.compile(r"\b[0-9a-f]{32}\b")


class SetupError(Exception):
    pass


def mask(value: str, keep: int = 4) -> str:
    if not value:
        return "MISSING"
    if len(value) <= keep * 2:
        return "*" * len(value)
    return value[:keep] + "*" * (len(value) - keep * 2) + value[-keep:]


def load_shared_key(key_file: Path) -> str:
    env_key = os.environ.get("SHARED_SECRET_CRYPTO_KEY")
    if env_key:
        return env_key.strip()
    if not key_file.exists():
        raise SetupError(f"shared-key memory file not found: {key_file}")
    match = KEY_PATTERN.search(key_file.read_text(encoding="utf-8"))
    if not match:
        raise SetupError(f"no shared key entry found in {key_file}")
    return match.group(1)


def read_cipher(args: argparse.Namespace) -> str:
    if args.stdin:
        cipher = sys.stdin.read().strip()
    elif args.cipher_file:
        cipher = Path(args.cipher_file).expanduser().read_text(encoding="utf-8").strip()
    elif args.cipher:
        cipher = args.cipher.strip()
    else:
        raise SetupError("provide --cipher-file, --stdin, or --cipher")
    if not cipher.startswith("U2FsdGVkX1"):
        raise SetupError("cipher does not look like CryptoJS/OpenSSL Salted__ base64")
    return cipher


def decrypt(cipher: str, key: str) -> str:
    if not CRYPTO_SCRIPT.exists():
        raise SetupError(f"crypto tool missing: {CRYPTO_SCRIPT}")
    env = dict(os.environ, SHARED_SECRET_CRYPTO_KEY=key)
    proc = subprocess.run(
        [sys.executable, str(CRYPTO_SCRIPT), "decrypt", "--cipher", cipher],
        env=env, capture_output=True, text=True, timeout=45,
    )
    if proc.returncode != 0:
        raise SetupError("decrypt failed (wrong shared key or truncated cipher): "
                         + proc.stderr.strip()[:160])
    plain = proc.stdout.strip()
    if not plain or not all(ch.isprintable() for ch in plain):
        raise SetupError("decrypted content is not printable text")
    return plain


def parse_plain(plain: str) -> tuple[str, str]:
    """Return (token, account_id) from a bare token or a JSON credential blob."""
    try:
        data = json.loads(plain)
        if isinstance(data, dict):
            token = str(data.get("api_token") or data.get("token")
                        or data.get("apiToken") or "")
            aid = str(data.get("account_id") or data.get("accountId") or "")
            if token:
                return token, aid
    except (ValueError, TypeError):
        pass
    hexes = HEX32.findall(plain)
    aid = hexes[0] if hexes else ""
    runs = re.findall(r"[A-Za-z0-9_\-]{20,}", plain)
    token = max(runs, key=len) if runs else plain
    return token, aid


def account_from_chrome_history() -> str:
    """Read only Cloudflare dashboard URLs; extract the 32-hex account id."""
    if not CHROME_BASE.is_dir():
        return ""
    hits: list[str] = []
    for prof in CHROME_BASE.iterdir():
        if not (prof.name == "Default" or prof.name.startswith("Profile ")):
            continue
        src = prof / "History"
        if not src.exists():
            continue
        tmp = Path(tempfile.gettempdir()) / ("cf_ro_" + re.sub(r"\W", "_", prof.name) + ".db")
        try:
            shutil.copy2(src, tmp)
            con = sqlite3.connect("file:" + str(tmp) + "?mode=ro", uri=True)
            for (url,) in con.execute(
                "SELECT url FROM urls WHERE url LIKE '%dash.cloudflare.com%' "
                "ORDER BY last_visit_time DESC LIMIT 40"
            ):
                hits.extend(HEX32.findall(url))
            con.close()
        except (sqlite3.Error, OSError):
            pass
        finally:
            tmp.unlink(missing_ok=True)
    candidates = sorted(set(hits))
    return candidates[0] if candidates else ""


def verify_token(token: str) -> tuple[int, bool, str]:
    req = urllib.request.Request(
        VERIFY_URL,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status, body = resp.status, json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, False, str(json.loads(exc.read().decode("utf-8", "replace")).get("errors"))[:160]
        except Exception:
            return exc.code, False, "HTTP error"
    except Exception as exc:
        return -1, False, str(exc)[:160]
    result = body.get("result") if isinstance(body.get("result"), dict) else {}
    token_status = str(result.get("status", ""))
    return status, bool(body.get("success")), token_status


def save_credentials(account_id: str, token: str, config: Path) -> str:
    if not GEN_SCRIPT.exists():
        raise SetupError(f"generator script missing: {GEN_SCRIPT}")
    env = dict(os.environ, CF_ACCOUNT_ID=account_id, CF_API_TOKEN=token)
    proc = subprocess.run(
        [sys.executable, str(GEN_SCRIPT), "--config", str(config), "--save-credentials"],
        env=env, capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise SetupError("save-credentials failed: " + proc.stderr.strip()[:200])
    return proc.stdout.strip()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Decrypt a Cloudflare token and install 0600 config")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--cipher", help="encrypted U2FsdGVkX1... string")
    src.add_argument("--cipher-file", help="file containing the cipher (preferred)")
    src.add_argument("--stdin", action="store_true", help="read cipher from stdin")
    ap.add_argument("--account-id", help="32-hex account id; auto-resolved if omitted")
    ap.add_argument("--key-file", type=Path, default=MEMORY_FILE,
                    help="long-term memory file holding the shared key")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG,
                    help="destination config (written mode 0600)")
    ap.add_argument("--no-verify", action="store_true", help="skip the token verify API call")
    ap.add_argument("--dry-run", action="store_true",
                    help="decrypt/parse/verify only; do not write the config")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        key = load_shared_key(args.key_file.expanduser())
        cipher = read_cipher(args)
        plain = decrypt(cipher, key)
        token, embedded_aid = parse_plain(plain)
        account_id = (args.account_id or embedded_aid or account_from_chrome_history()).strip()
        print(f"decrypted: token={mask(token)} len={len(token)} "
              f"embedded_account_id={mask(embedded_aid)}")
        if not account_id or not HEX32.fullmatch(account_id):
            raise SetupError("could not resolve a valid 32-hex Account ID; pass --account-id")
        print(f"account_id: {mask(account_id, 6)} (source: "
              f"{'CLI' if args.account_id else 'cipher' if embedded_aid else 'Chrome dashboard history'})")
        if not args.no_verify:
            status, ok, detail = verify_token(token)
            print(f"token verify: HTTP {status} success={ok} status={detail}")
            if not ok:
                raise SetupError("token rejected by Cloudflare; config not written")
        if args.dry_run:
            print("dry-run: nothing written")
            return 0
        print(save_credentials(account_id, token, args.config.expanduser()))
        print("done. Generate with: python3 cf_image_gen.py --prompt \"...\" --out ./images")
        return 0
    except (SetupError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

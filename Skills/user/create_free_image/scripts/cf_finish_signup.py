#!/usr/bin/env python3
"""
cf_finish_signup.py - Finish a MANUAL Cloudflare signup via the 163 mailbox.

The human registers in their own ordinary Chrome (no automation fingerprints,
so Turnstile passes). This script handles only the mailbox side of the flow:

  1. Locate the Cloudflare verification email (existing, specific, or new).
  2. Extract the verification link / one-time code.
  3. Open the verification link in the user's ordinary Chrome.
  4. Detect the "[Confirmation] Email verification complete" follow-up and
     warn that Cloudflare auto-enables email 2FA on new accounts.
  5. Save the result to /tmp/cf_verify_result.json and print next steps.

Modes (exactly one is used, in this priority order):
  --mail-id ID         process a specific, already-arrived email immediately
  --process-existing   process the newest verification email already in inbox
  --print-2fa          print the newest one-time sign-in code and exit
  (default)            poll for a NEW Cloudflare verification email

Usage examples:
  python3 cf_finish_signup.py --process-existing --no-open
  python3 cf_finish_signup.py --mail-id 6
  python3 cf_finish_signup.py --print-2fa
  python3 cf_finish_signup.py --poll-seconds 1800

No browser automation is used here, and no credentials are printed.
Only the standard library is required.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

MAIL_TOOL = Path.home() / ".workbuddy" / "skills" / "mail-163" / "scripts" / "mail163_tool.py"
RESULT_FILE = Path("/tmp/cf_verify_result.json")
TMP_LIST = Path("/tmp/cf_finish_list.json")
TMP_BODY = Path("/tmp/cf_finish_body.json")

# Official deep link that lands on Workers AI > Use REST API (dashboard resolves
# the ":account" placeholder to the signed-in account).
REST_API_ENTRY = "https://dash.cloudflare.com/?to=/:account/ai/workers-ai"

VERIFY_WORDS = ("verify", "confirm", "activate", "email", "signup")
SKIP_LINK_WORDS = ("unintended-registration", "privacypolicy", "community.cloudflare")


def log(msg: str) -> None:
    print(f"[cf-finish] {msg}", flush=True)


def mail_search(keyword: str) -> list[dict]:
    if not MAIL_TOOL.exists():
        raise RuntimeError(f"mail163 tool not found: {MAIL_TOOL}")
    proc = subprocess.run(
        [sys.executable, str(MAIL_TOOL), "search", keyword, "-o", str(TMP_LIST)],
        capture_output=True, text=True, timeout=90,
    )
    if proc.returncode != 0:
        log("mail search stderr: " + proc.stderr.strip()[:150])
    if not TMP_LIST.exists():
        return []
    return json.loads(TMP_LIST.read_text(encoding="utf-8")).get("emails", [])


def mail_read(mail_id: str) -> str:
    subprocess.run(
        [sys.executable, str(MAIL_TOOL), "read", mail_id, "-o", str(TMP_BODY)],
        capture_output=True, text=True, timeout=90,
    )
    if not TMP_BODY.exists():
        return ""
    return json.loads(TMP_BODY.read_text(encoding="utf-8")).get("body", "") or ""


def extract(body: str) -> tuple[str, str]:
    """Return (verification_link, one_time_code) from a mail body."""
    links = [u.rstrip(").,;>\"'") for u in re.findall(r"https?://[^\s<>\"']+", body)]
    cf = [u for u in links
          if "cloudflare.com" in u.lower()
          and not any(bad in u.lower() for bad in SKIP_LINK_WORDS)]
    priority = [u for u in cf if any(k in u.lower() for k in VERIFY_WORDS)]
    link = priority[0] if priority else (cf[0] if cf else "")
    code_match = re.search(r"(?<!\d)(\d{6})(?!\d)", body)
    return link, (code_match.group(1) if code_match else "")


def is_verification_mail(mail: dict, body: str = "") -> bool:
    subject = (mail.get("subject") or "").lower()
    if "verify your email" in subject or "action required" in subject:
        return True
    return "dash.cloudflare.com/email-verification" in body


def extract_2fa(body: str) -> str:
    """Find a 6-digit code only when adjacent to a code label.

    A verification-link token is a long base64 string; a plain \\d{6} scan
    would happily pick six digits out of it, so require lexical proximity.
    """
    patterns = (
        r"(?:code|pin|otp)[^0-9]{0,40}(\d{6})(?!\d)",
        r"(?<!\d)(\d{6})(?!\d)[^0-9]{0,40}(?:code|pin|otp)",
        r"(?<!\d)(\d{3})[\s\-](\d{3})(?!\d)",
    )
    for pattern in patterns:
        match = re.search(pattern, body, re.I)
        if match:
            return "".join(g for g in match.groups() if g)
    return ""


def find_2fa_code() -> tuple[str, str]:
    """Return (code, mail_subject) from the newest Cloudflare sign-in code mail."""
    for mail in mail_search("Cloudflare"):
        body = mail_read(str(mail.get("id", "")))
        if not body:
            continue
        if re.search(r"one.?time|verification code|sign.?in code|two.?factor", body, re.I):
            code = extract_2fa(body)
            if code:
                return code, mail.get("subject", "")
    return "", ""


def report_confirmation() -> bool:
    """Cloudflare auto-enables email 2FA; tell the user so a future login isn't a surprise."""
    found = any("verification complete" in (m.get("subject") or "").lower()
                for m in mail_search("Cloudflare"))
    if found:
        log("email verification confirmed by Cloudflare (follow-up mail present)")
        log("NOTE: Cloudflare auto-enabled email two-factor authentication; "
            "each new dashboard sign-in sends a one-time code to this mailbox "
            "(use --print-2fa to fetch it).")
    return found


def process_mail(mail: dict, open_link: bool) -> bool:
    mid = str(mail.get("id", ""))
    subject = mail.get("subject", "")
    body = mail_read(mid)
    if not body:
        log(f"mail id={mid} body unreadable; skip")
        return False
    link, code = extract(body)
    log(f"processing mail id={mid} subject={subject!r}")
    if not (link or code):
        log("no verification link/code in this email")
        return False
    record = {
        "mail_id": mid,
        "subject": subject,
        "verification_link": link,
        "one_time_code": code,
    }
    RESULT_FILE.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    if code:
        log("ONE-TIME CODE: " + code + "  (enter it in the Cloudflare page if asked)")
    if link:
        log("VERIFICATION LINK: " + link[:120] + "...")
        if open_link:
            try:
                subprocess.run(["open", "-a", "Google Chrome", link],
                               check=False, timeout=20)
                log("opened verification link in ordinary Chrome")
            except Exception as exc:
                log("could not auto-open link; open it manually: " + str(exc)[:150])
    report_confirmation()
    print_next_steps()
    log("result saved to " + str(RESULT_FILE))
    return True


def print_next_steps() -> None:
    print("\n--- next: create the Workers AI API token (dashboard) ---")
    print("  1. Open: " + REST_API_ENTRY)
    print("  2. Select 'Use REST API' > 'Create a Workers AI API Token'")
    print("     (the template prefills BOTH 'Workers AI - Read' and 'Workers AI - Edit';")
    print("      a Read-only token returns HTTP 403)")
    print("  3. 'Create API Token' > 'Copy API Token'; also copy 'Account ID'")
    print("  4. Then run:")
    print("       export CF_ACCOUNT_ID=... CF_API_TOKEN=...")
    print("       python3 cf_image_gen.py --save-credentials")
    print("       python3 cf_image_gen.py --prompt \"...\" --out ./images")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Finish a manual Cloudflare signup via 163 mailbox")
    ap.add_argument("--mail-id", help="process a specific already-arrived mail id immediately")
    ap.add_argument("--process-existing", action="store_true",
                    help="process the newest verification mail already in the inbox")
    ap.add_argument("--print-2fa", action="store_true",
                    help="print the newest one-time sign-in code and exit")
    ap.add_argument("--poll-seconds", type=int, default=1800,
                    help="how long to watch for a NEW verification email (default 1800)")
    ap.add_argument("--interval", type=int, default=15, help="poll interval seconds (default 15)")
    ap.add_argument("--no-open", action="store_true", help="do not auto-open the link in Chrome")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    open_link = not args.no_open

    if args.print_2fa:
        code, subject = find_2fa_code()
        if code:
            print("ONE-TIME SIGN-IN CODE: " + code)
            print("from: " + subject)
            return 0
        log("no one-time code found in Cloudflare mails")
        return 2

    if args.mail_id:
        mails = mail_search("Cloudflare")
        mail = next((m for m in mails if str(m.get("id", "")) == args.mail_id), None)
        if not mail:
            log(f"mail id={args.mail_id} not found among Cloudflare mails")
            return 2
        return 0 if process_mail(mail, open_link) else 2

    if args.process_existing:
        mails = mail_search("Cloudflare")
        # Newest first: search results are ordered by recency in mail163_tool.
        for mail in mails:
            body = mail_read(str(mail.get("id", "")))
            if is_verification_mail(mail, body):
                return 0 if process_mail(mail, open_link) else 2
        log("no verification mail found in inbox")
        return 2

    seen = {str(m.get("id", "")) for m in mail_search("Cloudflare")}
    log(f"watching 163 mailbox for a NEW Cloudflare email (baseline {len(seen)} old, "
        f"{args.poll_seconds}s window)")
    deadline = time.time() + args.poll_seconds
    while time.time() < deadline:
        for mail in mail_search("Cloudflare"):
            mid = str(mail.get("id", ""))
            if not mid or mid in seen:
                continue
            seen.add(mid)
            body = mail_read(mid)
            if is_verification_mail(mail, body):
                if process_mail(mail, open_link):
                    return 0
            else:
                log(f"new mail id={mid} is not a verification mail; keep watching")
        log("no new verification email yet...")
        time.sleep(args.interval)
    log(f"timeout after {args.poll_seconds}s; no verification email arrived")
    return 2


if __name__ == "__main__":
    sys.exit(main())

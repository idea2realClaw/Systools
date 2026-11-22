#!/usr/bin/env python3
"""
cf_image_gen.py - Cloudflare Workers AI text-to-image, parameterized CLI.

Verified against Cloudflare official docs on 2026-11-07:

  endpoint : https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/{MODEL}
  auth     : Authorization: Bearer {API_TOKEN}
             token needs "Workers AI - Read" and "Workers AI - Edit"
  model    : @cf/black-forest-labs/flux-1-schnell
  input    : {"prompt": str, len 1..2048, "steps": int, <=8, default 4}
             Official input schema has additionalProperties=false.
             seed / size / width / height are NOT accepted by the REST API.
  output   : {"success": true, "result": {"image": "<base64 JPEG>"}, ...}
  free     : 10,000 Neurons per day, resets 00:00 UTC
  cost     : 4.80 neurons / 512x512 tile + 9.60 neurons / step
             A 1024x1024 image at 4 steps is ~57.6 neurons (~173 images/day).

Credentials are read from environment first, then from a 0600 JSON config.
Nothing is hardcoded. Core functionality uses the Python standard library only.
Pillow is optional and required only for --resize.

Examples:
  python3 cf_image_gen.py --init-config
  python3 cf_image_gen.py --self-test
  python3 cf_image_gen.py --dry-run --prompt "a celadon tea cup, morning light"
  python3 cf_image_gen.py --prompt "a celadon tea cup" --out ./images
  python3 cf_image_gen.py --batch-file prompts.txt --steps 8 --out ./images
  python3 cf_image_gen.py --prompt-file p.txt --resize 1536x1024 --resize-mode crop
  CF_ACCOUNT_ID=... CF_API_TOKEN=... python3 cf_image_gen.py --prompt "..."
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import logging
import os
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_BASE = "https://api.cloudflare.com/client/v4"
DEFAULT_MODEL = "@cf/black-forest-labs/flux-1-schnell"
DEFAULT_CONFIG = Path.home() / ".workbuddy" / "cf_workers_ai.conf"
DEFAULT_QUOTA = 10000
NEURONS_PER_TILE = 4.80
NEURONS_PER_STEP = 9.60
DEFAULT_TILES = 4  # 1024x1024 output = four 512x512 tiles

LOG = logging.getLogger("cf_image_gen")


class ConfigError(Exception):
    pass


class ApiError(Exception):
    pass


# --------------------------------------------------------------------------
# credentials
# --------------------------------------------------------------------------

def mask(value: str) -> str:
    if not value:
        return "<not set>"
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * 6 + value[-4:]


def read_config_file(path: Path) -> dict:
    if not path.exists():
        return {}
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        LOG.warning("config %s is readable by group/other (mode %o); run: chmod 600 %s",
                    path, mode, path)
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"config {path} must be a JSON object")
    return data


def resolve_credentials(config_path: Path) -> tuple[str, str, dict]:
    cfg = read_config_file(config_path)
    account_id = os.environ.get("CF_ACCOUNT_ID") or cfg.get("account_id", "")
    api_token = os.environ.get("CF_API_TOKEN") or cfg.get("api_token", "")
    for label, value in (("CF_ACCOUNT_ID", account_id), ("CF_API_TOKEN", api_token)):
        if value and ("REPLACE_ME" in value or value.strip() != value):
            raise ConfigError(f"{label} looks like a placeholder or has surrounding whitespace")
    return account_id.strip(), api_token.strip(), cfg


def init_config(path: Path, force: bool) -> int:
    if path.exists() and not force:
        print(f"config already exists: {path} (use --force to overwrite)", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    template = {
        "account_id": "REPLACE_ME",
        "api_token": "REPLACE_ME",
        "_comment": "Get both from dash.cloudflare.com > Workers AI > Use REST API",
    }
    with path.open("w", encoding="utf-8") as fh:
        json.dump(template, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.chmod(path, 0o600)
    print(f"wrote {path} (mode 0600). Fill in account_id and api_token.")
    return 0


# --------------------------------------------------------------------------
# request building and response parsing
# --------------------------------------------------------------------------

def build_payload(prompt: str, steps: int, extra: dict | None = None) -> dict:
    if not isinstance(prompt, str) or not (1 <= len(prompt) <= 2048):
        raise ValueError("prompt must be 1..2048 characters")
    if not isinstance(steps, int) or not (1 <= steps <= 8):
        raise ValueError("steps must be an integer in 1..8")
    payload = {"prompt": prompt, "steps": steps}
    if extra:
        conflicts = sorted(set(extra) & {"prompt", "steps"})
        if conflicts:
            raise ValueError(f"--extra-json must not override {', '.join(conflicts)}")
        payload.update(extra)
    return payload


def estimate_neurons(steps: int, tiles: int = DEFAULT_TILES) -> float:
    return round(NEURONS_PER_TILE * tiles + NEURONS_PER_STEP * steps, 2)


def build_url(account_id: str, model: str) -> str:
    return f"{API_BASE}/accounts/{urllib.parse.quote(account_id, safe='')}/ai/run/{model}"


def extract_image(body: bytes, content_type: str) -> tuple[bytes, str]:
    """Return (image bytes, extension). Handles JSON base64 and raw image responses."""
    ct = (content_type or "").lower()
    if ct.startswith("image/"):
        return body, (".png" if "png" in ct else ".jpg")

    try:
        obj = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(f"unexpected response (content-type={ct!r}): {body[:200]!r}") from exc

    if isinstance(obj, dict) and obj.get("success") is False:
        errors = obj.get("errors") or []
        raise ApiError("API returned success=false: " + json.dumps(errors, ensure_ascii=False)[:500])

    result = obj.get("result", obj) if isinstance(obj, dict) else {}
    image = result.get("image") if isinstance(result, dict) else None
    if not isinstance(image, str) or not image:
        raise ApiError("response has no result.image field: " + json.dumps(obj, ensure_ascii=False)[:300])
    if image.startswith("data:"):
        image = image.split(",", 1)[-1]
    try:
        data = base64.b64decode(image, validate=False)
    except (ValueError, binascii.Error) as exc:
        raise ApiError(f"result.image is not valid base64: {exc}") from exc
    if not data:
        raise ApiError("decoded image is empty")
    ext = ".png" if data.startswith(b"\x89PNG\r\n\x1a\n") else ".jpg"
    return data, ext


def post_once(url: str, token: str, payload: dict, timeout: float) -> tuple[bytes, str]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, image/*",
            "User-Agent": "cf-image-gen/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode("utf-8", errors="replace")
        raise ApiError(f"HTTP {exc.code} {exc.reason}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise ApiError(f"network error: {exc.reason}") from exc


RETRYABLE = (429, 500, 502, 503, 504)


def generate(url: str, token: str, payload: dict, timeout: float,
             retries: int, backoff: float) -> tuple[bytes, str]:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            raw, ctype = post_once(url, token, payload, timeout)
            return extract_image(raw, ctype)
        except ApiError as exc:
            last = exc
            msg = str(exc)
            code = next((c for c in RETRYABLE if f"HTTP {c} " in msg), None)
            network = "network error" in msg
            if attempt >= retries or not (code or network):
                if "HTTP 401" in msg or "HTTP 403" in msg:
                    raise ApiError(f"{msg}\nHint: token needs Workers AI - Read/Edit; check CF_ACCOUNT_ID.") from exc
                if "HTTP 400" in msg:
                    raise ApiError(f"{msg}\nHint: schema allows only prompt and steps (no seed/size).") from exc
                raise
            delay = backoff ** attempt
            LOG.warning("attempt %d/%d failed (%s), retrying in %.1fs",
                        attempt + 1, retries + 1, msg[:120], delay)
            time.sleep(delay)
    raise ApiError(f"all {retries + 1} attempts failed: {last}")


# --------------------------------------------------------------------------
# optional local post-processing
# --------------------------------------------------------------------------

def resize_image(data: bytes, target: tuple[int, int], mode: str, out_path: Path) -> None:
    try:
        from PIL import Image
    except ImportError as exc:
        raise ConfigError(
            "--resize requires Pillow. Install it with: python3 -m pip install Pillow"
        ) from exc
    import io
    src = Image.open(io.BytesIO(data)).convert("RGB")
    tw, th = target
    if mode == "crop":
        src_ratio = src.width / src.height
        dst_ratio = tw / th
        if src_ratio > dst_ratio:
            nw = int(src.height * dst_ratio)
            left = (src.width - nw) // 2
            src = src.crop((left, 0, left + nw, src.height))
        else:
            nh = int(src.width / dst_ratio)
            top = (src.height - nh) // 2
            src = src.crop((0, top, src.width, top + nh))
        src = src.resize((tw, th), Image.Resampling.LANCZOS)
    else:
        scale = min(tw / src.width, th / src.height)
        src = src.resize((max(1, int(src.width * scale)), max(1, int(src.height * scale))),
                         Image.Resampling.LANCZOS)
    src.save(out_path, "PNG" if out_path.suffix.lower() == ".png" else "JPEG", quality=92)


# --------------------------------------------------------------------------
# job loading and output
# --------------------------------------------------------------------------

def load_jobs(args) -> list[dict]:
    jobs: list[dict] = []
    if args.prompt:
        jobs.append({"prompt": args.prompt, "steps": args.steps})
    if args.prompt_file:
        text = Path(args.prompt_file).read_text(encoding="utf-8").strip()
        if text:
            jobs.append({"prompt": text, "steps": args.steps})
    if args.batch_file:
        for lineno, line in enumerate(Path(args.batch_file).read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ConfigError(f"{args.batch_file}:{lineno}: invalid JSON: {exc}") from exc
                if not isinstance(obj, dict) or "prompt" not in obj:
                    raise ConfigError(f"{args.batch_file}:{lineno}: JSON line needs a prompt field")
                item = {"prompt": obj["prompt"], "steps": obj.get("steps", args.steps)}
                item.update({k: v for k, v in obj.items() if k not in ("prompt", "steps")})
                jobs.append(item)
            else:
                jobs.append({"prompt": line, "steps": args.steps})
    if not jobs:
        raise ConfigError("no prompts given: use --prompt, --prompt-file or --batch-file")
    return jobs


def job_payload(job: dict, default_extra: dict | None) -> dict:
    """Merge CLI-level extra fields with per-job fields from a JSONL batch line."""
    extra = dict(default_extra or {})
    extra.update({k: v for k, v in job.items() if k not in ("prompt", "steps")})
    return build_payload(job["prompt"], job["steps"], extra)


def parse_size(text: str) -> tuple[int, int]:
    try:
        w, h = (int(x) for x in text.lower().split("x"))
    except ValueError as exc:
        raise ConfigError("--resize must look like 1536x1024") from exc
    if not (64 <= w <= 4096 and 64 <= h <= 4096):
        raise ConfigError("--resize dimensions must be within 64..4096")
    return w, h


def append_log(log_path: Path, record: dict) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def self_test() -> int:
    p = build_payload("hello", 4)
    assert p == {"prompt": "hello", "steps": 4}, p
    assert estimate_neurons(4) == 57.6, estimate_neurons(4)
    assert estimate_neurons(8) == 96.0, estimate_neurons(8)
    assert round(DEFAULT_QUOTA / estimate_neurons(4)) == 174
    assert build_url("abc123", DEFAULT_MODEL).endswith("/ai/run/" + DEFAULT_MODEL)
    assert mask("abcdefghijklmnop") == "abcd******mnop", mask("abcdefghijklmnop")

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    raw = json.dumps({"success": True, "result": {"image": base64.b64encode(png).decode()},
                      "errors": [], "messages": []}).encode()
    data, ext = extract_image(raw, "application/json")
    assert ext == ".png" and data.startswith(b"\x89PNG"), (ext, data[:8])
    data2, ext2 = extract_image(png, "image/png")
    assert ext2 == ".png" and data2 == png
    try:
        build_payload("x", 9)
    except ValueError:
        pass
    else:
        raise AssertionError("steps=9 should be rejected")
    try:
        extract_image(json.dumps({"success": False, "errors": [{"code": 1000}]}).encode(),
                      "application/json")
    except ApiError:
        pass
    else:
        raise AssertionError("success=false should raise")
    print("self-test: all 10 checks passed (no network calls, no credentials needed)")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def make_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Cloudflare Workers AI text-to-image (free tier) - parameterized CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Docs: https://developers.cloudflare.com/workers-ai/get-started/rest-api/",
    )
    src = ap.add_argument_group("prompt sources (at least one required)")
    src.add_argument("--prompt", help="single prompt text")
    src.add_argument("--prompt-file", help="read one prompt from a UTF-8 file")
    src.add_argument("--batch-file", help="one prompt per line; JSON lines may set steps per job")

    gen = ap.add_argument_group("generation")
    gen.add_argument("--steps", type=int, default=4, help="diffusion steps 1..8 (default 4)")
    gen.add_argument("--model", default=DEFAULT_MODEL, help="model id (default flux-1-schnell)")
    gen.add_argument("--extra-json", help='extra payload fields per the target model schema, e.g. \'{"x":1}\'')

    out = ap.add_argument_group("output")
    out.add_argument("--out", default="./generated-images", help="output directory")
    out.add_argument("--prefix", default="cf", help="filename prefix")
    out.add_argument("--resize", help="local post-processing to WxH (API has no size parameter)")
    out.add_argument("--resize-mode", choices=("crop", "contain"), default="crop",
                      help="crop = center-crop to ratio first (default)")
    out.add_argument("--log", help="JSONL audit log path (default <out>/generation_log.jsonl)")

    cfg = ap.add_argument_group("config and reliability")
    cfg.add_argument("--config", default=str(DEFAULT_CONFIG), help="JSON config path")
    cfg.add_argument("--init-config", action="store_true", help="write a 0600 config template and exit")
    cfg.add_argument("--force", action="store_true", help="allow --init-config to overwrite")
    cfg.add_argument("--save-credentials", action="store_true",
                     help="write CF_ACCOUNT_ID/CF_API_TOKEN env vars into the 0600 config and exit")
    cfg.add_argument("--timeout", type=float, default=60.0, help="per-request timeout seconds")
    cfg.add_argument("--retries", type=int, default=3, help="retries on 429/5xx/network (default 3)")
    cfg.add_argument("--backoff", type=float, default=2.0, help="exponential backoff base (default 2.0)")
    cfg.add_argument("--quota", type=int, default=DEFAULT_QUOTA, help="daily neuron budget for warnings")

    ctl = ap.add_argument_group("control")
    ctl.add_argument("--self-test", action="store_true", help="run offline unit checks and exit")
    ctl.add_argument("--dry-run", action="store_true", help="validate and preview requests without calling the API")
    ctl.add_argument("--verbose", action="store_true", help="debug logging")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="[%(levelname)s] %(message)s",
    )
    if args.self_test:
        return self_test()
    if args.init_config:
        return init_config(Path(args.config).expanduser(), args.force)
    if args.save_credentials:
        aid = os.environ.get("CF_ACCOUNT_ID", "").strip()
        tok = os.environ.get("CF_API_TOKEN", "").strip()
        if not (aid and tok):
            print("[error] set CF_ACCOUNT_ID and CF_API_TOKEN environment variables first",
                  file=sys.stderr)
            return 1
        dest = Path(args.config).expanduser()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w", encoding="utf-8") as fh:
            json.dump({"account_id": aid, "api_token": tok}, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.chmod(dest, 0o600)
        print(f"saved to {dest} (mode 0600): account_id={mask(aid)} api_token={mask(tok)}")
        print('verify with: python3 cf_image_gen.py --dry-run --prompt "test"')
        return 0

    try:
        extra = json.loads(args.extra_json) if args.extra_json else None
        if extra is not None and not isinstance(extra, dict):
            raise ConfigError("--extra-json must be a JSON object")
        jobs = load_jobs(args)
        for job in jobs:
            job_payload(job, extra)
        target = parse_size(args.resize) if args.resize else None
    except (ConfigError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    config_path = Path(args.config).expanduser()
    try:
        account_id, api_token, _ = resolve_credentials(config_path)
    except ConfigError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    url = build_url(account_id or "<ACCOUNT_ID>", args.model)
    total_neurons = sum(estimate_neurons(j["steps"]) for j in jobs)
    LOG.info("model=%s jobs=%d steps_default=%d est_neurons=%.2f (free quota %d/day)",
             args.model, len(jobs), args.steps, total_neurons, args.quota)
    if total_neurons > args.quota:
        LOG.warning("estimated %.0f neurons exceeds daily free allocation %d; later calls may fail",
                    total_neurons, args.quota)

    if args.dry_run:
        preview = {
            "url": API_BASE + "/accounts/" + mask(account_id) + "/ai/run/" + args.model,
            "account_id": mask(account_id),
            "api_token": mask(api_token),
            "credentials_ready": bool(account_id and api_token),
            "headers": {"Authorization": "Bearer " + mask(api_token),
                        "Content-Type": "application/json"},
            "payload": job_payload(jobs[0], extra),
            "resize_local": f"{target[0]}x{target[1]} ({args.resize_mode})" if target else None,
            "estimated_neurons_total": total_neurons,
            "note": "REST schema accepts only prompt and steps; seed/size are not supported.",
        }
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        return 0

    if not (account_id and api_token):
        print("[error] credentials missing. Options:\n"
              "  1) python3 cf_image_gen.py --init-config  (then fill in the values)\n"
              "  2) export CF_ACCOUNT_ID=... CF_API_TOKEN=...\n"
              "Get both at dash.cloudflare.com > Workers AI > Use REST API.", file=sys.stderr)
        return 1

    if target:
        try:
            from PIL import Image  # noqa: F401
        except ImportError:
            print("[error] --resize requires Pillow: python3 -m pip install Pillow", file=sys.stderr)
            return 1

    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(args.log).expanduser() if args.log else out_dir / "generation_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    successes = 0
    failures = 0
    for index, job in enumerate(jobs, 1):
        prompt = job["prompt"]
        steps = job["steps"]
        digest = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:8]
        stem = f"{args.prefix}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{index:03d}_{digest}"
        payload = job_payload(job, extra)
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "model": args.model, "steps": steps, "prompt_sha1": digest,
            "prompt": prompt, "neurons_est": estimate_neurons(steps),
        }
        try:
            data, ext = generate(url, api_token, payload, args.timeout, args.retries, args.backoff)
            dest = out_dir / (stem + ext)
            if target:
                dest = out_dir / (stem + "_" + f"{target[0]}x{target[1]}" + ".png")
                resize_image(data, target, args.resize_mode, dest)
            else:
                dest.write_bytes(data)
            record.update(status="ok", out=str(dest), bytes=len(data))
            successes += 1
            LOG.info("[%d/%d] saved %s (%d bytes, ~%.1f neurons)",
                     index, len(jobs), dest, len(data), record["neurons_est"])
        except (ApiError, ConfigError, OSError) as exc:
            record.update(status="error", error=str(exc)[:800])
            failures += 1
            LOG.error("[%d/%d] failed: %s", index, len(jobs), str(exc)[:300])
        append_log(log_path, record)

    LOG.info("done: %d succeeded, %d failed; audit log %s", successes, failures, log_path)
    return 0 if failures == 0 else 3


if __name__ == "__main__":
    sys.exit(main())

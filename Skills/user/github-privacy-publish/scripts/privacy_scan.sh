#!/usr/bin/env bash
# Six-category privacy scan before publishing a repo to GitHub.
# Usage:  bash privacy_scan.sh <repo-path> [--history]
#   --history   also scan the full git history (git log -p) of the current branch
#
# Exit code 0 = clean, 1 = findings (review them manually; some may be false positives).

set -uo pipefail
REPO="${1:-.}"
SCAN_HISTORY=0
[ "${2:-}" = "--history" ] && SCAN_HISTORY=1

cd "$REPO" || { echo "cannot cd to $REPO"; exit 2; }

FOUND=0
INC=(--include="*.py" --include="*.js" --include="*.ts" --include="*.json" --include="*.md"
     --include="*.yaml" --include="*.yml" --include="*.toml" --include="*.txt"
     --include="*.bat" --include="*.cmd" --include="*.sh" --include="*.html" --include="*.css")

# Filter out known-safe false positives.
denoise() {
  grep -v "^\./\.git/" \
  | grep -v "\.workbuddy/" \
  | grep -v "import secrets" \
  | grep -v "secrets\.token" \
  | grep -v "check_hostname"
}

section() {
  local title="$1"; shift
  local pattern="$1"; shift
  local flags="${1:--rnE}"
  echo "### $title"
  local hits
  hits=$(grep $flags "$pattern" "${INC[@]}" . 2>/dev/null | denoise | head -25)
  if [ -n "$hits" ]; then
    echo "$hits"
    FOUND=1
  else
    echo "  OK - none"
  fi
  echo
}

echo "=== Privacy scan: $(pwd) ==="
echo

section "1. Credentials / keys" \
  '(api[_-]?key|secret[_-]?key|passwd|password|bearer |ghp_[A-Za-z0-9]{20}|gho_[A-Za-z0-9]{20}|sk-[A-Za-z0-9]{16}|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16})' \
  '-rniE'

section "2. Local absolute paths" \
  '([A-Za-z]:\\\\[A-Za-z]|[A-Za-z]:/[A-Za-z]|/home/[a-z]|/Users/[A-Za-z])' \
  '-rnE'

section "3. Personal info (email / phone / id)" \
  '(@(gmail|163|qq|outlook|foxmail|hotmail)\.com|1[3-9][0-9]{9}|[0-9]{17}[0-9Xx])' \
  '-rniE'

# Only scan docs here: code referencing "outputs/<name>" is normal plumbing and
# generates pure noise. The real risk is (a) doc prose describing real people's
# media, and (b) actual artifact files present on disk (checked further below).
echo "### 4. Runtime-artifact / real-media mentions in DOCS"
hits4=$(grep -rniE '(real face|user photo|真人照片|人脸照片|\.heic|[0-9]{8}-[0-9]{6}-)' \
        --include="*.md" --include="*.json" --include="*.yaml" . 2>/dev/null | denoise | head -15)
if [ -n "$hits4" ]; then echo "$hits4"; FOUND=1; else echo "  OK - none"; fi
echo

section "5. Private IPs / internal doc refs" \
  '(192\.168\.[0-9]|10\.[0-9]+\.[0-9]+\.[0-9]|172\.(1[6-9]|2[0-9]|3[01])\.|100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.|缺口|§[0-9]|内部编号)' \
  '-rnE'

section "6. Private-life descriptions in docs" \
  '(wedding|婚礼|family photo|私人照片|my (wife|kid|son|daughter)|personal dataset)' \
  '-rniE'

echo "### Untracked-but-present sensitive dirs"
for d in outputs uploads inputs samples testdata runs .env; do
  if [ -e "$d" ]; then
    if git check-ignore -q "$d" 2>/dev/null; then
      echo "  present but gitignored (OK): $d"
    else
      echo "  !! PRESENT AND NOT IGNORED: $d"
      FOUND=1
    fi
  fi
done
echo

if [ "$SCAN_HISTORY" = "1" ]; then
  echo "### Git history (current branch only - avoids stale origin/* refs)"
  BR=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)
  hits=$(git log -p "$BR" 2>/dev/null \
    | grep -inE '(C:\\\\|/Users/[A-Za-z]|wedding|婚礼|api[_-]?key|password|ghp_|sk-[A-Za-z0-9]{16})' \
    | head -25)
  if [ -n "$hits" ]; then echo "$hits"; FOUND=1; else echo "  OK - none"; fi
  echo
fi

if [ "$FOUND" = "1" ]; then
  echo "RESULT: findings above need review (some may be false positives)."
  exit 1
fi
echo "RESULT: clean."
exit 0

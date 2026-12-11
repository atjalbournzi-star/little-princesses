# scripts/audit_secrets.py
# Gate 0 - Deterministic Tracked-Secret Scanner (Zero External Dependencies)
# Architectural Standards: Strictly <= 220 lines per file

import re
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
ALLOWED_ENV_FILES = {".env.example", ".env.sample", ".env.template"}
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".svg", ".woff", ".woff2",
    ".ttf", ".eot", ".zip", ".gz", ".tar", ".pdf", ".db", ".sqlite", ".pyc",
}
SKIP_FILENAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}
SAFE_DSN_MARKERS = (
    "127.0.0.1", "localhost", "db.internal", "10.0.0.", "example.", "mock.", "host/",
    "your_password", "your_host", "{pwd}", "{password}", ":password@", "@host:", "db_name", "<", "[",
)

RULES = (
    ("private_key_pem", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("stripe_live_key", re.compile(r"\bsk_live_[0-9A-Za-z]{24,}\b")),
    ("postgres_real_dsn", re.compile(r"postgres(?:ql)?://[^:\s'\"`]+:[^@\s'\"`]{4,}@[^\s/'\"`]+(?::\d+)?/[^\s'\"`]+", re.I)),
)


def _list_tracked_files():
    out = subprocess.check_output(["git", "ls-files"], cwd=ROOT_DIR, text=True, encoding="utf-8")
    return [line.strip() for line in out.splitlines() if line.strip()]


def _should_skip(rel_path: str) -> bool:
    p = Path(rel_path)
    if rel_path == "scripts/audit_secrets.py":
        return True
    if p.name in SKIP_FILENAMES or p.suffix.lower() in SKIP_SUFFIXES:
        return True
    return rel_path.endswith(".min.js")


def _is_forbidden_env_file(rel_path: str) -> bool:
    name = Path(rel_path).name.lower()
    if name in ALLOWED_ENV_FILES or name.endswith(".env.example"):
        return False
    return name == ".env" or (name.startswith(".env.") and name not in ALLOWED_ENV_FILES)


def scan_repo() -> list:
    findings = []
    for rel in _list_tracked_files():
        if _is_forbidden_env_file(rel):
            findings.append((rel, 0, "tracked_env_file", rel))
            continue
        if _should_skip(rel):
            continue
        full = ROOT_DIR / rel
        if not full.is_file():
            continue
        try:
            text = full.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for rule_name, pattern in RULES:
                match = pattern.search(line)
                if not match:
                    continue
                matched = match.group(0)
                if rule_name == "postgres_real_dsn" and any(m in matched.lower() for m in SAFE_DSN_MARKERS):
                    continue
                if rule_name == "private_key_pem" and "tests/" in rel.replace("\\", "/"):
                    continue
                findings.append((rel, lineno, rule_name, matched[:16] + "...[MASKED]"))
    return findings


def main():
    findings = scan_repo()
    if findings:
        print(f"[FAIL] Gate 0 secret scan detected {len(findings)} potential secret(s):")
        for rel, lineno, rule, preview in findings:
            print(f"  - {rel}:{lineno} [{rule}] {preview}")
        sys.exit(1)
    print("[PASS] Gate 0 secret scan: 0 tracked secrets or forbidden .env files found.")


if __name__ == "__main__":
    main()

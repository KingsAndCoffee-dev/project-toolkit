from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from .cartridges import Cartridge

# Safe template filenames that look like .env but hold no real secrets
SAFE_ENV_TEMPLATE_RE = re.compile(r"(^|/)\.env\.(example|sample|template)$", re.IGNORECASE)

# Hard-blocked secret/credential targets (never overrideable)
SECRET_PATH_PATTERNS = [
    re.compile(r"credentials\.(txt|json|ya?ml)$", re.IGNORECASE),
    re.compile(r"credentials\.txt", re.IGNORECASE),
    re.compile(r"(^|/)secrets?\.(json|ya?ml|txt|toml)$", re.IGNORECASE),
    re.compile(r"(^|/)\.env(\.|$)", re.IGNORECASE),
    re.compile(r"id_(rsa|ed25519|ecdsa)(\.pub)?$", re.IGNORECASE),
    re.compile(r"\.(pem|key|p12|pfx)$", re.IGNORECASE),
    re.compile(r"\.aws/credentials", re.IGNORECASE),
    re.compile(r"(^|/)\.(netrc|npmrc|pypirc)$", re.IGNORECASE),
    re.compile(r"(^|/)token\.json$", re.IGNORECASE),
    re.compile(r"service[-_]?account[^/]*\.json$", re.IGNORECASE),
    re.compile(r"keychain", re.IGNORECASE),
]

# Hard-blocked destructive or privileged shell patterns (never overrideable)
HARD_DENY_SHELL_PATTERNS = [
    re.compile(r"\brm\s+-[a-z]*(?:r[a-z]*f|f[a-z]*r)[a-z]*\s+(/|~|\$HOME)(?:\s|$|\*)"),
    re.compile(r"\bmkfs\b"),
    re.compile(r"\bdd\s+if="),
    re.compile(r"\bsudo\b"),
    re.compile(r"\bsecurity\s+find-(generic|internet)-password\b"),
    re.compile(r"\bprintenv\b|\benv\b\s*($|\|)"),
    re.compile(r"\bexport\s+cookies\b", re.IGNORECASE),
]

# Confirm-gated actions (delete, send, post, buy, submit, push, settings)
CONFIRM_SHELL_PATTERNS = [
    re.compile(r"\b(rm|unlink|mv|chmod|chown|kill|pkill|shutdown|reboot)\b"),
    re.compile(r"\bgit\s+(push|reset|clean|rebase|checkout\s+--)\b"),
    re.compile(r"\b(curl|wget)\b.*(-X\s*(POST|PUT|DELETE|PATCH)|-d\s|--data)"),
    re.compile(r"\b(send|mail|osascript|defaults\s+write|networksetup|passwd)\b"),
]

# Narrow safe read-only shell command prefixes
SAFE_SHELL_PREFIXES = (
    ("ls",),
    ("pwd",),
    ("date",),
    ("uname",),
    ("whoami",),
    ("wc",),
    ("head",),
    ("tail",),
    ("git", "status"),
    ("git", "diff"),
    ("git", "log"),
    ("git", "branch"),
    ("python3", "--version"),
    ("python3", "scripts/verify_all.py"),
)

SHELL_META_CHARS = ("&&", "||", ";", "|", chr(96), "$(", ">", "<")
PATH_ARG_KEYS = {"path", "repo_path", "cwd", "target", "stage_dir", "file"}


@dataclass
class SafetyDecision:
    verdict: str  # "allow" | "confirm" | "deny"
    reason: str


def _contains_secret_target(text: str) -> bool:
    norm = text.replace("\\", "/").strip()
    if not norm:
        return False
    if SAFE_ENV_TEMPLATE_RE.search(norm):
        return False
    return any(p.search(norm) for p in SECRET_PATH_PATTERNS)


def resolve_safe_path(raw_path: str, cwd: Optional[Path] = None) -> Path:
    """Expand ~ and resolve symlinks and '..' segments before safety checks."""
    p = Path(raw_path).expanduser()
    if not p.is_absolute() and cwd is not None:
        p = cwd.expanduser() / p
    return p.resolve(strict=False)


def is_secret_path(raw_path: str, cwd: Optional[Path] = None) -> bool:
    """Check both the raw path and its symlink/.. resolved canonical target."""
    if _contains_secret_target(raw_path):
        return True
    try:
        resolved = resolve_safe_path(raw_path, cwd=cwd)
        if _contains_secret_target(str(resolved)):
            return True
    except (OSError, RuntimeError, ValueError):
        pass
    return False


def _shell_targets_secret(cmd: str, cwd: Optional[Path] = None) -> Optional[str]:
    if _contains_secret_target(cmd):
        return cmd
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split()
    # POSIX splitting eats the backslashes in Windows paths, so also read them as written.
    try:
        raw = shlex.split(cmd, posix=False)
    except ValueError:
        raw = cmd.split()
    for tok in tokens[1:] + [t.strip("\"'") for t in raw[1:]]:
        if not tok or tok.startswith("-"):
            continue
        if is_secret_path(tok, cwd=cwd):
            return tok
    return None


def _is_safe_readonly_shell(cmd: str) -> bool:
    if any(meta in cmd for meta in SHELL_META_CHARS):
        return False
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return False
    if not tokens:
        return False
    for prefix in SAFE_SHELL_PREFIXES:
        if tuple(tokens[: len(prefix)]) == prefix:
            return True
    return False


def evaluate_safety(
    cartridge: Cartridge,
    args: Dict[str, Any],
    approved: bool = False,
    cwd: Optional[Path] = None,
) -> SafetyDecision:
    """Deterministic Tier 2 safety gate. Never trusts the LLM's own risk field."""
    effective_cwd = cwd
    if effective_cwd is None and isinstance(args.get("cwd"), str) and args["cwd"].strip():
        effective_cwd = Path(args["cwd"]).expanduser()

    # 1. Inspect all string arguments (raw + symlink/.. resolved for path args)
    for k, val in args.items():
        if not isinstance(val, str):
            continue
        if k in PATH_ARG_KEYS or cartridge.executor in ("file_read", "file_write", "file_list"):
            if is_secret_path(val, cwd=effective_cwd):
                return SafetyDecision("deny", f"Blocked secret/credential path in arg '{k}'.")
        elif _contains_secret_target(val):
            return SafetyDecision("deny", f"Blocked secret/credential access in arg '{k}'.")

    # 2. Executor-specific hard checks
    if cartridge.executor == "shell":
        cmd = str(args.get("command", "")).strip()
        bad_tok = _shell_targets_secret(cmd, cwd=effective_cwd)
        if bad_tok is not None:
            return SafetyDecision("deny", f"Blocked secret/credential access in shell command ({bad_tok}).")
        for pat in HARD_DENY_SHELL_PATTERNS:
            if pat.search(cmd):
                return SafetyDecision("deny", "Hard-blocked unsafe shell command pattern.")
        if _is_safe_readonly_shell(cmd):
            return SafetyDecision("allow", "Allowlisted read-only shell command.")
        for pat in CONFIRM_SHELL_PATTERNS:
            if pat.search(cmd):
                if approved:
                    return SafetyDecision("allow", "Explicitly approved sensitive shell command.")
                return SafetyDecision("confirm", "Shell command modifies state, deletes, sends, or pushes.")
        if approved:
            return SafetyDecision("allow", "Explicitly approved shell command.")
        return SafetyDecision("confirm", "Non-allowlisted shell command requires explicit OK.")

    if cartridge.executor == "http":
        method = str(args.get("method", "GET")).upper()
        url = str(args.get("url", ""))
        if method != "GET":
            if approved:
                return SafetyDecision("allow", f"Explicitly approved HTTP {method}.")
            return SafetyDecision("confirm", f"HTTP {method} sends/mutates data; requires OK.")
        if not (url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
            if approved:
                return SafetyDecision("allow", "Explicitly approved external HTTP GET.")
            return SafetyDecision("confirm", "External HTTP request requires explicit OK.")
        return SafetyDecision("allow", "Localhost read-only HTTP GET.")

    if cartridge.executor == "file_write":
        if approved:
            return SafetyDecision("allow", "Explicitly approved file write.")
        return SafetyDecision("confirm", "Writing or overwriting files requires explicit OK.")

    if cartridge.executor in ("macos_open", "macos_shortcut"):
        if approved:
            return SafetyDecision("allow", f"Explicitly approved {cartridge.executor}.")
        return SafetyDecision("confirm", f"Triggering macOS action ({cartridge.executor}) requires OK.")

    # 3. Respect cartridge-declared confirm risk as floor
    if cartridge.risk == "confirm":
        if approved:
            return SafetyDecision("allow", "Explicitly approved confirm-risk cartridge.")
        return SafetyDecision("confirm", f"Cartridge '{cartridge.name}' requires explicit OK.")

    return SafetyDecision("allow", f"Safe read-only cartridge '{cartridge.name}'.")

REDACTED_MARKER = "[REDACTED_SECRET]"

SECRET_VALUE_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), REDACTED_MARKER),
    (re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}\b"), REDACTED_MARKER),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), REDACTED_MARKER),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"), REDACTED_MARKER),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), REDACTED_MARKER),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), REDACTED_MARKER),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), REDACTED_MARKER),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{20,}\b"), f"Bearer {REDACTED_MARKER}"),
    (
        re.compile(
            r"(\b(?:[A-Z0-9_]*?(?:API_?KEY|SECRET_?KEY|ACCESS_?TOKEN|AUTH_?TOKEN|PRIVATE_?KEY|CLIENT_?SECRET|PASSWORD|PASSWD|TOKEN))\s*[:=]\s*['\"]?)([^\s'\"#,;]{8,})(['\"]?)",
            re.IGNORECASE,
        ),
        rf"\1{REDACTED_MARKER}\3",
    ),
]


def redact_secrets(text: str) -> str:
    """Redact API keys, tokens, private keys, and secret assignments from tool output."""
    if not text:
        return text
    redacted = text
    for pat, repl in SECRET_VALUE_PATTERNS:
        redacted = pat.sub(repl, redacted)
    return redacted

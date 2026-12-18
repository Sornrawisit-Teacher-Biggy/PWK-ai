"""Shared safety guards and evidence logging for the PWK Vision OS survey tools.

Every tool in this package is READ-ONLY toward the device:
  * targets must be private / link-local / loopback addresses (never the internet)
  * HTTP: only GET/HEAD, and only URLs that pass ``url_is_safe_to_fetch``
  * no credential guessing: credentials are used only when the operator supplies them
  * nothing is ever POSTed, uploaded, flashed, reset or rebooted
"""
from __future__ import annotations

import datetime as _dt
import getpass
import hashlib
import ipaddress
import json
import os
import platform
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple
from urllib.parse import urlsplit

TOOL_VERSION = "0.1.0"

# Root of the vision-os project (tools/pwkvos/common.py -> vision-os/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVIDENCE_DIR = PROJECT_ROOT / "evidence"

# Words that mark a static page name as possibly state-changing. Static pages
# whose names contain these are recorded but never requested.
STRONG_DANGEROUS_WORDS = (
    "reboot", "restart", "reset", "factory", "upgrade", "update", "upload",
    "firmware", "flash", "format", "delete", "erase", "calib", "restore",
    "import", "shutdown", "poweroff", "logout", "maint",
)
# Broader list used for dynamic endpoints (CGI query names) and for flagging forms.
DANGEROUS_WORDS = STRONG_DANGEROUS_WORDS + (
    "default", "remove", "save", "apply", "submit", "write", "commit", "set",
    "modify", "clear", "ptz", "reload", "record", "add", "del",
)
# Short words that only match at the start of a token (setxxx, delxxx, addxxx)
# when the token is not an ordinary word such as "settings"/"address"/"delta".
_SHORT_WORD_EXCEPTIONS = ("setting", "setup", "address", "addr", "delay", "delta")

# Extensions that are normally static content (safe to GET).
STATIC_EXTENSIONS = (
    ".htm", ".html", ".js", ".css", ".png", ".gif", ".jpg", ".jpeg", ".ico",
    ".bmp", ".svg", ".xml", ".txt", ".asp",  # .asp pages on these devices render forms
)

_WORD_SPLIT = re.compile(r"[^a-z0-9]+")


class SafetyError(RuntimeError):
    """Raised when an action would violate the read-only policy."""


def check_target(host: str) -> str:
    """Return ``host`` if it is a private/link-local/loopback IP; raise otherwise.

    Hostnames are refused on purpose: the operator must name the exact device IP.
    """
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise SafetyError(f"target must be a literal IP address, got {host!r}") from exc
    if not (ip.is_private or ip.is_link_local or ip.is_loopback):
        raise SafetyError(f"refusing non-private target {host} (lab network only)")
    if ip.is_multicast or ip.is_unspecified:
        raise SafetyError(f"refusing multicast/unspecified target {host}")
    return str(ip)


def _tokens(text: str) -> Iterable[str]:
    return [t for t in _WORD_SPLIT.split(text.lower()) if t]


def dangerous_reason(url_or_path: str, words: Iterable[str] = DANGEROUS_WORDS) -> Optional[str]:
    """Return the matching dangerous word if the URL/path looks state-changing.

    A token matches when it equals a word or starts with it (``setnetattr``,
    ``rebootdevice``); strong words also match inside a token (``sysreset``). Ordinary words like ``settings``/``address`` are exempt
    from the short-word rule. Conservative on purpose.
    """
    for tok in _tokens(url_or_path):
        for word in words:
            if tok == word:
                return word
            if word in STRONG_DANGEROUS_WORDS and word in tok:  # sysreset, dorebootnow
                return word
            if tok.startswith(word):
                if len(word) <= 3 and tok.startswith(_SHORT_WORD_EXCEPTIONS):
                    continue
                return word
    return None


def url_is_safe_to_fetch(url: str, *, allow_readonly_cgi: bool = False) -> Tuple[bool, str]:
    """Decide whether a URL may be fetched with GET.

    Returns (allowed, reason). Static files with harmless names are allowed.
    CGI-style URLs are allowed only when ``allow_readonly_cgi`` is set AND every
    ``cmd=``/``action=`` value starts with ``get`` AND no dangerous word appears.
    """
    parts = urlsplit(url)
    path = parts.path or "/"
    query = parts.query
    if path == "/" and not query:
        return True, "root page"
    word = dangerous_reason(path, STRONG_DANGEROUS_WORDS)
    if word:
        return False, f"path contains '{word}'"
    is_static = path.lower().endswith(STATIC_EXTENSIONS) or path.endswith("/")
    if is_static and not query:
        return True, "static resource"
    word = dangerous_reason(path)
    if word:
        return False, f"dynamic path contains '{word}'"
    if not allow_readonly_cgi:
        return False, "dynamic endpoint (use --try-readonly-cgi to allow get* commands)"
    # Read-only CGI mode: require explicit get-commands only.
    params = [p.split("=", 1) for p in query.split("&") if p]
    cmds = [v.lower() for k, *rest in params for v in rest if k.lower() in ("cmd", "action", "op")]
    if not cmds:
        return False, "dynamic endpoint without explicit cmd=get*"
    for value in cmds:
        if not value.startswith("get"):
            return False, f"cmd '{value}' is not a get-command"
    other = "&".join(f"{p[0]}" for p in params if p[0].lower() not in ("cmd", "action", "op"))
    word = dangerous_reason(other)
    if word:
        return False, f"query contains '{word}'"
    return True, "read-only get command"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def redact(value: Any, secrets: Iterable[str]) -> Any:
    """Recursively replace secret strings with ``***``."""
    secrets = [s for s in secrets if s]
    if isinstance(value, str):
        for s in secrets:
            value = value.replace(s, "***")
        return value
    if isinstance(value, dict):
        return {k: redact(v, secrets) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, secrets) for v in value]
    return value


class Evidence:
    """A timestamped evidence folder with raw files, result.json and SHA256SUMS."""

    def __init__(self, step: str, root: Optional[Path] = None, secrets: Iterable[str] = ()):
        root = Path(root) if root else DEFAULT_EVIDENCE_DIR
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.dir = root / f"{stamp}_{step}"
        n = 1
        while self.dir.exists():
            n += 1
            self.dir = root / f"{stamp}_{step}_{n}"
        self.dir.mkdir(parents=True)
        self.step = step
        self.secrets = list(secrets)
        self.started = now_iso()
        self.log_lines = []

    def log(self, message: str) -> None:
        line = f"[{now_iso()}] {redact(message, self.secrets)}"
        self.log_lines.append(line)
        print(line, flush=True)

    def save_bytes(self, name: str, data: bytes) -> Path:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")[:120] or "file"
        path = self.dir / safe
        n = 1
        while path.exists():
            n += 1
            path = self.dir / f"{n}_{safe}"
        path.write_bytes(data)
        return path

    def save_text(self, name: str, text: str) -> Path:
        return self.save_bytes(name, redact(text, self.secrets).encode("utf-8"))

    def finish(self, result: Dict[str, Any], args: Optional[Dict[str, Any]] = None) -> Path:
        meta = {
            "step": self.step,
            "tool_version": TOOL_VERSION,
            "started": self.started,
            "finished": now_iso(),
            "operator_host": {
                "os": platform.platform(),
                "python": sys.version.split()[0],
                "user": _safe_user(),
            },
            "args": redact(args or {}, self.secrets),
            "policy": "read-only; no write/flash/reset; operator-supplied credentials only",
        }
        (self.dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
        (self.dir / "result.json").write_text(
            json.dumps(redact(result, self.secrets), ensure_ascii=False, indent=2), "utf-8"
        )
        (self.dir / "log.txt").write_text("\n".join(self.log_lines) + "\n", "utf-8")
        sums = []
        for path in sorted(self.dir.iterdir()):
            if path.is_file() and path.name != "SHA256SUMS":
                sums.append(f"{sha256_file(path)}  {path.name}")
        (self.dir / "SHA256SUMS").write_text("\n".join(sums) + "\n", "utf-8")
        print(f"\nEvidence saved: {self.dir}")
        return self.dir


def _safe_user() -> str:
    try:
        return getpass.getuser()
    except Exception:  # pragma: no cover - platform dependent
        return "unknown"


def ask_password(user: Optional[str], env_var: str = "PWKVOS_PASSWORD") -> Optional[str]:
    """Return a password from env or interactive prompt; never from argv."""
    if not user:
        return None
    pw = os.environ.get(env_var)
    if pw is not None:
        return pw
    if sys.stdin.isatty():
        return getpass.getpass(f"Password for {user} (not stored): ")
    return None

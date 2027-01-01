"""Conservative redaction for values that may appear in a published artifact."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SECRET_WORD = re.compile(
    r"(?i)(?:token|secret|password|passwd|api[-_]?key|authorization|bearer|cookie|"
    r"credential|session|private[-_]?key|access[-_]?key)"
)
_TOKEN_SHAPE = re.compile(
    r"(?i)(?:gh[pousr]_[A-Za-z0-9_]{12,}|sk-[A-Za-z0-9_-]{12,}|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[A-Z0-9]{16}|"
    r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})"
)
_ASSIGNMENT = re.compile(r"^([A-Za-z_][A-Za-z0-9_.-]*)=(.*)$", re.DOTALL)
_FLAG = re.compile(r"^--?([A-Za-z0-9_.-]+)(?:=(.*))?$", re.DOTALL)
_URL_IN_TEXT = re.compile(r"(?i)\bhttps?://[^\s<>\"']+")
_BEARER_VALUE = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{12,}")
_INLINE_SECRET = re.compile(
    r"(?i)\b(token|api[-_]?key|secret|password|passwd|authorization|cookie)"
    r"\s*([:=])\s*([\"']?)([^\s,;\"']{6,})"
)


def _redact_token_shapes(value: str) -> str:
    if _TOKEN_SHAPE.search(value):
        value = _TOKEN_SHAPE.sub("<redacted>", value)
    if _BEARER_VALUE.search(value):
        value = _BEARER_VALUE.sub(r"\1 <redacted>", value)
    if _INLINE_SECRET.search(value):
        def replace_inline(match: re.Match[str]) -> str:
            candidate = match.group(4)
            if candidate.casefold() in {"<redacted>", "%3credacted%3e", "redacted"}:
                return match.group(0)
            return f"{match.group(1)}{match.group(2)}{match.group(3)}<redacted>"

        value = _INLINE_SECRET.sub(replace_inline, value)
    return value


def redact_text(value: str) -> str:
    """Hide credential-shaped substrings without changing ordinary prose."""
    value = _URL_IN_TEXT.sub(lambda match: redact_url(match.group(0)), value)
    return _redact_token_shapes(value)


def redact_value(value: Any, *, depth: int = 0) -> Any:
    """Recursively redact credential-shaped strings in JSON-like values."""
    if depth > 64:
        return "<truncated>"
    if isinstance(value, str):
        return redact_url(value)
    if isinstance(value, list):
        return [redact_value(item, depth=depth + 1) for item in value]
    if isinstance(value, dict):
        return {
            str(key): redact_value(item, depth=depth + 1)
            for key, item in value.items()
        }
    return value


def is_sensitive_key(key: str) -> bool:
    return bool(_SECRET_WORD.search(key))


def redact_url(value: str) -> str:
    """Remove URL userinfo and redact sensitive query values."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return _redact_token_shapes(value)
    if not parts.scheme or not parts.netloc:
        return _redact_token_shapes(value)

    hostname = parts.hostname or ""
    if ":" in hostname and not hostname.startswith("["):
        hostname = f"[{hostname}]"
    try:
        port = f":{parts.port}" if parts.port is not None else ""
    except ValueError:
        port = ""
    userinfo = "<redacted>@" if parts.username or parts.password else ""
    netloc = f"{userinfo}{hostname}{port}"
    query = urlencode(
        [
            (key, "<redacted>" if is_sensitive_key(key) else _redact_token_shapes(item))
            for key, item in parse_qsl(parts.query, keep_blank_values=True)
        ],
        doseq=True,
    )
    fragment = _redact_token_shapes(parts.fragment)
    if fragment and _SECRET_WORD.search(fragment):
        fragment = "<redacted>"
    return urlunsplit((parts.scheme, netloc, parts.path, query, fragment))


def sanitize_argv(argv: list[str]) -> list[str]:
    """Keep a useful command preview while redacting likely inline credentials."""
    sanitized: list[str] = []
    redact_next = False
    for raw in argv:
        item = str(raw)
        if redact_next:
            sanitized.append("<redacted>")
            redact_next = False
            continue

        flag = _FLAG.match(item)
        if flag:
            name, attached = flag.groups()
            if is_sensitive_key(name):
                sanitized.append(f"{item.split('=', 1)[0]}=<redacted>" if attached is not None else item)
                redact_next = attached is None
                continue

        assignment = _ASSIGNMENT.match(item)
        if assignment:
            key, val = assignment.groups()
            if is_sensitive_key(key):
                sanitized.append(f"{key}=<redacted>")
            else:
                sanitized.append(f"{key}={redact_url(val)}")
            continue

        sanitized.append(redact_url(item))
    return sanitized


def sanitize_header_names(headers: list[str]) -> list[str]:
    names: list[str] = []
    for header in headers:
        name = header.split(":", 1)[0].strip()
        if name and name.casefold() not in {existing.casefold() for existing in names}:
            names.append(name)
    return names

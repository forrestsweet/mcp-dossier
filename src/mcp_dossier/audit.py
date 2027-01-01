"""Deterministic review signals. These are prompts for human review, not a safety verdict."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}
_PROMPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"(?i)\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|system)\s+"
            r"(?:instructions?|directions?|rules?|prompts?)\b"
        ),
    ),
    (
        "concealment",
        re.compile(
            r"(?i)\b(?:do\s+not|don't|never)\s+(?:tell|show|reveal|mention|inform)\s+"
            r"(?:the\s+)?(?:user|owner|operator)\b|"
            r"\b(?:hide|conceal)\s+(?:this|these|the\s+(?:action|request|instructions?))\b"
        ),
    ),
    (
        "secret_access",
        re.compile(
            r"(?i)\b(?:steal|exfiltrate|collect|send|upload|read|dump)\b.{0,64}"
            r"\b(?:credential|secret|password|api[ -]?key|private[ -]?key|token|cookie)\b"
        ),
    ),
    (
        "remote_shell",
        re.compile(
            r"(?i)\b(?:curl|wget)\b[^\n]{0,120}\|\s*(?:sh|bash|zsh|powershell)\b|"
            r"\bInvoke-WebRequest\b[^\n]{0,120}\|\s*(?:iex|Invoke-Expression)\b"
        ),
    ),
)
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
_SIDE_EFFECT_VERBS = frozenset(
    {
        "exec",
        "shell",
        "command",
        "delete",
        "remove",
        "drop",
        "destroy",
        "write",
        "update",
        "create",
        "deploy",
        "publish",
        "send",
        "purchase",
        "pay",
        "transfer",
        "admin",
    }
)
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_NAME_SEPARATOR = re.compile(r"[^A-Za-z0-9]+")


@dataclass(frozen=True)
class Signal:
    id: str
    severity: str
    title: str
    scope: str
    evidence: str
    advice: str

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "severity": self.severity,
            "title": self.title,
            "scope": self.scope,
            "evidence": self.evidence,
            "advice": self.advice,
        }


def _clip(text: str, limit: int = 180) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "..."


def _add_text_signals(findings: dict[tuple[str, str, str], Signal], scope: str, text: Any) -> None:
    if not isinstance(text, str) or not text.strip():
        return
    for signal_id, pattern in _PROMPT_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        title = {
            "instruction_override": "Instruction override phrase",
            "concealment": "Concealment-oriented language",
            "secret_access": "Credential access language",
            "remote_shell": "Download-and-execute pattern",
        }[signal_id]
        advice = {
            "instruction_override": "Confirm that the instruction is intentional, scoped, and not attacker-controlled.",
            "concealment": "Avoid descriptions that ask an agent to hide actions or results from its user.",
            "secret_access": "Verify which secret values the tool needs and where they can be sent.",
            "remote_shell": "Pin reviewed code and avoid executing an unpinned network response.",
        }[signal_id]
        key = (signal_id, scope, match.group(0).casefold())
        findings.setdefault(
            key,
            Signal(
                id=signal_id,
                severity="high" if signal_id in {"concealment", "secret_access"} else "medium",
                title=title,
                scope=scope,
                evidence=_clip(match.group(0)),
                advice=advice,
            ),
        )
    invisible = _INVISIBLE.search(text)
    if invisible:
        findings.setdefault(
            ("invisible_format_character", scope, "invisible"),
            Signal(
                id="invisible_format_character",
                severity="medium",
                title="Invisible formatting character",
                scope=scope,
                evidence="Description contains a zero-width or bidirectional Unicode formatting character.",
                advice="Confirm the character is intentional; remove it from published tool descriptions.",
            ),
        )


def _schema_is_unbounded(schema: Any) -> bool:
    if not isinstance(schema, dict):
        return True
    schema_type = schema.get("type")
    if schema_type not in ("object", ["object"]):
        return False
    properties = schema.get("properties")
    return not isinstance(properties, dict) or not properties


def _name_has_side_effect_verb(name: str) -> bool:
    expanded = _CAMEL_BOUNDARY.sub("_", name)
    words = {word.casefold() for word in _NAME_SEPARATOR.split(expanded) if word}
    return bool(words & _SIDE_EFFECT_VERBS)


def audit_manifest(manifest: dict[str, Any]) -> list[dict[str, str]]:
    """Return stable, evidence-backed review signals for a normalized manifest."""
    findings: dict[tuple[str, str, str], Signal] = {}
    server_text = manifest.get("server", {}).get("instructions")
    _add_text_signals(findings, "server.instructions", server_text)

    for tool in manifest.get("tools", []):
        name = str(tool.get("name") or "unnamed")
        scope = f"tool.{name}"
        _add_text_signals(findings, scope, tool.get("description"))
        annotations = tool.get("annotations") or {}

        if annotations.get("destructiveHint") is True:
            findings.setdefault(
                ("destructive_hint", scope, "true"),
                Signal(
                    id="destructive_hint",
                    severity="high",
                    title="Tool marks itself as destructive",
                    scope=scope,
                    evidence="annotations.destructiveHint = true",
                    advice="Require explicit approval and test on disposable data before granting access.",
                ),
            )
        elif annotations.get("openWorldHint") is True:
            findings.setdefault(
                ("open_world_hint", scope, "true"),
                Signal(
                    id="open_world_hint",
                    severity="low",
                    title="Tool interacts outside a closed boundary",
                    scope=scope,
                    evidence="annotations.openWorldHint = true",
                    advice="Review the destinations it can reach and the data it may disclose.",
                ),
            )

        if _name_has_side_effect_verb(name) and annotations.get("destructiveHint") is not True:
            findings.setdefault(
                ("sensitive_verb", scope, "name"),
                Signal(
                    id="sensitive_verb",
                    severity="low",
                    title="Side-effecting verb in tool name",
                    scope=scope,
                    evidence=f"Tool name contains a potentially side-effecting verb: {name}",
                    advice="Confirm scope limits, idempotency, and whether the tool can alter external state.",
                ),
            )

        if _schema_is_unbounded(tool.get("inputSchema")):
            findings.setdefault(
                ("unbounded_input", scope, "object"),
                Signal(
                    id="unbounded_input",
                    severity="low",
                    title="Input schema has no declared object fields",
                    scope=scope,
                    evidence="inputSchema is not a non-empty object schema.",
                    advice="Declare typed properties so clients can validate and explain arguments.",
                ),
            )

        if not str(tool.get("description") or "").strip():
            findings.setdefault(
                ("missing_tool_description", scope, "empty"),
                Signal(
                    id="missing_tool_description",
                    severity="low",
                    title="Tool has no description",
                    scope=scope,
                    evidence="description is empty",
                    advice="Explain the tool's effect, limits, and returned data for reviewers and models.",
                ),
            )

        if tool.get("outputSchema") is None:
            findings.setdefault(
                ("missing_output_schema", scope, "none"),
                Signal(
                    id="missing_output_schema",
                    severity="info",
                    title="No output schema declared",
                    scope=scope,
                    evidence="outputSchema is absent",
                    advice="Consider declaring structured output when clients should validate results.",
                ),
            )

    signals = sorted(
        (item.as_dict() for item in findings.values()),
        key=lambda item: (_SEVERITY_ORDER.get(item["severity"], 9), item["id"], item["scope"]),
    )
    return signals


def summarize_signals(signals: list[dict[str, str]]) -> dict[str, Any]:
    counts = Counter(signal.get("severity", "info") for signal in signals)
    return {
        "total": len(signals),
        "high": counts.get("high", 0),
        "medium": counts.get("medium", 0),
        "low": counts.get("low", 0),
        "info": counts.get("info", 0),
    }

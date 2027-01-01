"""Command-line entry point for MCP Dossier."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .protocol import DEFAULT_PROTOCOL_VERSION, ProbeError, probe_server
from .render import render_badge, render_llms, render_manifest, render_report

_SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-dossier",
        description="Probe a Model Context Protocol server and generate an offline capability dossier.",
    )
    parser.add_argument("--version", action="version", version=f"mcp-dossier {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    probe = subparsers.add_parser(
        "probe",
        help="connect to a live MCP server and render its advertised surface",
        description=(
            "Perform an MCP initialize handshake, list advertised capabilities, and write a "
            "self-contained HTML report. Pass a stdio server command after --, or use --http URL."
        ),
    )
    probe.add_argument("--http", metavar="URL", help="connect to a Streamable HTTP MCP endpoint")
    probe.add_argument(
        "--header",
        action="append",
        default=[],
        metavar="NAME: VALUE",
        help="HTTP request header (repeatable; values are never written to the report)",
    )
    probe.add_argument(
        "--env",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="environment variable for a stdio server (repeatable; values are never written)",
    )
    probe.add_argument("--timeout", type=float, default=10.0, metavar="SECONDS", help="per-request timeout")
    probe.add_argument(
        "--protocol-version",
        default=DEFAULT_PROTOCOL_VERSION,
        metavar="VERSION",
        help=f"protocol version requested during initialize (default: {DEFAULT_PROTOCOL_VERSION})",
    )
    probe.add_argument("--out", default="mcp-dossier.html", metavar="FILE", help="HTML report path")
    probe.add_argument("--manifest", metavar="FILE", help="also write normalized JSON manifest")
    probe.add_argument("--llms", metavar="FILE", help="also write a compact llms.txt overview")
    probe.add_argument("--badge", metavar="FILE", help="also write a static SVG badge")
    probe.add_argument(
        "--fail-on",
        choices=("none", "high", "medium", "low"),
        default="none",
        help="exit 2 when a review signal at or above this severity is present",
    )
    probe.add_argument(
        "server_command",
        nargs=argparse.REMAINDER,
        metavar="-- COMMAND [ARG ...]",
        help="stdio MCP server command, introduced by --",
    )

    render = subparsers.add_parser("render", help="re-render an existing JSON manifest")
    render.add_argument("manifest", metavar="FILE")
    render.add_argument("--out", default="mcp-dossier.html", metavar="FILE")
    render.add_argument("--llms", metavar="FILE")
    render.add_argument("--badge", metavar="FILE")
    render.add_argument("--json", dest="json_out", metavar="FILE", help="normalize and rewrite the JSON manifest")

    return parser


def _parse_env(values: list[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw in values:
        key, separator, value = raw.partition("=")
        if not separator or not key or "\x00" in key or "\x00" in value:
            raise ProbeError(f"Invalid --env value {raw!r}; expected KEY=VALUE")
        parsed[key] = value
    return parsed


def _write(path: str, content: str) -> None:
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise ProbeError(f"Could not write {path!r}: {exc}") from exc


def _fail_threshold_met(signals: list[dict[str, str]], threshold: str) -> bool:
    if threshold == "none":
        return False
    limit = _SEVERITY_RANK[threshold]
    return any(_SEVERITY_RANK.get(signal.get("severity", "info"), 0) >= limit for signal in signals)


def _run_probe(args: argparse.Namespace) -> int:
    command = list(args.server_command)
    if command and command[0] == "--":
        command = command[1:]
    if args.http and command:
        raise ProbeError("Use either --http URL or a stdio command after --, not both")
    if not args.http and not command:
        raise ProbeError("Provide a stdio command after --, for example: mcp-dossier probe -- python server.py")

    manifest = probe_server(
        command=command or None,
        env_overrides=_parse_env(args.env),
        url=args.http,
        headers=args.header,
        timeout=args.timeout,
        protocol_version=args.protocol_version,
    )
    _write(args.out, render_report(manifest))
    if args.manifest:
        _write(args.manifest, render_manifest(manifest))
    if args.llms:
        _write(args.llms, render_llms(manifest))
    if args.badge:
        _write(args.badge, render_badge(manifest))

    server = manifest["server"]
    summary = manifest["summary"]
    signals = summary["signals"]
    print(
        f"Wrote {args.out} for {server['name']} "
        f"({summary['tools']} tools, {summary['resources']} resources, {summary['prompts']} prompts)"
    )
    print(
        "Review signals: "
        f"{signals['total']} total ({signals['high']} high, {signals['medium']} medium, "
        f"{signals['low']} low, {signals['info']} info)"
    )
    return 2 if _fail_threshold_met(manifest["signals"], args.fail_on) else 0


def _run_render(args: argparse.Namespace) -> int:
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProbeError(f"Could not read manifest {args.manifest!r}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != "mcp-dossier/v1":
        raise ProbeError("Input is not an mcp-dossier/v1 manifest")
    try:
        _write(args.out, render_report(manifest))
        if args.llms:
            _write(args.llms, render_llms(manifest))
        if args.badge:
            _write(args.badge, render_badge(manifest))
        if args.json_out:
            _write(args.json_out, render_manifest(manifest))
    except (KeyError, TypeError, ValueError) as exc:
        raise ProbeError(f"Manifest {args.manifest!r} is incomplete or malformed: {exc}") from exc
    print(f"Wrote {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "probe":
            return _run_probe(args)
        if args.command == "render":
            return _run_render(args)
    except ProbeError as exc:
        print(f"mcp-dossier: {exc}", file=sys.stderr)
        return 1
    parser.print_help()
    return 1

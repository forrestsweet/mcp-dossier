"""Small stdlib-only MCP client used to collect a factual capability snapshot."""

from __future__ import annotations

import json
import math
import os
import queue
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable
from urllib.parse import urlparse

from . import __version__
from .audit import audit_manifest, summarize_signals
from .redact import redact_text, redact_url, redact_value, sanitize_argv, sanitize_header_names

DEFAULT_PROTOCOL_VERSION = "2025-11-25"
_MAX_PAGES = 100
_MAX_ITEMS = 5000
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class ProbeError(RuntimeError):
    """A protocol, transport, or server error with safe user-facing text."""


class JsonRpcError(ProbeError):
    def __init__(self, code: Any, message: str) -> None:
        super().__init__(f"JSON-RPC error {code}: {redact_text(str(message))}")
        self.code = code


@dataclass(frozen=True)
class TransportSpec:
    kind: str
    command: tuple[str, ...] = ()
    env_keys: tuple[str, ...] = ()
    url: str | None = None
    header_names: tuple[str, ...] = ()


class _NoCrossOriginRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urlparse(req.full_url)
        new = urlparse(newurl)
        if (old.scheme, old.hostname, old.port) != (new.scheme, new.hostname, new.port):
            raise ProbeError("Refused a cross-origin redirect while preserving MCP request headers")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Transport:
    def request(self, method: str, params: dict[str, Any] | None, timeout: float) -> Any:
        raise NotImplementedError

    def notify(self, method: str, params: dict[str, Any] | None) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


class StdioTransport(_Transport):
    def __init__(self, command: list[str], env_overrides: dict[str, str]) -> None:
        child_env = os.environ.copy()
        child_env.update(env_overrides)
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=child_env,
            )
        except OSError as exc:
            raise ProbeError(f"Could not start MCP command: {exc}") from exc
        self._messages: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._stderr_tail: list[str] = []
        self._next_id = 1
        self._lock = threading.Lock()
        self._stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self._stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
        self._stdout_thread.start()
        self._stderr_thread.start()

    def _read_stdout(self) -> None:
        assert self._process.stdout is not None
        try:
            for line in self._process.stdout:
                try:
                    self._messages.put(("json", json.loads(line)))
                except json.JSONDecodeError:
                    self._messages.put(("noise", redact_text(line.rstrip())[:500]))
        except ValueError:
            pass
        self._messages.put(("eof", None))

    def _read_stderr(self) -> None:
        assert self._process.stderr is not None
        try:
            for line in self._process.stderr:
                text = redact_text(line.rstrip())
                if text:
                    self._stderr_tail.append(text[:500])
                    del self._stderr_tail[:-20]
        except ValueError:
            pass

    def _send(self, payload: dict[str, Any]) -> None:
        assert self._process.stdin is not None
        try:
            self._process.stdin.write(json.dumps(payload, separators=(",", ":")) + "\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise ProbeError(self._exit_message(f"MCP server closed stdin: {exc}")) from exc

    def _exit_message(self, prefix: str) -> str:
        tail = " ".join(self._stderr_tail[-3:])
        suffix = f" Stderr: {tail}" if tail else ""
        return prefix + suffix

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        with self._lock:
            self._send(payload)

    def request(self, method: str, params: dict[str, Any] | None, timeout: float) -> Any:
        with self._lock:
            request_id = self._next_id
            self._next_id += 1
            payload: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
            if params is not None:
                payload["params"] = params
            self._send(payload)
            deadline = time.monotonic() + timeout
            noise = ""
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ProbeError(
                        f"Timed out after {timeout:g}s waiting for {method}"
                        + (f" (ignored stdout: {noise})" if noise else "")
                    )
                try:
                    kind, message = self._messages.get(timeout=remaining)
                except queue.Empty as exc:
                    raise ProbeError(f"Timed out after {timeout:g}s waiting for {method}") from exc
                if kind == "eof":
                    raise ProbeError(self._exit_message(f"MCP server exited during {method}."))
                if kind == "noise":
                    noise = str(message)
                    continue
                if not isinstance(message, dict):
                    continue
                if "id" in message and message.get("id") == request_id:
                    if "error" in message:
                        error = message.get("error") or {}
                        raise JsonRpcError(error.get("code"), error.get("message", "Unknown server error"))
                    return message.get("result")
                if "id" in message and "method" in message:
                    # Rare server-to-client request. Keep the exchange moving without inventing support.
                    self._send(
                        {
                            "jsonrpc": "2.0",
                            "id": message.get("id"),
                            "error": {"code": -32601, "message": "Method not found"},
                        }
                    )

    def close(self) -> None:
        if self._process.poll() is None:
            if self._process.stdin is not None:
                try:
                    self._process.stdin.close()
                except OSError:
                    pass
            try:
                self._process.terminate()
                self._process.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=1.5)
        for stream in (self._process.stdout, self._process.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        self._stdout_thread.join(timeout=0.5)
        self._stderr_thread.join(timeout=0.2)


class HttpTransport(_Transport):
    def __init__(self, url: str, headers: list[str], timeout: float) -> None:
        self._url = url
        self._headers = self._parse_headers(headers)
        self._timeout = timeout
        self._session_id: str | None = None
        self._protocol_version: str | None = None
        self._next_id = 1
        self._opener = urllib.request.build_opener(_NoCrossOriginRedirect())

    @staticmethod
    def _parse_headers(headers: Iterable[str]) -> dict[str, str]:
        parsed: dict[str, str] = {}
        for raw in headers:
            name, separator, value = raw.partition(":")
            if not separator or not name.strip():
                raise ProbeError(f"Invalid header {raw!r}; expected 'Name: value'")
            parsed[name.strip()] = value.strip()
        return parsed

    def _post_payload(self, payload: dict[str, Any], timeout: float) -> Any:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": f"mcp-dossier/{__version__}",
            **self._headers,
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        if self._protocol_version:
            headers["MCP-Protocol-Version"] = self._protocol_version
        request = urllib.request.Request(
            self._url,
            data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=timeout) as response:
                session = response.headers.get("Mcp-Session-Id")
                if session:
                    self._session_id = session
                content_type = response.headers.get_content_type()
                if content_type == "text/event-stream":
                    return self._read_sse(response, payload.get("id"))
                raw_bytes = response.read(_MAX_RESPONSE_BYTES + 1)
                if len(raw_bytes) > _MAX_RESPONSE_BYTES:
                    raise ProbeError(
                        f"MCP response exceeded the {_MAX_RESPONSE_BYTES // (1024 * 1024)} MiB limit"
                    )
                raw = raw_bytes.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise ProbeError(
                f"HTTP {exc.code} from MCP endpoint: {redact_text(body[:500]) or exc.reason}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProbeError(f"HTTP transport failed: {redact_text(str(exc))}") from exc

        if not raw.strip():
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ProbeError(f"MCP endpoint returned invalid JSON: {redact_text(raw[:240])}") from exc

    @staticmethod
    def _read_sse(response: Any, request_id: Any) -> Any:
        data_lines: list[str] = []
        last_message: Any = None
        received = 0

        def consume_event() -> Any:
            nonlocal last_message
            if not data_lines:
                return None
            blob = "\n".join(data_lines)
            data_lines.clear()
            try:
                message = json.loads(blob)
            except json.JSONDecodeError:
                return None
            if isinstance(message, dict):
                if message.get("id") == request_id:
                    return message
                if request_id is None:
                    last_message = message
            return None

        for raw_line in response:
            received += len(raw_line)
            if received > _MAX_RESPONSE_BYTES:
                raise ProbeError(
                    f"MCP SSE response exceeded the {_MAX_RESPONSE_BYTES // (1024 * 1024)} MiB limit"
                )
            line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
            elif not line.strip() and data_lines:
                matched = consume_event()
                if matched is not None:
                    return matched
        matched = consume_event()
        if matched is not None:
            return matched
        if request_id is None and last_message is not None:
            return last_message
        raise ProbeError("SSE response ended without a matching JSON-RPC response")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._post_payload(payload, self._timeout)

    def request(self, method: str, params: dict[str, Any] | None, timeout: float) -> Any:
        request_id = self._next_id
        self._next_id += 1
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        message = self._post_payload(payload, timeout)
        if not isinstance(message, dict):
            raise ProbeError(f"MCP endpoint returned no JSON-RPC envelope for {method}")
        if "error" in message:
            error = message.get("error") or {}
            raise JsonRpcError(error.get("code"), error.get("message", "Unknown server error"))
        return message.get("result")

    def close(self) -> None:
        if not self._session_id:
            return
        headers = {"User-Agent": f"mcp-dossier/{__version__}", **self._headers}
        headers["Mcp-Session-Id"] = self._session_id
        if self._protocol_version:
            headers["MCP-Protocol-Version"] = self._protocol_version
        request = urllib.request.Request(self._url, headers=headers, method="DELETE")
        try:
            with self._opener.open(request, timeout=min(2.0, self._timeout)):
                pass
        except (urllib.error.URLError, TimeoutError, OSError):
            pass


def _result_dict(value: Any, method: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ProbeError(f"{method} returned {type(value).__name__}, expected an object")
    return value


def _collect_pages(
    transport: _Transport,
    method: str,
    timeout: float,
    notes: list[str],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    result_key = {
        "tools/list": "tools",
        "resources/list": "resources",
        "resources/templates/list": "resourceTemplates",
        "prompts/list": "prompts",
    }[method]
    for page in range(_MAX_PAGES):
        params: dict[str, Any] | None = {"cursor": cursor} if cursor else None
        try:
            result = _result_dict(transport.request(method, params, timeout), method)
        except JsonRpcError as exc:
            if exc.code in (-32601, -32602) and page == 0:
                notes.append(f"{method} is not available ({exc})")
                return []
            raise
        entries = result.get(result_key)
        if not isinstance(entries, list):
            entries = []
        for entry in entries:
            if isinstance(entry, dict):
                items.append(entry)
                if len(items) >= _MAX_ITEMS:
                    notes.append(f"{method} truncated at {_MAX_ITEMS} entries")
                    return items
        next_cursor = result.get("nextCursor")
        if not isinstance(next_cursor, str) or not next_cursor:
            return items
        if next_cursor in seen_cursors:
            notes.append(f"{method} repeated cursor {redact_text(next_cursor)!r}; stopped pagination")
            return items
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    notes.append(f"{method} reached the {_MAX_PAGES}-page safety limit")
    return items


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _normalize_tool(item: dict[str, Any]) -> dict[str, Any]:
    annotations = item.get("annotations") if isinstance(item.get("annotations"), dict) else {}
    return {
        "name": redact_text(_string(item.get("name")) or "unnamed"),
        "title": redact_text(title) if (title := _string(item.get("title"))) is not None else None,
        "description": redact_text(_string(item.get("description")) or ""),
        "inputSchema": (
            redact_value(item.get("inputSchema"))
            if isinstance(item.get("inputSchema"), dict)
            else {}
        ),
        "outputSchema": (
            redact_value(item.get("outputSchema"))
            if isinstance(item.get("outputSchema"), dict)
            else None
        ),
        "annotations": {
            key: redact_value(annotations[key])
            for key in (
                "title",
                "readOnlyHint",
                "destructiveHint",
                "idempotentHint",
                "openWorldHint",
            )
            if key in annotations
        },
    }


def _normalize_resource(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "uri": redact_url(_string(item.get("uri")) or ""),
        "name": redact_text(_string(item.get("name")) or "unnamed"),
        "title": redact_text(title) if (title := _string(item.get("title"))) is not None else None,
        "description": redact_text(_string(item.get("description")) or ""),
        "mimeType": redact_text(mime) if (mime := _string(item.get("mimeType"))) is not None else None,
        "size": item.get("size") if isinstance(item.get("size"), (int, float)) else None,
    }


def _normalize_template(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "uriTemplate": redact_url(_string(item.get("uriTemplate")) or ""),
        "name": redact_text(_string(item.get("name")) or "unnamed"),
        "title": redact_text(title) if (title := _string(item.get("title"))) is not None else None,
        "description": redact_text(_string(item.get("description")) or ""),
        "mimeType": redact_text(mime) if (mime := _string(item.get("mimeType"))) is not None else None,
    }


def _normalize_prompt(item: dict[str, Any]) -> dict[str, Any]:
    arguments = []
    for argument in item.get("arguments", []) if isinstance(item.get("arguments"), list) else []:
        if isinstance(argument, dict):
            arguments.append(
                {
                    "name": _string(argument.get("name")) or "unnamed",
                    "description": redact_text(_string(argument.get("description")) or ""),
                    "required": argument.get("required") is True,
                }
            )
    return {
        "name": redact_text(_string(item.get("name")) or "unnamed"),
        "title": redact_text(title) if (title := _string(item.get("title"))) is not None else None,
        "description": redact_text(_string(item.get("description")) or ""),
        "arguments": arguments,
    }


def probe_server(
    *,
    command: list[str] | None = None,
    env_overrides: dict[str, str] | None = None,
    url: str | None = None,
    headers: list[str] | None = None,
    timeout: float = 10.0,
    protocol_version: str = DEFAULT_PROTOCOL_VERSION,
) -> dict[str, Any]:
    """Connect, negotiate, list advertised capabilities, and return a portable manifest."""
    if bool(command) == bool(url):
        raise ProbeError("Choose exactly one transport: a stdio command or --http URL")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ProbeError("--timeout must be greater than zero")

    env_overrides = env_overrides or {}
    headers = headers or []
    if url:
        transport: _Transport = HttpTransport(url, headers, timeout)
        transport_spec = TransportSpec(
            kind="streamable-http",
            url=redact_url(url),
            header_names=tuple(sanitize_header_names(headers)),
        )
    else:
        assert command is not None
        transport = StdioTransport(command, env_overrides)
        transport_spec = TransportSpec(
            kind="stdio",
            command=tuple(sanitize_argv(command)),
            env_keys=tuple(sorted(env_overrides)),
        )

    notes: list[str] = []
    started = time.monotonic()
    try:
        initialize = _result_dict(
            transport.request(
                "initialize",
                {
                    "protocolVersion": protocol_version,
                    "capabilities": {},
                    "clientInfo": {"name": "mcp-dossier", "version": __version__},
                },
                timeout,
            ),
            "initialize",
        )
        negotiated = _string(initialize.get("protocolVersion")) or protocol_version
        if isinstance(transport, HttpTransport):
            transport._protocol_version = negotiated
        transport.notify("notifications/initialized", {})

        capabilities = (
            redact_value(initialize.get("capabilities"))
            if isinstance(initialize.get("capabilities"), dict)
            else {}
        )
        tools_raw: list[dict[str, Any]] = []
        resources_raw: list[dict[str, Any]] = []
        templates_raw: list[dict[str, Any]] = []
        prompts_raw: list[dict[str, Any]] = []

        if "tools" in capabilities:
            tools_raw = _collect_pages(transport, "tools/list", timeout, notes)
        if "resources" in capabilities:
            resources_raw = _collect_pages(transport, "resources/list", timeout, notes)
            templates_raw = _collect_pages(transport, "resources/templates/list", timeout, notes)
        if "prompts" in capabilities:
            prompts_raw = _collect_pages(transport, "prompts/list", timeout, notes)
        for capability in ("tools", "resources", "prompts"):
            if capability not in capabilities:
                notes.append(f"Server did not advertise the {capability} capability")
    finally:
        transport.close()

    server_info = initialize.get("serverInfo") if isinstance(initialize.get("serverInfo"), dict) else {}
    manifest: dict[str, Any] = {
        "schema": "mcp-dossier/v1",
        "generatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "probe": {
            "durationMs": round((time.monotonic() - started) * 1000),
            "requestedProtocolVersion": protocol_version,
            "negotiatedProtocolVersion": negotiated,
            "notes": notes,
        },
        "transport": {
            "kind": transport_spec.kind,
            "url": transport_spec.url,
            "command": list(transport_spec.command),
            "environmentKeys": list(transport_spec.env_keys),
            "headerNames": list(transport_spec.header_names),
        },
        "server": {
            "name": redact_text(_string(server_info.get("name")) or "unnamed-mcp-server"),
            "version": redact_text(version) if (version := _string(server_info.get("version"))) is not None else None,
            "title": redact_text(title) if (title := _string(server_info.get("title"))) is not None else None,
            "description": redact_text(description) if (description := _string(server_info.get("description"))) is not None else None,
            "websiteUrl": redact_url(_string(server_info.get("websiteUrl")) or "")
            if _string(server_info.get("websiteUrl"))
            else None,
            "instructions": redact_text(instructions) if (instructions := _string(initialize.get("instructions"))) is not None else None,
        },
        "capabilities": capabilities,
        "tools": [_normalize_tool(item) for item in tools_raw],
        "resources": [_normalize_resource(item) for item in resources_raw],
        "resourceTemplates": [_normalize_template(item) for item in templates_raw],
        "prompts": [_normalize_prompt(item) for item in prompts_raw],
    }
    manifest["signals"] = audit_manifest(manifest)
    manifest["summary"] = {
        "tools": len(manifest["tools"]),
        "resources": len(manifest["resources"]),
        "resourceTemplates": len(manifest["resourceTemplates"]),
        "prompts": len(manifest["prompts"]),
        "signals": summarize_signals(manifest["signals"]),
    }
    return manifest

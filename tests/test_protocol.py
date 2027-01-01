from __future__ import annotations

import json
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mcp_dossier.protocol import ProbeError, probe_server

FAKE_SERVER = Path(__file__).with_name("fake_server.py")


class StdioProbeTests(unittest.TestCase):
    def test_probe_collects_paginated_surface_and_redacts_secrets(self) -> None:
        manifest = probe_server(
            command=[
                sys.executable,
                str(FAKE_SERVER),
                "--api-key=ghp_abcdefghijklmnopqrstuvwx1234567890",
                "--token",
                "not-for-publication",
            ],
            env_overrides={"DEMO_API_TOKEN": "sk-exampleexampleexampleexample"},
            timeout=5,
        )
        self.assertEqual(manifest["schema"], "mcp-dossier/v1")
        self.assertEqual(manifest["server"]["name"], "mcp-dossier-demo")
        self.assertEqual(manifest["summary"]["tools"], 3)
        self.assertEqual(manifest["summary"]["resources"], 2)
        self.assertEqual(manifest["summary"]["resourceTemplates"], 1)
        self.assertEqual(manifest["summary"]["prompts"], 1)
        self.assertEqual(manifest["transport"]["environmentKeys"], ["DEMO_API_TOKEN"])
        serialized = json.dumps(manifest)
        self.assertNotIn("ghp_abcdef", serialized)
        self.assertNotIn("not-for-publication", serialized)
        self.assertNotIn("sk-example", serialized)
        self.assertIn("--api-key=<redacted>", manifest["transport"]["command"])
        signal_ids = {signal["id"] for signal in manifest["signals"]}
        self.assertIn("destructive_hint", signal_ids)
        self.assertIn("open_world_hint", signal_ids)

    def test_missing_tool_description_is_reported(self) -> None:
        # The bundled demo server has complete descriptions; validate the audit rule directly.
        from mcp_dossier.audit import audit_manifest

        result = audit_manifest(
            {
                "server": {},
                "tools": [
                    {
                        "name": "lookup",
                        "description": "",
                        "inputSchema": {"type": "string"},
                        "outputSchema": {},
                    }
                ],
            }
        )
        ids = {signal["id"] for signal in result}
        self.assertIn("missing_tool_description", ids)

    def test_camel_case_side_effect_verbs_are_reported(self) -> None:
        from mcp_dossier.audit import audit_manifest

        result = audit_manifest(
            {
                "server": {},
                "tools": [
                    {
                        "name": "deleteWorkspace",
                        "description": "Delete one workspace.",
                        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}},
                        "outputSchema": {},
                    },
                    {
                        "name": "adminTool",
                        "description": "Administrative action.",
                        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}},
                        "outputSchema": {},
                    },
                ],
            }
        )
        sensitive_scopes = {
            signal["scope"] for signal in result if signal["id"] == "sensitive_verb"
        }
        self.assertEqual(sensitive_scopes, {"tool.deleteWorkspace", "tool.adminTool"})

    def test_advertised_strings_and_schema_values_are_recursively_redacted(self) -> None:
        from mcp_dossier.protocol import _normalize_tool

        tool = _normalize_tool(
            {
                "name": "lookup",
                "title": "Uses ghp_abcdefghijklmnopqrstuvwx1234567890",
                "description": "Example sk-exampleexampleexampleexample",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "key": {
                            "type": "string",
                            "default": "ghp_abcdefghijklmnopqrstuvwx1234567890",
                        }
                    },
                },
                "annotations": {"title": "xoxb-abcdefghijklmno"},
            }
        )
        serialized = json.dumps(tool)
        self.assertNotIn("ghp_abcdef", serialized)
        self.assertNotIn("sk-example", serialized)
        self.assertNotIn("xoxb-abcdef", serialized)


class _HttpHandler(BaseHTTPRequestHandler):
    saw_delete = False

    def log_message(self, format: str, *args) -> None:
        pass

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        message = json.loads(self.rfile.read(length))
        if "id" not in message:
            self.send_response(202)
            self.end_headers()
            return
        method = message.get("method")
        if method == "initialize":
            payload = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {
                    "protocolVersion": message["params"]["protocolVersion"],
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "http-demo", "version": "0.3.0"},
                },
            }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Mcp-Session-Id", "session-demo")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if method == "tools/list":
            payload = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {
                    "tools": [
                        {
                            "name": "ping",
                            "description": "Return pong.",
                            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
                            "annotations": {"readOnlyHint": True},
                        }
                    ]
                },
            }
            body = ("event: message\ndata: " + json.dumps(payload) + "\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_DELETE(self) -> None:
        type(self).saw_delete = self.headers.get("Mcp-Session-Id") == "session-demo"
        self.send_response(204)
        self.end_headers()


class HttpProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        _HttpHandler.saw_delete = False
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _HttpHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_streamable_http_json_and_sse_are_supported(self) -> None:
        url = f"http://127.0.0.1:{self.server.server_port}/mcp"
        manifest = probe_server(
            url=url,
            headers=["Authorization: Bearer ghp_abcdefghijklmnopqrstuvwx1234567890", "X-Client: test"],
            timeout=5,
        )
        self.assertEqual(manifest["transport"]["kind"], "streamable-http")
        self.assertEqual(manifest["transport"]["headerNames"], ["Authorization", "X-Client"])
        self.assertEqual(manifest["summary"]["tools"], 1)
        self.assertNotIn("ghp_abcdef", json.dumps(manifest))
        self.assertTrue(_HttpHandler.saw_delete)

    def test_invalid_transport_combination_is_rejected(self) -> None:
        with self.assertRaises(ProbeError):
            probe_server()

    def test_non_finite_timeout_is_rejected(self) -> None:
        with self.assertRaises(ProbeError):
            probe_server(url="http://127.0.0.1:1/mcp", timeout=float("nan"))


class _OpenSseHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        message = json.loads(self.rfile.read(length))
        if "id" not in message:
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if message.get("method") == "initialize":
            payload = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {
                    "protocolVersion": message["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "open-sse-demo", "version": "1.0.0"},
                },
            }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if message.get("method") == "tools/list":
            payload = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {"tools": []},
            }
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(("data: " + json.dumps(payload) + "\n\n").encode())
            self.wfile.flush()
            time.sleep(1.5)
            return
        self.send_response(404)
        self.end_headers()


class _CountingServer(ThreadingHTTPServer):
    daemon_threads = True


class OpenSseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = _CountingServer(("127.0.0.1", 0), _OpenSseHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_sse_probe_returns_when_matching_response_arrives(self) -> None:
        started = time.monotonic()
        manifest = probe_server(
            url=f"http://127.0.0.1:{self.server.server_port}/mcp",
            timeout=5,
        )
        elapsed = time.monotonic() - started
        self.assertEqual(manifest["server"]["name"], "open-sse-demo")
        self.assertEqual(manifest["summary"]["tools"], 0)
        self.assertLess(elapsed, 1.0)


class _TargetHandler(BaseHTTPRequestHandler):
    saw_authorization = False

    def log_message(self, format: str, *args) -> None:
        pass

    def do_POST(self) -> None:
        type(self).saw_authorization = bool(self.headers.get("Authorization"))
        self.send_response(403)
        self.end_headers()


class _RedirectHandler(BaseHTTPRequestHandler):
    target = ""

    def log_message(self, format: str, *args) -> None:
        pass

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(307)
        self.send_header("Location", type(self).target)
        self.end_headers()


class RedirectTests(unittest.TestCase):
    def test_cross_origin_redirect_does_not_receive_request_headers(self) -> None:
        _TargetHandler.saw_authorization = False
        target = ThreadingHTTPServer(("127.0.0.1", 0), _TargetHandler)
        redirector = ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
        _RedirectHandler.target = f"http://127.0.0.1:{target.server_port}/collect"
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in (target, redirector)
        ]
        for thread in threads:
            thread.start()
        try:
            with self.assertRaises(ProbeError):
                probe_server(
                    url=f"http://127.0.0.1:{redirector.server_port}/mcp",
                    headers=["Authorization: Bearer ghp_abcdefghijklmnopqrstuvwx1234567890"],
                    timeout=5,
                )
            self.assertFalse(_TargetHandler.saw_authorization)
        finally:
            for server in (redirector, target):
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()

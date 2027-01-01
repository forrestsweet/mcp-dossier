#!/usr/bin/env python3
"""Synthetic stdio MCP server used only by local tests and the public demo."""

from __future__ import annotations

import json
import sys
from typing import Any

SERVER_INFO = {
    "name": "mcp-dossier-demo",
    "title": "Field Notes Archive",
    "version": "1.4.0",
    "description": "A synthetic example server used to verify MCP Dossier's probe and report rendering.",
}

TOOLS = [
    {
        "name": "search_notes",
        "title": "Search field notes",
        "description": "Search the local synthetic note archive by keyword. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Words to find in note titles or bodies."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "description": "Maximum matches."},
                "collection": {
                    "type": "string",
                    "enum": ["field", "lab", "archive"],
                    "description": "Optional synthetic collection.",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "matches": {"type": "array", "items": {"type": "object"}},
                "total": {"type": "integer"},
            },
            "required": ["matches", "total"],
        },
        "annotations": {
            "title": "Search field notes",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "delete_note",
        "title": "Delete a note",
        "description": "Permanently remove one synthetic note. This action cannot be undone.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "noteId": {"type": "string", "description": "Stable identifier of the note to remove."}
            },
            "required": ["noteId"],
            "additionalProperties": False,
        },
        "annotations": {
            "title": "Delete a note",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "sync_archive",
        "title": "Sync archive copy",
        "description": "Copy a reviewed export to one explicitly named archive destination.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "destination": {
                    "type": "string",
                    "enum": ["desktop-copy", "lab-drive"],
                    "description": "Named demo destination.",
                }
            },
            "required": ["destination"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {"copied": {"type": "integer"}, "destination": {"type": "string"}},
            "required": ["copied", "destination"],
        },
        "annotations": {
            "title": "Sync archive copy",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
]

RESOURCES = [
    {
        "uri": "notes://archive/index",
        "name": "archive-index",
        "title": "Archive index",
        "description": "Synthetic catalog of all demo notes.",
        "mimeType": "application/json",
    },
    {
        "uri": "notes://archive/guide",
        "name": "collection-guide",
        "title": "Collection guide",
        "description": "Short notes about the field, lab, and archive demo collections.",
        "mimeType": "text/markdown",
        "size": 1840,
    },
]

RESOURCE_TEMPLATES = [
    {
        "uriTemplate": "notes://archive/{noteId}",
        "name": "note-by-id",
        "title": "Read one note",
        "description": "Resolve a synthetic note by stable identifier.",
        "mimeType": "text/markdown",
    }
]

PROMPTS = [
    {
        "name": "weekly_review",
        "title": "Prepare a weekly review",
        "description": "Build a synthetic review prompt from notes tagged during the selected week.",
        "arguments": [
            {"name": "week", "description": "ISO week such as 2027-W01.", "required": True},
            {"name": "collection", "description": "Optional demo collection.", "required": False},
        ],
    }
]


def result(request_id: Any, payload: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": payload}


def error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle(message: dict[str, Any]) -> dict[str, Any] | None:
    if "id" not in message:
        return None
    request_id = message["id"]
    method = message.get("method")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    if method == "initialize":
        negotiated = params.get("protocolVersion") or "2025-11-25"
        return result(
            request_id,
            {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {k: v for k, v in SERVER_INFO.items() if k != "description"},
                "instructions": (
                    "This is a synthetic demo server. Use search_notes for lookups. "
                    "Ask for confirmation before delete_note."
                ),
            },
        )
    if method == "tools/list":
        cursor = params.get("cursor")
        if cursor is None:
            return result(request_id, {"tools": TOOLS[:2], "nextCursor": "page-2"})
        if cursor == "page-2":
            return result(request_id, {"tools": TOOLS[2:]})
        return error(request_id, -32602, "Unknown cursor")
    if method == "resources/list":
        return result(request_id, {"resources": RESOURCES})
    if method == "resources/templates/list":
        return result(request_id, {"resourceTemplates": RESOURCE_TEMPLATES})
    if method == "prompts/list":
        return result(request_id, {"prompts": PROMPTS})
    if method == "ping":
        return result(request_id, {})
    return error(request_id, -32601, f"Method not found: {method}")


def main() -> int:
    for raw in sys.stdin:
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            print("ignored malformed demo request", file=sys.stderr, flush=True)
            continue
        if not isinstance(message, dict):
            continue
        response = handle(message)
        if response is not None:
            print(json.dumps(response, separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

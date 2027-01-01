from __future__ import annotations

import unittest

from mcp_dossier.redact import redact_text, redact_url, sanitize_argv, sanitize_header_names


class RedactionTests(unittest.TestCase):
    def test_url_userinfo_and_sensitive_query_values_are_removed(self) -> None:
        value = "https://alice:pw@example.test/mcp?token=abc&mode=read&api_key=xyz"
        self.assertEqual(
            redact_url(value),
            "https://<redacted>@example.test/mcp?token=%3Credacted%3E&mode=read&api_key=%3Credacted%3E",
        )

    def test_argv_redacts_attached_and_separate_secret_flags(self) -> None:
        command = [
            "server",
            "--token",
            "top-secret-value",
            "--api-key=another-secret",
            "DATABASE_PASSWORD=hunter2",
            "--safe=visible",
        ]
        self.assertEqual(
            sanitize_argv(command),
            [
                "server",
                "--token",
                "<redacted>",
                "--api-key=<redacted>",
                "DATABASE_PASSWORD=<redacted>",
                "--safe=visible",
            ],
        )

    def test_common_token_shapes_are_hidden_in_text(self) -> None:
        text = "token ghp_abcdefghijklmnopqrstuvwxyz123456 and sk-exampleexampleexample"
        self.assertNotIn("ghp_abcdef", redact_text(text))
        self.assertNotIn("sk-exampleexample", redact_text(text))
        self.assertEqual(redact_text(text).count("<redacted>"), 2)

    def test_embedded_urls_bearer_values_and_inline_assignments_are_hidden(self) -> None:
        text = (
            "Open https://alice:pw@example.test/mcp?token=abc&mode=read "
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz "
            "api_key=top-secret-value"
        )
        redacted = redact_text(text)
        self.assertNotIn("alice", redacted)
        self.assertNotIn("token=abc", redacted)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", redacted)
        self.assertNotIn("top-secret-value", redacted)

    def test_sensitive_fragment_is_removed(self) -> None:
        self.assertEqual(
            redact_url("https://example.test/callback#access_token=abc123"),
            "https://example.test/callback#<redacted>",
        )

    def test_headers_only_publish_unique_names(self) -> None:
        self.assertEqual(
            sanitize_header_names(["Authorization: Bearer secret", "X-Client: demo", "x-client: other"]),
            ["Authorization", "X-Client"],
        )


if __name__ == "__main__":
    unittest.main()

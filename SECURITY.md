# Security Policy

## Supported versions

Security fixes are provided for the latest released version of MCP Dossier. At this time,
that is `0.1.x`.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting for
<https://github.com/forrestsweet/mcp-dossier/security/advisories/new>. Do not open a
public issue with exploit details, credentials, or sensitive server data.

Include the affected version, the transport involved, a minimal reproducer, and the
impact you observed. You may redact unrelated personal or proprietary information.

## Scope

Useful reports include:

- HTML, SVG, or `llms.txt` output that executes attacker-controlled content.
- Credential values from supported flags, headers, environment variables, URLs, or
  advertised schemas surviving into a generated artifact.
- Cross-origin redirects that forward MCP request headers.
- Parser, timeout, pagination, or resource-limit failures triggered by an untrusted MCP
  server.
- Packaging or workflow changes that weaken the no-dependency or offline-report design.

## Review signal limitations

Review signals are heuristics for human review. The absence of a signal is not evidence
that a server is safe. Descriptions may omit behavior, and a malicious server can craft
text that does not match a known pattern.

Probing a stdio server executes the selected local command. Probing an HTTP endpoint
connects to that endpoint and sends MCP initialization and list requests. Use a trusted
or isolated environment when evaluating unfamiliar software.

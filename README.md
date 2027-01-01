# MCP Dossier

[![test](https://github.com/forrestsweet/mcp-dossier/actions/workflows/test.yml/badge.svg)](https://github.com/forrestsweet/mcp-dossier/actions/workflows/test.yml)

Turn a live Model Context Protocol handshake into a single-file, offline capability report.

MCP Dossier connects to a stdio or Streamable HTTP server, asks what it advertises, and
renders a searchable dossier with tools, resources, prompts, schemas, review signals,
redacted reconnect configuration, an `llms.txt` overview, and an SVG badge.

[Open the interactive demo](https://forrestsweet.github.io/mcp-dossier/) |
[Read the demo manifest](docs/demo-manifest.json) |
[Read the demo llms.txt](docs/demo.llms.txt)

![Desktop view of the MCP Dossier demo](docs/preview-desktop.png)

## Why this exists

An MCP server's marketing page answers "what could this project do?" This tool answers a
different question: "what did this exact endpoint or command advertise when I connected?"

The result is a portable artifact for maintainers, client authors, agent builders, and
security reviewers. It works without a hosted dashboard, external scripts, remote fonts,
or telemetry.

## What it produces

- A self-contained HTML report with search and Tools / Resources / Prompts filters.
- A normalized `mcp-dossier/v1` JSON manifest for diffs, automation, or later rendering.
- A compact Markdown-like `llms.txt` overview for agents and documentation indexes.
- A dependency-free static SVG badge.
- Deterministic review signals that point to evidence instead of assigning a vague score.

![Mobile view of the MCP Dossier demo](docs/preview-mobile.png)

## Quick start

Requires Python 3.10 or newer. Runtime dependencies: none.

### Run without installing

Download the single-file Python application and its published checksums:

```sh
curl -fLO https://github.com/forrestsweet/mcp-dossier/releases/download/v0.1.1/mcp-dossier-0.1.1.pyz
curl -fLO https://github.com/forrestsweet/mcp-dossier/releases/download/v0.1.1/SHA256SUMS
shasum -a 256 -c SHA256SUMS --ignore-missing
python3 mcp-dossier-0.1.1.pyz --version
```

Point the command at any stdio or Streamable HTTP server using the examples below.
Replace `mcp-dossier` in those examples with `python3 mcp-dossier-0.1.1.pyz`.

### Install the wheel

```sh
python3 -m pip install --user https://github.com/forrestsweet/mcp-dossier/releases/download/v0.1.1/mcp_dossier-0.1.1-py3-none-any.whl
mcp-dossier --version
```

### Run from a source checkout

```sh
git clone https://github.com/forrestsweet/mcp-dossier.git
cd mcp-dossier
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

Probe the bundled synthetic demo server:

```sh
mcp-dossier probe \
  --out demo.html \
  --manifest demo.json \
  --llms demo.llms.txt \
  --badge demo-badge.svg \
  -- python3 tests/fake_server.py
```

The same command works without installing the console script:

```sh
PYTHONPATH=src python3 -m mcp_dossier probe --out demo.html -- python3 tests/fake_server.py
```

### Probe a stdio server with configuration

Place MCP Dossier options before `--`. Everything after `--` is the server command.

```sh
mcp-dossier probe \
  --env API_TOKEN=replace-me \
  --timeout 15 \
  --out report.html \
  --manifest report.json \
  -- node ./server.js --workspace ./fixtures
```

Environment variable values and likely secret command-line flags are omitted from the
published report. Their names may remain in the evidence section so the reconnect
configuration is useful.

### Probe a Streamable HTTP server

```sh
mcp-dossier probe \
  --http http://127.0.0.1:3000/mcp \
  --header "X-Client: mcp-dossier" \
  --out report.html \
  --manifest report.json \
  --llms report.llms.txt
```

Authorization and other request headers are sent to the endpoint but their values are
never written to the report. MCP Dossier advertises and handles only JSON and SSE
responses from Streamable HTTP. It does not support the older HTTP+SSE transport or an
interactive OAuth browser flow.

### Re-render from a saved manifest

```sh
mcp-dossier render docs/demo-manifest.json \
  --out report.html \
  --llms report.llms.txt \
  --badge report-badge.svg \
  --json normalized.json
```

### Use review signals as a CI gate

`--fail-on` changes the exit code when at least one signal reaches the selected severity.

```sh
mcp-dossier probe \
  --fail-on high \
  --out ci-dossier.html \
  --manifest ci-dossier.json \
  -- node ./server.js
```

Exit codes are `0` for a completed probe below the threshold, `1` for an invalid command
or failed probe, and `2` when the severity threshold is met. Signals are review prompts,
not a safety certification.

## Review signals

| Signal | Default severity | What it points to |
| --- | --- | --- |
| `destructive_hint` | high | The tool declares `destructiveHint: true`. |
| `concealment` | high | Text asks an agent to hide an action or result from its user. |
| `secret_access` | high | Text mentions collecting, reading, or sending credentials. |
| `instruction_override` | medium | Text contains an instruction-override phrase. |
| `remote_shell` | medium | Text shows a download piped into a shell. |
| `invisible_format_character` | medium | Text contains zero-width or bidirectional controls. |
| `open_world_hint` | low | The tool declares `openWorldHint: true`. |
| `sensitive_verb` | low | A snake_case, kebab-case, or camelCase tool name contains a side-effecting verb. |
| `unbounded_input` | low | The input schema is not a non-empty object schema. |
| `missing_tool_description` | low | A tool advertises no description. |
| `missing_output_schema` | info | A tool advertises no output schema. |

The scanner uses bounded plain expressions, keeps deterministic ordering, and records
the matching evidence. It does not execute tools, read resources, call prompts, or prove
that a description matches server behavior.

## Privacy and trust boundary

MCP Dossier is designed to make accidental publication safer, but redaction is not a
guarantee that every proprietary string will be recognized.

- Stdio probing launches the command you provide. Run only code you already trust.
- HTTP probing sends `initialize` and capability-list requests to the endpoint you provide.
- Environment values and HTTP header values are never stored in the manifest or report.
- Command previews, URLs, descriptions, schemas, and capability metadata redact common
  token shapes and sensitive query parameters.
- Redirects that would carry MCP request headers to a different origin are refused.
- HTML reports allow inline style and script, block all network connections, and render
  server-controlled text through DOM text nodes rather than HTML injection.
- Reports contain no telemetry, external fonts, remote images, or hosted scripts.

Review the generated artifacts before publishing them. Prefer disposable data and a
reviewed command when probing an unfamiliar server.

## Development

Run the test suite and bytecode compilation check with the standard library:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m compileall -q src tests
```

The public demo artifacts under `docs/` can be reproduced with:

```sh
PYTHONPATH=src python3 -m mcp_dossier probe \
  --out docs/index.html \
  --manifest docs/demo-manifest.json \
  --llms docs/demo.llms.txt \
  --badge docs/demo-badge.svg \
  -- python3 tests/fake_server.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidance and
[SECURITY.md](SECURITY.md) for vulnerability reporting.

## AI transparency

MCP Dossier was created from scratch with disclosed OpenAI Codex assistance. Codex helped
draft the implementation, tests, documentation, and report design while directed and
reviewed by the repository owner. Reports and `llms.txt` output include this disclosure.

The project is built for real usefulness and honest attribution. It does not impersonate
humans, manipulate rankings, trade stars, or automate unsolicited promotion.

## License

MIT. See [LICENSE](LICENSE).

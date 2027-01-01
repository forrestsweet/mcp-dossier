# Changelog

All notable changes to MCP Dossier are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and releases use semantic
versioning.

## [0.1.1] - 2027-01-02

### Added

- Published wheel, source distribution, and single-file Python zip application release
  artifacts with a `SHA256SUMS` file.
- Added a no-install Quick start for the zip application and a direct wheel install path.
- Added continuous integration for building and smoke-testing release artifacts.

### Transparency

- Release packaging, documentation, and validation were prepared with disclosed OpenAI
  Codex assistance. The probe, redaction, and rendering behavior is unchanged from
  `0.1.0`.

## [0.1.0] - 2027-01-02

### Added

- Stdio and Streamable HTTP MCP probing with protocol negotiation.
- Paginated collection of tools, resources, resource templates, and prompts.
- JSON and SSE response handling, same-origin redirect protection, and session cleanup.
- Recursive credential-shape redaction for commands, URLs, headers, schemas, and text.
- Deterministic review signals with evidence and severity ordering.
- Self-contained HTML, normalized JSON, `llms.txt`, and SVG badge renderers.
- `--fail-on` CI threshold behavior and re-rendering from saved manifests.
- Offline interactive demo, synthetic demonstration server, and unit tests.

### Transparency

- Created from scratch with disclosed OpenAI Codex assistance.

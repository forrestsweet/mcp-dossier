# Contributing

Thanks for considering a contribution to MCP Dossier.

## Before opening a pull request

1. Open an issue for a new signal, transport, output format, or substantial behavior change
   so the evidence and compatibility boundary can be discussed first.
2. Keep runtime dependencies at zero unless a concrete blocker makes that impossible.
3. Do not weaken the offline report's CSP, network isolation, escaping, or redaction rules.
4. Add focused tests for parser, redaction, rendering, and CLI behavior.
5. Disclose material AI assistance in your pull request and commits when applicable.

## Local checks

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m compileall -q src tests
git diff --check
```

If you change the bundled demo server or renderer output, regenerate the artifacts under
`docs/` with the command in the README and inspect them at desktop and mobile widths.

Build and verify release artifacts with Python 3.11 or newer:

```sh
python3 -m pip install build
python3 -m build
stage=$(mktemp -d)
mkdir -p "$stage/mcp_dossier"
cp src/mcp_dossier/*.py "$stage/mcp_dossier/"
python3 -m zipapp "$stage" -m mcp_dossier.cli:main -p "/usr/bin/env python3" \
  -o dist/mcp-dossier-0.1.1.pyz
cd dist
shasum -a 256 *.whl *.tar.gz *.pyz > SHA256SUMS
```

The tag and release version must match the version in both `pyproject.toml` and
`src/mcp_dossier/__init__.py`. The `test` workflow also builds, installs, and smoke-tests
the wheel and zip application without publishing them.

## Compatibility

- Python 3.10 and newer.
- The normalized manifest schema is `mcp-dossier/v1`. Changing its meaning requires a
  schema version decision and migration notes.
- New protocol behavior should degrade cleanly when an older or partial server does not
  advertise a capability.

## Contribution conduct

Be specific, kind, and evidence-driven. Do not use issues or pull requests for unsolicited
promotion, star exchanges, or pressure on maintainers. Contributions are reviewed on
technical merit.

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

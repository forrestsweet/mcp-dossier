"""Offline artifact renderers for the normalized MCP dossier manifest."""

from __future__ import annotations

import html
import json
from typing import Any

from . import __version__

_STYLE = r"""
:root {
  --paper: #f2f5ee;
  --surface: #ffffff;
  --ink: #101411;
  --muted: #566058;
  --line: #cbd4ca;
  --soft-line: #e2e8e0;
  --acid: #caf33f;
  --blue: #2453e8;
  --orange: #e3492e;
  --yellow: #f2b82e;
  --teal: #168f83;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
  --sans: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); scroll-behavior: smooth; }
body {
  margin: 0;
  min-width: 320px;
  font-family: var(--sans);
  font-size: 15px;
  line-height: 1.55;
  letter-spacing: 0;
  background:
    linear-gradient(var(--soft-line) 1px, transparent 1px),
    linear-gradient(90deg, var(--soft-line) 1px, transparent 1px),
    var(--paper);
  background-size: 40px 40px;
}
button, input { font: inherit; }
button { color: inherit; }
a { color: var(--blue); }

.masthead {
  background: var(--ink);
  color: #fff;
  border-bottom: 5px solid var(--acid);
}
.masthead-inner, .page {
  width: min(1180px, calc(100% - 40px));
  margin: 0 auto;
}
.masthead-inner {
  min-height: 62px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}
.wordmark {
  display: inline-flex;
  align-items: center;
  gap: 11px;
  font-weight: 850;
  letter-spacing: 0;
  text-transform: uppercase;
  font-size: 14px;
}
.wordmark-mark {
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  background: var(--acid);
  color: var(--ink);
  font-family: var(--mono);
  font-weight: 900;
  border-radius: 3px;
}
.masthead-note {
  color: #b9c2b9;
  font-family: var(--mono);
  font-size: 12px;
}
.page { padding: 34px 0 64px; }

.hero {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(300px, 0.55fr);
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow: 8px 8px 0 rgba(16, 20, 17, 0.08);
}
.hero-copy { padding: 34px 36px 30px; min-width: 0; }
.eyebrow {
  margin: 0 0 12px;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  color: var(--blue);
}
h1 {
  margin: 0;
  max-width: 820px;
  font-size: clamp(34px, 5vw, 60px);
  line-height: 1.02;
  letter-spacing: 0;
  overflow-wrap: anywhere;
}
.lede {
  max-width: 720px;
  margin: 18px 0 0;
  color: var(--muted);
  font-size: 17px;
}
.meta-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }
.pill {
  display: inline-flex;
  align-items: center;
  min-height: 27px;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px 10px;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 650;
  background: var(--paper);
  white-space: nowrap;
}
.pill strong { font-weight: 850; }
.stat-rail {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  border-left: 1px solid var(--line);
}
.stat {
  min-height: 108px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding: 20px;
  border-bottom: 1px solid var(--line);
}
.stat:nth-child(odd) { border-right: 1px solid var(--line); }
.stat:nth-last-child(-n+2) { border-bottom: 0; }
.stat-value {
  font-family: var(--mono);
  font-size: 31px;
  line-height: 1;
  font-weight: 800;
}
.stat-label {
  margin-top: 7px;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 11px;
  text-transform: uppercase;
}

.signal-band {
  margin-top: 24px;
  display: grid;
  grid-template-columns: 285px minmax(0, 1fr);
  border: 1px solid var(--ink);
  background: var(--surface);
}
.signal-intro {
  padding: 24px;
  background: var(--ink);
  color: #fff;
}
.signal-intro h2 {
  margin: 0 0 8px;
  font-size: 20px;
  line-height: 1.15;
}
.signal-intro p { margin: 0; color: #bdc6bd; font-size: 13px; }
.signal-counts { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 18px; }
.signal-count {
  border: 1px solid #4f5a50;
  border-radius: 3px;
  padding: 3px 7px;
  font-family: var(--mono);
  font-size: 11px;
}
.signal-list { min-width: 0; }
.signal-row {
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr);
  gap: 14px;
  padding: 15px 18px;
  border-bottom: 1px solid var(--soft-line);
}
.signal-row:last-child { border-bottom: 0; }
.severity {
  align-self: start;
  text-align: center;
  border-radius: 3px;
  padding: 3px 6px;
  font-family: var(--mono);
  font-size: 10px;
  font-weight: 850;
  text-transform: uppercase;
  color: #fff;
}
.severity.high { background: var(--orange); }
.severity.medium { background: #b4770a; }
.severity.low { background: var(--blue); }
.severity.info { background: var(--teal); }
.signal-title { margin: 0; font-weight: 780; }
.signal-scope { margin-left: 7px; color: var(--muted); font-family: var(--mono); font-size: 12px; font-weight: 500; }
.signal-evidence { margin: 4px 0 0; font-family: var(--mono); font-size: 12px; color: #303831; overflow-wrap: anywhere; }
.signal-advice { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
.empty-note { padding: 22px; margin: 0; color: var(--muted); }

.explorer { margin-top: 38px; }
.section-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  margin: 0 0 14px;
}
.section-heading h2 { margin: 0; font-size: 26px; line-height: 1.1; }
.section-heading p { margin: 5px 0 0; color: var(--muted); }
.controls {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) auto;
  gap: 12px;
  padding: 12px;
  background: var(--ink);
}
.search-wrap { position: relative; }
.search-wrap::before {
  content: "/";
  position: absolute;
  left: 13px;
  top: 9px;
  color: #7f8a81;
  font-family: var(--mono);
}
#search {
  width: 100%;
  height: 38px;
  border: 1px solid #3e4840;
  border-radius: 3px;
  background: #1b211c;
  color: #fff;
  padding: 0 12px 0 32px;
  outline: none;
}
#search:focus { border-color: var(--acid); box-shadow: 0 0 0 2px rgba(202, 243, 63, 0.2); }
.filters { display: flex; gap: 4px; }
.filter {
  height: 38px;
  border: 1px solid #3e4840;
  border-radius: 3px;
  background: transparent;
  color: #dce3dc;
  padding: 0 12px;
  cursor: pointer;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 700;
}
.filter:hover { border-color: #8a978b; }
.filter[aria-pressed="true"] { background: var(--acid); border-color: var(--acid); color: var(--ink); }

.surface { display: block; background: var(--surface); border: 1px solid var(--line); border-top: 0; }
.surface[hidden] { display: none; }
.surface-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 15px 18px;
  border-bottom: 1px solid var(--line);
  background: var(--paper);
}
.surface-head h3 { margin: 0; font-size: 16px; }
.surface-head span { font-family: var(--mono); font-size: 11px; color: var(--muted); }
.entry { border-bottom: 1px solid var(--soft-line); }
.entry:last-child { border-bottom: 0; }
.entry-head {
  width: 100%;
  border: 0;
  background: var(--surface);
  display: grid;
  grid-template-columns: 44px minmax(0, 1fr) auto 24px;
  align-items: start;
  gap: 12px;
  padding: 17px 18px;
  text-align: left;
  cursor: pointer;
}
.entry-head:hover { background: #f8faf5; }
.entry-index { color: #8a958b; font-family: var(--mono); font-size: 11px; padding-top: 3px; }
.entry-name { font-family: var(--mono); font-size: 14px; font-weight: 780; overflow-wrap: anywhere; }
.entry-description { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
.entry-badges { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 5px; padding-top: 1px; }
.tag {
  border: 1px solid var(--line);
  border-radius: 3px;
  padding: 2px 6px;
  background: var(--paper);
  font-family: var(--mono);
  font-size: 10px;
  white-space: nowrap;
}
.tag.destructive { border-color: #efb4a7; background: #fff0ec; color: #9a2b17; }
.tag.readonly { border-color: #acd9d3; background: #eaf8f5; color: #0e695f; }
.tag.side-effecting { border-color: #b7c5fa; background: #eef2ff; color: #2448af; }
.entry-toggle {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: 1px solid var(--line);
  border-radius: 3px;
  font-family: var(--mono);
  font-size: 16px;
  line-height: 1;
}
.entry-body { padding: 0 18px 20px 74px; }
.entry-body[hidden] { display: none; }
.entry-full-desc { margin: 0 0 14px; max-width: 880px; color: #303831; white-space: pre-wrap; }
.detail-grid { display: grid; grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.15fr); gap: 18px; }
.detail-block h4 { margin: 0 0 7px; font-size: 12px; text-transform: uppercase; font-family: var(--mono); }
.arg-list { margin: 0; padding: 0; list-style: none; }
.arg-list li { padding: 6px 0; border-top: 1px solid var(--soft-line); }
.arg-list code { font-family: var(--mono); font-weight: 750; font-size: 12px; }
.arg-list span { color: var(--muted); font-size: 12px; }
details.schema { border: 1px solid var(--line); border-radius: 3px; background: #fbfcf9; }
details.schema + details.schema { margin-top: 7px; }
details.schema summary { cursor: pointer; padding: 9px 11px; font-family: var(--mono); font-size: 11px; font-weight: 750; }
pre {
  margin: 0;
  padding: 12px;
  overflow: auto;
  border-top: 1px solid var(--line);
  background: #151a16;
  color: #e7eee7;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.55;
}
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 12px 18px; border-bottom: 1px solid var(--soft-line); text-align: left; vertical-align: top; }
th { font-family: var(--mono); font-size: 10px; text-transform: uppercase; color: var(--muted); background: var(--paper); }
td { font-size: 13px; }
td code { font-family: var(--mono); font-size: 12px; overflow-wrap: anywhere; }
tr:last-child td { border-bottom: 0; }

.setup {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(320px, 0.95fr);
  margin-top: 30px;
  border: 1px solid var(--ink);
  background: var(--surface);
}
.setup-copy { padding: 28px; }
.setup-copy h2 { margin: 0 0 6px; font-size: 24px; }
.setup-copy p { margin: 0 0 18px; color: var(--muted); }
.code-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 11px;
  background: var(--ink);
  color: #d8e1d8;
  font-family: var(--mono);
  font-size: 11px;
}
.copy-button {
  border: 1px solid #566157;
  border-radius: 3px;
  background: transparent;
  color: #fff;
  padding: 3px 8px;
  cursor: pointer;
  font-family: var(--mono);
  font-size: 10px;
}
.copy-button:hover { border-color: var(--acid); color: var(--acid); }
.setup-aside {
  padding: 28px;
  border-left: 1px solid var(--line);
  background: #edf5e7;
}
.setup-aside h3 { margin: 0 0 12px; font-size: 15px; }
.fact-list { margin: 0; padding: 0; list-style: none; }
.fact-list li { padding: 8px 0; border-top: 1px solid #cfdbcf; font-size: 13px; overflow-wrap: anywhere; }
.fact-list code { font-family: var(--mono); font-size: 12px; }

.protocol {
  margin-top: 30px;
  border: 1px solid var(--line);
  background: var(--surface);
}
.protocol summary {
  cursor: pointer;
  padding: 18px 20px;
  font-weight: 780;
}
.protocol-grid { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid var(--line); }
.protocol-grid > div { padding: 18px 20px; min-width: 0; }
.protocol-grid > div + div { border-left: 1px solid var(--line); }
.protocol-grid h3 { margin: 0 0 9px; font-size: 13px; text-transform: uppercase; font-family: var(--mono); }

.footer {
  margin-top: 34px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 12px;
  color: var(--muted);
  font-size: 12px;
}
.footer p { margin: 0; max-width: 800px; }

@media (max-width: 860px) {
  .hero { grid-template-columns: 1fr; }
  .stat-rail { border-left: 0; border-top: 1px solid var(--line); }
  .signal-band { grid-template-columns: 1fr; }
  .setup { grid-template-columns: 1fr; }
  .setup-aside { border-left: 0; border-top: 1px solid var(--line); }
  .detail-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .masthead-inner, .page { width: min(100% - 24px, 1180px); }
  .masthead-note { display: none; }
  .page { padding-top: 18px; }
  .hero-copy { padding: 26px 21px 22px; }
  h1 { font-size: 36px; }
  .lede { font-size: 15px; }
  .stat { min-height: 88px; padding: 14px; }
  .stat-value { font-size: 25px; }
  .controls { grid-template-columns: 1fr; }
  .filters { overflow-x: auto; }
  .filter { flex: 1 0 auto; }
  .entry-head { grid-template-columns: 31px minmax(0, 1fr) 24px; gap: 8px; padding: 15px 13px; }
  .entry-badges { grid-column: 2; justify-content: flex-start; }
  .entry-toggle { grid-column: 3; grid-row: 1; }
  .entry-body { padding: 0 15px 18px; }
  .signal-row { grid-template-columns: 1fr; gap: 7px; }
  .severity { justify-self: start; }
  .protocol-grid { grid-template-columns: 1fr; }
  .protocol-grid > div + div { border-left: 0; border-top: 1px solid var(--line); }
  .setup-copy, .setup-aside { padding: 21px; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
}
"""

_BODY = r"""
<header class="masthead">
  <div class="masthead-inner">
    <div class="wordmark"><span class="wordmark-mark">M</span><span>MCP Dossier</span></div>
    <div class="masthead-note">offline artifact / schema mcp-dossier/v1</div>
  </div>
</header>
<main class="page">
  <section class="hero" aria-labelledby="server-name">
    <div class="hero-copy">
      <p class="eyebrow" id="eyebrow">MCP capability dossier</p>
      <h1 id="server-name">Loading dossier...</h1>
      <p class="lede" id="server-description"></p>
      <div class="meta-row" id="meta-row"></div>
    </div>
    <div class="stat-rail" id="stats" aria-label="Capability counts"></div>
  </section>

  <section class="signal-band" aria-labelledby="signals-title">
    <div class="signal-intro">
      <h2 id="signals-title">Review signals</h2>
      <p>Deterministic static cues from the advertised surface. Signals are prompts for review, not a safety certification.</p>
      <div class="signal-counts" id="signal-counts"></div>
    </div>
    <div class="signal-list" id="signals"></div>
  </section>

  <section class="explorer" aria-labelledby="surface-title">
    <div class="section-heading">
      <div>
        <h2 id="surface-title">Advertised surface</h2>
        <p>Search names, descriptions, schemas, annotations, and resource types.</p>
      </div>
    </div>
    <div class="controls">
      <label class="search-wrap">
        <span style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">Search the dossier</span>
        <input id="search" type="search" placeholder="Search tools, resources, prompts..." autocomplete="off">
      </label>
      <div class="filters" role="group" aria-label="Filter capability type">
        <button class="filter" data-filter="all" aria-pressed="true">All</button>
        <button class="filter" data-filter="tools" aria-pressed="false">Tools</button>
        <button class="filter" data-filter="resources" aria-pressed="false">Resources</button>
        <button class="filter" data-filter="prompts" aria-pressed="false">Prompts</button>
      </div>
    </div>

    <div class="surface" id="tools-surface">
      <div class="surface-head"><h3>Tools</h3><span id="tools-count"></span></div>
      <div id="tools-list"></div>
    </div>

    <div class="surface" id="resources-surface">
      <div class="surface-head"><h3>Resources &amp; templates</h3><span id="resources-count"></span></div>
      <div class="table-wrap"><table><thead><tr><th>Name</th><th>URI</th><th>Type</th><th>Description</th></tr></thead><tbody id="resources-body"></tbody></table></div>
      <div id="templates-list"></div>
    </div>

    <div class="surface" id="prompts-surface">
      <div class="surface-head"><h3>Prompts</h3><span id="prompts-count"></span></div>
      <div id="prompts-list"></div>
    </div>
    <p class="empty-note" id="no-results" hidden>No capabilities match the current filter.</p>
  </section>

  <section class="setup" aria-labelledby="setup-title">
    <div class="setup-copy">
      <h2 id="setup-title">Reconnect config</h2>
      <p>Generic MCP client shape. Review placeholders and choose a trusted client before running the server.</p>
      <div class="code-head"><span>mcp.client.json</span><button class="copy-button" id="copy-config" type="button">Copy config</button></div>
      <pre id="config-code"></pre>
    </div>
    <aside class="setup-aside">
      <h3>Probe evidence</h3>
      <ul class="fact-list" id="facts"></ul>
    </aside>
  </section>

  <details class="protocol">
    <summary>Protocol handshake and raw capability declaration</summary>
    <div class="protocol-grid">
      <div><h3>Initialize result</h3><pre id="protocol-init"></pre></div>
      <div><h3>Capabilities</h3><pre id="protocol-capabilities"></pre></div>
    </div>
  </details>

  <footer class="footer">
    <p>Generated by <strong>MCP Dossier</strong>. This artifact records what a server advertised during one local probe. It does not execute tools or prove that descriptions match behavior.</p>
    <p>Built with disclosed OpenAI Codex assistance. No telemetry, external scripts, or remote fonts are used by this report.</p>
  </footer>
  <noscript><p class="empty-note">JavaScript is disabled. The normalized JSON manifest is embedded in this file under #dossier-data.</p></noscript>
</main>
<script id="dossier-data" type="application/json">__DOSSIER_DATA__</script>
<script>
(() => {
  "use strict";
  const manifest = JSON.parse(document.getElementById("dossier-data").textContent);
  const byId = (id) => document.getElementById(id);
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const safe = (value, fallback = "") => typeof value === "string" && value.trim() ? value : fallback;
  const pretty = (value) => JSON.stringify(value ?? null, null, 2);
  const plural = (count, one, many = one + "s") => `${count} ${count === 1 ? one : many}`;
  const server = manifest.server || {};
  const summary = manifest.summary || {};
  const transport = manifest.transport || {};

  document.title = `${safe(server.name, "MCP server")} / MCP Dossier`;
  byId("server-name").textContent = safe(server.title, safe(server.name, "Unnamed MCP server"));
  byId("server-description").textContent = safe(server.description,
    safe(server.instructions, "A factual snapshot of the capabilities this MCP server advertised during the probe."));

  const meta = [
    ["name", safe(server.name, "unnamed")],
    ["version", safe(server.version, "not declared")],
    ["transport", safe(transport.kind, "unknown")],
    ["protocol", safe(manifest.probe && manifest.probe.negotiatedProtocolVersion, "unknown")],
  ];
  for (const [label, value] of meta) {
    byId("meta-row").append(el("span", "pill", `${label} ${value}`));
  }

  const stats = [
    [summary.tools || 0, "tools"],
    [summary.resources || 0, "resources"],
    [summary.prompts || 0, "prompts"],
    [(summary.signals && summary.signals.total) || 0, "signals"],
  ];
  for (const [value, label] of stats) {
    const item = el("div", "stat");
    item.append(el("span", "stat-value", value), el("span", "stat-label", label));
    byId("stats").append(item);
  }

  const signalSummary = summary.signals || {total: 0};
  for (const severity of ["high", "medium", "low", "info"]) {
    if (signalSummary[severity]) {
      byId("signal-counts").append(el("span", "signal-count", `${severity} ${signalSummary[severity]}`));
    }
  }
  if (!manifest.signals || manifest.signals.length === 0) {
    byId("signals").append(el("p", "empty-note", "No deterministic review signals matched this probe. That is not a safety certification."));
  } else {
    for (const signal of manifest.signals) {
      const row = el("article", "signal-row");
      const copy = el("div");
      const title = el("p", "signal-title");
      title.append(document.createTextNode(signal.title), el("span", "signal-scope", signal.scope));
      copy.append(title, el("p", "signal-evidence", signal.evidence), el("p", "signal-advice", signal.advice));
      row.append(el("span", `severity ${signal.severity}`, signal.severity), copy);
      byId("signals").append(row);
    }
  }

  function schemaArgs(schema) {
    if (!schema || typeof schema !== "object" || !schema.properties || typeof schema.properties !== "object") return [];
    const required = new Set(Array.isArray(schema.required) ? schema.required : []);
    return Object.entries(schema.properties).map(([name, value]) => ({
      name,
      type: value && typeof value === "object" ? safe(value.type, safe(value.$ref, "value")) : "value",
      description: value && typeof value === "object" ? safe(value.description, required.has(name) ? "Required" : "Optional") : "",
      required: required.has(name),
    }));
  }

  const toolEntries = [];
  manifest.tools.forEach((tool, index) => {
    const annotations = tool.annotations || {};
    const searchText = [
      tool.name, tool.title, tool.description, JSON.stringify(tool.inputSchema || {}),
      JSON.stringify(tool.outputSchema || {}), JSON.stringify(annotations),
    ].filter(Boolean).join(" ").toLowerCase();
    const article = el("article", "entry tool-entry");
    article.dataset.search = searchText;
    article.dataset.kind = "tools";
    const head = el("button", "entry-head");
    head.type = "button";
    head.setAttribute("aria-expanded", "false");
    const indexNode = el("span", "entry-index", String(index + 1).padStart(2, "0"));
    const titleWrap = el("span");
    titleWrap.append(el("span", "entry-name", safe(tool.name, "unnamed")),
      el("p", "entry-description", safe(tool.description, "No description provided.")));
    const badges = el("span", "entry-badges");
    if (annotations.destructiveHint === true) badges.append(el("span", "tag destructive", "destructive"));
    if (annotations.readOnlyHint === true) badges.append(el("span", "tag readonly", "read only"));
    if (annotations.openWorldHint === true) badges.append(el("span", "tag side-effecting", "open world"));
    if (annotations.idempotentHint === true) badges.append(el("span", "tag", "idempotent"));
    const toggle = el("span", "entry-toggle", "+");
    head.append(indexNode, titleWrap, badges, toggle);
    const body = el("div", "entry-body");
    body.hidden = true;
    if (tool.description) body.append(el("p", "entry-full-desc", tool.description));
    const grid = el("div", "detail-grid");
    const argsBlock = el("div", "detail-block");
    const args = schemaArgs(tool.inputSchema);
    argsBlock.append(el("h4", "", `Inputs / ${plural(args.length, "field")}`));
    if (args.length === 0) {
      argsBlock.append(el("p", "empty-note", "No named input object fields were declared."));
    } else {
      const list = el("ul", "arg-list");
      for (const arg of args) {
        const li = el("li");
        li.append(el("code", "", arg.name), el("span", "", `  ${arg.type}${arg.required ? " / required" : ""} — ${arg.description}`));
        list.append(li);
      }
      argsBlock.append(list);
    }
    const schemaBlock = el("div", "detail-block");
    schemaBlock.append(el("h4", "", "Schemas & annotations"));
    for (const [label, value] of [
      ["inputSchema", tool.inputSchema || {}],
      ["outputSchema", tool.outputSchema],
      ["annotations", tool.annotations || {}],
    ]) {
      const details = el("details", "schema");
      details.append(el("summary", "", label), el("pre", "", pretty(value)));
      schemaBlock.append(details);
    }
    grid.append(argsBlock, schemaBlock);
    body.append(grid);
    head.addEventListener("click", () => {
      body.hidden = !body.hidden;
      head.setAttribute("aria-expanded", String(!body.hidden));
      toggle.textContent = body.hidden ? "+" : "−";
    });
    article.append(head, body);
    byId("tools-list").append(article);
    toolEntries.push(article);
  });
  if (toolEntries.length === 0) {
    byId("tools-list").append(el("p", "empty-note", "This server did not advertise any tools."));
  }
  byId("tools-count").textContent = plural(toolEntries.length, "tool");

  const resourcesBody = byId("resources-body");
  const resourceSearchNodes = [];
  for (const resource of manifest.resources || []) {
    const row = el("tr");
    const name = el("td");
    name.append(el("strong", "", safe(resource.title, safe(resource.name, "unnamed"))));
    if (resource.title && resource.name) name.append(el("div", "signal-scope", resource.name));
    const uri = el("td");
    uri.append(el("code", "", safe(resource.uri, "not declared")));
    const type = el("td", "", safe(resource.mimeType, "unspecified"));
    const description = el("td", "", safe(resource.description, "No description provided."));
    row.append(name, uri, type, description);
    row.dataset.search = [resource.name, resource.title, resource.uri, resource.mimeType, resource.description].filter(Boolean).join(" ").toLowerCase();
    row.dataset.kind = "resources";
    resourcesBody.append(row);
    resourceSearchNodes.push(row);
  }

  let templateCount = 0;
  for (const template of manifest.resourceTemplates || []) {
    templateCount += 1;
    const details = el("details", "schema");
    const title = safe(template.title, safe(template.name, "unnamed template")) + "  " + safe(template.uriTemplate, "no template");
    details.append(el("summary", "", title));
    details.append(el("pre", "", safe(template.description, "No description provided.") + "\n\n" + safe(template.mimeType, "MIME type unspecified")));
    details.dataset.search = JSON.stringify(template).toLowerCase();
    details.dataset.kind = "resources";
    byId("templates-list").append(details);
  }
  if ((manifest.resources || []).length === 0) {
    const row = el("tr");
    const cell = el("td", "empty-note", "No concrete resources were advertised.");
    cell.colSpan = 4;
    row.append(cell);
    resourcesBody.append(row);
  }
  if (templateCount) {
    const note = el("p", "empty-note", `${plural(templateCount, "resource template")}`);
    byId("templates-list").prepend(note);
  }
  byId("resources-count").textContent = `${plural((manifest.resources || []).length, "resource")} / ${plural(templateCount, "template")}`;

  const promptNodes = [];
  for (const prompt of manifest.prompts || []) {
    const article = el("article", "entry");
    article.dataset.search = [prompt.name, prompt.title, prompt.description, JSON.stringify(prompt.arguments || [])].filter(Boolean).join(" ").toLowerCase();
    article.dataset.kind = "prompts";
    const head = el("button", "entry-head");
    head.type = "button";
    head.setAttribute("aria-expanded", "false");
    const titleWrap = el("span");
    titleWrap.append(el("span", "entry-name", safe(prompt.name, "unnamed")),
      el("p", "entry-description", safe(prompt.description, "No description provided.")));
    const badges = el("span", "entry-badges");
    if (Array.isArray(prompt.arguments) && prompt.arguments.length) badges.append(el("span", "tag", plural(prompt.arguments.length, "argument")));
    const toggle = el("span", "entry-toggle", "+");
    head.append(el("span", "entry-index", "P"), titleWrap, badges, toggle);
    const body = el("div", "entry-body");
    body.hidden = true;
    const list = el("ul", "arg-list");
    for (const arg of prompt.arguments || []) {
      const li = el("li");
      li.append(el("code", "", arg.name), el("span", "", `  ${arg.required ? "required" : "optional"} — ${arg.description || "No description"}`));
      list.append(li);
    }
    if (!(prompt.arguments || []).length) list.append(el("li", "", "No arguments declared."));
    body.append(list);
    head.addEventListener("click", () => {
      body.hidden = !body.hidden;
      head.setAttribute("aria-expanded", String(!body.hidden));
      toggle.textContent = body.hidden ? "+" : "−";
    });
    article.append(head, body);
    byId("prompts-list").append(article);
    promptNodes.push(article);
  }
  if (promptNodes.length === 0) {
    byId("prompts-list").append(el("p", "empty-note", "This server did not advertise any prompts."));
  }
  byId("prompts-count").textContent = plural(promptNodes.length, "prompt");

  function genericConfig() {
    const key = safe(server.name, "mcp-server").replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "") || "mcp-server";
    if (transport.kind === "streamable-http") {
      const headers = {};
      for (const name of transport.headerNames || []) headers[name] = "<set-in-client>";
      return {mcpServers: {[key]: {type: "http", url: transport.url || "<endpoint>", ...(Object.keys(headers).length ? {headers} : {})}}};
    }
    const command = Array.isArray(transport.command) && transport.command.length ? transport.command : ["<command>"];
    const environment = {};
    for (const name of transport.environmentKeys || []) environment[name] = "<set-in-client>";
    return {mcpServers: {[key]: {
      command: command[0],
      args: command.slice(1),
      ...(Object.keys(environment).length ? {env: environment} : {}),
    }}};
  }
  const configText = pretty(genericConfig());
  byId("config-code").textContent = configText;

  const facts = [
    ["Transport", safe(transport.kind, "unknown")],
    ["Protocol negotiated", safe(manifest.probe && manifest.probe.negotiatedProtocolVersion, "unknown")],
    ["Probe duration", `${safe(manifest.probe && manifest.probe.durationMs, "?")} ms`],
    ["Generated", safe(manifest.generatedAt, "unknown")],
  ];
  if (transport.url) facts.push(["Endpoint", transport.url]);
  if (Array.isArray(transport.command) && transport.command.length) facts.push(["Command", transport.command.join(" ")]);
  if (transport.environmentKeys && transport.environmentKeys.length) facts.push(["Env keys", transport.environmentKeys.join(", ")]);
  if (transport.headerNames && transport.headerNames.length) facts.push(["Header names", transport.headerNames.join(", ")]);
  for (const [label, value] of facts) {
    const li = el("li", "", `${label}: `);
    li.append(el("code", "", value));
    byId("facts").append(li);
  }
  const initEvidence = {
    protocolVersion: manifest.probe && manifest.probe.negotiatedProtocolVersion,
    server: server,
    instructions: server.instructions || null,
  };
  byId("protocol-init").textContent = pretty(initEvidence);
  byId("protocol-capabilities").textContent = pretty(manifest.capabilities || {});

  let activeFilter = "all";
  const search = byId("search");
  const nodes = Array.from(document.querySelectorAll("[data-search][data-kind]"));
  function applyFilter() {
    const query = search.value.trim().toLowerCase();
    let visibleTools = 0, visibleResources = 0, visiblePrompts = 0;
    for (const node of nodes) {
      const kindOk = activeFilter === "all" || node.dataset.kind === activeFilter;
      const textOk = !query || node.dataset.search.includes(query);
      const visible = kindOk && textOk;
      node.hidden = !visible;
      if (visible) {
        if (node.dataset.kind === "tools") visibleTools += 1;
        if (node.dataset.kind === "resources") visibleResources += 1;
        if (node.dataset.kind === "prompts") visiblePrompts += 1;
      }
    }
    const showTools = (activeFilter === "all" || activeFilter === "tools") && (visibleTools > 0 || (!query && toolEntries.length === 0));
    const showResources = (activeFilter === "all" || activeFilter === "resources") && (visibleResources > 0 || (!query && (manifest.resources || []).length === 0 && templateCount === 0));
    const showPrompts = (activeFilter === "all" || activeFilter === "prompts") && (visiblePrompts > 0 || (!query && promptNodes.length === 0));
    byId("tools-surface").hidden = !showTools;
    byId("resources-surface").hidden = !showResources;
    byId("prompts-surface").hidden = !showPrompts;
    byId("no-results").hidden = showTools || showResources || showPrompts;
  }
  search.addEventListener("input", applyFilter);
  for (const button of document.querySelectorAll(".filter")) {
    button.addEventListener("click", () => {
      activeFilter = button.dataset.filter;
      for (const peer of document.querySelectorAll(".filter")) {
        peer.setAttribute("aria-pressed", String(peer === button));
      }
      applyFilter();
    });
  }
  byId("copy-config").addEventListener("click", async () => {
    const button = byId("copy-config");
    try {
      await navigator.clipboard.writeText(configText);
      button.textContent = "Copied";
    } catch (_) {
      const area = document.createElement("textarea");
      area.value = configText;
      document.body.append(area);
      area.select();
      document.execCommand("copy");
      area.remove();
      button.textContent = "Copied";
    }
    window.setTimeout(() => { button.textContent = "Copy config"; }, 1500);
  });
})();
</script>
"""

_HTML = (
    "<!doctype html>\n<html lang=\"en\">\n<head>\n"
    "  <meta charset=\"utf-8\">\n"
    "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
    "  <meta name=\"color-scheme\" content=\"light\">\n"
    "  <meta name=\"generator\" content=\"mcp-dossier " + __version__ + "\">\n"
    "  <meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; img-src data:; base-uri 'none'; form-action 'none'\">\n"
    "  <title>MCP Dossier</title>\n"
    "  <style>" + _STYLE + "</style>\n"
    "</head>\n<body>" + _BODY + "</body>\n</html>\n"
)


def _embed_json(manifest: dict[str, Any]) -> str:
    raw = json.dumps(manifest, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    return raw.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def render_report(manifest: dict[str, Any]) -> str:
    """Render a self-contained offline HTML report with no external assets."""
    return _HTML.replace("__DOSSIER_DATA__", _embed_json(manifest))


def render_manifest(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def render_llms(manifest: dict[str, Any]) -> str:
    """Render a compact plain-text entry point for agents and site search."""
    server = manifest.get("server", {})
    summary = manifest.get("summary", {})
    name = server.get("title") or server.get("name") or "MCP Server"
    lines = [f"# {name}", ""]
    if server.get("description"):
        lines += [server["description"], ""]
    lines += [
        f"Server: {server.get('name', 'unnamed')} {server.get('version') or ''}".rstrip(),
        f"Protocol: {manifest.get('probe', {}).get('negotiatedProtocolVersion', 'unknown')}",
        f"Surface: {summary.get('tools', 0)} tools, {summary.get('resources', 0)} resources, "
        f"{summary.get('prompts', 0)} prompts",
        f"Generated: {manifest.get('generatedAt', 'unknown')} by mcp-dossier {__version__}",
        "",
        "This file records advertised capabilities. Review signal counts are static prompts for human review,",
        "not a safety rating. Tool inputs are schemas, not instructions to execute them.",
        "",
        "## Tools",
        "",
    ]
    if not manifest.get("tools"):
        lines += ["No tools advertised.", ""]
    for tool in manifest.get("tools", []):
        lines += [f"### {tool.get('name', 'unnamed')}", "", tool.get("description") or "No description."]
        properties = tool.get("inputSchema", {}).get("properties", {})
        required = set(tool.get("inputSchema", {}).get("required", []))
        if isinstance(properties, dict) and properties:
            args = []
            for arg_name, schema in properties.items():
                kind = schema.get("type", "value") if isinstance(schema, dict) else "value"
                args.append(f"{arg_name}:{kind}{'*' if arg_name in required else ''}")
            lines += ["", "Inputs: " + ", ".join(args)]
        annotations = tool.get("annotations", {})
        if annotations:
            hints = ", ".join(f"{key}={value}" for key, value in annotations.items())
            lines += ["", "Annotations: " + hints]
        lines.append("")

    lines += ["## Resources", ""]
    if not manifest.get("resources"):
        lines += ["No resources advertised.", ""]
    for resource in manifest.get("resources", []):
        lines.append(
            f"- {resource.get('name', 'unnamed')} ({resource.get('uri', 'no URI')}, "
            f"{resource.get('mimeType') or 'type unspecified'}): {resource.get('description') or 'No description.'}"
        )
    if manifest.get("resources"):
        lines.append("")

    lines += ["## Prompts", ""]
    if not manifest.get("prompts"):
        lines += ["No prompts advertised.", ""]
    for prompt in manifest.get("prompts", []):
        lines.append(f"- {prompt.get('name', 'unnamed')}: {prompt.get('description') or 'No description.'}")
    if manifest.get("prompts"):
        lines.append("")

    lines += ["## Review signals", ""]
    if not manifest.get("signals"):
        lines += ["No deterministic review signals matched this probe. This is not a safety certification.", ""]
    for signal in manifest.get("signals", []):
        lines.append(
            f"- [{signal.get('severity', 'info').upper()}] {signal.get('id')}: {signal.get('title')} "
            f"({signal.get('scope')}): {signal.get('evidence')}"
        )
    lines += ["", "Generated with disclosed OpenAI Codex assistance.", ""]
    return "\n".join(lines)


def render_badge(manifest: dict[str, Any]) -> str:
    """Render a compact static SVG badge with escaped text."""
    server_name = (manifest.get("server", {}).get("name") or "mcp").replace("-", " ")
    tool_count = manifest.get("summary", {}).get("tools", 0)
    signal_count = manifest.get("summary", {}).get("signals", {}).get("total", 0)
    left = html.escape(f"MCP {server_name}"[:28], quote=True)
    right = html.escape(f"{tool_count} tools / {signal_count} signals", quote=True)
    left_w = max(74, min(230, len(left) * 7 + 18))
    right_w = max(112, min(240, len(right) * 7 + 18))
    total = left_w + right_w
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="28" role="img" '
        f'aria-label="{left}: {right}">'
        f'<rect width="{left_w}" height="28" rx="4" fill="#101411"/>'
        f'<rect x="{left_w}" width="{right_w}" height="28" rx="4" fill="#caf33f"/>'
        f'<rect x="{left_w - 5}" width="10" height="28" fill="#caf33f"/>'
        f'<g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700">'
        f'<text x="{left_w / 2:.1f}" y="18" text-anchor="middle" fill="#ffffff">{left}</text>'
        f'<text x="{left_w + right_w / 2:.1f}" y="18" text-anchor="middle" fill="#101411">{right}</text>'
        "</g></svg>\n"
    )

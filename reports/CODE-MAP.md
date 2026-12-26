# ANTIGRAVITY IDE — CODE-MAP (companion to Antigravity-IDE-FINAL-REPORT.md)

Per-layer map of every recovered artifact: file, size, what it contains, counts.
This is the "give me everything you have" index. Nothing here is Google's original
source; each row states what kind of artifact it actually is (minified / unminified /
decoded-structure / string-recovered / observed-behavior).

Evidence root: `<evidence-root>/` (raw captures are not published)

---

## LAYER 1 — UI SHELL (Electron / VS Code fork)

| Artifact | Size | Kind | Contents |
|---|---|---|---|
| `%LOCALAPPDATA%\Programs\Antigravity IDE\resources\app\package.json` + `product.json` | ~40KB | shipped manifest | Identity: VS Code 1.107.0 base, Electron 39.2.3, Chromium 142.0.7444.175, build 2026-10-26, `isGoogleInternal`, open-vsx gallery, custom `antigravity.*` settings + command IDs |
| `out\vs\code\electron-browser\workbench\workbench.js` | ~4MB | minified JS | Stock VS Code workbench boot (CDP-confirmed: MonacoBootstrapWindow, _VSCODE_NLS_*) |
| `pageagent_main.js` (copy in agy-work) | 11,463,990 B | fetched SPA bundle | Daemon-served browser-page agent UI; React 18.3.1-next fork; version-pin globals `__agyExpectedPageAgentBundleVersion=4c461d01…`, Facade=`b04bb6aa…` |
| `t6_dom.json` / `t6_webviews.json` | <2KB | CDP observation | Renderer target census: titlebar class `cascade-panel-open`; agent iframe URL template `http://127.0.0.1:<port>/?extensionView=true&extensionVariant=vs-code&ideVersion=1.107.0&useWebSocket=true` |

## LAYER 2 — AGENT CLIENT (JS bridge inside IDE)

| Artifact | Size | Kind | Contents |
|---|---|---|---|
| `resources\app\out\jetskiAgent\main.js` | 11.8MB | **unminified** shipped JS | The real client↔daemon bridge. 571,877 lines after webcrack → `unminified/NNN.js` chunks (100+ files). Contains all gRPC-web/protobuf call sites, tool-result rendering, approval-flow UI logic. Original names mostly survive (not minified by vendor). |
| `proto_schema_names.txt` | 21KB | extracted registry | **1,029 protobuf `*Schema` message/service names** harvested from that bundle — full client-side wire vocabulary |
| `webcrack.log` / `webcrack2.log` | small | tool log | Deobfuscation provenance |

## LAYER 3 — AGENT DAEMON (Go binary)

| Artifact | Size | Kind | Contents |
|---|---|---|---|
| `~\.gemini\bin\agy.exe` v1.5.0 (was 1.4.10, auto-updated mid-observation) | 212,941,464 B | compiled PE, stripped pclntab-unrecoverable | Go 1.25.4. The actual engine: Cascade runner, sandbox proxy, auth store, MCP host. |
| `agy_symbols_recovered.txt` | 2.2MB | stringtable regex recovery | **30,703 full Go symbol names**: jetski/cortex/utils/authstore complete API (fileStore/keychainStore/overflowStore/pluginKeychain), devtools/ai/sandbox/proxy MITM (handleConnect/serveH1/H2/localcert Root.Issue), cortex/command/sandboxproxy/credentialkey per-host redaction, code/v1internal.GetIsAntigravityUser, TokenAuthConfig proto |
| `sbom_full.json` | 77KB | Syft SPDX | 34 packages: stdlib go1.25.4, x/text v0.29.0, Scintilla 5.5.4, winpty, esbuild, Inno components |
| `grype_table.txt` / `grype_results.json` | ~6KB | Grype sweep | ~40 stdlib advisories (3 Critical GO-2026-4337/6612/6604), x/text High×2, Scintilla CVE-2019-16294 High RISK 7.3 |

## LAYER 4 — PROTOCOL SURFACE (wire contracts)

| Artifact | Size | Kind | Contents |
|---|---|---|---|
| embedded descriptors in agy.exe | (in-binary) | decoded-structure | Services incl. `exa.language_server_pb.LanguageServerService`, `code/v1internal`, `aiplatform master`, `assistant/api`, `search/wga` namespaces |
| local endpoints (observed) | — | behavior | HTTPS/TLS hub 127.0.0.1:49292 (self-signed CN=localhost HTTP/2, cert DER saved `t1_cert_49292.der`), plain web UI :56758 (`window.__APP_CONFIG__{productName:"antigravity", csrfToken:[REDACTED]}`), page-agent SPA :54035, UDS `devtools/ai/sandbox/urpc.sock`, `jetski_connectd.sock` |
| egress (F-P7-01) | — | behavior | 4 sustained :443 channels: 142.250.182.97 (auth range) + 172.217.112/116/119.4 (jnn-pa/cloudcode-pa/generativelanguage/agsa VIP block). OAuth device flow, X-Codeium-Csrf-Token header, iamcredentials workforce pools, scope aicodeModel. **Ignores HTTPS_PROXY = anti-MITM dialer.** |

## LAYER 5 — LOCAL PERSISTENCE (two separate roots!)

| Artifact | Kind | Contents |
|---|---|---|
| `%APPDATA%\Antigravity IDE\User\globalStorage\state.vscdb` | SQLite, live-delta captured | ItemTable 5240→5241 during task drive; single key `antigravityUnifiedStateSync.trajectorySummaries` = growing repeated-message list; legacy store holds oauthToken [REDACTED] |
| `~\.gemini\antigravity-ide\conversations\<uuid>.db` + `<uuid>.pb` | per-Cascade pair (live-confirmed F-P4-12) | conversation store + protobuf sidecar per task |
| `~\.gemini\antigravity-ide\brain\<cascade-uuid>\` | tree | trajectory artifacts + checkpoints per task |
| `~\.gemini\antigravity-cli\` (NEW root, CLI path) | 16-file census | conversations db, brain/.system_generated/{logs/transcript[_full].jsonl+chunks, steps/N/output.txt}, annotations pbtxt, presence lock, cache/last_conversations.json, implicit pb, jetbox_summaries_proto.pb, bin/agentapi.bat, mcp/StitchMCP materialization |
| `~\.gemini\antigravity-cli\browser_recordings\` | dir | written only when browser tool invoked (verified untouched) |

## LAYER 6 — SECURITY POSTURE

| Fact | Evidence |
|---|---|
| Electron fuses: RunAsNode ON, AsarIntegrity OFF, CookieEncryption OFF, NodeCliInspect ON, GrantFileProtocolExtraPrivileges ON | `fuses*.py` reads of exe fuse config |
| Per-request sandbox bypass field exists next to enforcement field | schema grep (rule 12 applied) |
| Credential storage: OS keychain primary + encrypted-file fallback (writeFileAtomic, UserScope/PinnedScope) | authstore symbols F-P5-06 |
| Model catalog: Gemini 3.8 Flash H/M/L, Claude Sonnet/Opus 4.6 Thinking, GPT-OSS 120B | invalid --model error leak |
| Auto-updater preserves old binary `.old` + crash logs | observed mid-run F-P4-12 |

---

## FEASIBILITY VERDICT: can we build an Antigravity clone from this?

### YES — buildable with high fidelity (all contracts observable):
1. **VS Code fork shell** — VSCodium/open-source base + product.json values are factual.
2. **Client↔daemon protocol** — 1,029 schema names + unminified main.js give exact message shapes and call order.
3. **Local persistence layout** — fully mapped (per-cascade db+pb pairing, brain tree, step outputs, locks).
4. **Tool interface set** — file write/read, terminal exec, browser control, approval flow: observed end-to-end in live drives.
5. **Daemon architecture skeleton** — Go, sandbox proxy w/ localhost CA MITM, credential-key redaction, authstore layering, MCP hosting: symbol-level API surface known.

### NO — not recoverable, hard ceiling:
1. **Server-side orchestration** — Cortex policy, routing, quotas, safety filters: never on client.
2. **Models** — Gemini/Claude/GPT-OSS weights belong to vendors; a clone must substitute public APIs (OpenRouter/Groq/free tiers).
3. **System prompts & agent policies** — server-held.
4. **Exact function bodies in agy.exe** — stripped; only names recovered.
5. **Legal**: cloning the wire protocol against Google's backend = ToS violation + account suspension risk. A clone must talk to its OWN backends only.

### Realistic clone scope if attempted:
A Tauri/Electron editor + local Go daemon speaking a self-defined protocol modeled on the observed shape, backed by public model APIs. That is a months-scale engineering project, not a script — but its architecture is specified by this evidence set.

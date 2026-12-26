# PHASE 6 — FINAL TECHNICAL REPORT: Google Antigravity IDE 2.6.0
## Evidence-backed architecture reconstruction from authorized local static + read-only runtime analysis
Date: 2026-11-03 · Analyst: Independent security research (user-owned machine, own installation) · Methodology: Phased static + read-only runtime analysis

---

## 1. EXECUTIVE SUMMARY

Antigravity IDE is a **Google-maintained fork of VS Code** (base v1.107.0, Electron 39.2.3 / Chromium 142) whose differentiator is an **agent runtime split across two local layers**:

1. A **minified JS agent layer** (`jetskiAgent/main.js`, 11.8 MB) rendered inside the workbench as the "Antigravity" side panel webview;
2. A **Go daemon** (`~/.gemini/bin/agy.exe`, v1.4.10, 203 MB, Go 1.25.4 per Syft/Grype stdlib detection — corrected from an earlier go1.28 marker misread) that owns all agent state, tool execution, checkpointing and browser control, exposing **Connect-RPC services on localhost**.

The two talk over HTTP/HTTPS loopback with a CSRF-token design inherited from the **Codeium/Windsurf lineage** ("exa" internal namespace), while orchestration lives in a subsystem codenamed **Cortex** running "Cascade" task runs. Model IDs compiled into the daemon show a **multi-model router** (Gemini 3.x family, Claude Sonnet/Opus, GPT-OSS) — but inference itself happens server-side at Google endpoints behind OAuth2 device-flow auth. The product is effectively Windsurf's language-server DNA + Gemini CLI's agent shell + a VS Code skin.

Everything below cites Finding IDs (F-*) traceable to raw evidence files listed in §14.

---

## 2. CONFIRMED TECHNOLOGY STACK

| Layer | Technology | Evidence | Confidence |
|---|---|---|---|
| Desktop shell | Electron 39.2.3, Chromium 142.0.7444.175, Node 22.21.1 utility procs | F-P1 (VERSIONINFO + .rdata strings + live /json/version) | Confirmed |
| Editor core | VS Code 1.107.0 fork, commit `9e3a5da…` absent from public microsoft/vscode | F-TGT-04 (ls-remote empty, GitHub 404) | Strong inference (internal fork) |
| Packaging | Inno Setup user-scope install + inno_updater delta updater | F-TGT-10 | Confirmed |
| Agent UI | React-family bundle (chevrotain grammar, lexical editor libs seen in strings), Tailwind CSS artifact | F-TGT-06, domain counts | Confirmed (presence) / Unverified (framework exact) |
| Agent transport | Connect-RPC (@connectrpc/connect-node 2.x, @bufbuild/protobuf 2.2.3) JSON-over-HTTP(S) localhost | F-P2-05, F-COC-03, F-P4-01 | Confirmed |
| Agent daemon | Go **1.25.4** binary (Syft/Grype stdlib detection; corrected from go1.28 marker misread), stripped build info, gopclntab header unresolvable by GoReSym BUT stringtable regex recovered 30,703 full symbol names (F-P5-06) — product namespace `google3/third_party/jetski/*`, authstore/sandbox-proxy APIs recovered | F-GO-01, F-P5-06 | Confirmed |
| Orchestration | Internal engine "Cortex"; task run = "Cascade"; legacy service namespace `exa.language_server_pb` (Codeium lineage) | F-GO-03, cortex.* symbol hits | Confirmed |
| Browser control | Chrome DevTools Protocol embedded (Page.navigate, Target.attachToTarget, Input.dispatchMouseEvent) | F-P3-04, F-P4-02 (Browser panel server live) | Strong inference → Confirmed surface |
| Gallery | open-vsx.org (not MS marketplace) | F-TGT-07 | Confirmed |
| Auth | OAuth2 device flow + iamcredentials workforce pools; scope `aicodeModel`; DPAPI token store | F-P3-05, F-DB-03 | Strong inference (static strings) |

## 3. APPLICATION DIRECTORY MAP (key paths)
```
%LOCALAPPDATA%\Programs\Antigravity IDE\          # install (NotSigned exe+unins+updater F-TGT-08/F-P5-add)
 ├─ Antigravity IDE.exe                           # Electron main launcher
 ├─ resources\app\                                # UNPACKED app tree (asar validation fuse OFF, F-SEC-01)
 │   ├─ out\vs\                                   # VS Code workbench (forked)
 │   ├─ out\jetskiAgent\main.js                   # 11.8MB agent layer [generated/minified; maps 404 F-P2-04]
 │   ├─ extensions\                               # 101 built-ins incl. agy, code-executor, dev-containers, remote-{ssh,wsl}
 │   └─ node_modules\                             # 1732 pkgs unpacked; node_modules.asar EMPTY (F-P2-03)
 ├─ tools\inno_updater.exe                        # delta updater (NotSigned)
%APPDATA%\Antigravity IDE\                       # userData: logs, state.vscdb (5240 rows), caches
%APPDATA%\Antigravity\                            # legacy userData w/ full unified-state-sync keys
~\.gemini\bin\agy.exe (+agy.version.json)         # Go agent daemon + Cloud Run updater URL
~\.gemini\antigravity-ide\                        # conversations(.db+.pb), brain/<uuid>/, mcp/, plugins/, browser_recordings/ (17,637 files observed)
```

## 4. COMPONENT ARCHITECTURE
See phase3-diagrams.html (Mermaid). Core edges, each evidenced:
- Renderer webview `antigravity.panel` ⇄ jetskiAgent JS (manifest, F-P3-06 identifiers)
- JS layer → daemon via Connect-RPC localhost (F-P4-01 listeners on agy.exe pid)
- Daemon → CDP-controlled browser + terminal + FS tools (F-P3-03/04, F-P4-02 Browser server on :58277)
- Daemon → Google cloud (OAuth2 device flow; endpoints from strings only — no traffic captured; T3 deferred)
- Daemon → disk persistence: trajectorySummaries triple-nested base64 protobuf in state.vscdb (F-DB-02, decoded structure-only)

## 5. PROCESS ARCHITECTURE (live observation, host-safe subset)
- 18 Electron processes (main/GPU/renderers/utilities) + **1 shared agy.exe daemon per user** (F-P4-03).
- Daemon listeners: **:49292 HTTPS** (self-signed CN=localhost, HTTP/2, ~6-month cert rotation — DER saved) and **:56758 HTTP** serving the Agent Web UI (`__APP_CONFIG__` w/ csrfToken, redacted).
- IDE main owns **:58277** built-in Browser preview; utility proc owns **:65205** Node inspector socket (fuse-enabled, observed without flags — raises F-SEC-01 severity, F-P4-02).
- Ports are **ephemeral per session**; static port strings (5387/4713/50001/4000) not listening → dynamic port selection (F-P4-05).
- Idle = zero writes for 90 s across 17,637 files → event-driven persistence (F-P4-04).

## 6. DATA-FLOW (task lifecycle, observable)
create → PlanMode gate → step loop {tool invoke → result → TaskServerEventBatch stream → approval card → PermissionPreset grant} → checkpoint snapshot → task_boundary → trajectorySummaries persist. Evidence: F-P3-03 (both-layer tool names identical), F-P4-04, F-DB-02; one real cascade measured at **1392 steps**.

### 6a. Tool interface (Confirmed, identical JS↔Go)
files: read_file, write_file, edit_file, view_file, view_content_chunk, search_in_file
exec: run_command (sandbox-gated), search_web, search_marketplace
browser: browser_get_dom, browser_list_network_requests, browser_get_network_request, browser_origin_access, browser_authentication
lifecycle: task_boundary, wait_for_*, create_artifact, update_artifact, suggest_*

### 6b. Cortex internals recovered from symbol table (Confidence: Confirmed presence / semantics inferred)
`cortex.CascadeManager` (New/List/Fork), `cortex.ForkRequest/ForkResult/ForkWorkspaceTarget` (cascade forking!), `TurnListener`, `WaitForIdleOptions`, `ConversationSummaryEntry/Page/Filter` (history API), `AnnotationsManager`, `ChaptersStore`, `BattleArm/StartBattleMode/EndBattleMode` (**"Battle mode" = competing-agent feature**), `ResolvedAgentConfig`, `OwnsPermissionPreset`, `SensitivityLevel`. Approval enums: ApprovalMode/Status, PermissionMode/State/Unlocked.

### 6c. Feature-flag surface (259 CASCADE_* flags in daemon; named ones in JS)
Runtime-tunable behaviors include: COMMANDS_AUTO_EXECUTION_{OFF|EAGER|AUTO|PROCEED_IN_SANDBOX}, ENFORCE_QUOTA, ENABLE_AUTOMATED_MEMORIES + USER_MEMORIES_IN_SYS_PROMPT (memory system!), USE_REPLACE_CONTENT_EDIT_TOOL, EXPERIMENT_CHECKPOINTER, ENABLE_MCP_TOOLS, AUTO_FIX_LINTS, ANTIGRAVITY_BROWSER_TOOLS_ENABLED, PLAN_BASED_CONFIG_OVERRIDE, BACKGROUND_RESEARCH_CONFIG_OVERRIDE, DEFAULT_MODEL_OVERRIDE/BASE_MODEL_ID. Numeric flags CASCADE_2xxxxx = unlabeled experiment space.

### 6d. Models routed by daemon (strings; version fragments truncated in binary)
gemini-3.1-pro/-flash(-lite-preview)/-image, gemini-3.8-flash-high/low, claude-sonnet-5(5?), claude-opus-5(5?), gpt-oss-120b/20b (MAAS policy string adjacent), antigravity-cli/plugin/sdk-python/hub/guide ids. Routing logic + pricing = server-side Unknown.

## 7. EXTENSION ARCHITECTURE
Standard VS Code extension host + 101 built-ins. Agent-relevant: `agy` (webview panel + 2 customEditors + 25 commands incl. inlineDiff accept/reject suite), `antigravity-code-executor`, dev-containers, remote-ssh/wsl forks. MCP attaches at **daemon** level (McpServerSpec proto + ~/.gemini/.../mcp/) not editor level. Migration importers for VSCode/Cursor/Antigravity settings (F-P3-01). Proposals-based private APIs: antigravityInlineCompletions/TabToJump/LanguageServer/UnifiedStateSync (F-TGT-06).

## 8. LOCAL STORAGE ANALYSIS
state.vscdb ItemTable: 5240 rows; agent keys under `antigravityUnifiedStateSync.*`: oauthToken(1072B, undecrypted-by-design), userStatus(7996B), theme(18516B), **trajectorySummaries** = base64→protobuf{cascadeId UUID, base64→layer3 CascadeTrajectorySummary{f1 title, f2 step-count, f4 workspace-id, f7/f10 timestamps, f9 path, f16 counter, f17 boundary-msg}} — independently matches community schema.proto field map (F-DB-02). Artifacts/conversations in ~/.gemini/antigravity-ide (brain/<uuid>/, .db+.pb pairs). Privacy note: obfuscation ≠ encryption for trajectories.

## 9. NETWORK ARCHITECTURE
Local: Connect-RPC JSON over HTTP(:56758 UI)+HTTPS(:49292 RPC), CSRF header X-Codeium-Csrf-Token; socket names jetski_connectd.sock, google3/devtools/ai/sandbox/urpc.sock (F-P3-02). Remote (static-string evidence only, no traffic captured): oauth2.googleapis.com/device/code+/token, iamcredentials.googleapis.com (workforce pools), antigravity.google(.com), ai.google.dev, feedback-pa.googleapis.com; Sentry telemetry (ANTIGRAVITY_SENTRY_SAMPLE_RATE flag); CLI auto-update via GCP Cloud Run app. Internal-only refs unreachable: jetski.corp.google.com, agent-marketplace.corp.google.com, uberproxy-pen-redirect.corp.google.com, source.corp.google.com (F-P2-06).

## 10. DEPENDENCY INVENTORY & SUPPLY CHAIN
SBOM seed: 1732 npm pkgs (sbom_node.json). OSV hot-subset scan (osv_hot.json): dompurify@3.2.7 ×21 advisories (highest reachability — markdown/artifact render pipeline w/ marked present), undici@7.9.0 ×27, tar@6.2.1 ×12, js-yaml@4.1.1 ×4 (DoS-only), ws@8.18.3 ×2, shell-quote@1.7.3 ×2, tmp@0.0.33 ×2; clean: marked, minimist, node-fetch, semver, yargs-parser. **Go daemon CLOSED (Session 7, F-P5-08)**: Syft SPDX full-tree scan complete (sbom_full.json, 34 pkgs) + Grype sweep → stdlib **go1.25.4** (corrects earlier "unrecoverable"/go1.28 claims), ~40 stdlib advisories incl. GO-2026-4337/6612/6604 Critical, x/text v0.29.0 High×2, x/sys Low, Scintilla 5.5.4 CVE-2019-16294 High (RISK 7.3, highest row). Caveat: module-granularity matching (no function symbols), per-advisory reachability unproven. Build hygiene finding: ISCC.exe + rcedit shipped in production tree (F-P2-07) = packaging residue.

## 11. SECURITY FINDINGS (severity-assessed, observation-only)
| ID | Finding | Severity | Basis |
|---|---|---|---|
| F-SEC-01/P4-02 | Dev fuses ON (RunAsNode, NODE_OPTIONS, --inspect) AND utility-process debug socket observed live | Medium (local attacker, single-user mitigations) | readFuses + netstat attribution |
| F-P5-add | Install tree NotSigned (exe, unins000, inno_updater) + writable unpacked app dir | Medium | Authenticode recheck 2026-11-03 |
| F-P4-01 | Self-signed TLS on agent RPC (CA-less, 6-mo rotation) | Low-Med (localhost trust model) | cert DER |
| F-DB-02/03 | Trajectory history stored unencrypted (base64-obfuscated protobuf); tokens DPAPI | Info-Low | structure decode, values untouched |
| F-P4-01 | Agent Web UI on plain HTTP localhost with in-page CSRF token | Low (any local process can fetch page; RPC gated) | GET / observed |
Positives: CSRF design on RPC, sandboxMode+sandboxAllowNetwork gating, permission presets, plan-mode, quota enforcement flag. No exploits attempted; no auth bypassed; ToS respected (describe-only, third-party-client ban noted F-P2-01).

## 12. VS CODE vs ANTIGRAVITY-SPECIFIC SPLIT
VS Code-derived: out/vs, extension host, 96 stock built-ins, Inno packaging pattern, gallery plumbing (open-vsx swap). Antigravity-specific: out/jetskiAgent/*, extensions/{agy, antigravity-*}, exa/cortex/task_events protos, ~/.gemini state tree, agy.exe daemon, import bridges, Battle Mode, Chapters/Annotations stores, memory system, 259 CASCADE flags. Lineage: Codeium/Windsurf (exa namespace, CSRF header name) merged into Google "Jetski/Cascade/Gems" naming.

## 6e. Full protobuf schema registry (NEW — webcrack unminify of jetskiAgent/main.js, 2026-11-03)
webcrack (node --max-old-space-size=8192; default heap OOM-crashed = tool pitfall logged) unpacked the webpack bundle → `unminified/deobfuscated.js` (571,877 lines) + **1,029 unique `*Schema` exports** = the complete client-side protobuf type registry for the agent protocol. Highlights:
- **Memory system**: CortexMemory{Global|Local|Project}Scope, MemoryConfig/ToolConfig/ActionType, CortexStepRetrieveMemory (retrieval step), ConversationChapters.
- **Planning subsystem**: PlanMode, PlanningModeJudgeConfig (a judge evaluates plans!), PlannerRetryConfig, PlanEntryDeltaSummary, PlanState/Status.
- **Battle Mode**: BattleModeConfig/Info/Metadata, BattleEndType — competing-agent feature confirmed at protocol level.
- **Browser control plane**: BrowserSubagentMode, BrowserJsAutoRunPolicy/JsExecutionPolicy, BrowserVerifyCompleteness/ScreenshotsMode, BrowserStateDiffingConfig, AgentBrowserTools, full Cascade*Interaction family (ClickBrowserPixel, CaptureScreenshot…).
- **Knowledge bases**: KnowledgeBaseSearch/Chunk/Group/ScopeItem/KnowledgeReferences — RAG-style project knowledge tool.
- **Full tool set beyond prior list**: GenerateImageToolConfig, NotebookEditToolConfig, AskQuestionToolConfig, AskCustomPermissionToolConfig, MqueryToolConfig (DB query), ClusterQuery/InspectCluster (k8s!), GitCloneStrategy/GitRepoInfo, ScheduleToolConfig (scheduled tasks), FindToolConfig, IntentToolConfig, EnterpriseToolConfig, ReadUrlContentToolConfig, ReplaceContentToolConfig, CommandStatusToolConfig, ListPluginAccountsToolConfig, MemoryToolConfig, InvokeSubagentToolConfig, McpServerToolConfig.
- Subagents are first-class protocol objects: SubagentSpec/Descriptor/State/Snapshot/Result/Metadata/ReminderMode.
- Sandbox detail: RunCommandToolConfig_SandboxProxy(_Http/_SearchFallbackMode), CnsSandboxMountSchema — command sandbox has an HTTP proxy + mount model.
File: proto_schema_names.txt (all 1,029 names). Confidence: Confirmed presence / semantics inferred from names+grouping.

## 13. UNKNOWNS & LIMITATIONS (Part 0 honesty contract)
Server-side: Cortex orchestration policy, model routing/pricing, prompts, quotas, safety filters — unrecoverable from client. Client-side gaps: original TS/Go source (maps 404, build-info stripped); GoReSym pclntab failure limits daemon decompilation to string-table quality; **egress + renderer trace CLOSED host-side Sessions 8b/9 (F-P6-01/F-P7-01)** — residual gap is per-TLS-session SNI only, because agy.exe uses a custom dialer that ignores HTTPS_PROXY (anti-MITM product property, not tooling failure); whether CascadeTree implies hierarchical multi-cascade; which Chromium build the controlled browser launches; safeStorage specifics. All reconstructed views are labeled generated/minified/decoded-structure — never "original source".

## 14. EVIDENCE FILES (reproducibility)
investigation-log.md (master, git-versionable), coc-intel.md, gosym-findings.md, phase3-architecture.md, phase3_evidence.json, net_ipc_exts.json, phase4-results.md, t1_services.json, t1_cert_49292.der, t2_snap1.json, t2_delta_result.json, phase5-security.md, sbom_node.json, osv_hot.json, scripts: fuses*.py, peattrs.py, gopcln.py, decode_traj[1-4].py, probe_net_ext.py, probe_phase3.py, enum_probe.py, sig_recheck.py, osv_batch.py, t1[a-e]*.py, t2_delta.py, t4_cdp.py. Tool versions: electron-fuses CLI, GoReSym 3.4.1, webcrack 2.16.0 (run pending), pefile 2024.8.26, sqlite 3.53.4, jq 1.8.2, 7-Zip 26.05, OSV API live queries 2026-11-02/03.

## 15. RECOMMENDED NEXT STEPS
1. ~~VM session~~ **CLOSED host-side Session 9 (F-P7-01)**: T3 egress observation done via PID-scoped netstat polling + DNS-correlation attribution — 4 sustained :443 Google VIP channels during a live task; agy.exe ignores HTTPS_PROXY (custom dialer = anti-MITM property, documented). mitmproxy `--mode local` loopback limitation logged as pitfall. Renderer CDP trace closed earlier (F-P6-01).
2. webcrack output analysis when complete → call-site confirmation of shell-quote usage (F-P5-03) + UI component hierarchy (§19 completion). DONE Session 6: 571,877-line deobfuscated.js + 1,029 schema names.
3. Ghidra + manual gopclntab loader for agy.exe if function-level daemon detail wanted beyond symbol strings. SUPERSEDED Session 7: stringtable regex recovered 30,703 symbols incl. full authstore/sandbox-proxy package APIs without disassembly (F-P5-06); Ghidra remains optional for call-graph only.
4. Syft+Grype full-tree SBOM scan (approval-gated installs). DONE Session 7 (F-P5-08): go1.25.4 stdlib census + x/text/x/sys/Scintilla findings.
5. Publication pass: convert this report + diagrams to publishable notes (own words, path citations, zero Google code) once you decide to share.

const MAX_VISIBLE_MESSAGES = 300;
const numberFormat = new Intl.NumberFormat("en-US");

const state = {
  data: null,
  messages: [],
  services: [],
  messageNames: new Set(),
  enums: new Map(),
  filtered: [],
  filteredServices: [],
  view: "messages",
  query: "",
  packageFilter: "",
  selected: null,
  selectedService: null,
  selectedEnum: null,
  sourceCache: new Map(),
  sourceToken: 0,
};

const els = {
  stats: document.getElementById("stats"),
  search: document.getElementById("search"),
  packageFilter: document.getElementById("package-filter"),
  resultMeta: document.getElementById("result-meta"),
  messageList: document.getElementById("message-list"),
  detail: document.getElementById("detail"),
  inspector: document.getElementById("inspector"),
  toast: document.getElementById("toast"),
  cliButton: document.getElementById("cli-button"),
  cliDialog: document.getElementById("cli-dialog"),
  cliClose: document.getElementById("cli-close"),
  footer: document.querySelector(".footer"),
  viewTabs: document.querySelector(".view-tabs"),
  messageCount: document.getElementById("message-count"),
  serviceCount: document.getElementById("service-count"),
  browserHint: document.getElementById("browser-hint"),
};

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function shortName(name) {
  return name.split(".").pop();
}

function packageName(name) {
  return name.split(".").slice(0, -1).join(".");
}

function fieldLabel(field) {
  if (field.label === "repeated") return "repeated";
  if (field.label === "required") return "required";
  return "optional";
}

function typeMarkup(field) {
  const text = escapeHtml(field.type);
  if (field.kind === "message") {
    return `<button class="type-button" type="button" data-select-message="${escapeHtml(field.type)}">${text}</button>`;
  }
  if (field.kind === "enum") {
    return `<button class="type-button" type="button" data-select-enum="${escapeHtml(field.type)}">${text}</button>`;
  }
  if (field.kind === "unresolved") {
    return `<span class="type-unresolved" title="Synthetic map-entry type; payload is preserved as raw bytes">${text}</span>`;
  }
  return `<span class="type-scalar">${text}</span>`;
}

function sourceHref(source) {
  return `./protocol/${encodeURIComponent(source)}`;
}

function setHash(key, value) {
  history.replaceState(null, "", `#${key}=${encodeURIComponent(value)}`);
}

function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  return {
    message: params.get("m"),
    enum: params.get("e"),
    service: params.get("s"),
  };
}

function rpcTypeMarkup(type) {
  const text = escapeHtml(type);
  if (state.messageNames.has(type)) {
    return `<button class="type-button" type="button" data-select-message="${escapeHtml(type)}">${text}</button>`;
  }
  if (state.enums.has(type)) {
    return `<button class="type-button" type="button" data-select-enum="${escapeHtml(type)}">${text}</button>`;
  }
  return `<span class="type-unresolved">${text}</span>`;
}

function updateTabs() {
  if (!els.viewTabs) return;
  for (const tab of els.viewTabs.querySelectorAll("[data-view]")) {
    const active = tab.dataset.view === state.view;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  }
  els.messageCount.textContent = numberFormat.format(state.messages.length);
  els.serviceCount.textContent = numberFormat.format(state.services.length);
  els.search.placeholder =
    state.view === "services"
      ? "Search services, RPCs, packages…"
      : "Search messages, fields, packages…";
  els.browserHint.textContent =
    state.view === "services"
      ? "Click a service to inspect RPCs"
      : "Click a message to inspect fields";
}

function renderStats() {
  const stats = state.data.stats;
  els.stats.innerHTML = [
    `<span class="stat"><b>${numberFormat.format(stats.messages)}</b> messages</span>`,
    `<span class="stat"><b>${numberFormat.format(stats.fields)}</b> fields</span>`,
    `<span class="stat"><b>${numberFormat.format(stats.enums)}</b> enums</span>`,
    `<span class="stat"><b>${numberFormat.format(stats.services)}</b> services</span>`,
  ].join("");

  if (els.footer) {
    els.footer.innerHTML = `
      <span>${numberFormat.format(stats.messages)} named messages · ${stats.files} descriptor files · ${stats.rpcs} RPCs</span>
      <span>Research artifact · <span class="footer-accent">not affiliated with Google</span></span>
    `;
  }
  updateTabs();
}

function populatePackages() {
  const packages = [
    ...new Set([
      ...state.messages.map((message) => message.package),
      ...state.services.map((service) => service.package),
      ...state.data.enums.map((enumDef) => enumDef.package),
    ]),
  ].sort();
  els.packageFilter.insertAdjacentHTML(
    "beforeend",
    packages
      .map((packageNameValue) => `<option value="${escapeHtml(packageNameValue)}">${escapeHtml(packageNameValue)}</option>`)
      .join(""),
  );
}

function applyFilter() {
  const query = state.query.trim().toLowerCase();
  if (state.view === "services") {
    state.filteredServices = state.services.filter((service) => {
      if (state.packageFilter && service.package !== state.packageFilter) return false;
      return !query || service.searchText.includes(query);
    });
    renderList();
    return;
  }
  state.filtered = state.messages.filter((message) => {
    if (state.packageFilter && message.package !== state.packageFilter) return false;
    return !query || message.searchText.includes(query);
  });
  renderList();
}

function renderList() {
  if (state.view === "services") {
    renderServiceList();
    return;
  }
  const total = state.filtered.length;
  const visible = state.filtered.slice(0, MAX_VISIBLE_MESSAGES);
  const selectedName = state.selected ? state.selected.name : "";
  els.resultMeta.textContent = total
    ? `${numberFormat.format(total)} match${total === 1 ? "" : "es"}${total > MAX_VISIBLE_MESSAGES ? ` · showing first ${MAX_VISIBLE_MESSAGES}` : ""}`
    : "No matching messages";

  if (!visible.length) {
    els.messageList.innerHTML = `
      <div class="empty-message">
        No message matches this filter. Try a field name, package, or a shorter query.
      </div>
    `;
    return;
  }

  els.messageList.innerHTML = visible
    .map(
      (message) => `
        <button
          class="message-item ${message.name === selectedName ? "selected" : ""}"
          type="button"
          role="option"
          aria-selected="${message.name === selectedName}"
          data-message="${escapeHtml(message.name)}"
        >
          <span class="message-short">${escapeHtml(shortName(message.name))}</span>
          <span class="message-package">${escapeHtml(message.package)}</span>
          <span class="message-count">${message.fields.length}</span>
        </button>
      `,
    )
    .join("");
}

function renderServiceList() {
  const total = state.filteredServices.length;
  const selectedName = state.selectedService ? state.selectedService.name : "";
  els.resultMeta.textContent = total
    ? `${numberFormat.format(total)} service${total === 1 ? "" : "s"}`
    : "No matching services";

  if (!total) {
    els.messageList.innerHTML = `
      <div class="empty-message">
        No service matches this filter. Try a service name, RPC, or package.
      </div>
    `;
    return;
  }

  els.messageList.innerHTML = state.filteredServices
    .map(
      (service) => `
        <button
          class="message-item ${service.name === selectedName ? "selected" : ""}"
          type="button"
          role="option"
          aria-selected="${service.name === selectedName}"
          data-service="${escapeHtml(service.name)}"
        >
          <span class="message-short">${escapeHtml(shortName(service.name))}</span>
          <span class="message-package">${escapeHtml(service.package)}</span>
          <span class="message-count">${service.rpcs.length}</span>
        </button>
      `,
    )
    .join("");
}

function renderServiceDetail() {
  const service = state.selectedService;
  const rpcs = service.rpcs || [];
  const rpcRows = rpcs.length
    ? rpcs
        .map(
          (rpc) => `
            <tr>
              <td><span class="rpc-name">${escapeHtml(rpc.name)}</span></td>
              <td class="field-type">${rpcTypeMarkup(rpc.request)}</td>
              <td class="field-type">${rpcTypeMarkup(rpc.response)}</td>
            </tr>
          `,
        )
        .join("")
    : `<tr><td colspan="3"><div class="empty-message">No RPCs were emitted for this service.</div></td></tr>`;

  els.detail.innerHTML = `
    <div class="detail-scroll">
      <div class="eyebrow">
        <span class="pill">SERVICE</span>
        <span>${escapeHtml(service.package || "no package")}</span>
      </div>
      <h1>${escapeHtml(shortName(service.name))}</h1>
      <div class="detail-fullname">${escapeHtml(service.name)}</div>
      <div class="detail-actions">
        <a class="source-link" href="${sourceHref(service.source)}" target="_blank" rel="noreferrer">Open descriptor ↗</a>
        <button class="copy-button" type="button" data-copy-source="${escapeHtml(service.source)}">Copy .proto</button>
      </div>
      <div class="metric-row">
        <div class="metric">
          <span class="metric-label">RPCs</span>
          <span class="metric-value">${rpcs.length}</span>
        </div>
        <div class="metric">
          <span class="metric-label">Package</span>
          <span class="metric-value service-metric-value" title="${escapeHtml(service.package)}">${escapeHtml(service.package || "—")}</span>
        </div>
        <div class="metric">
          <span class="metric-label">Descriptor</span>
          <span class="metric-value" title="${escapeHtml(service.source)}">${escapeHtml(service.source)}</span>
        </div>
      </div>
      <div class="section-heading">
        <h2>RPC methods</h2>
        <span>${rpcs.length} total</span>
      </div>
      <div class="field-table-wrap">
        <table class="field-table rpc-table">
          <thead>
            <tr><th>Method</th><th>Request</th><th>Response</th></tr>
          </thead>
          <tbody>${rpcRows}</tbody>
        </table>
      </div>
      <p class="detail-note">
        Service and RPC names come from the reconstructed descriptors. Request and
        response types link to their message definitions when present.
      </p>
    </div>
  `;
}

function renderDetail() {
  if (state.selectedService) {
    renderServiceDetail();
    return;
  }
  const message = state.selected;
  if (!message) {
    els.detail.innerHTML = `<div class="empty-message">Select a message type to inspect its fields.</div>`;
    return;
  }

  const fields = message.fields;
  const fieldRows = fields.length
    ? fields
        .map(
          (field) => `
            <tr>
              <td><span class="field-number">#${field.number}</span></td>
              <td><span class="field-name">${escapeHtml(field.name)}</span></td>
              <td class="field-type">${typeMarkup(field)}</td>
              <td><span class="label-badge ${field.label === "repeated" ? "repeated" : ""}">${escapeHtml(fieldLabel(field))}</span></td>
            </tr>
          `,
        )
        .join("")
    : `<tr><td colspan="4"><div class="empty-message">This message has no fields in the rendered descriptor.</div></td></tr>`;

  els.detail.innerHTML = `
    <div class="detail-scroll">
      <div class="eyebrow">
        <span class="pill">MESSAGE</span>
        <span>${escapeHtml(message.package || "no package")}</span>
      </div>
      <h1>${escapeHtml(shortName(message.name))}</h1>
      <div class="detail-fullname">${escapeHtml(message.name)}</div>
      <div class="detail-actions">
        <a class="source-link" href="${sourceHref(message.source)}" target="_blank" rel="noreferrer">Open descriptor ↗</a>
        <button class="copy-button" type="button" data-copy-source="${escapeHtml(message.source)}">Copy .proto</button>
      </div>
      <div class="metric-row">
        <div class="metric">
          <span class="metric-label">Fields</span>
          <span class="metric-value">${fields.length}</span>
        </div>
        <div class="metric">
          <span class="metric-label">Package</span>
          <span class="metric-value" title="${escapeHtml(message.package)}">${escapeHtml(message.package || "—")}</span>
        </div>
        <div class="metric">
          <span class="metric-label">Descriptor</span>
          <span class="metric-value" title="${escapeHtml(message.source)}">${escapeHtml(message.source)}</span>
        </div>
      </div>
      <div class="section-heading">
        <h2>Fields</h2>
        <span>${fields.length} total</span>
      </div>
      <div class="field-table-wrap">
        <table class="field-table">
          <thead>
            <tr><th>#</th><th>Field</th><th>Type</th><th>Card.</th></tr>
          </thead>
          <tbody>${fieldRows}</tbody>
        </table>
      </div>
      <p class="detail-note">
        Structural descriptors only. Click a message or enum type to follow it.
        Amber types are synthetic map-entry references whose definitions were not
        emitted; the decoder preserves their payload as raw bytes.
      </p>
    </div>
  `;
}

async function loadSource(source, token) {
  if (state.sourceCache.has(source)) {
    return state.sourceCache.get(source);
  }
  const response = await fetch(sourceHref(source), { cache: "no-store" });
  if (!response.ok) throw new Error(`descriptor request failed (${response.status})`);
  const text = await response.text();
  state.sourceCache.set(source, text);
  return text;
}

function inspectorHead(kicker, title, subtitle, source, copyLabel) {
  return `
    <div class="inspector-head">
      <div>
        <span class="inspector-kicker">${escapeHtml(kicker)}</span>
        <h2 class="inspector-title">${escapeHtml(title)}</h2>
        <div class="inspector-subtitle">${escapeHtml(subtitle)}</div>
      </div>
      ${
        source
          ? `<button class="copy-button" type="button" data-copy-source="${escapeHtml(source)}">${escapeHtml(copyLabel || "Copy")}</button>`
          : ""
      }
    </div>
  `;
}

function renderEnumInspector(enumDef) {
  const values = enumDef.values.length
    ? enumDef.values
        .map(
          (value) => `
            <div class="enum-row">
              <span class="enum-name">${escapeHtml(value.name)}</span>
              <span class="enum-number">${value.number}</span>
            </div>
          `,
        )
        .join("")
    : `<div class="inspector-empty">No values were emitted for this enum.</div>`;

  els.inspector.innerHTML = `
    ${inspectorHead("ENUM", shortName(enumDef.name), enumDef.name, enumDef.source, "Copy .proto")}
    <div class="inspector-body">
      <div class="source-label"><span>Values</span><span>${enumDef.values.length}</span></div>
      <div class="enum-list">${values}</div>
      <p class="inspector-empty">Enum values are rendered from the descriptor and may include unresolved aliases.</p>
    </div>
  `;
}

function renderSourceInspector(kicker, title, subtitle, source, isActive) {
  const token = ++state.sourceToken;
  els.inspector.innerHTML = `
    ${inspectorHead(kicker, title, subtitle, source, "Copy .proto")}
    <div class="inspector-body">
      <div class="loading-state compact"><span class="spinner"></span><p>Loading source…</p></div>
    </div>
  `;

  loadSource(source, token)
    .then((text) => {
      if (token !== state.sourceToken || !isActive()) return;
      const body = els.inspector.querySelector(".inspector-body");
      if (!body) return;
      body.innerHTML = `
        <div class="source-label"><span>Raw rendered descriptor</span><span>${text.split("\n").length} lines</span></div>
        <pre class="source-pre">${escapeHtml(text)}</pre>
      `;
    })
    .catch((error) => {
      if (token !== state.sourceToken) return;
      const body = els.inspector.querySelector(".inspector-body");
      if (!body) return;
      body.innerHTML = `<div class="inspector-empty">Could not load the descriptor: ${escapeHtml(error.message)}</div>`;
    });
}

function renderMessageInspector(message) {
  renderSourceInspector(
    "DESCRIPTOR",
    message.source,
    message.name,
    message.source,
    () => !state.selectedService && state.selected?.name === message.name,
  );
}

function renderServiceInspector(service) {
  renderSourceInspector(
    "DESCRIPTOR",
    service.source,
    service.name,
    service.source,
    () => state.selectedService?.name === service.name,
  );
}

function renderInspector() {
  if (state.selectedEnum) {
    renderEnumInspector(state.selectedEnum);
    return;
  }
  if (state.selectedService) {
    renderServiceInspector(state.selectedService);
    return;
  }
  if (state.selected) {
    renderMessageInspector(state.selected);
    return;
  }
  els.inspector.innerHTML = `
    <div class="inspector-head">
      <div>
        <span class="inspector-kicker">DEFINITION</span>
        <h2 class="inspector-title">Select a type</h2>
      </div>
    </div>
    <div class="inspector-body">
      <p class="inspector-empty">The raw descriptor and enum values will appear here.</p>
    </div>
  `;
}

function selectMessage(name, updateHash = true) {
  const message = state.messages.find((candidate) => candidate.name === name);
  if (!message) return;
  state.view = "messages";
  state.selected = message;
  state.selectedService = null;
  state.selectedEnum = null;
  updateTabs();
  renderList();
  renderDetail();
  renderInspector();
  if (updateHash) setHash("m", name);
}

function selectService(name, updateHash = true) {
  const service = state.services.find((candidate) => candidate.name === name);
  if (!service) return;
  state.view = "services";
  state.selected = null;
  state.selectedService = service;
  state.selectedEnum = null;
  updateTabs();
  renderList();
  renderDetail();
  renderInspector();
  if (updateHash) setHash("s", name);
}

function setView(view) {
  state.view = view;
  updateTabs();
  if (view === "services") {
    state.selected = null;
    state.selectedService = null;
    state.selectedEnum = null;
    applyFilter();
    if (state.filteredServices.length) {
      selectService(state.filteredServices[0].name, false);
    } else {
      renderDetail();
      renderInspector();
    }
    return;
  }

  state.selectedService = null;
  state.selectedEnum = null;
  applyFilter();
  if (!state.selected && state.filtered.length) {
    selectMessage(state.filtered[0].name, false);
  } else {
    renderDetail();
    renderInspector();
  }
}

function selectEnum(name) {
  const enumDef = state.enums.get(name);
  if (!enumDef) return;
  state.sourceToken += 1;
  state.selectedEnum = enumDef;
  renderInspector();
  setHash("e", name);
}

function selectFromHash() {
  const { message, enum: enumName, service } = readHash();
  if (service) {
    const match = state.services.find((candidate) => candidate.name === service);
    if (match) {
      selectService(match.name, false);
      return;
    }
  }
  if (enumName && state.enums.has(enumName)) {
    selectEnum(enumName);
    return;
  }
  if (message) {
    const match = state.messages.find((candidate) => candidate.name === message);
    if (match) {
      selectMessage(match.name, false);
      return;
    }
  }
  if (state.selectedService) return;
  if (!state.selected && state.messages.length) {
    selectMessage(state.messages[0].name, false);
  }
}

function showToast(message) {
  els.toast.textContent = message;
  els.toast.classList.add("visible");
  clearTimeout(showToast.timeout);
  showToast.timeout = setTimeout(() => els.toast.classList.remove("visible"), 2200);
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  document.execCommand("copy");
  textarea.remove();
}

async function copySource(source) {
  try {
    const text = await loadSource(source);
    await copyText(text);
    showToast(`${source} copied to clipboard`);
  } catch (error) {
    showToast(`Copy failed: ${error.message}`);
  }
}

function showLoadError(error) {
  els.stats.innerHTML = "";
  els.resultMeta.textContent = "Explorer unavailable";
  els.messageList.innerHTML = "";
  els.detail.innerHTML = `
    <div class="detail-scroll">
      <div class="eyebrow"><span class="pill">ERROR</span><span>schema.json</span></div>
      <h1>Could not load the protocol map</h1>
      <div class="detail-fullname">${escapeHtml(error.message)}</div>
      <div class="metric-row"><div class="metric"><span class="metric-label">Fix</span><span class="metric-value">Serve the docs directory</span></div></div>
      <p class="detail-note">
        Browsers block JSON fetches from <code>file://</code>. From the repository root run:
      </p>
      <pre class="source-pre">python3 -m http.server 8080 -d docs
# open http://localhost:8080</pre>
    </div>
  `;
  els.inspector.innerHTML = `<div class="inspector-body"><p class="inspector-empty">No schema loaded.</p></div>`;
}

function bindEvents() {
  els.search.addEventListener("input", () => {
    state.query = els.search.value;
    applyFilter();
  });

  els.packageFilter.addEventListener("change", () => {
    state.packageFilter = els.packageFilter.value;
    applyFilter();
  });

  els.messageList.addEventListener("click", (event) => {
    const messageTarget = event.target.closest("[data-message]");
    if (messageTarget) {
      selectMessage(messageTarget.dataset.message);
      return;
    }
    const serviceTarget = event.target.closest("[data-service]");
    if (serviceTarget) selectService(serviceTarget.dataset.service);
  });

  els.viewTabs.addEventListener("click", (event) => {
    const tab = event.target.closest("[data-view]");
    if (tab) setView(tab.dataset.view);
  });

  els.detail.addEventListener("click", (event) => {
    const messageTarget = event.target.closest("[data-select-message]");
    if (messageTarget) {
      selectMessage(messageTarget.dataset.selectMessage);
      return;
    }
    const enumTarget = event.target.closest("[data-select-enum]");
    if (enumTarget) {
      selectEnum(enumTarget.dataset.selectEnum);
      return;
    }
    const copyTarget = event.target.closest("[data-copy-source]");
    if (copyTarget) copySource(copyTarget.dataset.copySource);
  });

  els.inspector.addEventListener("click", (event) => {
    const copyTarget = event.target.closest("[data-copy-source]");
    if (copyTarget) copySource(copyTarget.dataset.copySource);
  });

  els.cliButton.addEventListener("click", () => els.cliDialog.showModal());
  els.cliClose.addEventListener("click", () => els.cliDialog.close());
  els.cliDialog.addEventListener("click", (event) => {
    if (event.target === els.cliDialog) els.cliDialog.close();
  });

  document.addEventListener("keydown", (event) => {
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
    if (event.key === "/" && !typing) {
      event.preventDefault();
      els.search.focus();
      els.search.select();
    }
    if (event.key === "Escape") {
      if (els.cliDialog.open) {
        els.cliDialog.close();
      } else if (document.activeElement === els.search && els.search.value) {
        els.search.value = "";
        state.query = "";
        applyFilter();
      }
    }
  });

  window.addEventListener("hashchange", selectFromHash);
}

async function init() {
  bindEvents();
  try {
    const response = await fetch("./schema.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`schema.json returned ${response.status}`);
    state.data = await response.json();
    state.messages = state.data.messages.map((message) => ({
      ...message,
      searchText: `${message.name} ${message.package} ${message.fields
        .map((field) => field.name)
        .join(" ")}`.toLowerCase(),
    }));
    state.services = state.data.services.map((service) => ({
      ...service,
      searchText: `${service.name} ${service.package} ${service.rpcs
        .map((rpc) => `${rpc.name} ${rpc.request} ${rpc.response}`)
        .join(" ")}`.toLowerCase(),
    }));
    state.messageNames = new Set(state.messages.map((message) => message.name));
    for (const enumDef of state.data.enums) state.enums.set(enumDef.name, enumDef);
    renderStats();
    populatePackages();
    state.filtered = state.messages;
    state.filteredServices = state.services;
    renderList();
    selectFromHash();
    renderDetail();
    renderInspector();
  } catch (error) {
    showLoadError(error);
  }
}

init();

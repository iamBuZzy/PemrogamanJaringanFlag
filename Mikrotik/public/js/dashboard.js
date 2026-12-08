/* MNMS v2.0 Frontend: Full Live CRUD & Monitoring via Python Flask REST API (/rest/*). */
const byId = (id) => document.getElementById(id);
const routerIp = document.body.dataset.routerIp || "—";

let interfaceItems = [];
let ipAddressItems = [];
let dhcpServerItems = [];
let dhcpNetworkItems = [];
let dhcpLeaseItems = [];
let dhcpPoolItems = [];
let bandwidthQueueItems = [];
let wirelessInterfaceItems = [];
let wirelessProfileItems = [];
let wirelessClientItems = [];
let firewallFilterItems = [];
let firewallNatItems = [];
let routeItems = [];
let systemUserItems = [];
let systemGroupItems = [];
let currentRouterIdentity = "MikroTik";
let activeView = "overview";

let currentModalSubmitHandler = null;
let toastTimer = null;

// Escape dynamic strings before inserting into HTML.
function escapeHtml(value) {
  return String(value ?? "—").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  }[char]));
}

function isTrue(value) {
  return value === true || ["true", "yes", "1", "enabled"].includes(String(value).toLowerCase());
}

function formatBytes(bytes) {
  const value = Number(bytes || 0);
  if (!value) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / (1024 ** index)).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

function formatBits(bits) {
  const value = Number(bits || 0);
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(2)} Gbps`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)} Mbps`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)} Kbps`;
  return `${value.toFixed(0)} bps`;
}

// Unified REST API client targeting our Python Flask backend (/rest/*).
async function apiRequest(method, path, body = undefined) {
  const options = {
    method,
    headers: { Accept: "application/json" },
    cache: "no-store"
  };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch (networkError) {
    throw new Error(
      `Gagal menghubungi backend Flask (${window.location.origin}${path}). Pastikan server Flask berjalan dan sertifikat HTTPS dipercaya.`
    );
  }
  const payload = await response.json().catch(() => ({}));
  if (response.status === 401) {
    window.location.replace("/login");
    throw new Error(payload.message || "Sesi login berakhir. Mengalihkan ke halaman login...");
  }
  if (!response.ok || !payload.success) {
    throw new Error(payload.message || `Request gagal (HTTP ${response.status}).`);
  }
  return payload;
}

let forceNextGet = false;

async function apiGet(path) {
  const sep = path.includes("?") ? "&" : "?";
  const finalPath = forceNextGet ? `${path}${sep}fresh=1` : path;
  const payload = await apiRequest("GET", finalPath);
  return payload.data;
}

function apiPost(path, body) {
  return apiRequest("POST", path, body);
}

function apiPatch(path, body) {
  return apiRequest("PATCH", path, body);
}

function apiDelete(path) {
  return apiRequest("DELETE", path);
}

function encodeId(id) {
  return encodeURIComponent(String(id || ""));
}

function showToast(message, isError = false) {
  const toast = byId("mnmsToast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3600);
}

function setConnection(online, message) {
  const chip = byId("connectionChip");
  chip.classList.toggle("offline", !online);
  byId("connectionText").textContent = message;
  byId("sideOnlineDot").style.background = online ? "#49d6a0" : "#fb7185";
  byId("sideOnlineDot").style.boxShadow = online
    ? "0 0 9px rgba(73,214,160,.7)"
    : "0 0 8px rgba(251,113,133,.5)";
}

function setUpdated() {
  const now = new Date().toLocaleTimeString("id-ID");
  document.querySelectorAll(".last-updated").forEach((node) => { node.textContent = now; });
}

function showError(id, message) {
  const box = byId(id);
  if (!box) return;
  box.textContent = message;
  box.classList.remove("d-none");
}

function clearError(id) {
  const box = byId(id);
  if (box) box.classList.add("d-none");
}

function setBar(id, value) {
  const node = byId(id);
  if (node) node.style.width = `${Math.max(0, Math.min(100, Number(value) || 0))}%`;
}

function pill(label, off = false, info = false) {
  const cls = info ? "status-pill info" : off ? "status-pill off" : "status-pill";
  return `<span class="${cls}">${escapeHtml(label)}</span>`;
}

function syncDatalist(listId, values) {
  const node = byId(listId);
  if (!node) return;
  const unique = [...new Set(values.map((v) => String(v || "").trim()).filter((v) => v && v !== "—"))];
  node.innerHTML = unique.map((v) => `<option value="${escapeHtml(v)}"></option>`).join("");
}

async function ensureInterfaceSuggestions() {
  if (interfaceItems.length) {
    syncDatalist("interfaceNameOptions", interfaceItems.map((row) => row.name));
    return;
  }
  try {
    const rows = await apiGet("/rest/interfaces");
    interfaceItems = rows;
    syncDatalist("interfaceNameOptions", rows.map((row) => row.name));
  } catch {
    // Suggestions are optional; users can still type interface names manually.
  }
}

// ===========================================================================
// REUSABLE DYNAMIC CRUD MODAL
// ===========================================================================

function openCrudModal({
  kicker = "ROUTEROS CONFIGURATION",
  title = "Configure",
  subtitle = "Perubahan akan dikirim langsung ke MikroTik melalui Python Flask REST API.",
  submitLabel = "Save",
  fields = [],
  onSubmit
}) {
  byId("crudModalKicker").textContent = kicker;
  byId("crudModalTitle").textContent = title;
  byId("crudModalSubtitle").textContent = subtitle;
  const submitBtn = byId("crudModalSubmit");
  submitBtn.textContent = submitLabel;
  submitBtn.disabled = false;

  const errorBox = byId("crudModalError");
  errorBox.textContent = "";
  errorBox.classList.add("d-none");

  const container = byId("crudModalFields");
  container.innerHTML = fields.map((f) => {
    const wideCls = f.wide ? " mnms-field-wide" : "";
    const reqAttr = f.required ? " required" : "";
    const listAttr = f.datalist ? ` list="${escapeHtml(f.datalist)}"` : "";
    const placeholderAttr = f.placeholder ? ` placeholder="${escapeHtml(f.placeholder)}"` : "";
    const hint = f.hint ? `<small>${escapeHtml(f.hint)}</small>` : "";
    const inputId = `crud-field-${escapeHtml(f.name)}`;
    let control = "";

    if (f.type === "select") {
      const opts = (f.options || []).map((opt) => {
        const val = typeof opt === "object" ? opt.value : opt;
        const lbl = typeof opt === "object" ? opt.label : opt;
        const selected = String(val) === String(f.value ?? "") ? " selected" : "";
        return `<option value="${escapeHtml(val)}"${selected}>${escapeHtml(lbl)}</option>`;
      }).join("");
      control = `<select id="${inputId}" name="${escapeHtml(f.name)}"${reqAttr}>${opts}</select>`;
    } else if (f.type === "textarea") {
      control = `<textarea id="${inputId}" name="${escapeHtml(f.name)}" rows="${f.rows || 2}"${placeholderAttr}${reqAttr}>${escapeHtml(f.value ?? "")}</textarea>`;
    } else {
      const type = f.type || "text";
      const valAttr = f.value !== undefined && f.value !== null ? ` value="${escapeHtml(f.value)}"` : "";
      const minAttr = f.min !== undefined ? ` min="${f.min}"` : "";
      const maxAttr = f.max !== undefined ? ` max="${f.max}"` : "";
      control = `<input id="${inputId}" name="${escapeHtml(f.name)}" type="${escapeHtml(type)}"${valAttr}${placeholderAttr}${listAttr}${minAttr}${maxAttr}${reqAttr} autocomplete="off">`;
    }

    return `<label class="mnms-field${wideCls}"><span>${escapeHtml(f.label)}</span>${control}${hint}</label>`;
  }).join("");

  currentModalSubmitHandler = onSubmit;
  byId("crudModal").classList.remove("d-none");
  byId("crudModal").setAttribute("aria-hidden", "false");
  const firstInput = container.querySelector("input, select, textarea");
  if (firstInput) firstInput.focus();
}

function closeCrudModal() {
  byId("crudModal").classList.add("d-none");
  byId("crudModal").setAttribute("aria-hidden", "true");
  currentModalSubmitHandler = null;
}

byId("crudModalForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!currentModalSubmitHandler) return;

  const formData = new FormData(event.currentTarget);
  const values = {};
  for (const [key, val] of formData.entries()) {
    values[key] = typeof val === "string" ? val.trim() : val;
  }

  const errorBox = byId("crudModalError");
  const submitBtn = byId("crudModalSubmit");
  const originalLabel = submitBtn.textContent;
  errorBox.classList.add("d-none");
  submitBtn.disabled = true;
  submitBtn.textContent = "Menyimpan...";

  try {
    const resultMessage = await currentModalSubmitHandler(values);
    closeCrudModal();
    if (resultMessage) showToast(resultMessage);
    await loadActiveView();
  } catch (error) {
    errorBox.textContent = error.message || "Gagal menyimpan perubahan.";
    errorBox.classList.remove("d-none");
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = originalLabel;
  }
});

async function runQuickMutation(fn, fallbackMessage) {
  try {
    const res = await fn();
    showToast(res?.message || fallbackMessage);
    await loadActiveView();
  } catch (error) {
    showToast(error.message || "Operasi gagal.", true);
  }
}

// ===========================================================================
// SIDEBAR & OVERVIEW
// ===========================================================================

async function loadSidebarSummary() {
  try {
    const summary = await apiGet("/rest/sidebar-summary");
    const counts = summary.counts || {};
    currentRouterIdentity = summary.identity || "MikroTik";
    byId("sideRouterName").textContent = currentRouterIdentity;
    byId("sideRouterIp").textContent = routerIp;
    byId("footerRouter").textContent = routerIp;

    const navCounts = {
      navInterfaceCount: counts.interfaces,
      navIpCount: counts.ip_addresses,
      navDhcpCount: counts.dhcp_leases,
      navFirewallCount: counts.firewall_rules,
      navRouteCount: counts.routes
    };
    Object.entries(navCounts).forEach(([id, value]) => {
      if (value !== null && value !== undefined) byId(id).textContent = value;
    });

    setConnection(true, "Router connected");
  } catch (error) {
    setConnection(false, "Router unreachable");
    console.warn("MNMS shared status:", error.message);
  }
}

function renderOverviewInterfaces(items) {
  const tbody = byId("overviewInterfaceTable");
  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="table-placeholder">Tidak ada interface.</td></tr>';
    return;
  }
  tbody.innerHTML = items.slice(0, 6).map((item) => {
    const active = isTrue(item.running) && !isTrue(item.disabled);
    return `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.type)}</td><td>${escapeHtml(item.mac_address)}</td><td>${pill(active ? "Running" : "Tidak aktif", !active)}</td></tr>`;
  }).join("");
}

async function loadDashboard() {
  const globalError = byId("globalError");
  globalError.classList.add("d-none");
  try {
    const data = await apiGet("/rest/dashboard");
    const { router, usage, interfaces } = data;
    currentRouterIdentity = router.identity;
    byId("routerIdentity").textContent = router.identity;
    byId("sideRouterName").textContent = router.identity;
    byId("routerSubtitle").textContent = `${router.board} · ${router.architecture} · ${router.platform}`;
    byId("routerVersion").textContent = `RouterOS ${router.version}`;
    byId("routerAddress").textContent = routerIp;
    byId("footerRouter").textContent = routerIp;
    byId("sideRouterIp").textContent = routerIp;
    byId("cpuValue").textContent = usage.cpu_percent;
    setBar("cpuBar", usage.cpu_percent);
    byId("cpuState").textContent = usage.cpu_percent >= 85 ? "HIGH LOAD" : usage.cpu_percent >= 65 ? "MODERATE" : "NORMAL";
    byId("memoryValue").textContent = usage.memory_percent;
    setBar("memoryBar", usage.memory_percent);
    byId("memoryInfo").textContent = `${formatBytes(usage.used_memory_bytes)} digunakan dari ${formatBytes(usage.total_memory_bytes)}`;
    byId("memoryState").textContent = usage.memory_percent >= 85 ? "HIGH USAGE" : "IN USE";
    byId("uptimeValue").textContent = router.uptime;
    byId("uptimeMetric").textContent = router.uptime;
    byId("activeInterfaces").textContent = interfaces.running;
    byId("totalInterfaces").textContent = `/ ${interfaces.total}`;
    setBar("interfaceBar", interfaces.total ? (interfaces.running / interfaces.total) * 100 : 0);
    byId("interfaceState").textContent = `${interfaces.running} ACTIVE`;
    byId("boardName").textContent = router.board;
    byId("architecture").textContent = router.architecture;
    byId("processor").textContent = router.cpu;
    byId("cpuFrequency").textContent = `${router.cpu_frequency} MHz`;
    byId("cpuCount").textContent = router.cpu_count;
    byId("platform").textContent = router.platform;
    renderOverviewInterfaces(interfaces.items || []);
    syncDatalist("interfaceNameOptions", (interfaces.items || []).map((i) => i.name));
    byId("navInterfaceCount").textContent = interfaces.total;
    setConnection(true, "Router connected");
    setUpdated();
  } catch (error) {
    setConnection(false, "Router unreachable");
    globalError.textContent = `${error.message} Pastikan PC dapat menjangkau ${routerIp} dan konfigurasi .env benar.`;
    globalError.classList.remove("d-none");
    throw error;
  }
}

// ===========================================================================
// 1. INTERFACES (READ + UPDATE / TOGGLE)
// ===========================================================================

function filterInterfaces() {
  const query = byId("interfaceSearch").value.trim().toLowerCase();
  const rows = interfaceItems.filter((row) =>
    [row.name, row.type, row.mac_address, row.mtu, row.comment]
      .some((value) => String(value ?? "").toLowerCase().includes(query))
  );
  const tbody = byId("interfaceFullTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="8" class="table-placeholder">Interface tidak ditemukan.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((row) => {
    const running = isTrue(row.running) && !isTrue(row.disabled);
    const disabled = isTrue(row.disabled);
    const actions = row.id
      ? `<button type="button" class="ip-row-button" data-iface-action="edit" data-id="${escapeHtml(row.id)}">Edit</button>` +
        `<button type="button" class="ip-row-button ${disabled ? "" : "warn"}" data-iface-action="toggle" data-id="${escapeHtml(row.id)}">${disabled ? "Enable" : "Disable"}</button>`
      : '<span class="row-muted-tag">Read-only</span>';
    return `<tr>
      <td class="interface-name">${escapeHtml(row.name)}</td>
      <td>${escapeHtml(row.type)}</td>
      <td>${escapeHtml(row.mac_address)}</td>
      <td>${escapeHtml(row.mtu)}</td>
      <td>${pill(running ? "Running" : "Down", !running)}</td>
      <td>${pill(disabled ? "Disabled" : "Enabled", disabled)}</td>
      <td>${escapeHtml(row.comment || "—")}</td>
      <td class="ip-row-actions">${actions}</td>
    </tr>`;
  }).join("");
}

async function loadInterfaces() {
  clearError("interfacesError");
  try {
    interfaceItems = await apiGet("/rest/interfaces");
    syncDatalist("interfaceNameOptions", interfaceItems.map((row) => row.name));
    const running = interfaceItems.filter((row) => isTrue(row.running) && !isTrue(row.disabled)).length;
    const disabled = interfaceItems.filter((row) => isTrue(row.disabled)).length;
    byId("interfaceTotalStat").textContent = interfaceItems.length;
    byId("interfaceRunningStat").textContent = running;
    byId("interfaceDisabledStat").textContent = disabled;
    byId("navInterfaceCount").textContent = interfaceItems.length;
    filterInterfaces();
    setUpdated();
  } catch (error) {
    byId("interfaceFullTable").innerHTML = `<tr><td colspan="8" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    showError("interfacesError", error.message);
    throw error;
  }
}

function openInterfaceEditModal(item) {
  openCrudModal({
    kicker: "INTERFACE CONFIGURATION",
    title: `Edit Interface: ${item.name}`,
    subtitle: "Mengirim PATCH /api/interfaces/:id ke MikroTik.",
    submitLabel: "Save Interface",
    fields: [
      { name: "name", label: "INTERFACE NAME", value: item.name, required: true },
      { name: "mtu", label: "MTU", value: item.mtu === "—" ? "" : item.mtu, placeholder: "1500 atau auto" },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        value: item.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT", type: "textarea", wide: true, value: item.comment || "", placeholder: "Keterangan interface..." }
    ],
    onSubmit: async (values) => {
      const res = await apiPatch(`/rest/interfaces/${encodeId(item.id)}`, {
        name: values.name,
        mtu: values.mtu,
        disabled: values.disabled === "true",
        comment: values.comment
      });
      return res.message;
    }
  });
}

// ===========================================================================
// 2. IP ADDRESSES (FULL LIVE CRUD)
// ===========================================================================

function filterIpAddresses() {
  const query = byId("ipAddressSearch").value.trim().toLowerCase();
  const rows = ipAddressItems.filter((item) =>
    [item.address, item.network, item.interface, item.actual_interface, item.comment]
      .some((value) => String(value ?? "").toLowerCase().includes(query))
  );
  const tbody = byId("ipAddressTable");
  byId("ipAddressCount").textContent = `${rows.length}${query ? ` / ${ipAddressItems.length}` : ""} IP address`;
  byId("navIpCount").textContent = ipAddressItems.length;
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="table-placeholder">Tidak ada IP address yang cocok.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => {
    const type = item.dynamic ? pill("Dynamic", false, true) : pill("Static");
    const status = item.invalid ? pill("Invalid", true) : item.disabled ? pill("Disabled", true) : pill("Active");
    const actions = item.dynamic || !item.id
      ? '<span class="row-muted-tag">Dynamic (auto)</span>'
      : `<button type="button" class="ip-row-button" data-ip-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>` +
        `<button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-ip-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>` +
        `<button type="button" class="ip-row-button danger" data-ip-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`;
    return `<tr>
      <td class="interface-name">${escapeHtml(item.address)}</td>
      <td>${escapeHtml(item.network)}</td>
      <td>${escapeHtml(item.interface)}</td>
      <td>${type}</td>
      <td>${status}</td>
      <td>${escapeHtml(item.comment || "—")}</td>
      <td class="ip-row-actions">${actions}</td>
    </tr>`;
  }).join("");
}

async function loadIpAddresses() {
  clearError("ipAddressError");
  try {
    ipAddressItems = await apiGet("/rest/ip-addresses");
    filterIpAddresses();
    setUpdated();
  } catch (error) {
    byId("ipAddressTable").innerHTML = `<tr><td colspan="7" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    showError("ipAddressError", error.message);
    throw error;
  }
}

async function openIpAddressModal(item = null) {
  await ensureInterfaceSuggestions();
  openCrudModal({
    kicker: "IP ADDRESS CRUD",
    title: item ? "Edit IP Address" : "Add IP Address",
    subtitle: item ? "Memperbarui konfigurasi IP Address di MikroTik." : "Menambahkan IP Address baru ke MikroTik (/ip/address).",
    submitLabel: item ? "Update IP Address" : "Add IP Address",
    fields: [
      {
        name: "address",
        label: "IP ADDRESS / PREFIX",
        wide: true,
        required: true,
        value: item?.address || "",
        placeholder: "192.168.10.1/24",
        hint: "Format IPv4 CIDR, contoh 192.168.10.1/24."
      },
      {
        name: "interface",
        label: "INTERFACE",
        required: true,
        datalist: "interfaceNameOptions",
        value: item?.interface || "",
        placeholder: "ether2 / bridge"
      },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      {
        name: "comment",
        label: "COMMENT (OPTIONAL)",
        type: "textarea",
        wide: true,
        value: item?.comment || "",
        placeholder: "Keterangan alamat IP..."
      }
    ],
    onSubmit: async (values) => {
      const payload = {
        address: values.address,
        interface: values.interface,
        disabled: values.disabled === "true",
        comment: values.comment
      };
      const res = item
        ? await apiPatch(`/rest/ip-addresses/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/ip-addresses", payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 3. DHCP SERVERS, NETWORKS & LEASES (FULL LIVE CRUD)
// ===========================================================================

function filterDhcpLeases() {
  const query = byId("dhcpLeaseSearch").value.trim().toLowerCase();
  const rows = dhcpLeaseItems.filter((item) =>
    [item.address, item.mac_address, item.host_name, item.server, item.status, item.comment]
      .some((value) => String(value ?? "").toLowerCase().includes(query))
  );
  const tbody = byId("dhcpLeaseTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="table-placeholder">Tidak ada DHCP lease yang cocok.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => {
    const typePill = item.dynamic ? pill("Dynamic", false, true) : pill("Static");
    const statusPill = item.disabled
      ? pill("Disabled", true)
      : pill(item.status, item.status === "waiting" || item.status === "offered");
    const actions = [];
    if (item.dynamic && item.id) {
      actions.push(`<button type="button" class="ip-row-button warn" data-dhcp-lease-action="make-static" data-id="${escapeHtml(item.id)}">Make Static</button>`);
    } else if (item.id) {
      actions.push(`<button type="button" class="ip-row-button" data-dhcp-lease-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>`);
      actions.push(`<button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-dhcp-lease-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>`);
    }
    if (item.id) {
      actions.push(`<button type="button" class="ip-row-button danger" data-dhcp-lease-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`);
    }
    return `<tr>
      <td class="interface-name">${escapeHtml(item.address)}</td>
      <td>${escapeHtml(item.mac_address)}</td>
      <td>${escapeHtml(item.host_name)}</td>
      <td>${escapeHtml(item.server)}</td>
      <td>${typePill} ${statusPill}</td>
      <td>${escapeHtml(item.expires_after)}</td>
      <td class="ip-row-actions">${actions.join("")}</td>
    </tr>`;
  }).join("");
}

async function loadDhcp() {
  clearError("dhcpError");
  try {
    const data = await apiGet("/rest/dhcp");
    dhcpServerItems = data.servers || [];
    dhcpNetworkItems = data.networks || [];
    dhcpLeaseItems = data.leases || [];
    dhcpPoolItems = data.pools || [];

    syncDatalist("dhcpServerNameOptions", dhcpServerItems.map((s) => s.name));
    syncDatalist("dhcpPoolNameOptions", dhcpPoolItems.map((p) => p.name));

    byId("dhcpServerCount").textContent = dhcpServerItems.length;
    byId("dhcpNetworkCount").textContent = dhcpNetworkItems.length;
    byId("dhcpLeaseCount").textContent = dhcpLeaseItems.length;
    byId("navDhcpCount").textContent = dhcpLeaseItems.length;

    byId("dhcpServerTable").innerHTML = dhcpServerItems.length
      ? dhcpServerItems.map((item) => `<tr>
          <td class="interface-name">${escapeHtml(item.name)}</td>
          <td>${escapeHtml(item.interface)}</td>
          <td>${escapeHtml(item.address_pool)}</td>
          <td>${escapeHtml(item.lease_time)}</td>
          <td>${item.disabled || item.invalid ? pill(item.invalid ? "Invalid" : "Disabled", true) : pill("Enabled")}</td>
          <td class="ip-row-actions">
            <button type="button" class="ip-row-button" data-dhcp-server-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>
            <button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-dhcp-server-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>
            <button type="button" class="ip-row-button danger" data-dhcp-server-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>
          </td>
        </tr>`).join("")
      : '<tr><td colspan="6" class="table-placeholder">Belum ada DHCP server.</td></tr>';

    byId("dhcpNetworkTable").innerHTML = dhcpNetworkItems.length
      ? dhcpNetworkItems.map((item) => `<tr>
          <td class="interface-name">${escapeHtml(item.address)}</td>
          <td>${escapeHtml(item.gateway)}</td>
          <td>${escapeHtml(item.dns_server)}</td>
          <td>${escapeHtml(item.domain)}</td>
          <td class="ip-row-actions">
            <button type="button" class="ip-row-button" data-dhcp-network-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>
            <button type="button" class="ip-row-button danger" data-dhcp-network-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>
          </td>
        </tr>`).join("")
      : '<tr><td colspan="5" class="table-placeholder">Belum ada DHCP network.</td></tr>';

    filterDhcpLeases();
    setUpdated();
  } catch (error) {
    showError("dhcpError", error.message);
    throw error;
  }
}

async function openDhcpServerModal(item = null) {
  await ensureInterfaceSuggestions();
  openCrudModal({
    kicker: "DHCP SERVER",
    title: item ? "Edit DHCP Server" : "Add DHCP Server",
    submitLabel: item ? "Update Server" : "Add Server",
    fields: [
      { name: "name", label: "SERVER NAME", required: true, value: item?.name || "", placeholder: "dhcp1" },
      { name: "interface", label: "INTERFACE", required: true, datalist: "interfaceNameOptions", value: item?.interface || "", placeholder: "bridge / ether2" },
      { name: "address_pool", label: "ADDRESS POOL", datalist: "dhcpPoolNameOptions", value: item?.address_pool === "—" ? "" : (item?.address_pool || ""), placeholder: "dhcp_pool0" },
      { name: "lease_time", label: "LEASE TIME", value: item?.lease_time === "—" ? "10m" : (item?.lease_time || "10m"), placeholder: "10m atau 1d" },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        wide: true,
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      }
    ],
    onSubmit: async (values) => {
      const payload = {
        name: values.name,
        interface: values.interface,
        address_pool: values.address_pool,
        lease_time: values.lease_time,
        disabled: values.disabled === "true"
      };
      const res = item
        ? await apiPatch(`/rest/dhcp/servers/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/dhcp/servers", payload);
      return res.message;
    }
  });
}

function openDhcpNetworkModal(item = null) {
  openCrudModal({
    kicker: "DHCP NETWORK",
    title: item ? "Edit DHCP Network" : "Add DHCP Network",
    submitLabel: item ? "Update Network" : "Add Network",
    fields: [
      { name: "address", label: "NETWORK (CIDR)", required: true, value: item?.address || "", placeholder: "192.168.88.0/24" },
      { name: "gateway", label: "GATEWAY", value: item?.gateway === "—" ? "" : (item?.gateway || ""), placeholder: "192.168.88.1" },
      { name: "dns_server", label: "DNS SERVER", value: item?.dns_server === "—" ? "" : (item?.dns_server || ""), placeholder: "8.8.8.8,1.1.1.1" },
      { name: "domain", label: "DOMAIN (OPTIONAL)", value: item?.domain === "—" ? "" : (item?.domain || ""), placeholder: "lan.local" },
      { name: "comment", label: "COMMENT (OPTIONAL)", type: "textarea", wide: true, value: item?.comment || "" }
    ],
    onSubmit: async (values) => {
      const res = item
        ? await apiPatch(`/rest/dhcp/networks/${encodeId(item.id)}`, values)
        : await apiPost("/rest/dhcp/networks", values);
      return res.message;
    }
  });
}

function openDhcpLeaseModal(item = null) {
  openCrudModal({
    kicker: "STATIC DHCP LEASE",
    title: item ? "Edit DHCP Lease" : "Add Static DHCP Lease",
    submitLabel: item ? "Update Lease" : "Add Static Lease",
    fields: [
      { name: "address", label: "IP ADDRESS", required: true, value: item?.address || "", placeholder: "192.168.22.50" },
      { name: "mac_address", label: "MAC ADDRESS", required: true, value: item?.mac_address || "", placeholder: "AA:BB:CC:DD:EE:FF" },
      { name: "server", label: "DHCP SERVER", datalist: "dhcpServerNameOptions", value: item?.server === "—" ? "" : (item?.server || ""), placeholder: "dhcp1 (opsional)" },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT / DEVICE NAME", type: "textarea", wide: true, value: item?.comment || "", placeholder: "Printer Kantor / PC Admin" }
    ],
    onSubmit: async (values) => {
      const payload = {
        address: values.address,
        mac_address: values.mac_address,
        server: values.server,
        disabled: values.disabled === "true",
        comment: values.comment
      };
      const res = item
        ? await apiPatch(`/rest/dhcp/leases/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/dhcp/leases", payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 4. BANDWIDTH
// ===========================================================================

function filterBandwidthQueues() {
  const query = byId("bandwidthQueueSearch").value.trim().toLowerCase();
  const rows = bandwidthQueueItems.filter((item) =>
    [item.name, item.target, item.upload_limit, item.download_limit, item.comment]
      .some((value) => String(value ?? "").toLowerCase().includes(query))
  );
  const tbody = byId("bandwidthQueueTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="table-placeholder">Belum ada rule bandwidth limit. Klik + Add Bandwidth Limit untuk mengatur limit per port.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => {
    const status = item.invalid ? pill("Invalid", true) : item.disabled ? pill("Disabled", true) : pill("Enabled");
    const actions = item.dynamic || !item.id
      ? '<span class="row-muted-tag">Dynamic</span>'
      : `<button type="button" class="ip-row-button" data-queue-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>` +
        `<button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-queue-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>` +
        `<button type="button" class="ip-row-button danger" data-queue-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`;
    return `<tr>
      <td class="interface-name">${escapeHtml(item.name)}</td>
      <td>${escapeHtml(item.target)}</td>
      <td><span class="rate-tx">${escapeHtml(item.upload_limit)}</span></td>
      <td><span class="rate-rx">${escapeHtml(item.download_limit)}</span></td>
      <td>${status}</td>
      <td>${escapeHtml(item.comment || "—")}</td>
      <td class="ip-row-actions">${actions}</td>
    </tr>`;
  }).join("");
}

async function openBandwidthQueueModal(item = null) {
  await ensureInterfaceSuggestions();
  openCrudModal({
    kicker: "BANDWIDTH LIMIT (SIMPLE QUEUE)",
    title: item ? `Edit Limit: ${item.name}` : "Add Bandwidth Limit per Port",
    subtitle: "Mengatur batas kecepatan Upload/Download pada port atau IP di MikroTik (/queue/simple).",
    submitLabel: item ? "Update Limit" : "Save Limit",
    fields: [
      { name: "name", label: "RULE NAME", required: true, value: item?.name || "", placeholder: "limit-port4" },
      {
        name: "target",
        label: "TARGET PORT / IP",
        required: true,
        datalist: "interfaceNameOptions",
        value: item?.target || "",
        placeholder: "ether4 atau 192.168.10.0/24",
        hint: "Pilih nama port (ether2, ether4, bridgeLocal) atau ketik IP/subnet."
      },
      {
        name: "upload_limit",
        label: "MAX UPLOAD (TX)",
        value: item?.raw_upload_limit || "",
        placeholder: "5M (kosong = Unlimited)",
        hint: "Contoh: 512k, 5M, 10M"
      },
      {
        name: "download_limit",
        label: "MAX DOWNLOAD (RX)",
        value: item?.raw_download_limit || "",
        placeholder: "10M (kosong = Unlimited)",
        hint: "Contoh: 1M, 10M, 20M"
      },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        wide: true,
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT (OPTIONAL)", type: "textarea", wide: true, value: item?.comment || "" }
    ],
    onSubmit: async (values) => {
      const payload = {
        name: values.name,
        target: values.target,
        upload_limit: values.upload_limit || "0",
        download_limit: values.download_limit || "0",
        disabled: values.disabled === "true",
        comment: values.comment
      };
      const res = item
        ? await apiPatch(`/rest/bandwidth/queues/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/bandwidth/queues", payload);
      return res.message;
    }
  });
}

async function loadBandwidth() {
  clearError("bandwidthError");
  try {
    const rows = await apiGet("/rest/bandwidth");
    const rxTotal = rows.reduce((sum, row) => sum + Number(row.rx_bps || 0), 0);
    const txTotal = rows.reduce((sum, row) => sum + Number(row.tx_bps || 0), 0);
    byId("bandwidthRxTotal").textContent = formatBits(rxTotal);
    byId("bandwidthTxTotal").textContent = formatBits(txTotal);
    byId("bandwidthTable").innerHTML = rows.length
      ? rows.map((row) => `<tr><td class="interface-name">${escapeHtml(row.name)}</td><td><span class="rate-rx">${formatBits(row.rx_bps)}</span></td><td><span class="rate-tx">${formatBits(row.tx_bps)}</span></td><td>${Number(row.rx_pps || 0).toLocaleString("id-ID")}</td><td>${Number(row.tx_pps || 0).toLocaleString("id-ID")}</td></tr>`).join("")
      : '<tr><td colspan="5" class="table-placeholder">Tidak ada interface running yang dapat di-sample.</td></tr>';

    bandwidthQueueItems = await apiGet("/rest/bandwidth/queues");
    byId("bandwidthInterfaceCount").textContent = bandwidthQueueItems.length;
    filterBandwidthQueues();
    setUpdated();
  } catch (error) {
    byId("bandwidthTable").innerHTML = `<tr><td colspan="5" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    showError("bandwidthError", error.message);
    throw error;
  }
}

// ===========================================================================
// 4B. WIRELESS (/interface/wireless & security-profiles)
// ===========================================================================

function filterWirelessClients() {
  const query = byId("wirelessClientSearch").value.trim().toLowerCase();
  const rows = wirelessClientItems.filter((item) =>
    [item.mac_address, item.interface, item.last_ip, item.signal_strength]
      .some((v) => String(v ?? "").toLowerCase().includes(query))
  );
  const tbody = byId("wirelessClientTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="table-placeholder">Belum ada perangkat Wi-Fi yang terhubung.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => `<tr>
    <td class="interface-name">${escapeHtml(item.mac_address)}</td>
    <td>${escapeHtml(item.interface)}</td>
    <td>${escapeHtml(item.last_ip)}</td>
    <td>${escapeHtml(item.signal_strength)}</td>
    <td>${escapeHtml(item.tx_rate)} / ${escapeHtml(item.rx_rate)}</td>
    <td>${escapeHtml(item.uptime)}</td>
  </tr>`).join("");
}

async function loadWireless() {
  clearError("wirelessError");
  try {
    const data = await apiGet("/rest/wireless");
    wirelessInterfaceItems = data.interfaces || [];
    wirelessProfileItems = data.security_profiles || [];
    wirelessClientItems = data.clients || [];

    byId("wirelessInterfaceCount").textContent = wirelessInterfaceItems.length;
    byId("wirelessProfileCount").textContent = wirelessProfileItems.length;
    byId("wirelessClientCount").textContent = wirelessClientItems.length;
    if (byId("navWirelessCount")) byId("navWirelessCount").textContent = wirelessClientItems.length;

    byId("wirelessInterfaceTable").innerHTML = wirelessInterfaceItems.length
      ? wirelessInterfaceItems.map((item) => {
          const status = item.disabled
            ? pill("Disabled", true)
            : item.running
              ? pill("Running")
              : pill("Ready (No Client)", false, true);
          return `<tr>
            <td class="interface-name">${escapeHtml(item.name)}</td>
            <td>${escapeHtml(item.ssid)}</td>
            <td>${escapeHtml(item.mode)}</td>
            <td>${escapeHtml(item.band)} · ${escapeHtml(item.frequency)}</td>
            <td>${escapeHtml(item.security_profile)}</td>
            <td>${status}</td>
            <td class="ip-row-actions">
              <button type="button" class="ip-row-button" data-wlan-action="edit" data-id="${escapeHtml(item.id)}">Edit Wi-Fi</button>
              <button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-wlan-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>
            </td>
          </tr>`;
        }).join("")
      : '<tr><td colspan="7" class="table-placeholder">Tidak ada interface wireless pada router ini.</td></tr>';

    byId("wirelessProfileTable").innerHTML = wirelessProfileItems.length
      ? wirelessProfileItems.map((item) => {
          const pwPill = item.mode === "none"
            ? pill("Open (No Password)", true)
            : item.has_password
              ? pill("WPA2 Protected")
              : pill("Key Not Set", true);
          const delBtn = item.is_default
            ? ""
            : `<button type="button" class="ip-row-button danger" data-wsec-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`;
          return `<tr>
            <td class="interface-name">${escapeHtml(item.name)}</td>
            <td>${escapeHtml(item.mode)}</td>
            <td>${escapeHtml(item.authentication_types)}</td>
            <td>${pwPill}</td>
            <td class="ip-row-actions">
              <button type="button" class="ip-row-button" data-wsec-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>
              ${delBtn}
            </td>
          </tr>`;
        }).join("")
      : '<tr><td colspan="5" class="table-placeholder">Belum ada security profile.</td></tr>';

    filterWirelessClients();
    if (data.warnings && data.warnings.length) {
      showError("wirelessError", data.warnings.join(" | "));
    }
    setUpdated();
  } catch (error) {
    showError("wirelessError", error.message);
    throw error;
  }
}

function openWirelessInterfaceModal(item) {
  const profileNames = wirelessProfileItems.length
    ? wirelessProfileItems.map((p) => p.name)
    : ["default"];
  if (item.security_profile && !profileNames.includes(item.security_profile)) {
    profileNames.push(item.security_profile);
  }
  const modes = ["ap-bridge", "bridge", "station", "station-bridge"];
  if (item.mode && !modes.includes(item.mode)) modes.push(item.mode);
  const bands = ["2ghz-b/g/n", "2ghz-b/g", "2ghz-onlyn", "2ghz-g/n"];
  if (item.band && !bands.includes(item.band)) bands.push(item.band);

  openCrudModal({
    kicker: "WIRELESS ACCESS POINT",
    title: `Edit Wi-Fi: ${item.name}`,
    subtitle: "Mengubah SSID, band, dan security profile langsung di MikroTik (/interface/wireless).",
    submitLabel: "Save Wi-Fi",
    fields: [
      { name: "ssid", label: "SSID (NAMA WI-FI)", wide: true, required: true, value: item.raw_ssid || item.ssid, placeholder: "MikroTik-WiFi" },
      { name: "mode", label: "WIRELESS MODE", type: "select", value: item.mode, options: modes },
      { name: "band", label: "BAND", type: "select", value: item.band, options: bands },
      { name: "security_profile", label: "SECURITY PROFILE", type: "select", value: item.security_profile, options: profileNames },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        value: item.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT (OPTIONAL)", type: "textarea", wide: true, value: item.comment || "" }
    ],
    onSubmit: async (values) => {
      const res = await apiPatch(`/rest/wireless/interfaces/${encodeId(item.id)}`, {
        ssid: values.ssid,
        mode: values.mode,
        band: values.band,
        security_profile: values.security_profile,
        disabled: values.disabled === "true",
        comment: values.comment
      });
      return res.message;
    }
  });
}

function openSecurityProfileModal(item = null) {
  openCrudModal({
    kicker: "WI-FI SECURITY PROFILE",
    title: item ? `Edit Profile: ${item.name}` : "Add Security Profile (Password Wi-Fi)",
    subtitle: item
      ? "Kosongkan password jika tidak ingin mengganti password yang sudah ada."
      : "Buat profil WPA2-PSK baru, lalu pilih profil ini pada interface wlan.",
    submitLabel: item ? "Update Profile" : "Add Profile",
    fields: [
      { name: "name", label: "PROFILE NAME", required: true, value: item?.name || "", placeholder: "wifi-wpa2" },
      {
        name: "mode",
        label: "SECURITY MODE",
        type: "select",
        value: item?.mode || "dynamic-keys",
        options: [
          { value: "dynamic-keys", label: "WPA2-PSK (Pakai Password)" },
          { value: "none", label: "Open (Tanpa Password)" }
        ]
      },
      {
        name: "password",
        label: item ? "PASSWORD WI-FI BARU (OPSIONAL)" : "PASSWORD WI-FI (MIN. 8 KARAKTER)",
        type: "password",
        wide: true,
        required: false,
        placeholder: item ? "Biarkan kosong jika tidak diubah" : "Minimal 8 karakter..."
      }
    ],
    onSubmit: async (values) => {
      const payload = {
        name: values.name,
        mode: values.mode,
        authentication_types: values.mode === "dynamic-keys" ? "wpa2-psk" : ""
      };
      if (values.password) payload.password = values.password;
      const res = item
        ? await apiPatch(`/rest/wireless/security-profiles/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/wireless/security-profiles", payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 5. FIREWALL (FILTER & NAT FULL LIVE CRUD)
// ===========================================================================

function filterFirewallTable(kind) {
  const isFilter = kind === "filter";
  const input = byId(isFilter ? "firewallFilterSearch" : "firewallNatSearch");
  const rows = isFilter ? firewallFilterItems : firewallNatItems;
  const tbody = byId(isFilter ? "firewallFilterTable" : "firewallNatTable");
  const query = input.value.trim().toLowerCase();
  const filtered = rows.filter((row) => Object.values(row).some((value) => String(value ?? "").toLowerCase().includes(query)));
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="table-placeholder">Tidak ada ${isFilter ? "filter" : "NAT"} rule yang cocok.</td></tr>`;
    return;
  }
  tbody.innerHTML = filtered.map((row) => {
    const status = row.disabled || row.invalid ? pill(row.invalid ? "Invalid" : "Disabled", true) : pill("Enabled");
    const actions = row.dynamic || !row.id
      ? '<span class="row-muted-tag">Dynamic</span>'
      : `<button type="button" class="ip-row-button" data-fw-kind="${kind}" data-fw-action="edit" data-id="${escapeHtml(row.id)}">Edit</button>` +
        `<button type="button" class="ip-row-button ${row.disabled ? "" : "warn"}" data-fw-kind="${kind}" data-fw-action="toggle" data-id="${escapeHtml(row.id)}">${row.disabled ? "Enable" : "Disable"}</button>` +
        `<button type="button" class="ip-row-button danger" data-fw-kind="${kind}" data-fw-action="delete" data-id="${escapeHtml(row.id)}">Delete</button>`;

    if (isFilter) {
      return `<tr>
        <td>${escapeHtml(row.chain)}</td>
        <td class="interface-name">${escapeHtml(row.action)}</td>
        <td>${escapeHtml(row.protocol)}</td>
        <td>${escapeHtml(row.src_address)}</td>
        <td>${escapeHtml(row.dst_address)}</td>
        <td>${Number(row.packets || 0).toLocaleString("id-ID")}</td>
        <td>${formatBytes(row.bytes)}</td>
        <td>${status}</td>
        <td class="ip-row-actions">${actions}</td>
      </tr>`;
    }
    return `<tr>
      <td>${escapeHtml(row.chain)}</td>
      <td class="interface-name">${escapeHtml(row.action)}</td>
      <td>${escapeHtml(row.protocol)}</td>
      <td>${escapeHtml(row.in_interface)}</td>
      <td>${escapeHtml(row.out_interface)}</td>
      <td>${escapeHtml(row.src_address)}</td>
      <td>${escapeHtml(row.dst_address)}</td>
      <td>${status}</td>
      <td class="ip-row-actions">${actions}</td>
    </tr>`;
  }).join("");
}

async function loadFirewall() {
  clearError("firewallError");
  try {
    const data = await apiGet("/rest/firewall");
    firewallFilterItems = data.filter || [];
    firewallNatItems = data.nat || [];
    const disabledCount = [...firewallFilterItems, ...firewallNatItems].filter((row) => row.disabled || row.invalid).length;
    byId("firewallFilterCount").textContent = firewallFilterItems.length;
    byId("firewallNatCount").textContent = firewallNatItems.length;
    byId("firewallDisabledCount").textContent = disabledCount;
    byId("navFirewallCount").textContent = firewallFilterItems.length + firewallNatItems.length;
    filterFirewallTable("filter");
    filterFirewallTable("nat");
    setUpdated();
  } catch (error) {
    showError("firewallError", error.message);
    throw error;
  }
}

async function openFirewallModal(kind, item = null) {
  await ensureInterfaceSuggestions();
  const isFilter = kind === "filter";
  const chainOptions = isFilter ? ["input", "forward", "output"] : ["srcnat", "dstnat"];
  if (item?.chain && !chainOptions.includes(item.chain)) chainOptions.push(item.chain);

  const actionOptions = isFilter
    ? ["accept", "drop", "reject", "fasttrack-connection", "log", "passthrough"]
    : ["masquerade", "src-nat", "dst-nat", "redirect", "accept", "netmap"];
  if (item?.action && !actionOptions.includes(item.action)) actionOptions.push(item.action);

  const fields = [
    { name: "chain", label: "CHAIN", type: "select", required: true, value: item?.chain || chainOptions[0], options: chainOptions },
    { name: "action", label: "ACTION", type: "select", required: true, value: item?.action || actionOptions[0], options: actionOptions },
    {
      name: "protocol",
      label: "PROTOCOL",
      type: "select",
      value: item?.raw_protocol || "",
      options: [
        { value: "", label: "any (kosongkan)" },
        { value: "tcp", label: "tcp" },
        { value: "udp", label: "udp" },
        { value: "icmp", label: "icmp" },
        { value: "gre", label: "gre" }
      ]
    },
    {
      name: "disabled",
      label: "STATUS",
      type: "select",
      value: item?.disabled ? "true" : "false",
      options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
    },
    { name: "src_address", label: "SRC ADDRESS", value: item?.raw_src_address || "", placeholder: "192.168.22.0/24" },
    { name: "dst_address", label: "DST ADDRESS", value: item?.raw_dst_address || "", placeholder: "0.0.0.0/0" },
    { name: "src_port", label: "SRC PORT", value: item?.src_port || "", placeholder: "opsional (butuh tcp/udp)" },
    { name: "dst_port", label: "DST PORT", value: item?.dst_port || "", placeholder: "80,443 (butuh tcp/udp)" },
    { name: "in_interface", label: "IN INTERFACE", datalist: "interfaceNameOptions", value: item?.raw_in_interface || "", placeholder: "opsional" },
    { name: "out_interface", label: "OUT INTERFACE", datalist: "interfaceNameOptions", value: item?.raw_out_interface || "", placeholder: "ether1" }
  ];

  if (!isFilter) {
    fields.push(
      { name: "to_addresses", label: "TO ADDRESSES (NAT)", value: item?.to_addresses || "", placeholder: "untuk src-nat / dst-nat" },
      { name: "to_ports", label: "TO PORTS (NAT)", value: item?.to_ports || "", placeholder: "mis. 8080" }
    );
  }

  fields.push({
    name: "comment",
    label: "COMMENT",
    type: "textarea",
    wide: true,
    value: item?.comment || "",
    placeholder: "Deskripsi firewall rule..."
  });

  openCrudModal({
    kicker: isFilter ? "FIREWALL FILTER RULE" : "FIREWALL NAT RULE",
    title: `${item ? "Edit" : "Add"} ${isFilter ? "Filter" : "NAT"} Rule`,
    submitLabel: item ? "Update Rule" : "Add Rule",
    fields,
    onSubmit: async (values) => {
      const payload = { ...values, disabled: values.disabled === "true" };
      const res = item
        ? await apiPatch(`/rest/firewall/${kind}/${encodeId(item.id)}`, payload)
        : await apiPost(`/rest/firewall/${kind}`, payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 6. ROUTING (/ip/route FULL LIVE CRUD)
// ===========================================================================

function filterRoutes() {
  const query = byId("routeSearch").value.trim().toLowerCase();
  const rows = routeItems.filter((item) =>
    [item.dst_address, item.gateway, item.immediate_gateway, item.routing_table, item.comment]
      .some((value) => String(value ?? "").toLowerCase().includes(query))
  );
  byId("routingTable").innerHTML = rows.length
    ? rows.map((item) => {
        const status = item.active
          ? pill("Active")
          : item.disabled
            ? pill("Disabled", true)
            : item.unreachable
              ? pill("Unreachable", true)
              : item.filtered
                ? pill("Filtered", true)
                : pill("Inactive", true);
        const routeType = item.route_type || (item.dynamic ? "Dynamic" : "Static");
        const type = routeType === "Blackhole"
          ? pill(routeType, true)
          : routeType === "Static"
            ? pill(routeType)
            : pill(routeType, false, true);
        const actions = item.editable
          ? `<button type="button" class="ip-row-button" data-route-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>` +
            `<button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-route-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>` +
            `<button type="button" class="ip-row-button danger" data-route-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`
          : '<span class="row-muted-tag">Dynamic / Auto</span>';

        return `<tr>
          <td class="interface-name">${escapeHtml(item.dst_address)}</td>
          <td>${escapeHtml(item.gateway)}</td>
          <td>${escapeHtml(item.immediate_gateway)}</td>
          <td>${escapeHtml(item.routing_table)}</td>
          <td>${escapeHtml(item.distance)}</td>
          <td>${type}</td>
          <td>${status}</td>
          <td class="ip-row-actions">${actions}</td>
        </tr>`;
      }).join("")
    : '<tr><td colspan="8" class="table-placeholder">Tidak ada route yang cocok.</td></tr>';
}

async function loadRouting() {
  clearError("routingError");
  try {
    routeItems = await apiGet("/rest/routes");
    byId("routeTotalCount").textContent = routeItems.length;
    byId("routeActiveCount").textContent = routeItems.filter((row) => row.active).length;
    byId("routeDynamicCount").textContent = routeItems.filter((row) => row.dynamic).length;
    byId("navRouteCount").textContent = routeItems.length;
    filterRoutes();
    setUpdated();
  } catch (error) {
    showError("routingError", error.message);
    throw error;
  }
}

async function openRouteModal(item = null) {
  await ensureInterfaceSuggestions();
  openCrudModal({
    kicker: "STATIC ROUTING (/ip/route)",
    title: item ? "Edit Static Route" : "Add Static Route",
    submitLabel: item ? "Update Route" : "Add Route",
    fields: [
      { name: "dst_address", label: "DESTINATION (CIDR)", required: true, value: item?.dst_address || "", placeholder: "0.0.0.0/0 atau 10.10.0.0/24" },
      { name: "gateway", label: "GATEWAY (IP / INTERFACE)", required: true, datalist: "interfaceNameOptions", value: item?.gateway === "—" ? "" : (item?.gateway || ""), placeholder: "192.168.1.1 atau ether1" },
      { name: "distance", label: "DISTANCE (1–255)", type: "number", min: 1, max: 255, value: item?.distance === "—" ? "1" : (item?.distance || "1") },
      { name: "routing_table", label: "ROUTING TABLE", value: item?.routing_table || "main", placeholder: "main" },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        wide: true,
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT (OPTIONAL)", type: "textarea", wide: true, value: item?.comment || "" }
    ],
    onSubmit: async (values) => {
      const payload = {
        dst_address: values.dst_address,
        gateway: values.gateway,
        distance: values.distance,
        routing_table: values.routing_table,
        disabled: values.disabled === "true",
        comment: values.comment
      };
      const res = item
        ? await apiPatch(`/rest/routes/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/routes", payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 7. SYSTEM (IDENTITY & USERS CRUD)
// ===========================================================================

async function loadSystem() {
  clearError("systemError");
  try {
    const data = await apiGet("/rest/system");
    const r = data.resource;
    currentRouterIdentity = data.identity.name;
    systemUserItems = data.users || [];
    systemGroupItems = data.groups || [];

    byId("systemIdentity").textContent = currentRouterIdentity;
    byId("sideRouterName").textContent = currentRouterIdentity;
    byId("systemVersion").textContent = r.version;
    byId("systemBoard").textContent = r.board;
    byId("systemPlatform").textContent = r.platform;
    byId("systemArchitecture").textContent = r.architecture;
    byId("systemCpu").textContent = r.cpu;
    byId("systemCpuCores").textContent = r.cpu_count;
    byId("systemCpuFrequency").textContent = `${r.cpu_frequency} MHz`;
    byId("systemUptime").textContent = r.uptime;
    byId("systemTotalMemory").textContent = formatBytes(r.total_memory);
    byId("systemFreeMemory").textContent = formatBytes(r.free_memory);
    byId("systemDate").textContent = data.clock.date;
    byId("systemTime").textContent = data.clock.time;
    byId("systemTimezone").textContent = data.clock.time_zone;
    byId("systemGmt").textContent = data.clock.gmt_offset;
    byId("packageCount").textContent = `${data.packages.length} packages`;

    byId("packageTable").innerHTML = data.packages.length
      ? data.packages.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.version)}</td><td>${escapeHtml(item.build_time)}</td><td>${item.disabled ? pill("Disabled", true) : pill("Enabled")}</td></tr>`).join("")
      : '<tr><td colspan="4" class="table-placeholder">Tidak ada package yang dikembalikan.</td></tr>';

    byId("userTable").innerHTML = systemUserItems.length
      ? systemUserItems.map((item) => `<tr>
          <td class="interface-name">${escapeHtml(item.name)}</td>
          <td>${escapeHtml(item.group)}</td>
          <td>${escapeHtml(item.last_logged_in)}</td>
          <td>${item.disabled ? pill("Disabled", true) : pill("Enabled")}</td>
          <td>${escapeHtml(item.comment || "—")}</td>
          <td class="ip-row-actions">
            <button type="button" class="ip-row-button" data-user-action="edit" data-id="${escapeHtml(item.id)}">Edit</button>
            <button type="button" class="ip-row-button ${item.disabled ? "" : "warn"}" data-user-action="toggle" data-id="${escapeHtml(item.id)}">${item.disabled ? "Enable" : "Disable"}</button>
            <button type="button" class="ip-row-button danger" data-user-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>
          </td>
        </tr>`).join("")
      : '<tr><td colspan="6" class="table-placeholder">Tidak ada user yang dikembalikan.</td></tr>';

    byId("userGroupTable").innerHTML = systemGroupItems.length
      ? systemGroupItems.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.policy)}</td></tr>`).join("")
      : '<tr><td colspan="2" class="table-placeholder">Tidak ada user group yang dikembalikan.</td></tr>';

    if (data.warnings && data.warnings.length) {
      showError("systemError", `Sebagian data System tidak dapat dibaca: ${data.warnings.join(" | ")}`);
    }
    setUpdated();
  } catch (error) {
    showError("systemError", error.message);
    throw error;
  }
}

function openIdentityModal() {
  openCrudModal({
    kicker: "SYSTEM IDENTITY",
    title: "Edit Router Identity",
    subtitle: "Mengubah nama router pada MikroTik (/system/identity).",
    submitLabel: "Save Identity",
    fields: [
      {
        name: "name",
        label: "ROUTER IDENTITY NAME",
        wide: true,
        required: true,
        value: currentRouterIdentity,
        placeholder: "MikroTik-Lab"
      }
    ],
    onSubmit: async (values) => {
      const res = await apiPatch("/rest/system/identity", { name: values.name });
      return res.message;
    }
  });
}

function openUserModal(item = null) {
  const groupNames = systemGroupItems.length
    ? systemGroupItems.map((g) => g.name)
    : ["full", "write", "read"];
  if (item?.group && !groupNames.includes(item.group)) groupNames.push(item.group);

  openCrudModal({
    kicker: "ROUTEROS USER MANAGEMENT",
    title: item ? `Edit User: ${item.name}` : "Add RouterOS User",
    subtitle: item
      ? "Kosongkan password jika tidak ingin mengganti password user."
      : "Membuat akun baru di RouterOS (membutuhkan policy 'policy' pada akun API).",
    submitLabel: item ? "Update User" : "Add User",
    fields: [
      { name: "name", label: "USERNAME", required: true, value: item?.name || "", placeholder: "operator" },
      { name: "group", label: "GROUP", type: "select", required: true, value: item?.group || groupNames[0], options: groupNames },
      {
        name: "password",
        label: item ? "PASSWORD BARU (OPSIONAL)" : "PASSWORD",
        type: "password",
        required: !item,
        placeholder: item ? "Biarkan kosong jika tidak berubah" : "Masukkan password"
      },
      {
        name: "disabled",
        label: "STATUS",
        type: "select",
        value: item?.disabled ? "true" : "false",
        options: [{ value: "false", label: "Enabled" }, { value: "true", label: "Disabled" }]
      },
      { name: "comment", label: "COMMENT (OPTIONAL)", type: "textarea", wide: true, value: item?.comment || "" }
    ],
    onSubmit: async (values) => {
      const payload = {
        name: values.name,
        group: values.group,
        disabled: values.disabled === "true",
        comment: values.comment
      };
      if (values.password) payload.password = values.password;
      const res = item
        ? await apiPatch(`/rest/system/users/${encodeId(item.id)}`, payload)
        : await apiPost("/rest/system/users", payload);
      return res.message;
    }
  });
}

// ===========================================================================
// 8. CONNECTION
// ===========================================================================

async function loadConnection() {
  clearError("connectionError");
  try {
    const data = await apiGet("/rest/connection");
    byId("connectionLargeDot").classList.add("online");
    byId("connectionStatusTitle").textContent = "Router connected";
    byId("connectionStatusDescription").textContent = "Backend Python Flask berhasil terhubung ke RouterOS REST API.";
    byId("connectionIdentity").textContent = data.identity;
    byId("sideRouterName").textContent = data.identity;
    byId("connectionRouterIp").textContent = routerIp;
    if (byId("connectionWebApiUrl")) {
      byId("connectionWebApiUrl").textContent = `${window.location.origin}/rest`;
    }
    byId("connectionRestUrl").textContent = data.rest_url;
    byId("connectionTransport").textContent = `${data.transport} JSON REST (No Binary API 8728/8729)`;
    byId("connectionMode").textContent = data.mode;
    setConnection(true, "Router connected");
    setUpdated();
  } catch (error) {
    byId("connectionLargeDot").classList.remove("online");
    byId("connectionStatusTitle").textContent = "Connection failed";
    byId("connectionStatusDescription").textContent = error.message;
    showError("connectionError", error.message);
    setConnection(false, "Router unreachable");
    throw error;
  }
}

// ===========================================================================
// NAVIGATION, POLLING & EVENT DELEGATION
// ===========================================================================

const loaders = {
  overview: loadDashboard,
  interfaces: loadInterfaces,
  "ip-address": loadIpAddresses,
  dhcp: loadDhcp,
  bandwidth: loadBandwidth,
  wireless: loadWireless,
  firewall: loadFirewall,
  routing: loadRouting,
  system: loadSystem,
  connection: loadConnection
};

let activeLoadInProgress = false;
let pendingReloadRequested = false;

async function loadActiveView() {
  if (activeLoadInProgress) {
    pendingReloadRequested = true;
    return;
  }
  activeLoadInProgress = true;
  const viewAtStart = activeView;
  if (viewAtStart !== "overview") {
    byId("globalError").classList.add("d-none");
  }
  const loader = loaders[viewAtStart] || loadDashboard;
  try {
    await loader();
    setConnection(true, "Router connected");
  } catch (error) {
    setConnection(false, "Router request failed");
    console.warn(`MNMS ${viewAtStart}:`, error.message);
  } finally {
    activeLoadInProgress = false;
    if (pendingReloadRequested || activeView !== viewAtStart) {
      pendingReloadRequested = false;
      loadActiveView();
    }
  }
}

function renderActiveViewFromHash() {
  const requested = (window.location.hash || "#overview").slice(1);
  activeView = Object.prototype.hasOwnProperty.call(loaders, requested) ? requested : "overview";
  document.querySelectorAll(".module-view").forEach((view) => view.classList.toggle("active", view.id === `view-${activeView}`));
  document.querySelectorAll(".side-link[data-view]").forEach((link) => link.classList.toggle("active", link.dataset.view === activeView));
  const page = byId(`view-${activeView}`);
  byId("currentSectionLabel").textContent = page?.dataset.title || "Overview";
  closeSidebar();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function navigateFromHash() {
  renderActiveViewFromHash();
  loadActiveView();
}

const sidebar = byId("sidebar");
const overlay = byId("mobileOverlay");
function closeSidebar() {
  sidebar.classList.remove("open");
  overlay.classList.remove("show");
}

byId("mobileMenu").addEventListener("click", () => {
  sidebar.classList.add("open");
  overlay.classList.add("show");
});
byId("sidebarClose").addEventListener("click", closeSidebar);
overlay.addEventListener("click", closeSidebar);
byId("refreshButton").addEventListener("click", async () => {
  const btn = byId("refreshButton");
  btn.disabled = true;
  forceNextGet = true;
  try {
    await loadActiveView();
    forceNextGet = false;
    await loadSidebarSummary();
  } finally {
    forceNextGet = false;
    btn.disabled = false;
  }
});

// Modal close listeners
byId("closeCrudModal").addEventListener("click", closeCrudModal);
byId("cancelCrudModal").addEventListener("click", closeCrudModal);
byId("crudModal").addEventListener("click", (event) => {
  if (event.target.hasAttribute("data-close-crud-modal")) closeCrudModal();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !byId("crudModal").classList.contains("d-none")) closeCrudModal();
});

// Search filters
byId("interfaceSearch").addEventListener("input", filterInterfaces);
byId("ipAddressSearch").addEventListener("input", filterIpAddresses);
byId("dhcpLeaseSearch").addEventListener("input", filterDhcpLeases);
byId("bandwidthQueueSearch").addEventListener("input", filterBandwidthQueues);
byId("wirelessClientSearch").addEventListener("input", filterWirelessClients);
byId("firewallFilterSearch").addEventListener("input", () => filterFirewallTable("filter"));
byId("firewallNatSearch").addEventListener("input", () => filterFirewallTable("nat"));
byId("routeSearch").addEventListener("input", filterRoutes);

// Top-level Add / Edit buttons
byId("addIpAddressBtn").addEventListener("click", () => openIpAddressModal());
byId("addDhcpServerBtn").addEventListener("click", () => openDhcpServerModal());
byId("addDhcpNetworkBtn").addEventListener("click", () => openDhcpNetworkModal());
byId("addDhcpLeaseBtn").addEventListener("click", () => openDhcpLeaseModal());
byId("addBandwidthQueueBtn").addEventListener("click", () => openBandwidthQueueModal());
byId("addSecurityProfileBtn").addEventListener("click", () => openSecurityProfileModal());
byId("addFirewallFilterBtn").addEventListener("click", () => openFirewallModal("filter"));
byId("addFirewallNatBtn").addEventListener("click", () => openFirewallModal("nat"));
byId("addRouteBtn").addEventListener("click", () => openRouteModal());
byId("editIdentityBtn").addEventListener("click", () => openIdentityModal());
byId("addUserBtn").addEventListener("click", () => openUserModal());

// Delegated table row actions: Interfaces
byId("interfaceFullTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-iface-action]");
  if (!btn) return;
  const item = interfaceItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.ifaceAction === "edit") {
    openInterfaceEditModal(item);
  } else if (btn.dataset.ifaceAction === "toggle") {
    const nextDisabled = !item.disabled;
    const actionLabel = nextDisabled ? "Nonaktifkan" : "Aktifkan";
    if (!window.confirm(`${actionLabel} interface ${item.name}?`)) return;
    runQuickMutation(
      () => apiPatch(`/rest/interfaces/${encodeId(item.id)}`, { disabled: nextDisabled }),
      `Interface ${item.name} berhasil diubah.`
    );
  }
});

// Delegated table row actions: IP Addresses
byId("ipAddressTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-ip-action]");
  if (!btn) return;
  const item = ipAddressItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.ipAction === "edit") {
    openIpAddressModal(item);
  } else if (btn.dataset.ipAction === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/ip-addresses/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status IP ${item.address} diperbarui.`
    );
  } else if (btn.dataset.ipAction === "delete") {
    if (!window.confirm(`Hapus IP Address ${item.address} dari MikroTik?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/ip-addresses/${encodeId(item.id)}`),
      `IP Address ${item.address} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: DHCP Servers
byId("dhcpServerTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-dhcp-server-action]");
  if (!btn) return;
  const item = dhcpServerItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.dhcpServerAction === "edit") {
    openDhcpServerModal(item);
  } else if (btn.dataset.dhcpServerAction === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/dhcp/servers/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status DHCP Server ${item.name} diperbarui.`
    );
  } else if (btn.dataset.dhcpServerAction === "delete") {
    if (!window.confirm(`Hapus DHCP Server ${item.name}?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/dhcp/servers/${encodeId(item.id)}`),
      `DHCP Server ${item.name} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: DHCP Networks
byId("dhcpNetworkTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-dhcp-network-action]");
  if (!btn) return;
  const item = dhcpNetworkItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.dhcpNetworkAction === "edit") {
    openDhcpNetworkModal(item);
  } else if (btn.dataset.dhcpNetworkAction === "delete") {
    if (!window.confirm(`Hapus DHCP Network ${item.address}?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/dhcp/networks/${encodeId(item.id)}`),
      `DHCP Network ${item.address} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: DHCP Leases
byId("dhcpLeaseTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-dhcp-lease-action]");
  if (!btn) return;
  const item = dhcpLeaseItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  const act = btn.dataset.dhcpLeaseAction;
  if (act === "edit") {
    openDhcpLeaseModal(item);
  } else if (act === "make-static") {
    runQuickMutation(
      () => apiPost(`/rest/dhcp/leases/${encodeId(item.id)}/make-static`, {}),
      `Lease ${item.address} diubah menjadi static.`
    );
  } else if (act === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/dhcp/leases/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status lease ${item.address} diperbarui.`
    );
  } else if (act === "delete") {
    if (!window.confirm(`Hapus DHCP Lease ${item.address} (${item.mac_address})?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/dhcp/leases/${encodeId(item.id)}`),
      `DHCP Lease ${item.address} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: Bandwidth Simple Queues
byId("bandwidthQueueTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-queue-action]");
  if (!btn) return;
  const item = bandwidthQueueItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  const act = btn.dataset.queueAction;
  if (act === "edit") {
    openBandwidthQueueModal(item);
  } else if (act === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/bandwidth/queues/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status limit ${item.name} diperbarui.`
    );
  } else if (act === "delete") {
    if (!window.confirm(`Hapus limit bandwidth '${item.name}' (${item.target})?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/bandwidth/queues/${encodeId(item.id)}`),
      `Limit bandwidth ${item.name} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: Wireless Interfaces & Security Profiles
byId("wirelessInterfaceTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-wlan-action]");
  if (!btn) return;
  const item = wirelessInterfaceItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.wlanAction === "edit") {
    openWirelessInterfaceModal(item);
  } else if (btn.dataset.wlanAction === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/wireless/interfaces/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Wi-Fi ${item.name} berhasil ${item.disabled ? "diaktifkan" : "dinonaktifkan"}.`
    );
  }
});

byId("wirelessProfileTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-wsec-action]");
  if (!btn) return;
  const item = wirelessProfileItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  if (btn.dataset.wsecAction === "edit") {
    openSecurityProfileModal(item);
  } else if (btn.dataset.wsecAction === "delete") {
    if (!window.confirm(`Hapus Security Profile '${item.name}'?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/wireless/security-profiles/${encodeId(item.id)}`),
      `Security Profile ${item.name} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: Firewall Filter & NAT
function handleFirewallTableClick(event) {
  const btn = event.target.closest("button[data-fw-action]");
  if (!btn) return;
  const kind = btn.dataset.fwKind;
  const list = kind === "filter" ? firewallFilterItems : firewallNatItems;
  const item = list.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  const act = btn.dataset.fwAction;
  if (act === "edit") {
    openFirewallModal(kind, item);
  } else if (act === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/firewall/${kind}/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status firewall ${kind.toUpperCase()} rule diperbarui.`
    );
  } else if (act === "delete") {
    if (!window.confirm(`Hapus firewall ${kind.toUpperCase()} rule (${item.chain} → ${item.action})?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/firewall/${kind}/${encodeId(item.id)}`),
      `Firewall ${kind.toUpperCase()} rule berhasil dihapus.`
    );
  }
}
byId("firewallFilterTable").addEventListener("click", handleFirewallTableClick);
byId("firewallNatTable").addEventListener("click", handleFirewallTableClick);

// Delegated table row actions: Routing
byId("routingTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-route-action]");
  if (!btn) return;
  const item = routeItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  const act = btn.dataset.routeAction;
  if (act === "edit") {
    openRouteModal(item);
  } else if (act === "toggle") {
    runQuickMutation(
      () => apiPatch(`/rest/routes/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status route ${item.dst_address} diperbarui.`
    );
  } else if (act === "delete") {
    if (!window.confirm(`Hapus static route ${item.dst_address} via ${item.gateway}?`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/routes/${encodeId(item.id)}`),
      `Static route ${item.dst_address} berhasil dihapus.`
    );
  }
});

// Delegated table row actions: System Users
byId("userTable").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-user-action]");
  if (!btn) return;
  const item = systemUserItems.find((row) => row.id === btn.dataset.id);
  if (!item) return;
  const act = btn.dataset.userAction;
  if (act === "edit") {
    openUserModal(item);
  } else if (act === "toggle") {
    if (!window.confirm(`${item.disabled ? "Aktifkan" : "Nonaktifkan"} user ${item.name}?`)) return;
    runQuickMutation(
      () => apiPatch(`/rest/system/users/${encodeId(item.id)}`, { disabled: !item.disabled }),
      `Status user ${item.name} diperbarui.`
    );
  } else if (act === "delete") {
    if (!window.confirm(`Hapus user RouterOS '${item.name}'? Pastikan ini bukan akun aktif yang sedang dipakai API.`)) return;
    runQuickMutation(
      () => apiDelete(`/rest/system/users/${encodeId(item.id)}`),
      `User ${item.name} berhasil dihapus.`
    );
  }
});

// Boot application
if (!window.location.hash) window.location.hash = "#overview";
renderActiveViewFromHash();
window.addEventListener("hashchange", navigateFromHash);

async function initializeMNMS() {
  await loadActiveView();
  await loadSidebarSummary();
  setInterval(() => {
    // Pause background polling when tab is hidden or CRUD modal is open to keep hAP lite CPU cool.
    if (!document.hidden && byId("crudModal").classList.contains("d-none")) {
      loadActiveView();
    }
  }, 60000);
}

initializeMNMS();

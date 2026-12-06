/* MNMS frontend: read-only monitoring modules backed by Flask JSON endpoints. */
const byId = (id) => document.getElementById(id);
const routerIp = document.body.dataset.routerIp || "—";
let ipAddressItems = [];
let interfaceItems = [];
let dhcpLeaseItems = [];
let firewallFilterItems = [];
let firewallNatItems = [];
let routeItems = [];
let activeView = "overview";

// Escape dynamic router strings before putting them into table cells.
function escapeHtml(value) {
  return String(value ?? "—").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  }[char]));
}

// RouterOS may return booleans as strings, so do not use Boolean("false").
function isTrue(value) {
  return value === true || ["true", "yes", "1", "enabled"].includes(String(value).toLowerCase());
}

// Format byte counters into readable units.
function formatBytes(bytes) {
  const value = Number(bytes || 0);
  if (!value) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / (1024 ** index)).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

// Format interface bit rates as bps, Kbps, Mbps, or Gbps.
function formatBits(bits) {
  const value = Number(bits || 0);
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(2)} Gbps`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)} Mbps`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)} Kbps`;
  return `${value.toFixed(0)} bps`;
}

// Use one API helper to enforce JSON errors and no-cache refreshes.
async function apiGet(path) {
  const response = await fetch(path, {
    headers: { Accept: "application/json" },
    cache: "no-store"
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok || !payload.success) {
    throw new Error(payload.message || `Request gagal (HTTP ${response.status}).`);
  }
  return payload.data;
}

// Update the shared connection indicator after successful RouterOS requests.
function setConnection(online, message) {
  const chip = byId("connectionChip");
  chip.classList.toggle("offline", !online);
  byId("connectionText").textContent = message;
  byId("sideOnlineDot").style.background = online ? "#49d6a0" : "#fb7185";
  byId("sideOnlineDot").style.boxShadow = online
    ? "0 0 9px rgba(73,214,160,.7)"
    : "0 0 8px rgba(251,113,133,.5)";
}

async function loadSidebarSummary() {
  // Load shared identity and menu counters even when a deep-linked module opens first.
  try {
    const summary = await apiGet("/api/sidebar-summary");
    const counts = summary.counts || {};

    byId("sideRouterName").textContent = summary.identity || "MikroTik";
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
    if (summary.warnings && summary.warnings.length) {
      console.warn("MNMS sidebar summary partial:", summary.warnings.join(" | "));
    }
  } catch (error) {
    setConnection(false, "Router unreachable");
    console.warn("MNMS shared status:", error.message);
  }
}

function setUpdated() {
  const now = new Date().toLocaleTimeString("id-ID");
  document.querySelectorAll(".last-updated").forEach((node) => { node.textContent = now; });
}

// Show a module-local error while keeping other pages available.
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

// Return a status pill with safe, consistent wording.
function pill(label, off = false, info = false) {
  const cls = info ? "status-pill info" : off ? "status-pill off" : "status-pill";
  return `<span class="${cls}">${escapeHtml(label)}</span>`;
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
    const data = await apiGet("/api/dashboard");
    const { router, usage, interfaces } = data;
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

function filterInterfaces() {
  const query = byId("interfaceSearch").value.trim().toLowerCase();
  const rows = interfaceItems.filter((row) => [row.name, row.type, row["mac-address"], row.mtu]
    .some((value) => String(value ?? "").toLowerCase().includes(query)));
  const tbody = byId("interfaceFullTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="table-placeholder">Interface tidak ditemukan.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((row) => {
    const running = isTrue(row.running) && !isTrue(row.disabled);
    return `<tr><td class="interface-name">${escapeHtml(row.name)}</td><td>${escapeHtml(row.type)}</td><td>${escapeHtml(row["mac-address"])}</td><td>${escapeHtml(row.mtu)}</td><td>${pill(running ? "Running" : "Down", !running)}</td><td>${pill(isTrue(row.disabled) ? "Yes" : "No", isTrue(row.disabled))}</td></tr>`;
  }).join("");
}

async function loadInterfaces() {
  try {
    interfaceItems = await apiGet("/api/interfaces");
    const running = interfaceItems.filter((row) => isTrue(row.running) && !isTrue(row.disabled)).length;
    const disabled = interfaceItems.filter((row) => isTrue(row.disabled)).length;
    byId("interfaceTotalStat").textContent = interfaceItems.length;
    byId("interfaceRunningStat").textContent = running;
    byId("interfaceDisabledStat").textContent = disabled;
    byId("navInterfaceCount").textContent = interfaceItems.length;
    filterInterfaces();
    setConnection(true, "Router connected");
    setUpdated();
  } catch (error) {
    byId("interfaceFullTable").innerHTML = `<tr><td colspan="6" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    throw error;
  }
}

function filterIpAddresses() {
  const input = byId("ipAddressSearch");
  const query = input.value.trim().toLowerCase();
  const rows = ipAddressItems.filter((item) => [item.address, item.network, item.interface, item.actual_interface, item.comment]
    .some((value) => String(value ?? "").toLowerCase().includes(query)));
  const tbody = byId("ipAddressTable");
  byId("ipAddressCount").textContent = `${rows.length}${query ? ` / ${ipAddressItems.length}` : ""} IP address`;
  byId("navIpCount").textContent = ipAddressItems.length;
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="table-placeholder">Tidak ada IP address yang cocok.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => {
    const type = item.dynamic ? pill("Dynamic", false, true) : pill("Static");
    const status = item.invalid ? pill("Invalid", true) : item.disabled ? pill("Disabled", true) : pill("Active");
    return `<tr><td class="interface-name">${escapeHtml(item.address)}</td><td>${escapeHtml(item.network)}</td><td>${escapeHtml(item.interface)}</td><td>${type}</td><td>${status}</td><td>${escapeHtml(item.comment || "—")}</td></tr>`;
  }).join("");
}

async function loadIpAddresses() {
  clearError("ipAddressError");
  try {
    ipAddressItems = await apiGet("/api/ip-addresses");
    filterIpAddresses();
    setUpdated();
  } catch (error) {
    byId("ipAddressTable").innerHTML = `<tr><td colspan="6" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    showError("ipAddressError", error.message);
    throw error;
  }
}

function filterDhcpLeases() {
  const query = byId("dhcpLeaseSearch").value.trim().toLowerCase();
  const rows = dhcpLeaseItems.filter((item) => [item.address, item.mac_address, item.host_name, item.server, item.status]
    .some((value) => String(value ?? "").toLowerCase().includes(query)));
  const tbody = byId("dhcpLeaseTable");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="table-placeholder">Tidak ada DHCP lease yang cocok.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map((item) => `<tr><td class="interface-name">${escapeHtml(item.address)}</td><td>${escapeHtml(item.mac_address)}</td><td>${escapeHtml(item.host_name)}</td><td>${escapeHtml(item.server)}</td><td>${pill(item.status, item.status === "waiting" || item.status === "offered")}</td><td>${escapeHtml(item.expires_after)}</td></tr>`).join("");
}

async function loadDhcp() {
  clearError("dhcpError");
  try {
    const data = await apiGet("/api/dhcp");
    dhcpLeaseItems = data.leases || [];
    byId("dhcpServerCount").textContent = (data.servers || []).length;
    byId("dhcpNetworkCount").textContent = (data.networks || []).length;
    byId("dhcpLeaseCount").textContent = dhcpLeaseItems.length;
    byId("navDhcpCount").textContent = dhcpLeaseItems.length;
    byId("dhcpServerTable").innerHTML = data.servers.length ? data.servers.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.interface)}</td><td>${escapeHtml(item.address_pool)}</td><td>${escapeHtml(item.lease_time)}</td><td>${item.disabled || item.invalid ? pill("Disabled / Invalid", true) : pill("Enabled")}</td></tr>`).join("") : '<tr><td colspan="5" class="table-placeholder">Belum ada DHCP server.</td></tr>';
    byId("dhcpNetworkTable").innerHTML = data.networks.length ? data.networks.map((item) => `<tr><td class="interface-name">${escapeHtml(item.address)}</td><td>${escapeHtml(item.gateway)}</td><td>${escapeHtml(item.dns_server)}</td><td>${escapeHtml(item.domain)}</td></tr>`).join("") : '<tr><td colspan="4" class="table-placeholder">Belum ada DHCP network.</td></tr>';
    filterDhcpLeases();
    setUpdated();
  } catch (error) {
    showError("dhcpError", error.message);
    throw error;
  }
}

async function loadBandwidth() {
  clearError("bandwidthError");
  try {
    const rows = await apiGet("/api/bandwidth");
    const rxTotal = rows.reduce((sum, row) => sum + Number(row.rx_bps || 0), 0);
    const txTotal = rows.reduce((sum, row) => sum + Number(row.tx_bps || 0), 0);
    byId("bandwidthRxTotal").textContent = formatBits(rxTotal);
    byId("bandwidthTxTotal").textContent = formatBits(txTotal);
    byId("bandwidthInterfaceCount").textContent = rows.length;
    byId("bandwidthTable").innerHTML = rows.length ? rows.map((row) => `<tr><td class="interface-name">${escapeHtml(row.name)}</td><td><span class="rate-rx">${formatBits(row.rx_bps)}</span></td><td><span class="rate-tx">${formatBits(row.tx_bps)}</span></td><td>${Number(row.rx_pps || 0).toLocaleString("id-ID")}</td><td>${Number(row.tx_pps || 0).toLocaleString("id-ID")}</td></tr>`).join("") : '<tr><td colspan="5" class="table-placeholder">Tidak ada interface running yang dapat di-sample.</td></tr>';
    setUpdated();
  } catch (error) {
    byId("bandwidthTable").innerHTML = `<tr><td colspan="5" class="table-placeholder">${escapeHtml(error.message)}</td></tr>`;
    showError("bandwidthError", error.message);
    throw error;
  }
}

function filterFirewallTable(kind) {
  const isFilter = kind === "filter";
  const input = byId(isFilter ? "firewallFilterSearch" : "firewallNatSearch");
  const rows = isFilter ? firewallFilterItems : firewallNatItems;
  const tbody = byId(isFilter ? "firewallFilterTable" : "firewallNatTable");
  const query = input.value.trim().toLowerCase();
  const filtered = rows.filter((row) => Object.values(row).some((value) => String(value ?? "").toLowerCase().includes(query)));
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="${isFilter ? 8 : 8}" class="table-placeholder">Tidak ada ${isFilter ? "filter" : "NAT"} rule yang cocok.</td></tr>`;
    return;
  }
  tbody.innerHTML = filtered.map((row) => {
    const status = row.disabled || row.invalid ? pill(row.invalid ? "Invalid" : "Disabled", true) : pill("Enabled");
    if (isFilter) return `<tr><td>${escapeHtml(row.chain)}</td><td class="interface-name">${escapeHtml(row.action)}</td><td>${escapeHtml(row.protocol)}</td><td>${escapeHtml(row.src_address)}</td><td>${escapeHtml(row.dst_address)}</td><td>${Number(row.packets || 0).toLocaleString("id-ID")}</td><td>${formatBytes(row.bytes)}</td><td>${status}</td></tr>`;
    return `<tr><td>${escapeHtml(row.chain)}</td><td class="interface-name">${escapeHtml(row.action)}</td><td>${escapeHtml(row.protocol)}</td><td>${escapeHtml(row.in_interface)}</td><td>${escapeHtml(row.out_interface)}</td><td>${escapeHtml(row.src_address)}</td><td>${escapeHtml(row.dst_address)}</td><td>${status}</td></tr>`;
  }).join("");
}

async function loadFirewall() {
  clearError("firewallError");
  try {
    const data = await apiGet("/api/firewall");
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

function filterRoutes() {
  const query = byId("routeSearch").value.trim().toLowerCase();
  const rows = routeItems.filter((item) => [item.dst_address, item.gateway, item.immediate_gateway, item.routing_table]
    .some((value) => String(value ?? "").toLowerCase().includes(query)));
  byId("routingTable").innerHTML = rows.length ? rows.map((item) => {
    const status = item.active
      ? pill("Active")
      : item.disabled
        ? pill("Disabled", true)
        : item.unreachable
          ? pill("Unreachable", true)
          : item.filtered
            ? pill("Filtered", true)
            : pill("Inactive", true);
    const routeType = item.route_type || (item.blackhole ? "Blackhole" : String(item.belongs_to || "").toLowerCase() === "interface" ? "Interface" : "Other");
    const type = routeType === "Blackhole"
      ? pill(routeType, true)
      : routeType === "Static"
        ? pill(routeType)
        : pill(routeType, false, true);
    return `<tr><td class="interface-name">${escapeHtml(item.dst_address)}</td><td>${escapeHtml(item.gateway)}</td><td>${escapeHtml(item.immediate_gateway)}</td><td>${escapeHtml(item.routing_table)}</td><td>${escapeHtml(item.distance)}</td><td>${type}</td><td>${status}</td></tr>`;
  }).join("") : '<tr><td colspan="7" class="table-placeholder">Tidak ada route yang cocok.</td></tr>';
}

async function loadRouting() {
  clearError("routingError");
  try {
    routeItems = await apiGet("/api/routes");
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

async function loadSystem() {
  clearError("systemError");
  try {
    const data = await apiGet("/api/system");
    const r = data.resource;
    byId("systemIdentity").textContent = data.identity.name;
    byId("sideRouterName").textContent = data.identity.name;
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
    byId("packageTable").innerHTML = data.packages.length ? data.packages.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.version)}</td><td>${escapeHtml(item.build_time)}</td><td>${item.disabled ? pill("Disabled", true) : pill("Enabled")}</td></tr>`).join("") : '<tr><td colspan="4" class="table-placeholder">Tidak ada package yang dikembalikan.</td></tr>';
    byId("userTable").innerHTML = data.users.length ? data.users.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.group)}</td><td>${escapeHtml(item.last_logged_in)}</td><td>${item.disabled ? pill("Disabled", true) : pill("Enabled")}</td></tr>`).join("") : '<tr><td colspan="4" class="table-placeholder">Tidak ada user yang dikembalikan.</td></tr>';
    byId("userGroupTable").innerHTML = data.groups.length ? data.groups.map((item) => `<tr><td class="interface-name">${escapeHtml(item.name)}</td><td>${escapeHtml(item.policy)}</td></tr>`).join("") : '<tr><td colspan="2" class="table-placeholder">Tidak ada user group yang dikembalikan.</td></tr>';
    if (data.warnings && data.warnings.length) showError("systemError", `Sebagian data System tidak dapat dibaca: ${data.warnings.join(" | ")}`);
    setUpdated();
  } catch (error) {
    showError("systemError", error.message);
    throw error;
  }
}

async function loadConnection() {
  clearError("connectionError");
  try {
    const data = await apiGet("/api/connection");
    byId("connectionLargeDot").classList.add("online");
    byId("connectionStatusTitle").textContent = "Router connected";
    byId("connectionStatusDescription").textContent = "MNMS berhasil membaca identity router melalui RouterOS REST API.";
    byId("connectionIdentity").textContent = data.identity;
    byId("sideRouterName").textContent = data.identity;
    byId("connectionRouterIp").textContent = routerIp;
    byId("connectionRestUrl").textContent = data.rest_url;
    byId("connectionTransport").textContent = data.transport;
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

// Load only the selected module so each menu makes its own live REST requests.
const loaders = {
  overview: loadDashboard,
  interfaces: loadInterfaces,
  "ip-address": loadIpAddresses,
  dhcp: loadDhcp,
  bandwidth: loadBandwidth,
  firewall: loadFirewall,
  routing: loadRouting,
  system: loadSystem,
  connection: loadConnection
};

let activeLoadInProgress = false;

async function loadActiveView() {
  // Prevent the 15-second poll and a manual refresh from overlapping on a slow router.
  if (activeLoadInProgress) return;
  activeLoadInProgress = true;
  const loader = loaders[activeView] || loadDashboard;
  try {
    await loader();
    // Any successful live module request confirms the RouterOS connection.
    setConnection(true, "Router connected");
  } catch (error) {
    setConnection(false, "Router request failed");
    console.warn(`MNMS ${activeView}:`, error.message);
  } finally {
    activeLoadInProgress = false;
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

// Wire mobile sidebar controls and module-specific local search fields.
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
byId("refreshButton").addEventListener("click", loadActiveView);
byId("interfaceSearch").addEventListener("input", filterInterfaces);
byId("ipAddressSearch").addEventListener("input", filterIpAddresses);
byId("dhcpLeaseSearch").addEventListener("input", filterDhcpLeases);
byId("firewallFilterSearch").addEventListener("input", () => filterFirewallTable("filter"));
byId("firewallNatSearch").addEventListener("input", () => filterFirewallTable("nat"));
byId("routeSearch").addEventListener("input", filterRoutes);
// Start on the selected hash, initialize shared UI state, then load the active page.
if (!window.location.hash) window.location.hash = "#overview";
renderActiveViewFromHash();
window.addEventListener("hashchange", navigateFromHash);

async function initializeMNMS() {
  // Sequential startup avoids bursting several RouterOS requests at once.
  await loadSidebarSummary();
  await loadActiveView();
  setInterval(loadActiveView, 15000);
}

initializeMNMS();

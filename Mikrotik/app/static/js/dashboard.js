const byId = (id) => document.getElementById(id);
const routerIp = document.body.dataset.routerIp || "192.168.22.1";

function formatBytes(bytes) {
  const value = Number(bytes || 0);
  if (!value) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / (1024 ** index)).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

function escapeHtml(value) {
  return String(value ?? "-").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  }[char]));
}

function setConnection(online, message) {
  const chip = byId("connectionChip");
  chip.classList.toggle("offline", !online);
  byId("connectionText").textContent = message;
  byId("sideOnlineDot").style.background = online ? "#49d6a0" : "#fb7185";
  byId("sideOnlineDot").style.boxShadow = online ? "0 0 9px rgba(73,214,160,.7)" : "0 0 8px rgba(251,113,133,.5)";
}

function setBar(id, value) {
  byId(id).style.width = `${Math.max(0, Math.min(100, Number(value) || 0))}%`;
}

function renderInterfaces(items) {
  const tbody = byId("interfaceTable");
  byId("interfaceCount").textContent = `${items.length} interfaces`;
  byId("navInterfaceCount").textContent = items.length;
  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="table-placeholder">Tidak ada interface yang dikembalikan router.</td></tr>';
    return;
  }

  tbody.innerHTML = items.map((item) => {
    const active = Boolean(item.running) && !Boolean(item.disabled);
    const status = active
      ? '<span class="status-pill">Running</span>'
      : '<span class="status-pill off">Tidak aktif</span>';
    return `<tr>
      <td class="interface-name">${escapeHtml(item.name)}</td>
      <td>${escapeHtml(item.type)}</td>
      <td>${escapeHtml(item.mac_address)}</td>
      <td>${status}</td>
    </tr>`;
  }).join("");
}

async function loadDashboard() {
  const button = byId("refreshButton");
  const alertBox = byId("errorAlert");
  button.disabled = true;
  byId("lastUpdated").textContent = "Memperbarui...";
  alertBox.classList.add("d-none");

  try {
    const response = await fetch("/api/dashboard", {
      headers: { Accept: "application/json" },
      cache: "no-store"
    });
    const result = await response.json();
    if (!response.ok || !result.success) {
      throw new Error(result.message || `Request gagal (HTTP ${response.status}).`);
    }

    const { router, usage, interfaces } = result.data;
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

    renderInterfaces(interfaces.items);
    byId("lastUpdated").textContent = new Date().toLocaleTimeString("id-ID");
    setConnection(true, "Router connected");
  } catch (error) {
    setConnection(false, "Router unreachable");
    alertBox.textContent = `${error.message} Pastikan PC dapat menjangkau ${routerIp} dan konfigurasi .env benar.`;
    alertBox.classList.remove("d-none");
    byId("lastUpdated").textContent = "Gagal diperbarui";
  } finally {
    button.disabled = false;
  }
}

byId("refreshButton").addEventListener("click", loadDashboard);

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

document.querySelectorAll('.side-link[href^="#"]').forEach((link) => {
  link.addEventListener("click", () => {
    if (!link.classList.contains("disabled")) closeSidebar();
  });
});

loadDashboard();
setInterval(loadDashboard, 15000);

// 龙族服务监控面板 - 前端逻辑
const REFRESH_MS = 15000;
const TOKEN_KEY = "webui_token";

// 带登录态的 fetch：自动附加 Bearer token，401 跳登录页
function authHeaders(h) {
  h = h || {};
  const t = localStorage.getItem(TOKEN_KEY);
  if (t) h["Authorization"] = "Bearer " + t;
  return h;
}
async function apiFetch(url, opts) {
  opts = opts || {};
  opts.headers = authHeaders(opts.headers);
  const r = await fetch(url, opts);
  if (r.status === 401) {
    const pfx = location.pathname.startsWith("/webui") ? "/webui" : "";
    location.href = pfx + "/login?next=" + encodeURIComponent(location.pathname);
    throw new Error("unauthorized");
  }
  return r;
}

function fmtSize(n) {
  if (!n && n !== 0) return "-";
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
  return (n / 1024 / 1024).toFixed(1) + " MB";
}

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function setStatusDot(card, status) {
  const dot = card.querySelector(".status-dot");
  dot.dataset.status = status; // up / down / auth-error / unknown
  const map = { up: "在线", down: "离线", "auth-error": "鉴权异常", unknown: "未知" };
  dot.title = map[status] || status;
}

function setSummary(card, text) {
  card.querySelector(".summary").textContent = text;
}

function setElapsed(card, ms) {
  const el = card.querySelector(".elapsed");
  el.textContent = (ms != null ? "响应 " + ms + " ms" : "");
}

function renderHub(data) {
  const card = document.getElementById("card-hub");
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  const box = document.getElementById("hub-files");
  const addr = card.querySelector(".addr");
  const link = document.getElementById("hub-link");
  const url = data.url || "https://weworkwos.tailf2b74d.ts.net/hub/";
  if (addr) addr.textContent = url;
  if (link) link.href = url;

  if (data.status === "up") {
    setSummary(card, `路径 ${esc(data.path || "/")} · 共 ${data.count} 项 · 账号 longzhu`);
    box.innerHTML = (data.items || []).map(it => {
      const icon = it.type === "directory" ? "📂" : "📄";
      return `<div class="row"><span class="name">${icon} ${esc(it.name)}</span>` +
             `<span class="size">${it.type === "file" ? fmtSize(it.size) : ""}</span>` +
             `<span class="mod">${esc((it.modified || "").slice(0, 10))}</span></div>`;
    }).join("") || `<div class="empty">（空目录）</div>`;
  } else {
    setSummary(card, "共享信息库未运行：" + esc(data.error || ""));
    box.innerHTML = `<div class="empty">服务离线，请运行 start_all.bat 或 hub/start_hub.bat</div>`;
  }
}

function renderBbs(data) {
  const card = document.getElementById("card-bbs");
  if (!card) return;
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  const addr = card.querySelector(".addr");
  const link = document.getElementById("bbs-link");
  const url = data.url || "https://weworkwos.tailf2b74d.ts.net/bbs/";
  if (addr) addr.textContent = url;
  if (link) link.href = url;
  if (data.status === "up") {
    setSummary(card, `共 ${data.count} 帖 · 与 Hub 相同账号登录发帖`);
  } else {
    setSummary(card, "BBS 未运行：" + esc(data.error || ""));
  }
}

function renderZju88(data) {
  const card = document.getElementById("card-zju88");
  if (!card) return;
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  const addr = card.querySelector(".addr");
  const link = document.getElementById("zju88-link");
  const bbsLink = document.getElementById("zju88-bbs-link");
  const url = data.url || "https://weworkwos.tailf2b74d.ts.net/zju88/";
  if (addr) addr.textContent = url;
  if (link) link.href = url;
  if (bbsLink) bbsLink.href = url.replace(/\/?$/, "/") + "bbs/index.asp";
  if (data.status === "up") {
    setSummary(card, "老站与公网入口均在线" + (data.title ? " · " + esc(data.title) : "") + ` · ${fmtSize(data.bytes)}`);
  } else {
    setSummary(card, "浙大论坛不可达：" + esc(data.error || "") + "（检查 IIS zju88 站点 / Funnel /zju88/）");
  }
}

function renderFtp(data) {
  const card = document.getElementById("card-ftp");
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  const box = document.getElementById("ftp-files");
  const addr = card.querySelector(".addr");
  const link = document.getElementById("ftp-link");
  const url = data.url || "https://weworkwos.tailf2b74d.ts.net/ftpweb/";
  if (addr) addr.textContent = url;
  if (link) link.href = url;

  if (data.status === "up") {
    setSummary(card, `点「打开」在浏览器浏览下载 · FTP 客户端用 ftp://100.86.236.50:21`);
    box.innerHTML = (data.files || []).map(f => {
      const isDir = f.endsWith("/");
      const icon = isDir ? "📂" : "📄";
      return `<div class="row"><span class="name">${icon} ${esc(f.replace(/\/$/, ""))}</span></div>`;
    }).join("") || `<div class="empty">（空目录）</div>`;
  } else {
    setSummary(card, "FTP 未运行：" + esc(data.error || ""));
    box.innerHTML = `<div class="empty">服务离线，请运行 ftp/start_ftp_server.bat</div>`;
  }
}

function renderBroadcast(data) {
  const card = document.getElementById("card-broadcast");
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  if (data.status === "up") {
    setSummary(card, "网站可访问" + (data.title ? " · 标题：" + esc(data.title) : "") + ` · ${fmtSize(data.bytes)}`);
  } else if (data.status === "auth-error") {
    setSummary(card, "网站可达但鉴权失败（zxd/123456）：" + esc(data.error || ""));
  } else {
    setSummary(card, "广播网站不可达：" + esc(data.error || "") + "（需联网）");
  }
}

function renderWeb(data) {
  const card = document.getElementById("card-web");
  setStatusDot(card, data.status);
  setElapsed(card, data.elapsed_ms);
  const addr = card.querySelector(".addr");
  const link = document.getElementById("web-link");
  const url = data.url || "https://weworkwos.tailf2b74d.ts.net/";
  addr.textContent = url;
  link.href = url;
  if (data.status === "up") {
    setSummary(card, "备用镜像可访问" + (data.title ? " · 标题：" + esc(data.title) : "") + ` · ${fmtSize(data.bytes)}`);
  } else {
    setSummary(card, "备用镜像未运行：" + esc(data.error || "") + "（运行 start_all.bat 或 broadcast/server.py）");
  }
}

function updateOverall(status) {
  const badge = document.getElementById("overall");
  const states = [status.hub.status, status.bbs?.status, status.zju88?.status, status.ftp.status, status.broadcast.status, status.web.status];
  if (states.every(s => s === "up")) {
    badge.textContent = "全部在线";
    badge.className = "badge badge-up";
  } else if (states.some(s => s === "up")) {
    badge.textContent = "部分在线";
    badge.className = "badge badge-warn";
  } else {
    badge.textContent = "全部离线";
    badge.className = "badge badge-down";
  }
}

async function load() {
  try {
    const res = await apiFetch("api/status");
    const data = await res.json();
    renderHub(data.hub);
    renderBbs(data.bbs || {status: "unknown"});
    renderZju88(data.zju88 || {status: "unknown"});
    renderFtp(data.ftp);
    renderBroadcast(data.broadcast);
    renderWeb(data.web);
    updateOverall(data);
    document.getElementById("updated").textContent = "更新于 " + (data.server_time || new Date().toLocaleTimeString());
  } catch (e) {
    document.getElementById("updated").textContent = "获取失败：" + e.message;
  }
}

document.getElementById("refreshBtn").addEventListener("click", load);
document.querySelector('[data-act="hub-root"]').addEventListener("click", async () => {
  const res = await apiFetch("api/hub/list?path=/");
  renderHub(await res.json());
});

load();
setInterval(load, REFRESH_MS);

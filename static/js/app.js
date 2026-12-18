import { api, setCsrf, apiPost } from "./api.js";
import * as ui from "./ui.js";
import { getLang, langOptionsHtml, setLang, t } from "./i18n.js";
import { state, loadMeta, loadNotifications, isStaff, isAdmin, isSuperAdmin } from "./store.js";
import { renderLogin } from "./views/login.js";
import { renderRegister } from "./views/register.js";
import { renderForgot, renderReset } from "./views/reset.js";
import { renderJoin } from "./views/join.js";
import { renderPrivacy, renderPublicPrivacy } from "./views/privacy.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderTickets } from "./views/tickets.js";
import { renderTicket } from "./views/ticket.js";
import { renderUsers } from "./views/users.js";
import { renderSettings } from "./views/settings.js";
import { renderProfile } from "./views/profile.js";
import { renderCompanies } from "./views/companies.js";
import { renderClients } from "./views/clients.js";
import { renderEquipment } from "./views/equipment.js";

const app = document.getElementById("app");
let pollTimer = null;
let authView = "login"; // "login" | "register" | "forgot" | "reset"

/* ------------------------------------------------------------------- theme */

const THEME_ORDER = ["dark", "green", "light"];
const THEME_COLORS = { dark: "#080704", green: "#020704", light: "#f3f0e6" };

function currentTheme() {
  const theme = document.documentElement.dataset.theme;
  return theme === "light" || theme === "green" ? theme : "dark";
}

function themeLabel(theme = currentTheme()) {
  return t(theme === "light" ? "theme_paper" : theme === "green" ? "theme_green" : "theme_amber");
}

function themeIcon(theme = currentTheme()) {
  return ui.icon(theme === "light" ? "moon" : theme === "green" ? "zap" : "sun");
}

function applyTheme(theme) {
  const next = theme === "light" || theme === "green" ? theme : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem("tf-theme", next);
  } catch (_) {
    /* ignore */
  }
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute("content", THEME_COLORS[next]);
  const iconHtml = themeIcon(next).value;
  document.querySelectorAll("[data-theme-icon]").forEach((node) => {
    node.innerHTML = iconHtml;
  });
  const label = `${t("common_change_theme")} · ${themeLabel(next)}`;
  const toggle = document.getElementById("theme-toggle");
  if (toggle) {
    toggle.innerHTML = iconHtml;
    toggle.setAttribute("aria-label", label);
    toggle.setAttribute("title", label);
  }
  document.dispatchEvent(new CustomEvent("tf:theme", { detail: next }));
  return next;
}

function toggleTheme() {
  const next = THEME_ORDER[(THEME_ORDER.indexOf(currentTheme()) + 1) % THEME_ORDER.length];
  const applied = applyTheme(next);
  document
    .getElementById("theme-switch")
    ?.setAttribute("aria-checked", String(applied !== "light"));
}

/* ------------------------------------------------------------------ routing */

function parseRoute() {
  const hash = window.location.hash.replace(/^#\/?/, "");
  const [pathPart, queryPart] = hash.split("?");
  const segments = pathPart.split("/").filter(Boolean);
  const query = Object.fromEntries(new URLSearchParams(queryPart || ""));
  let name = segments[0] || "dashboard";
  if (name === "tickets" && segments[1]) name = "ticket";
  if (!["dashboard", "tickets", "ticket", "users", "settings", "profile", "companies", "privacy", "clients", "equipment"].includes(name)) {
    name = "dashboard";
  }
  return { name, segments, query };
}

function pageTitle(name) {
  return t(`nav_${name}`) || t("nav_dashboard");
}

function setActiveNav(name) {
  const key = name === "ticket" ? "tickets" : name;
  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.classList.toggle("active", link.dataset.nav === key);
    if (link.dataset.nav === key) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

function closeFlyouts() {
  document.getElementById("notif-panel")?.setAttribute("hidden", "");
  document.getElementById("user-menu")?.setAttribute("hidden", "");
  document.getElementById("notif-btn")?.setAttribute("aria-expanded", "false");
  document.getElementById("user-btn")?.setAttribute("aria-expanded", "false");
}

let routeSeq = 0;
let lastRouteName = null;

async function renderRoute() {
  if (!state.user) return;
  const route = parseRoute();
  const view = document.getElementById("view");
  if (!view) return;

  if (route.name === "users" && !isStaff()) {
    ui.toast(t("err_no_access_section"), "error");
    window.location.hash = "#/dashboard";
    return;
  }
  if (route.name === "settings" && !isAdmin()) {
    ui.toast(t("err_admin_only_settings"), "error");
    window.location.hash = "#/dashboard";
    return;
  }
  if (route.name === "companies" && !isSuperAdmin()) {
    ui.toast(t("err_superadmin_only"), "error");
    window.location.hash = "#/dashboard";
    return;
  }
  if (route.name === "clients" && !isStaff()) {
    ui.toast(t("err_no_access_section"), "error");
    window.location.hash = "#/dashboard";
    return;
  }
  if (route.name === "equipment" && !isStaff()) {
    ui.toast(t("err_no_access_section"), "error");
    window.location.hash = "#/dashboard";
    return;
  }

  const seq = ++routeSeq;
  const sameRoute = lastRouteName === route.name;
  lastRouteName = route.name;

  // Preservar foco y posición del cursor si el usuario está filtrando en la misma vista
  let savedFocus = null;
  const active = document.activeElement;
  if (sameRoute && active && view.contains(active) && active.id && active.tagName === "INPUT") {
    savedFocus = {
      id: active.id,
      start: typeof active.selectionStart === "number" ? active.selectionStart : null,
      end: typeof active.selectionEnd === "number" ? active.selectionEnd : null,
    };
  }

  // Cerrar modales huérfanos si el usuario navegó a otra ruta
  if (!sameRoute) {
    const modalRoot = document.getElementById("modal-root");
    if (modalRoot && modalRoot.childElementCount) {
      modalRoot.innerHTML = "";
      document.body.classList.remove("modal-open");
    }
  }

  setActiveNav(route.name);
  view.classList.toggle("view-wide", ["tickets", "clients", "users", "equipment"].includes(route.name));
  const workspaceName = state.company?.name || state.config?.site_name || "TicketsFix";
  document.title = `${pageTitle(route.name)} · ${workspaceName}`;
  document.getElementById("sidebar")?.classList.remove("open");
  closeFlyouts();
  if (!savedFocus) window.scrollTo({ top: 0 });

  if (!savedFocus) ui.render(view, ui.skeletonPage());

  const renderers = {
    dashboard: renderDashboard,
    tickets: renderTickets,
    ticket: renderTicket,
    users: renderUsers,
    settings: renderSettings,
    profile: renderProfile,
    companies: renderCompanies,
    privacy: renderPrivacy,
    clients: renderClients,
    equipment: renderEquipment,
  };

  try {
    const page = await renderers[route.name](route);
    if (seq !== routeSeq) return;
    ui.render(view, page.html);
    page.mount?.(view);
    if (savedFocus) {
      const target = view.querySelector(`#${CSS.escape(savedFocus.id)}`);
      if (target) {
        target.focus({ preventScroll: true });
        if (savedFocus.start !== null && typeof target.setSelectionRange === "function") {
          try {
            target.setSelectionRange(savedFocus.start, savedFocus.end ?? savedFocus.start);
          } catch (_) {
            /* inputs que no soportan selectionRange */
          }
        }
      }
    }
  } catch (error) {
    if (seq !== routeSeq) return;
    if (error?.status === 401) return;
    ui.render(
      view,
      ui.html`
        <div class="card">
          ${ui.emptyState({
            iconName: "alert",
            title: t("err_load_page"),
            message: error?.message || t("err_unexpected"),
            action: ui.html`<button class="btn btn-primary" data-retry>${t("common_retry")}</button>`,
          })}
        </div>
      `
    );
    view.querySelector("[data-retry]")?.addEventListener("click", renderRoute);
    ui.toast(error?.message || t("err_load_page"), "error");
  }
}

/* -------------------------------------------------------------------- shell */

function shellHtml() {
  const user = state.user;
  const staff = isStaff();
  const admin = isAdmin();
  const superAdmin = isSuperAdmin();
  const badges = state.meta?.badges || {};
  const unread = state.notifications.unread || 0;
  const appName = state.config?.site_name || "TicketsFix";
  const companyName = state.company?.name || appName;
  const openBadge = badges.open || 0;
  const mineBadge = badges.mine || 0;
  const unassignedBadge = badges.unassigned || 0;
  const overdueBadge = badges.overdue || 0;

  return ui.html`
    <aside class="sidebar" id="sidebar">
      <a class="brand" href="#/dashboard" aria-label="TicketsFix · makotech.ch">
        <span class="brand-mark">${ui.brandMark()}</span>
        <span class="brand-text">
          <strong id="brand-app-name">TicketsFix</strong>
          <small id="brand-company-name">${companyName.toLowerCase().includes('makotech') ? 'makotech.ch' : companyName}</small>
        </span>
      </a>

      <nav class="nav" aria-label="Main navigation">
        <p class="nav-label">${t("nav_workspace")}</p>
        <a class="nav-item" data-nav="dashboard" href="#/dashboard">
          ${ui.icon("grid")}<span>${t("nav_dashboard")}</span>
        </a>
        <a class="nav-item" data-nav="tickets" href="#/tickets">
          ${ui.icon("ticket")}<span>${t("nav_tickets")}</span>
          ${ui.raw(`<span class="nav-badge accent" data-badge="open"${openBadge ? "" : " hidden"}>${openBadge || ""}</span>`)}
        </a>
        ${staff ? ui.html`
          <a class="nav-item" data-nav="clients" href="#/clients">
            ${ui.icon("user")}<span>${t("nav_clients")}</span>
          </a>
          <a class="nav-item" data-nav="users" href="#/users">
            ${ui.icon("users")}<span>${t("nav_users")}</span>
          </a>` : ""}
        ${admin ? ui.html`
          <a class="nav-item" data-nav="settings" href="#/settings">
            ${ui.icon("settings")}<span>${t("nav_settings")}</span>
          </a>` : ""}

        <p class="nav-label">${t("nav_inboxes")}</p>
        <a class="nav-item" href="#/tickets?view=mine">
          ${ui.icon("inbox")}<span>${t("nav_mine")}</span>
          ${ui.raw(`<span class="nav-badge" data-badge="mine"${mineBadge ? "" : " hidden"}>${mineBadge || ""}</span>`)}
        </a>
        ${staff ? ui.html`
          <a class="nav-item" href="#/tickets?view=unassigned">
            ${ui.icon("layers")}<span>${t("nav_unassigned")}</span>
            ${ui.raw(`<span class="nav-badge" data-badge="unassigned"${unassignedBadge ? "" : " hidden"}>${unassignedBadge || ""}</span>`)}
          </a>
          <a class="nav-item" href="#/tickets?sla=breached">
            ${ui.icon("alert")}<span>${t("nav_overdue")}</span>
            ${ui.raw(`<span class="nav-badge danger" data-badge="overdue"${overdueBadge ? "" : " hidden"}>${overdueBadge || ""}</span>`)}
          </a>` : ""}

        ${superAdmin ? ui.html`
          <p class="nav-label">${t("nav_platform")}</p>
          <a class="nav-item" data-nav="companies" href="#/companies">
            ${ui.icon("building")}<span>${t("nav_companies")}</span>
          </a>` : ""}
      </nav>

      <div class="sidebar-footer">
        <div class="user-card">
          ${ui.avatar(user, "avatar-sm")}
          <div class="user-card-text">
            <strong>${user.name}</strong>
            <small>${ui.roleLabel(user.role)}</small>
          </div>
          <button class="icon-btn" id="logout-btn" title="${t("nav_logout")}" aria-label="${t("nav_logout")}">
            ${ui.icon("logout")}
          </button>
        </div>
        <div class="brand-credit">
          <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">by <strong>makotech.ch</strong></a>
          <span> · </span>
          <a href="#/privacy">${t("nav_privacy")}</a>
        </div>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <button class="icon-btn mobile-menu" id="mobile-menu" aria-label="${t("nav_open_menu")}">
          ${ui.icon("menu")}
        </button>
        <form class="topbar-search" id="global-search" role="search">
          ${ui.icon("search")}
          <input type="search" id="global-search-input" placeholder="${t("nav_search_placeholder")}" aria-label="${t("nav_search_aria")}">
          <kbd>↵</kbd>
        </form>
        <div class="topbar-actions">
          <label class="lang-switch" title="${t("common_change_language")}">
            ${ui.icon("globe", "icon-sm")}
            <select id="topbar-lang" aria-label="${t("common_language")}">
              ${ui.raw(langOptionsHtml(getLang(), false))}
            </select>
          </label>
          <button class="icon-btn" id="theme-toggle" aria-label="${t("common_change_theme")} · ${themeLabel()}" title="${t("common_change_theme")} · ${themeLabel()}">
            ${themeIcon()}
          </button>
          <div class="notif-wrap">
            <button class="icon-btn" id="notif-btn" aria-label="${t("notif_title")}" aria-expanded="false">
              ${ui.icon("bell")}
              ${unread ? ui.raw('<span class="dot"></span>') : ""}
            </button>
            <div class="notif-panel" id="notif-panel" hidden></div>
          </div>
          <div class="user-wrap">
            <button class="avatar-btn" id="user-btn" aria-label="${t("nav_user_menu")}" aria-expanded="false">
              ${ui.avatar(user, "avatar-sm")}
              ${ui.icon("chevron-down")}
            </button>
            <div class="dropdown" id="user-menu" hidden>
              <div class="dropdown-head">
                <strong>${user.name}</strong>
                <small>${user.email}</small>
              </div>
              <a class="dropdown-item" href="#/profile">${ui.icon("user")}${t("nav_profile")}</a>
              <a class="dropdown-item" href="#/tickets?view=mine">${ui.icon("inbox")}${t("nav_mine")}</a>
              ${admin ? ui.html`<a class="dropdown-item" href="#/settings">${ui.icon("settings")}${t("nav_settings")}</a>` : ""}
              <div class="dropdown-sep"></div>
              <button class="dropdown-item danger" id="logout-menu">${ui.icon("logout")}${t("nav_logout")}</button>
            </div>
          </div>
        </div>
      </header>

      <main class="content" id="view" tabindex="-1"></main>

      <footer class="statusbar" id="statusbar">
        <span class="status-item"><span class="status-led" aria-hidden="true"></span>${t("statusbar_online")}</span>
        <span class="status-item">${t("statusbar_open")} <b data-status-badge="open">${openBadge}</b></span>
        ${staff ? ui.html`
          <span class="status-item">${t("statusbar_unassigned")} <b data-status-badge="unassigned">${unassignedBadge}</b></span>
          <span class="status-item">${t("statusbar_overdue")} <b data-status-badge="overdue" class="${overdueBadge ? "danger" : ""}">${overdueBadge}</b></span>
        ` : ""}
        <span class="status-spacer"></span>
        <span class="status-item status-hint">
          ${ui.icon("search", "icon-sm")}<kbd data-search-kbd>Ctrl K</kbd> ${t("statusbar_search")}
        </span>
        <span class="status-item status-brand">TicketsFix · makotech.ch</span>
      </footer>
    </div>
  `;
}

function updateBadges() {
  const badges = state.meta?.badges || {};
  document.querySelectorAll("[data-badge]").forEach((node) => {
    const key = node.dataset.badge;
    if (!key) return;
    const value = badges[key] || 0;
    node.textContent = value || "";
    node.toggleAttribute("hidden", !value);
  });
  document.querySelectorAll("[data-status-badge]").forEach((node) => {
    const key = node.dataset.statusBadge;
    if (!key) return;
    const value = badges[key] || 0;
    node.textContent = String(value);
    if (key === "overdue") node.classList.toggle("danger", value > 0);
  });
}

function updateNotifIndicator() {
  const button = document.getElementById("notif-btn");
  if (!button) return;
  const unread = state.notifications.unread || 0;
  button.innerHTML = ui.html`${ui.icon("bell")}${unread ? ui.raw('<span class="dot"></span>') : ""}`.value;
  if (!document.getElementById("notif-panel").hidden) renderNotifPanel();
}

function renderNotifPanel() {
  const panel = document.getElementById("notif-panel");
  if (!panel) return;
  const { items, unread } = state.notifications;
  const rows = items.length
    ? items.map(
        (item) => ui.html`
        <button class="notif-item ${item.is_read ? "" : "unread"}" data-notif="${item.id}" data-ticket="${item.ticket_id || ""}">
          <span class="notif-dot ${item.is_read ? "read" : ""}"></span>
          <span class="notif-body">
            <p>${item.message}</p>
            <small>${item.ticket_ref ? `${item.ticket_ref} · ` : ""}${ui.fmtRelative(item.created_at)}</small>
          </span>
        </button>`
      )
    : ui.html`<div class="notif-empty">${t("notif_empty")}</div>`;

  ui.render(
    panel,
    ui.html`
      <div class="notif-head">
        <strong>${t("notif_title")} ${unread ? ui.raw(`<span class="badge st-open no-dot">${unread}</span>`) : ""}</strong>
        ${items.length ? ui.html`<button class="card-link" id="notif-read-all">${t("notif_mark_all")}</button>` : ""}
      </div>
      <div class="notif-list">${rows}</div>
    `
  );

  panel.querySelector("#notif-read-all")?.addEventListener("click", async () => {
    try {
      await apiPost("/notifications/read", { all: true });
      await loadNotifications();
      ui.toast(t("notif_marked_all"));
    } catch (error) {
      ui.toast(error.message, "error");
    }
  });

  panel.querySelectorAll("[data-notif]").forEach((node) => {
    node.addEventListener("click", async () => {
      const id = Number(node.dataset.notif);
      const ticketId = node.dataset.ticket;
      try {
        await apiPost("/notifications/read", { all: false, ids: [id] });
        state.notifications.items = state.notifications.items.map((item) =>
          item.id === id ? { ...item, is_read: true } : item
        );
        state.notifications.unread = Math.max(0, state.notifications.unread - 1);
        updateNotifIndicator();
      } catch (_) {
        /* non-blocking */
      }
      closeFlyouts();
      if (ticketId) window.location.hash = `#/tickets/${ticketId}`;
    });
  });
}

function mountShell() {
  app.className = "app-shell";
  ui.render(app, shellHtml());

  document.getElementById("theme-toggle").addEventListener("click", toggleTheme);
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || "");
  app.querySelectorAll("[data-search-kbd]").forEach((node) => {
    node.textContent = isMac ? "⌘ K" : "Ctrl K";
  });
  document.getElementById("topbar-lang")?.addEventListener("change", (event) => {
    setLang(event.target.value);
  });
  document.getElementById("logout-btn").addEventListener("click", logout);
  document.getElementById("logout-menu").addEventListener("click", logout);

  document.getElementById("notif-btn").addEventListener("click", async (event) => {
    event.stopPropagation();
    const panel = document.getElementById("notif-panel");
    const willOpen = panel.hasAttribute("hidden");
    closeFlyouts();
    if (willOpen) {
      panel.removeAttribute("hidden");
      document.getElementById("notif-btn").setAttribute("aria-expanded", "true");
      try {
        await loadNotifications();
      } catch (_) {
        /* keep panel with current data */
      }
      renderNotifPanel();
    }
  });

  document.getElementById("user-btn").addEventListener("click", (event) => {
    event.stopPropagation();
    const menu = document.getElementById("user-menu");
    const willOpen = menu.hasAttribute("hidden");
    closeFlyouts();
    if (willOpen) {
      menu.removeAttribute("hidden");
      document.getElementById("user-btn").setAttribute("aria-expanded", "true");
    }
  });

  document.getElementById("mobile-menu").addEventListener("click", (event) => {
    event.stopPropagation();
    document.getElementById("sidebar").classList.toggle("open");
  });

  document.getElementById("global-search").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = document.getElementById("global-search-input");
    const term = input.value.trim();
    if (!term) return;
    window.location.hash = `#/tickets?q=${encodeURIComponent(term)}`;
    input.value = "";
  });

  updateBadges();
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(async () => {
    if (!state.user) return;
    try {
      await loadNotifications();
    } catch (_) {
      /* silent */
    }
  }, 60_000);
}

/* -------------------------------------------------------------------- auth */

function startSession(me) {
  state.user = me.user;
  state.company = me.company || null;
  state.csrf = me.csrf_token;
  setCsrf(me.csrf_token);
  mountShell();
  if (
    !window.location.hash ||
    ["#/login", "#/register", "#/forgot", "#/join"].some((p) => window.location.hash.startsWith(p)) ||
    window.location.hash.startsWith("#/reset")
  ) {
    window.location.hash = "#/dashboard";
  }
  renderRoute();
  startPolling();
  loadMeta().catch(() => {});
  loadNotifications().catch(() => {});
}

function showLogin() {
  authView = "login";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("login_page_title")}`;
  renderLogin(app, {
    config: state.config,
    onLogin(data) {
      startSession(data);
    },
  });
}

function showRegister() {
  authView = "register";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("reg_page_title")}`;
  renderRegister(app, {
    config: state.config,
    onBack() {
      window.location.hash = "#/login";
      showLogin();
    },
  });
}

function showForgot() {
  authView = "forgot";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("forgot_page_title")}`;
  renderForgot(app, {
    config: state.config,
    onBack() {
      window.location.hash = "#/login";
      showLogin();
    },
  });
}

function showReset() {
  authView = "reset";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  const queryPart = window.location.hash.split("?")[1] || "";
  const token = new URLSearchParams(queryPart).get("token") || "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("reset_page_title")}`;
  renderReset(app, {
    config: state.config,
    token,
    onBack() {
      window.location.hash = "#/login";
      showLogin();
    },
  });
}

function showJoin() {
  authView = "join";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  const hash = window.location.hash.replace(/^#\/?/, "").split("?")[0];
  const slug = hash.split("/")[1] || "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("join_page_title")}`;
  renderJoin(app, {
    config: state.config,
    slug,
    onBack() {
      window.location.hash = "#/login";
      showLogin();
    },
  });
}

function showPrivacy() {
  authView = "privacy";
  stopPolling();
  state.user = null;
  state.company = null;
  state.meta = null;
  setCsrf("");
  app.className = "";
  document.title = `${state.config?.site_name || "TicketsFix"} · ${t("nav_privacy")}`;
  renderPublicPrivacy(app, {
    config: state.config,
    onBack() {
      window.location.hash = "#/login";
      showLogin();
    },
  });
}

function showAuthByHash() {
  if (window.location.hash.startsWith("#/register")) showRegister();
  else if (window.location.hash.startsWith("#/forgot")) showForgot();
  else if (window.location.hash.startsWith("#/reset")) showReset();
  else if (window.location.hash.startsWith("#/join/")) showJoin();
  else if (window.location.hash.startsWith("#/privacy")) showPrivacy();
  else showLogin();
}

async function logout() {
  try {
    await apiPost("/auth/logout", {});
  } catch (_) {
    /* ignore */
  }
  state.user = null;
  state.company = null;
  state.meta = null;
  state.notifications = { items: [], unread: 0 };
  setCsrf("");
  window.location.hash = "";
  showLogin();
  ui.toast(t("toast_logged_out"), "info");
}

/* ------------------------------------------------------------- global wiring */

document.querySelector(".skip-link")?.addEventListener("click", (event) => {
  event.preventDefault();
  const target = document.getElementById("view") || document.getElementById("app");
  target?.focus();
  target?.scrollIntoView({ block: "start" });
});

window.addEventListener("hashchange", () => {
  if (state.user) renderRoute();
  else showAuthByHash();
});

window.addEventListener("tf:unauthorized", () => {
  if (state.user) {
    ui.toast(t("err_session_expired"), "error");
    showLogin();
  }
});

document.addEventListener("keydown", (event) => {
  if (!state.user) return;
  const input = document.getElementById("global-search-input");
  if (!input) return;
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    input.focus();
    input.select();
  } else if (event.key === "Escape" && document.activeElement === input) {
    input.blur();
  }
});

document.addEventListener("tf:set-theme", (event) => {
  if (["dark", "green", "light"].includes(event.detail)) applyTheme(event.detail);
});

window.addEventListener("tf:meta", updateBadges);
window.addEventListener("tf:notifications", updateNotifIndicator);
window.addEventListener("tf:refresh", renderRoute);

window.addEventListener("tf:user", (event) => {
  if (!event.detail) return;
  state.user = event.detail;
  mountShell();
  renderRoute();
});

window.addEventListener("tf:settings", (event) => {
  const siteName = event.detail?.site_name;
  if (siteName && state.company) {
    state.company = { ...state.company, name: siteName };
    const el = document.getElementById("brand-company-name");
    if (el) el.textContent = siteName;
  }
});

window.addEventListener("tf:lang", () => {
  if (state.user) {
    mountShell();
    renderRoute();
  } else if (authView === "register") {
    showRegister();
  } else if (authView === "forgot") {
    showForgot();
  } else if (authView === "reset") {
    showReset();
  } else if (authView === "join") {
    showJoin();
  } else if (authView === "privacy") {
    showPrivacy();
  } else {
    showLogin();
  }
});

document.addEventListener("click", (event) => {
  if (!event.target.closest(".notif-wrap") && !event.target.closest(".user-wrap")) {
    closeFlyouts();
  }
  const sidebar = document.getElementById("sidebar");
  if (
    sidebar?.classList.contains("open") &&
    !event.target.closest("#sidebar") &&
    !event.target.closest("#mobile-menu")
  ) {
    sidebar.classList.remove("open");
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeFlyouts();
});

/* --------------------------------------------------------------------- boot */

async function boot() {
  try {
    state.config = await api("/public/config");
  } catch (_) {
    state.config = { site_name: "TicketsFix", version: "1.0.0" };
  }
  document.title = `${state.config.site_name} · ${t("login_support_sub")}`;

  try {
    const me = await api("/auth/me");
    startSession(me);
  } catch (error) {
    if (error?.status !== 401) console.error(error);
    showAuthByHash();
  }
}

boot();

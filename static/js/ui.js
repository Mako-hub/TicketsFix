/* Small DOM/formatting helpers shared by every view. */

import { getLocale, t } from "./i18n.js";

const ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ESCAPE_MAP[ch]);
}

class Safe {
  constructor(value) {
    this.value = value == null ? "" : String(value);
  }
  toString() {
    return this.value;
  }
}

export function raw(value) {
  return new Safe(value);
}

export function html(strings, ...values) {
  let out = "";
  strings.forEach((chunk, index) => {
    out += chunk;
    if (index < values.length) out += stringify(values[index]);
  });
  return new Safe(out);
}

function stringify(value) {
  if (value == null || value === false) return "";
  if (value instanceof Safe) return value.value;
  if (Array.isArray(value)) return value.map(stringify).join("");
  return escapeHtml(value);
}

export function render(target, content) {
  target.innerHTML = content instanceof Safe ? content.value : String(content ?? "");
  return target;
}

/* --------------------------------------------------------- dynamic labels */

export function statusMap() {
  return {
    open: { label: t("status_open"), cls: "st-open", dot: "var(--primary)" },
    in_progress: { label: t("status_in_progress"), cls: "st-in_progress", dot: "var(--info)" },
    waiting: { label: t("status_waiting"), cls: "st-waiting", dot: "var(--warning)" },
    resolved: { label: t("status_resolved"), cls: "st-resolved", dot: "var(--success)" },
    closed: { label: t("status_closed"), cls: "st-closed", dot: "var(--muted-2)" },
  };
}

export function priorityMap() {
  return {
    urgent: { label: t("priority_urgent"), cls: "pri-urgent", rank: 0 },
    high: { label: t("priority_high"), cls: "pri-high", rank: 1 },
    normal: { label: t("priority_normal"), cls: "pri-normal", rank: 2 },
    low: { label: t("priority_low"), cls: "pri-low", rank: 3 },
  };
}

export function sourceMap() {
  return {
    web: t("source_web"),
    email: t("source_email"),
    phone: t("source_phone"),
    chat: t("source_chat"),
  };
}

export function roleMap() {
  return {
    admin: t("role_admin"),
    agent: t("role_agent"),
    requester: t("role_requester"),
  };
}

export function slaStateMap() {
  return {
    met: t("sla_met"),
    on_track: t("sla_on_track"),
    at_risk: t("sla_at_risk"),
    breached: t("sla_breached"),
    none: t("sla_none"),
  };
}

export function statusLabel(status) {
  return (statusMap()[status] || { label: status }).label;
}

export function priorityLabel(priority) {
  return (priorityMap()[priority] || { label: priority }).label;
}

export function roleLabel(role) {
  return roleMap()[role] || role;
}

export function sourceLabel(source) {
  return sourceMap()[source] || source;
}

/* ------------------------------------------------------------------- icons */

export function icon(name, cls = "") {
  return html`<svg class="icon ${raw(cls)}" aria-hidden="true"><use href="#i-${raw(name)}"></use></svg>`;
}

export function brandMark(size = 38) {
  return raw(`<svg width="${size}" height="${size}" viewBox="0 0 512 512" aria-hidden="true">
    <defs>
      <linearGradient id="tf-logo-bg" x1="0" y1="0" x2="0.35" y2="1">
        <stop offset="0%" stop-color="#151c2c"/>
        <stop offset="100%" stop-color="#080c14"/>
      </linearGradient>
      <linearGradient id="tf-logo-amber" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#fbbf24"/>
        <stop offset="55%" stop-color="#f59e0b"/>
        <stop offset="100%" stop-color="#d97706"/>
      </linearGradient>
    </defs>
    <rect x="20" y="20" width="472" height="472" rx="112" fill="url(#tf-logo-bg)"/>
    <rect x="23" y="23" width="466" height="466" rx="109" fill="none" stroke="#28354d" stroke-width="6"/>
    <path d="M 140 120 L 372 120 Q 390 120 390 138 L 390 200 A 32 32 0 0 0 390 264 L 390 320 Q 390 338 372 338 L 140 338 Q 122 338 122 320 L 122 264 A 32 32 0 0 0 122 200 L 122 138 Q 122 120 140 120 Z" fill="url(#tf-logo-amber)"/>
    <path d="M 230 156 L 282 156 Q 288 156 288 162 L 288 296 Q 288 302 282 302 L 230 302 Q 224 302 224 296 L 224 162 Q 224 156 230 156 Z" fill="#0f172a" opacity="0.25"/>
    <rect x="236" y="348" width="136" height="54" rx="13" fill="#f8fafc"/>
  </svg>`);
}

/* ----------------------------------------------------------------- avatars */

export function initials(name) {
  if (!name) return "?";
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  const first = parts[0][0] || "";
  const second = parts.length > 1 ? parts[parts.length - 1][0] || "" : "";
  return (first + second).toUpperCase();
}

export function avatar(user, size = "") {
  if (!user) return "";
  const color = /^#[0-9a-f]{6}$/i.test(user.avatar_color || "") ? user.avatar_color : "#6366f1";
  return html`<span class="avatar ${raw(size)}" style="--av:${raw(color)}" title="${user.name || ""}">${initials(user.name)}</span>`;
}

/* ------------------------------------------------------------------ badges */

export function statusBadge(status) {
  const map = statusMap();
  const meta = map[status] || map.open;
  return html`<span class="badge ${raw(meta.cls)}">${meta.label}</span>`;
}

export function priorityBadge(priority) {
  const map = priorityMap();
  const meta = map[priority] || map.normal;
  return html`<span class="badge ${raw(meta.cls)}">${meta.label}</span>`;
}

export function roleChip(role) {
  const label =
    role === "admin"
      ? t("role_chip_admin")
      : role === "agent"
        ? t("role_chip_agent")
        : t("role_chip_requester");
  return html`<span class="role-chip ${raw(role === "requester" ? "requester" : role)}">${label}</span>`;
}

export function slaBadge(ticket) {
  const sla = ticket.sla || {};
  const closed = ["resolved", "closed"].includes(ticket.status);
  const state = closed ? (sla.resolution?.state || "none") : sla.overall || "none";
  const stateMeta = {
    met: { cls: "met", label: t("sla_met") },
    on_track: { cls: "on_track", label: t("sla_on_track") },
    at_risk: { cls: "at_risk", label: t("sla_at_risk") },
    breached: { cls: "breached", label: t("sla_breached") },
    none: { cls: "none", label: t("sla_none") },
  }[state] || { cls: "none", label: t("sla_none") };

  let label = stateMeta.label;
  if (state === "breached") {
    const candidates = [sla.response, sla.resolution]
      .filter((part) => part && part.state === "breached" && typeof part.remaining_seconds === "number")
      .map((part) => -part.remaining_seconds);
    if (candidates.length) label = t("sla_breached_dur", { dur: fmtDuration(Math.min(...candidates)) });
  } else if (state === "at_risk" || state === "on_track") {
    const candidates = [sla.resolution, sla.response]
      .filter((part) => part && typeof part.remaining_seconds === "number" && part.remaining_seconds > 0)
      .map((part) => part.remaining_seconds);
    if (candidates.length && state === "at_risk") {
      label = t("sla_remaining", { dur: fmtDuration(Math.min(...candidates)) });
    }
  }
  const iconName = state === "breached" ? "alert" : state === "met" ? "check-circle" : "clock";
  return html`<span class="sla-pill ${raw(stateMeta.cls)}">${icon(iconName)}${label}</span>`;
}

/* ------------------------------------------------------------------- dates */

let cachedLocale = "";
let dateFmt, dateTimeFmt, shortFmt, timeFmt, relFmt;

function ensureFormatters() {
  const locale = getLocale();
  if (locale === cachedLocale) return;
  cachedLocale = locale;
  dateFmt = new Intl.DateTimeFormat(locale, { day: "2-digit", month: "short", year: "numeric" });
  dateTimeFmt = new Intl.DateTimeFormat(locale, {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
  shortFmt = new Intl.DateTimeFormat(locale, { day: "2-digit", month: "short" });
  timeFmt = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" });
  relFmt = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
}

function toDate(value) {
  if (!value) return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function fmtDate(value) {
  ensureFormatters();
  const date = toDate(value);
  return date ? dateFmt.format(date) : "—";
}

export function fmtDateTime(value) {
  ensureFormatters();
  const date = toDate(value);
  return date ? dateTimeFmt.format(date) : "—";
}

export function fmtShortDate(value) {
  ensureFormatters();
  const date = toDate(value);
  return date ? shortFmt.format(date) : "—";
}

export function fmtTime(value) {
  ensureFormatters();
  const date = toDate(value);
  return date ? timeFmt.format(date) : "";
}

export function fmtRelative(value) {
  ensureFormatters();
  const date = toDate(value);
  if (!date) return "—";
  const diff = (date.getTime() - Date.now()) / 1000;
  const abs = Math.abs(diff);
  if (abs < 45) return t("common_now");
  if (abs < 3600) return relFmt.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return relFmt.format(Math.round(diff / 3600), "hour");
  if (abs < 86400 * 30) return relFmt.format(Math.round(diff / 86400), "day");
  if (abs < 86400 * 365) return relFmt.format(Math.round(diff / (86400 * 30)), "month");
  return relFmt.format(Math.round(diff / (86400 * 365)), "year");
}

export function fmtDuration(seconds) {
  if (seconds == null || Number.isNaN(Number(seconds))) return "—";
  const abs = Math.abs(Number(seconds));
  const days = Math.floor(abs / 86400);
  const hours = Math.floor((abs % 86400) / 3600);
  const minutes = Math.round((abs % 3600) / 60);
  if (days > 0) return `${days} d ${hours} h`;
  if (hours > 0) return `${hours} h ${minutes} min`;
  return `${Math.max(1, minutes)} min`;
}

export function fmtMinutes(minutes) {
  if (minutes == null) return "—";
  return fmtDuration(Number(minutes) * 60);
}

export function fmtBytes(bytes) {
  if (bytes == null) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let value = Number(bytes);
  let index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

/* ------------------------------------------------------------------ selects */

export function options(map, current, { includeEmpty = null } = {}) {
  const parts = [];
  if (includeEmpty !== null) {
    parts.push(html`<option value="">${includeEmpty}</option>`);
  }
  for (const [value, meta] of Object.entries(map)) {
    const label = typeof meta === "string" ? meta : meta.label;
    parts.push(html`<option value="${value}"${raw(value === current ? " selected" : "")}>${label}</option>`);
  }
  return html`${parts}`;
}

/* ------------------------------------------------------------------- toasts */

export function toast(message, type = "success") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const icons = { success: "check-circle", error: "alert", info: "bell" };
  const node = document.createElement("div");
  node.className = `toast ${type}`;
  node.innerHTML = html`
    ${icon(icons[type] || "bell")}
    <span class="grow">${message}</span>
    <button class="toast-close" aria-label="${t("common_close")}">${icon("close", "icon-sm")}</button>
  `.value;
  root.appendChild(node);
  const remove = () => {
    node.classList.add("out");
    setTimeout(() => node.remove(), 200);
  };
  node.querySelector(".toast-close").addEventListener("click", remove);
  setTimeout(remove, 4200);
}

/* ------------------------------------------------------------------- modals */

function focusables(root) {
  return [...root.querySelectorAll(
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter((el) => el.offsetParent !== null);
}

export function openModal({ title, subtitle = "", body, footer = null, size = "", onMount = null }) {
  const modalRoot = document.getElementById("modal-root");
  const previouslyFocused = document.activeElement;
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = html`
    <div class="modal ${raw(size)}" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <header class="modal-head">
        <div class="modal-head-text">
          <h2 class="modal-title" id="modal-title">${title}</h2>
          ${subtitle ? raw(`<p class="modal-sub">${escapeHtml(subtitle)}</p>`) : ""}
        </div>
        <button class="icon-btn" data-modal-close aria-label="${t("common_close")}">${icon("close")}</button>
      </header>
      <div class="modal-body">${body}</div>
      ${footer ? raw(`<footer class="modal-foot">${footer instanceof Safe ? footer.value : footer}</footer>`) : ""}
    </div>
  `.value;
  modalRoot.appendChild(backdrop);
  document.body.classList.add("modal-open");

  let closed = false;
  function close() {
    if (closed) return;
    closed = true;
    document.body.classList.remove("modal-open");
    document.removeEventListener("keydown", onKey);
    backdrop.remove();
    if (previouslyFocused && previouslyFocused.focus) previouslyFocused.focus();
  }

  function onKey(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "Tab") {
      const items = focusables(backdrop);
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  }

  document.addEventListener("keydown", onKey);
  backdrop.addEventListener("mousedown", (event) => {
    if (event.target === backdrop) close();
  });
  backdrop.querySelector("[data-modal-close]").addEventListener("click", close);
  onMount?.(backdrop.querySelector(".modal"), close);
  setTimeout(() => {
    const target = backdrop.querySelector("input, textarea, select, button.btn-primary") || backdrop.querySelector(".icon-btn");
    target?.focus();
  }, 30);

  return { close, root: backdrop, modal: backdrop.querySelector(".modal") };
}

export function confirmDialog({ title, message, confirmLabel = null, danger = false }) {
  const label = confirmLabel || t("common_confirm");
  return new Promise((resolve) => {
    let settled = false;
    openModal({
      title,
      body: html`<p class="text-muted" style="font-size:13.5px">${message}</p>`,
      footer: html`
        <button class="btn" data-cancel>${t("common_cancel")}</button>
        <button class="btn ${raw(danger ? "btn-danger" : "btn-primary")}" data-confirm>${label}</button>
      `,
      onMount(modal, closeModal) {
        modal.querySelector("[data-cancel]").addEventListener("click", () => {
          settled = true;
          resolve(false);
          closeModal();
        });
        modal.querySelector("[data-confirm]").addEventListener("click", () => {
          settled = true;
          resolve(true);
          closeModal();
        });
      },
    });
    const observer = new MutationObserver(() => {
      if (!document.body.contains(document.querySelector(".modal-backdrop"))) {
        if (!settled) resolve(false);
        observer.disconnect();
      }
    });
    observer.observe(document.getElementById("modal-root"), { childList: true });
  });
}

/* --------------------------------------------------------------- utilities */

export function debounce(fn, wait = 300) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  }
}

export function pageNumbers(current, total) {
  const pages = [];
  const push = (n) => pages.includes(n) || pages.push(n);
  push(1);
  for (let n = current - 1; n <= current + 1; n += 1) {
    if (n > 1 && n < total) push(n);
  }
  if (total > 1) push(total);
  const result = [];
  let previous = 0;
  for (const n of pages.sort((a, b) => a - b)) {
    if (n - previous > 1) result.push("…");
    result.push(n);
    previous = n;
  }
  return result;
}

export function emptyState({ iconName = "inbox", title, message, action = null }) {
  return html`
    <div class="empty">
      <div class="empty-art">${icon(iconName, "icon-lg")}</div>
      <h3>${title}</h3>
      <p>${message}</p>
      ${action || ""}
    </div>
  `;
}

export function skeletonPage() {
  return html`
    <div class="skeleton-page">
      <div class="skeleton" style="height:34px;width:220px"></div>
      <div class="skeleton" style="height:15px;width:340px"></div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:12px">
        <div class="skeleton" style="height:118px;border-radius:16px"></div>
        <div class="skeleton" style="height:118px;border-radius:16px"></div>
        <div class="skeleton" style="height:118px;border-radius:16px"></div>
        <div class="skeleton" style="height:118px;border-radius:16px"></div>
      </div>
      <div class="skeleton skeleton-row" style="height:300px;border-radius:16px;margin-top:6px"></div>
    </div>
  `;
}

export function prontofixUrl(rawId, ticketRef = null) {
  const digits = String(rawId || "").replace(/\D/g, "");
  if (digits.length !== 9) return "";
  const query = ticketRef ? `?ticket=${encodeURIComponent(ticketRef)}` : "";
  return `prontofix://connect/${digits}${query}`;
}

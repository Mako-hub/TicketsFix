/* Profile view. */

import { api, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";
import { state, isStaff, loadNotifications } from "../store.js";

export async function renderProfile() {
  const user = state.user;
  const dashboard = await api("/dashboard");
  const staff = isStaff();
  const unread = state.notifications.unread || 0;
  const stats = [
    { label: staff ? t("dash_kpi_open_team") : t("dash_kpi_open_personal"), value: dashboard.kpis.open, icon: "inbox" },
    { label: t("prof_resolved_30d"), value: dashboard.kpis.resolved_30d, icon: "check-circle" },
    {
      label: staff ? t("dash_kpi_overdue") : t("tk_sla_at_risk_chip"),
      value: staff ? dashboard.kpis.overdue : dashboard.kpis.at_risk,
      icon: "clock",
    },
  ];

  const currentTheme = ["light", "green"].includes(document.documentElement.dataset.theme)
    ? document.documentElement.dataset.theme
    : "dark";
  const themeChoices = [
    { id: "dark", icon: "sun", key: "theme_amber" },
    { id: "green", icon: "zap", key: "theme_green" },
    { id: "light", icon: "moon", key: "theme_paper" },
  ];

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("prof_eyebrow")}</p>
        <h1 class="page-title">${t("prof_title")}</h1>
        <p class="page-sub">${t("prof_sub")}</p>
      </div>
    </div>

    <div class="profile-grid">
      <div style="display:flex;flex-direction:column;gap:16px">
        <section class="card">
          <div class="profile-head">
            ${ui.avatar(user, "avatar-xl big-avatar")}
            <div class="grow">
              <p class="name">${user.name}</p>
              <p class="role">${user.title || ui.roleLabel(user.role)} · ${user.email}</p>
              <div class="row wrap mt-8" style="gap:6px">
                ${ui.roleChip(user.role)}
                <span class="status-dot">${t("prof_active_account")}</span>
              </div>
            </div>
            <div class="row" style="gap:6px">
              <span class="badge st-open no-dot">${t("prof_unread", { n: unread })}</span>
              <button class="icon-btn" title="${t("notif_title")}" aria-label="${t("notif_title")}" id="profile-bell">${ui.icon("bell")}</button>
            </div>
          </div>
          <div class="card-body" style="border-top:1px solid var(--border);display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px">
            ${stats.map(
              (stat) => ui.html`
                <div>
                  <div class="row gap-6" style="color:var(--muted)">
                    ${ui.icon(stat.icon, "icon-sm")}
                    <span class="text-sm">${stat.label}</span>
                  </div>
                  <p style="font-size:22px;font-weight:660;letter-spacing:-0.03em;margin-top:4px">${stat.value}</p>
                </div>
              `
            )}
          </div>
        </section>

        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("prof_personal_title")}</h2>
              <p class="card-sub">${t("prof_personal_sub")}</p>
            </div>
          </header>
          <div class="card-body">
            <form class="settings-form" id="profile-form">
              <div class="field">
                <label for="profile-name">${t("field_name")}</label>
                <input class="input" id="profile-name" maxlength="80" value="${user.name}" required>
              </div>
              <div class="field">
                <label for="profile-title">${t("field_title")}</label>
                <input class="input" id="profile-title" maxlength="100" value="${user.title || ""}" placeholder="Soporte N2">
              </div>
              <div class="field">
                <label>${t("field_email")}</label>
                <input class="input" value="${user.email}" disabled>
                <span class="hint">${t("prof_email_hint")}</span>
              </div>
              <div class="auth-error" id="profile-error" role="alert">${ui.icon("alert")}<span></span></div>
              <div><button class="btn btn-primary" type="submit">${ui.icon("check")} ${t("prof_save")}</button></div>
            </form>
          </div>
        </section>

        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("prof_security_title")}</h2>
              <p class="card-sub">${t("prof_security_sub")}</p>
            </div>
          </header>
          <div class="card-body">
            <form class="settings-form" id="password-form">
              <div class="field">
                <label for="current-password">${t("prof_cur_pass")}</label>
                <input class="input" id="current-password" type="password" autocomplete="current-password" required>
              </div>
              <div class="field">
                <label for="new-password">${t("prof_new_pass")}</label>
                <input class="input" id="new-password" type="password" minlength="8" autocomplete="new-password" required>
                <span class="hint">${t("prof_new_pass_hint")}</span>
              </div>
              <div class="field">
                <label for="confirm-password">${t("prof_confirm_pass")}</label>
                <input class="input" id="confirm-password" type="password" minlength="8" autocomplete="new-password" required>
              </div>
              <div class="auth-error" id="password-error" role="alert">${ui.icon("alert")}<span></span></div>
              <div><button class="btn btn-primary" type="submit">${ui.icon("lock")} ${t("prof_change_pass")}</button></div>
            </form>
          </div>
        </section>
      </div>

      <div style="display:flex;flex-direction:column;gap:16px">
        <section class="card">
          <header class="card-head"><h2 class="card-title">${t("prof_prefs_title")}</h2></header>
          <div class="card-body" style="display:flex;flex-direction:column;gap:14px">
            <div class="field theme-picker-field">
              <label>${t("prof_theme_title")}</label>
              <div class="theme-picker" role="radiogroup" aria-label="${t("prof_theme_title")}">
                ${themeChoices.map(
                  (choice) => ui.html`
                    <button type="button" class="theme-option ${choice.id === currentTheme ? "active" : ""}" data-theme-choice="${choice.id}" role="radio" aria-checked="${choice.id === currentTheme ? "true" : "false"}">
                      <span class="theme-swatch theme-swatch-${choice.id}">${ui.icon(choice.icon)}</span>
                      <span class="theme-option-label">${t(choice.key)}</span>
                    </button>
                  `
                )}
              </div>
              <span class="hint">${t("prof_dark_sub")}</span>
            </div>
            <div class="field" style="margin-top:0">
              <label for="profile-lang">${t("prof_lang_title")}</label>
              <select class="select" id="profile-lang">
                ${ui.raw(langOptionsHtml(getLang(), true))}
              </select>
              <span class="hint">${t("prof_lang_sub")}</span>
            </div>
            <div class="divider" style="margin:2px 0"></div>
            <button class="btn btn-block" id="refresh-notifs">${ui.icon("refresh")} ${t("prof_refresh_notifs")}</button>
            <button class="btn btn-block" id="logout-profile">${ui.icon("logout")} ${t("nav_logout")}</button>
          </div>
        </section>

        <section class="card">
          <header class="card-head"><h2 class="card-title">${t("prof_session_title")}</h2></header>
          <div class="card-body">
            <div class="list">
              <div class="row" style="justify-content:space-between;padding:4px 0">
                <span class="text-muted text-sm">${t("field_role")}</span>
                <span>${ui.roleLabel(user.role)}</span>
              </div>
              <div class="row" style="justify-content:space-between;padding:4px 0">
                <span class="text-muted text-sm">${t("prof_sessions_label")}</span>
                <span>${t("prof_this_device")}</span>
              </div>
              <div class="row" style="justify-content:space-between;padding:4px 0">
                <span class="text-muted text-sm">Cookies</span>
                <span class="badge st-resolved no-dot">HttpOnly · Lax</span>
              </div>
            </div>
            <p class="text-sm text-muted mt-12">${t("prof_session_note")}</p>
          </div>
        </section>

        <section class="card">
          <header class="card-head"><h2 class="card-title">${t("prof_shortcuts_title")}</h2></header>
          <div class="card-body" style="display:flex;flex-direction:column;gap:8px">
            <a class="btn btn-block" href="#/tickets?view=mine" style="justify-content:flex-start">${ui.icon("inbox")} ${t("nav_mine")}</a>
            <a class="btn btn-block" href="#/tickets" style="justify-content:flex-start">${ui.icon("ticket")} ${t("prof_all_tickets")}</a>
            ${staff ? ui.html`<a class="btn btn-block" href="#/users" style="justify-content:flex-start">${ui.icon("users")} ${t("nav_users")}</a>` : ""}
          </div>
        </section>
      </div>
    </div>
  `;

  return {
    html,
    mount(view) {
      view.querySelector("#profile-lang")?.addEventListener("change", (event) => {
        setLang(event.target.value);
      });

      view.querySelector("#profile-form")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = view.querySelector("#profile-error");
        error.classList.remove("show");
        try {
          const data = await apiPatch("/auth/profile", {
            name: view.querySelector("#profile-name").value.trim(),
            title: view.querySelector("#profile-title").value.trim() || null,
          });
          ui.toast(t("prof_updated"));
          window.dispatchEvent(new CustomEvent("tf:user", { detail: data.user }));
        } catch (err) {
          error.querySelector("span").textContent = err.message;
          error.classList.add("show");
        }
      });

      view.querySelector("#password-form")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = view.querySelector("#password-error");
        error.classList.remove("show");
        const current = view.querySelector("#current-password").value;
        const next = view.querySelector("#new-password").value;
        const confirm = view.querySelector("#confirm-password").value;
        if (next !== confirm) {
          error.querySelector("span").textContent = t("prof_pass_mismatch");
          error.classList.add("show");
          return;
        }
        if (next.length < 8) {
          error.querySelector("span").textContent = t("prof_pass_short");
          error.classList.add("show");
          return;
        }
        try {
          await apiPost("/auth/password", { current_password: current, new_password: next });
          ui.toast(t("prof_pass_updated"));
          event.target.reset();
        } catch (err) {
          error.querySelector("span").textContent = err.message;
          error.classList.add("show");
        }
      });

      const syncThemePicker = (theme) => {
        view.querySelectorAll("[data-theme-choice]").forEach((button) => {
          const selected = button.dataset.themeChoice === theme;
          button.classList.toggle("active", selected);
          button.setAttribute("aria-checked", String(selected));
        });
      };
      view.querySelectorAll("[data-theme-choice]").forEach((button) => {
        button.addEventListener("click", () => {
          document.dispatchEvent(new CustomEvent("tf:set-theme", { detail: button.dataset.themeChoice }));
        });
      });
      const onThemeChange = (event) => {
        if (!view.isConnected) {
          document.removeEventListener("tf:theme", onThemeChange);
          return;
        }
        syncThemePicker(event.detail);
      };
      document.addEventListener("tf:theme", onThemeChange);

      view.querySelector("#refresh-notifs")?.addEventListener("click", async () => {
        try {
          await loadNotifications();
          ui.toast(t("notif_updated"), "info");
          window.dispatchEvent(new Event("tf:refresh"));
        } catch (error) {
          ui.toast(error.message, "error");
        }
      });

      view.querySelector("#profile-bell")?.addEventListener("click", () => {
        document.getElementById("notif-btn")?.click();
      });

      view.querySelector("#logout-profile")?.addEventListener("click", () => {
        document.getElementById("logout-btn")?.click();
      });
    },
  };
}

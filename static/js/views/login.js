/* Login view — split marketing + auth card. */

import { apiPost } from "../api.js";
import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";

const DEMO_FALLBACK = [
  { role: "admin", email: "admin@ticketsfix.app", password: "Admin123!", name: "Alejandro Ruiz" },
  { role: "agent", email: "sofia@ticketsfix.app", password: "Agent123!", name: "Sofía Navarro" },
  { role: "requester", email: "cliente@ticketsfix.app", password: "Client123!", name: "Carla Méndez" },
];

export function renderLogin(root, { config, onLogin }) {
  const accounts = config?.demo_accounts?.length ? config.demo_accounts : DEMO_FALLBACK;
  const demo = config?.demo_mode !== false;
  const siteName = config?.site_name || "TicketsFix";

  ui.render(
    root,
    ui.html`
      <div class="login">
        <section class="login-brand">
          <div class="brand">
            <span class="brand-mark">${ui.brandMark(24)}</span>
            <span class="brand-text">
              <strong>${siteName}</strong>
              <small>${t("login_support_sub")}</small>
            </span>
          </div>

          <div class="login-copy">
            <h1>${t("login_hero_title_1")} <em>${t("login_hero_title_em")}</em> ${t("login_hero_title_2")}</h1>
            <p>${t("login_hero_sub")}</p>
            <ul class="login-points">
              <li><span class="tick">${ui.icon("check")}</span>${t("login_point_1")}</li>
              <li><span class="tick">${ui.icon("check")}</span>${t("login_point_2")}</li>
              <li><span class="tick">${ui.icon("check")}</span>${t("login_point_3")}</li>
            </ul>
            <p class="login-statusline"><span class="status-led" aria-hidden="true"></span>${t("login_statusline")}</p>
          </div>

          <div class="login-cards" aria-hidden="true">
            <article class="float-card">
              <div class="fc-top">
                <span class="ref">TCK-00042</span>
                <span class="badge pri-urgent no-dot">${t("priority_urgent")}</span>
              </div>
              <p>${t("login_card_1_title")}</p>
              <div class="fc-meta"><span>${t("login_card_1_meta")}</span></div>
            </article>
            <article class="float-card">
              <div class="fc-top">
                <span class="ref">TCK-00038</span>
                <span class="badge st-in_progress no-dot">${t("status_in_progress")}</span>
              </div>
              <p>${t("login_card_2_title")}</p>
              <div class="fc-meta"><span>${t("login_card_2_meta")}</span></div>
            </article>
            <article class="float-card">
              <div class="fc-top">
                <span class="ref">TCK-00035</span>
                <span class="badge st-resolved no-dot">${t("status_resolved")}</span>
              </div>
              <p>${t("login_card_3_title")}</p>
              <div class="fc-meta"><span>${t("login_card_3_meta")}</span></div>
            </article>
          </div>

          <p class="login-foot">© ${new Date().getFullYear()} ${siteName} · <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline;text-underline-offset:3px">makotech.ch</a> · ${t("login_foot")}</p>
        </section>

        <section class="login-side">
          <div class="auth-card">
            <div class="auth-top-row">
              <span class="auth-eyebrow">${ui.icon("shield", "icon-sm")}${t("login_eyebrow")}</span>
              <label class="lang-switch" title="${t("common_change_language")}">
                ${ui.icon("globe", "icon-sm")}
                <select id="auth-lang" aria-label="${t("common_language")}">
                  ${ui.raw(langOptionsHtml(getLang(), false))}
                </select>
              </label>
            </div>
            <h2>${t("login_heading")}</h2>
            <p class="auth-sub">${t("login_sub")}</p>

            <form class="auth-form" id="login-form" novalidate>
              <div class="auth-error" id="login-error" role="alert">
                ${ui.icon("alert")}<span id="login-error-text"></span>
              </div>
              <div class="field">
                <label for="login-email">${t("login_email_label")}</label>
                <div class="input-wrap">
                  ${ui.icon("mail")}
                  <input class="input" id="login-email" name="email" type="email" autocomplete="username" placeholder="${t("login_email_placeholder")}" required>
                </div>
              </div>
              <div class="field">
                <div class="field-label-row">
                  <label for="login-password">${t("login_password_label")}</label>
                  <a class="field-link" href="#/forgot" id="go-forgot">${t("login_forgot")}</a>
                </div>
                <div class="input-wrap">
                  ${ui.icon("lock")}
                  <input class="input" id="login-password" name="password" type="password" autocomplete="current-password" placeholder="••••••••" required>
                  <button type="button" class="toggle-pass" id="toggle-pass" aria-label="${t("login_show_pass")}">${ui.icon("eye")}</button>
                </div>
              </div>
              <button class="btn btn-primary btn-block" type="submit" id="login-submit">
                ${t("login_submit")}
              </button>
            </form>

            <button class="btn btn-ghost btn-block" type="button" id="resend-verify" hidden>
              ${t("login_resend_btn")}
            </button>

            <p class="auth-alt">
              ${t("login_first_time")}
              <a href="#/register" id="go-register">${t("login_create_company")}</a>
            </p>

            ${demo ? ui.html`
              <div class="demo-box">
                <div class="demo-box-head">${ui.icon("zap")}${t("login_demo_head")}</div>
                <div class="demo-accounts">
                  ${accounts.map(
                    (account) => ui.html`
                      <button type="button" class="demo-account" data-email="${account.email}" data-password="${account.password}">
                        ${ui.avatar({ name: account.name, avatar_color: account.role === "admin" ? "#8b5cf6" : account.role === "agent" ? "#0ea5e9" : "#f97316" }, "avatar-sm")}
                        <span class="grow">
                          <strong style="display:block;font-size:12.5px;font-weight:580">${account.name}</strong>
                          <span style="font-size:11px;color:var(--muted)">${account.email}</span>
                        </span>
                        <span class="role">${ui.roleLabel(account.role)}</span>
                      </button>
                    `
                  )}
                </div>
              </div>
            ` : ""}

            <p class="login-legal">${t("login_legal")}</p>
            <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a> · <a href="#/privacy">${t("nav_privacy")}</a></p>
          </div>
        </section>
      </div>
    `
  );

  const form = root.querySelector("#login-form");
  const email = root.querySelector("#login-email");
  const password = root.querySelector("#login-password");
  const submit = root.querySelector("#login-submit");
  const resend = root.querySelector("#resend-verify");
  const error = root.querySelector("#login-error");
  const errorText = root.querySelector("#login-error-text");

  root.querySelector("#auth-lang")?.addEventListener("change", (event) => {
    setLang(event.target.value);
  });

  function showError(message) {
    errorText.textContent = message;
    error.classList.add("show");
  }

  root.querySelector("#toggle-pass").addEventListener("click", (event) => {
    const button = event.currentTarget;
    const visible = password.type === "text";
    password.type = visible ? "password" : "text";
    button.innerHTML = ui.icon(visible ? "eye" : "close").value;
    button.setAttribute("aria-label", visible ? t("login_show_pass") : t("login_hide_pass"));
    password.focus();
  });

  root.querySelectorAll(".demo-account").forEach((button) => {
    button.addEventListener("click", () => {
      email.value = button.dataset.email;
      password.value = button.dataset.password;
      error.classList.remove("show");
      password.focus();
    });
  });

  [email, password].forEach((input) =>
    input.addEventListener("input", () => error.classList.remove("show"))
  );

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!email.value.trim() || !password.value) {
      showError(t("login_err_empty"));
      return;
    }
    submit.classList.add("loading");
    submit.textContent = t("login_submitting");
    try {
      const data = await apiPost("/auth/login", {
        email: email.value.trim(),
        password: password.value,
      });
      onLogin(data);
    } catch (err) {
      showError(err?.message || t("login_err_failed"));
      resend.hidden = !(err?.status === 403 && /correo|email|e-mail|confirm|conferma|bestätig/i.test(err.message || ""));
      submit.classList.remove("loading");
      submit.textContent = t("login_submit");
      password.select();
    }
  });

  resend.addEventListener("click", async () => {
    if (!email.value.trim()) {
      showError(t("login_err_email_resend"));
      return;
    }
    resend.disabled = true;
    try {
      await apiPost("/auth/resend", { email: email.value.trim() });
      ui.toast(t("login_toast_resent"), "success");
    } catch (err) {
      showError(err?.message || t("login_err_resend_failed"));
    } finally {
      resend.disabled = false;
    }
  });

  setTimeout(() => email.focus(), 60);
}

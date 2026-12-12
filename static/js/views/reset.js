/* Password recovery views: #/forgot and #/reset?token=... */

import { apiPost } from "../api.js";
import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";

function authHeader(siteName) {
  return ui.html`
    <div class="auth-top-row" style="margin-bottom:14px">
      <div class="auth-brand" style="margin-bottom:0">
        <span class="brand-mark">${ui.brandMark(20)}</span>
        <strong>${siteName}</strong>
      </div>
      <label class="lang-switch" title="${t("common_change_language")}">
        ${ui.icon("globe", "icon-sm")}
        <select id="auth-lang" aria-label="${t("common_language")}">
          ${ui.raw(langOptionsHtml(getLang(), false))}
        </select>
      </label>
    </div>
  `;
}

export function renderForgot(root, { config, onBack }) {
  const siteName = config?.site_name || "TicketsFix";

  const showForm = () => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card">
              ${authHeader(siteName)}
              <span class="auth-eyebrow">${ui.icon("lock", "icon-sm")}${t("forgot_eyebrow")}</span>
              <h2>${t("forgot_heading")}</h2>
              <p class="auth-sub">${t("forgot_sub")}</p>

              <form class="auth-form" id="forgot-form" novalidate>
                <div class="auth-error" id="forgot-error" role="alert">
                  ${ui.icon("alert")}<span id="forgot-error-text"></span>
                </div>
                <div class="field">
                  <label for="forgot-email">${t("login_email_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("mail")}
                    <input class="input" id="forgot-email" name="email" type="email" autocomplete="email" placeholder="${t("login_email_placeholder")}" required>
                  </div>
                </div>
                <button class="btn btn-primary btn-block" type="submit" id="forgot-submit">
                  ${t("forgot_submit")}
                </button>
              </form>

              <p class="auth-alt"><a href="#/login" id="back-login">${t("reg_done_back")}</a></p>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a></p>
            </div>
          </section>
        </div>
      `
    );

    const form = root.querySelector("#forgot-form");
    const email = root.querySelector("#forgot-email");
    const submit = root.querySelector("#forgot-submit");
    const error = root.querySelector("#forgot-error");
    const errorText = root.querySelector("#forgot-error-text");

    root.querySelector("#auth-lang")?.addEventListener("change", (e) => setLang(e.target.value));
    root.querySelector("#back-login")?.addEventListener("click", (e) => {
      e.preventDefault();
      onBack();
    });
    email.addEventListener("input", () => error.classList.remove("show"));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!email.value.trim() || !email.value.includes("@")) {
        errorText.textContent = t("usr_err_email");
        error.classList.add("show");
        return;
      }
      submit.classList.add("loading");
      submit.textContent = t("forgot_submitting");
      try {
        await apiPost("/auth/forgot", { email: email.value.trim() });
        showDone(email.value.trim());
      } catch (err) {
        errorText.textContent = err?.message || t("err_unexpected");
        error.classList.add("show");
        submit.classList.remove("loading");
        submit.textContent = t("forgot_submit");
      }
    });

    setTimeout(() => email.focus(), 60);
  };

  const showDone = (address) => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card auth-done">
              <div class="auth-done-icon">${ui.icon("mail")}</div>
              <h2>${t("forgot_done_title")}</h2>
              <p class="auth-sub">${t("forgot_done_sub", { email: address })}</p>
              <p class="auth-hint">${t("reg_done_hint")}</p>
              <p class="auth-alt"><a href="#/login" id="back-login">${t("reg_done_back")}</a></p>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a></p>
            </div>
          </section>
        </div>
      `
    );
    root.querySelector("#back-login")?.addEventListener("click", (e) => {
      e.preventDefault();
      onBack();
    });
  };

  showForm();
}

export function renderReset(root, { config, token, onBack }) {
  const siteName = config?.site_name || "TicketsFix";

  const showForm = () => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card">
              ${authHeader(siteName)}
              <span class="auth-eyebrow">${ui.icon("lock", "icon-sm")}${t("reset_eyebrow")}</span>
              <h2>${t("reset_heading")}</h2>
              <p class="auth-sub">${t("reset_sub")}</p>

              <form class="auth-form" id="reset-form" novalidate>
                <div class="auth-error ${token ? "" : "show"}" id="reset-error" role="alert">
                  ${ui.icon("alert")}<span id="reset-error-text">${token ? "" : t("reset_missing_token")}</span>
                </div>
                <div class="field">
                  <label for="reset-pass">${t("prof_new_pass")}</label>
                  <div class="input-wrap">
                    ${ui.icon("lock")}
                    <input class="input" id="reset-pass" name="password" type="password" autocomplete="new-password" placeholder="${t("reg_password_placeholder")}" required>
                  </div>
                </div>
                <div class="field">
                  <label for="reset-pass2">${t("prof_confirm_pass")}</label>
                  <div class="input-wrap">
                    ${ui.icon("lock")}
                    <input class="input" id="reset-pass2" name="password2" type="password" autocomplete="new-password" placeholder="••••••••" required>
                  </div>
                </div>
                <button class="btn btn-primary btn-block" type="submit" id="reset-submit"${token ? "" : " disabled"}>
                  ${t("reset_submit")}
                </button>
              </form>

              <p class="auth-alt"><a href="#/login" id="back-login">${t("reg_done_back")}</a></p>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a></p>
            </div>
          </section>
        </div>
      `
    );

    const form = root.querySelector("#reset-form");
    const pass = root.querySelector("#reset-pass");
    const pass2 = root.querySelector("#reset-pass2");
    const submit = root.querySelector("#reset-submit");
    const error = root.querySelector("#reset-error");
    const errorText = root.querySelector("#reset-error-text");

    const showError = (msg) => {
      errorText.textContent = msg;
      error.classList.add("show");
    };

    root.querySelector("#auth-lang")?.addEventListener("change", (e) => setLang(e.target.value));
    root.querySelector("#back-login")?.addEventListener("click", (e) => {
      e.preventDefault();
      onBack();
    });
    [pass, pass2].forEach((input) =>
      input.addEventListener("input", () => error.classList.remove("show"))
    );

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!token) return showError(t("reset_missing_token"));
      if (pass.value.length < 8) return showError(t("reg_err_pass_len"));
      if (pass.value !== pass2.value) return showError(t("reg_err_pass_match"));

      submit.classList.add("loading");
      submit.textContent = t("reset_submitting");
      try {
        await apiPost("/auth/reset", { token, password: pass.value });
        showDone();
      } catch (err) {
        showError(err?.message || t("err_unexpected"));
        submit.classList.remove("loading");
        submit.textContent = t("reset_submit");
      }
    });

    if (token) setTimeout(() => pass.focus(), 60);
  };

  const showDone = () => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card auth-done">
              <div class="auth-done-icon">${ui.icon("check-circle")}</div>
              <h2>${t("reset_done_title")}</h2>
              <p class="auth-sub">${t("reset_done_sub")}</p>
              <button class="btn btn-primary btn-block" type="button" id="go-login">${t("reset_go_login")}</button>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a></p>
            </div>
          </section>
        </div>
      `
    );
    root.querySelector("#go-login")?.addEventListener("click", onBack);
  };

  showForm();
}

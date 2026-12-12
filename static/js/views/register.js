/* Registro de nueva empresa con verificación de correo. */

import { apiPost } from "../api.js";
import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";

export function renderRegister(root, { config, onBack }) {
  const siteName = config?.site_name || "TicketsFix";

  const renderForm = () => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card">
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
              <span class="auth-eyebrow">${ui.icon("building", "icon-sm")}${t("reg_eyebrow")}</span>
              <h2>${t("reg_heading")}</h2>
              <p class="auth-sub">${t("reg_sub")}</p>

              <form class="auth-form" id="register-form" novalidate>
                <div class="auth-error" id="register-error" role="alert">
                  ${ui.icon("alert")}<span id="register-error-text"></span>
                </div>
                <div class="field">
                  <label for="register-company">${t("reg_company_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("building")}
                    <input class="input" id="register-company" name="company_name" type="text" autocomplete="organization" placeholder="${t("reg_company_placeholder")}" required>
                  </div>
                </div>
                <div class="field">
                  <label for="register-name">${t("reg_name_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("user")}
                    <input class="input" id="register-name" name="name" type="text" autocomplete="name" placeholder="${t("reg_name_placeholder")}" required>
                  </div>
                </div>
                <div class="field">
                  <label for="register-email">${t("reg_email_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("mail")}
                    <input class="input" id="register-email" name="email" type="email" autocomplete="email" placeholder="${t("reg_email_placeholder")}" required>
                  </div>
                </div>
                <div class="field">
                  <label for="register-password">${t("reg_password_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("lock")}
                    <input class="input" id="register-password" name="password" type="password" autocomplete="new-password" placeholder="${t("reg_password_placeholder")}" required>
                  </div>
                </div>
                <div class="field">
                  <label for="register-password2">${t("reg_password2_label")}</label>
                  <div class="input-wrap">
                    ${ui.icon("lock")}
                    <input class="input" id="register-password2" name="password2" type="password" autocomplete="new-password" placeholder="••••••••" required>
                  </div>
                </div>
                <button class="btn btn-primary btn-block" type="submit" id="register-submit">
                  ${t("reg_submit")}
                </button>
              </form>

              <p class="auth-alt">
                ${t("reg_has_account")}
                <a href="#/login" id="go-login">${t("reg_go_login")}</a>
              </p>
              <p class="login-legal">${t("reg_legal")}</p>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a> · <a href="#/privacy">${t("nav_privacy")}</a></p>
            </div>
          </section>
        </div>
      `
    );

    const form = root.querySelector("#register-form");
    const company = root.querySelector("#register-company");
    const name = root.querySelector("#register-name");
    const email = root.querySelector("#register-email");
    const password = root.querySelector("#register-password");
    const password2 = root.querySelector("#register-password2");
    const submit = root.querySelector("#register-submit");
    const error = root.querySelector("#register-error");
    const errorText = root.querySelector("#register-error-text");

    root.querySelector("#auth-lang")?.addEventListener("change", (event) => {
      setLang(event.target.value);
    });

    const showError = (message) => {
      errorText.textContent = message;
      error.classList.add("show");
    };

    [company, name, email, password, password2].forEach((input) =>
      input.addEventListener("input", () => error.classList.remove("show"))
    );

    root.querySelector("#go-login").addEventListener("click", (event) => {
      event.preventDefault();
      onBack();
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (company.value.trim().length < 2) return showError(t("reg_err_company"));
      if (name.value.trim().length < 2) return showError(t("reg_err_name"));
      if (!email.value.trim()) return showError(t("reg_err_email"));
      if (password.value.length < 8) return showError(t("reg_err_pass_len"));
      if (password.value !== password2.value) return showError(t("reg_err_pass_match"));

      submit.classList.add("loading");
      submit.textContent = t("reg_submitting");
      try {
        await apiPost("/auth/register", {
          company_name: company.value.trim(),
          name: name.value.trim(),
          email: email.value.trim(),
          password: password.value,
        });
        renderSent(email.value.trim(), company.value.trim());
      } catch (err) {
        showError(err?.message || t("reg_err_failed"));
        submit.classList.remove("loading");
        submit.textContent = t("reg_submit");
      }
    });

    setTimeout(() => company.focus(), 60);
  };

  const renderSent = (address, companyName) => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card auth-done">
              <div class="auth-done-icon">${ui.icon("mail")}</div>
              <h2>${t("reg_done_title")}</h2>
              <p class="auth-sub">
                ${t("reg_done_sub", { company: companyName, email: address })}
              </p>
              <p class="auth-hint">${t("reg_done_hint")}</p>
              <button class="btn btn-ghost btn-block" type="button" id="resend-mail">${t("reg_done_resend")}</button>
              <p class="auth-alt"><a href="#/login" id="back-login">${t("reg_done_back")}</a></p>
            </div>
          </section>
        </div>
      `
    );

    const resend = root.querySelector("#resend-mail");
    resend.addEventListener("click", async () => {
      resend.classList.add("loading");
      resend.textContent = t("reg_done_resending");
      try {
        await apiPost("/auth/resend", { email: address });
        ui.toast(t("login_toast_resent"), "success");
      } catch (err) {
        ui.toast(err?.message || t("login_err_resend_failed"), "error");
      } finally {
        resend.classList.remove("loading");
        resend.textContent = t("reg_done_resend");
      }
    });

    root.querySelector("#back-login").addEventListener("click", (event) => {
      event.preventDefault();
      onBack();
    });
  };

  renderForm();
}

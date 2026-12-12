/* Client self-registration portal for an existing company: #/join/<slug> */

import { api, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";

export async function renderJoin(root, { config, slug, onBack }) {
  const siteName = config?.site_name || "TicketsFix";

  const showErrorCard = (message) => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card auth-done">
              <div class="auth-done-icon">${ui.icon("alert")}</div>
              <h2>${siteName}</h2>
              <p class="auth-sub">${message}</p>
              <a class="btn btn-primary btn-block" href="#/login" id="back-login">${t("reg_done_back")}</a>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a> · <a href="#/privacy">${t("nav_privacy")}</a></p>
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

  let company;
  try {
    company = await api(`/public/companies/${encodeURIComponent(slug)}`);
  } catch (_) {
    showErrorCard(t("join_not_found"));
    return;
  }

  if (!company.allow_client_signup) {
    showErrorCard(t("join_closed"));
    return;
  }

  const showDone = (address) => {
    ui.render(
      root,
      ui.html`
        <div class="login login-solo">
          <section class="login-side">
            <div class="auth-card auth-done">
              <div class="auth-done-icon">${ui.icon("mail")}</div>
              <h2>${t("reg_done_title")}</h2>
              <p class="auth-sub">${t("join_done_sub", { company: company.name, email: address })}</p>
              <p class="auth-hint">${t("reg_done_hint")}</p>
              <button class="btn btn-ghost btn-block" type="button" id="resend-mail">${t("reg_done_resend")}</button>
              <p class="auth-alt"><a href="#/login" id="back-login">${t("reg_done_back")}</a></p>
              <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a> · <a href="#/privacy">${t("nav_privacy")}</a></p>
            </div>
          </section>
        </div>
      `
    );
    const resend = root.querySelector("#resend-mail");
    resend?.addEventListener("click", async () => {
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
    root.querySelector("#back-login")?.addEventListener("click", (e) => {
      e.preventDefault();
      onBack();
    });
  };

  ui.render(
    root,
    ui.html`
      <div class="login login-solo">
        <section class="login-side">
          <div class="auth-card">
            <div class="auth-top-row" style="margin-bottom:14px">
              <div class="auth-brand" style="margin-bottom:0">
                <span class="brand-mark">${ui.brandMark(20)}</span>
                <strong>${company.name}</strong>
              </div>
              <label class="lang-switch" title="${t("common_change_language")}">
                ${ui.icon("globe", "icon-sm")}
                <select id="auth-lang" aria-label="${t("common_language")}">
                  ${ui.raw(langOptionsHtml(getLang(), false))}
                </select>
              </label>
            </div>
            <span class="auth-eyebrow">${ui.icon("user", "icon-sm")}${t("join_eyebrow")}</span>
            <h2>${t("join_heading", { company: company.name })}</h2>
            <p class="auth-sub">${t("join_sub")}</p>

            <form class="auth-form" id="join-form" novalidate>
              <div class="auth-error" id="join-error" role="alert">
                ${ui.icon("alert")}<span id="join-error-text"></span>
              </div>
              <div class="field">
                <label for="join-name">${t("reg_name_label")}</label>
                <div class="input-wrap">
                  ${ui.icon("user")}
                  <input class="input" id="join-name" name="name" type="text" autocomplete="name" placeholder="${t("reg_name_placeholder")}" required>
                </div>
              </div>
              <div class="field">
                <label for="join-email">${t("reg_email_label")}</label>
                <div class="input-wrap">
                  ${ui.icon("mail")}
                  <input class="input" id="join-email" name="email" type="email" autocomplete="email" placeholder="${t("reg_email_placeholder")}" required>
                </div>
              </div>
              <div class="field">
                <label for="join-password">${t("reg_password_label")}</label>
                <div class="input-wrap">
                  ${ui.icon("lock")}
                  <input class="input" id="join-password" name="password" type="password" autocomplete="new-password" placeholder="${t("reg_password_placeholder")}" required>
                </div>
              </div>
              <div class="field">
                <label for="join-password2">${t("reg_password2_label")}</label>
                <div class="input-wrap">
                  ${ui.icon("lock")}
                  <input class="input" id="join-password2" name="password2" type="password" autocomplete="new-password" placeholder="••••••••" required>
                </div>
              </div>
              <button class="btn btn-primary btn-block" type="submit" id="join-submit">
                ${t("join_submit")}
              </button>
            </form>

            <p class="auth-alt">
              ${t("reg_has_account")}
              <a href="#/login" id="go-login">${t("reg_go_login")}</a>
            </p>
            <p class="auth-credit">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a> · <a href="#/privacy">${t("nav_privacy")}</a></p>
          </div>
        </section>
      </div>
    `
  );

  const form = root.querySelector("#join-form");
  const name = root.querySelector("#join-name");
  const email = root.querySelector("#join-email");
  const pass = root.querySelector("#join-password");
  const pass2 = root.querySelector("#join-password2");
  const submit = root.querySelector("#join-submit");
  const error = root.querySelector("#join-error");
  const errorText = root.querySelector("#join-error-text");

  const showError = (msg) => {
    errorText.textContent = msg;
    error.classList.add("show");
  };

  root.querySelector("#auth-lang")?.addEventListener("change", (e) => setLang(e.target.value));
  root.querySelector("#go-login")?.addEventListener("click", (e) => {
    e.preventDefault();
    onBack();
  });
  [name, email, pass, pass2].forEach((input) =>
    input.addEventListener("input", () => error.classList.remove("show"))
  );

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (name.value.trim().length < 2) return showError(t("reg_err_name"));
    if (!email.value.trim()) return showError(t("reg_err_email"));
    if (pass.value.length < 8) return showError(t("reg_err_pass_len"));
    if (pass.value !== pass2.value) return showError(t("reg_err_pass_match"));

    submit.classList.add("loading");
    submit.textContent = t("join_submitting");
    try {
      await apiPost(`/auth/join/${encodeURIComponent(company.slug)}`, {
        name: name.value.trim(),
        email: email.value.trim(),
        password: pass.value,
      });
      showDone(email.value.trim());
    } catch (err) {
      showError(err?.message || t("err_unexpected"));
      submit.classList.remove("loading");
      submit.textContent = t("join_submit");
    }
  });

  setTimeout(() => name.focus(), 60);
}

/* Privacy policy view (works both logged out and inside the app). */

import * as ui from "../ui.js";
import { getLang, langOptionsHtml, setLang, t } from "../i18n.js";

const SECTIONS = [
  ["priv_sec_operator_title", "priv_sec_operator_body"],
  ["priv_sec_roles_title", "priv_sec_roles_body"],
  ["priv_sec_data_title", "priv_sec_data_body"],
  ["priv_sec_infra_title", "priv_sec_infra_body"],
  ["priv_sec_cookies_title", "priv_sec_cookies_body"],
  ["priv_sec_retention_title", "priv_sec_retention_body"],
];

function policyBodyHtml() {
  return ui.html`
    <div class="privacy-sections">
      ${SECTIONS.map(
        ([titleKey, bodyKey]) => ui.html`
          <article class="privacy-item">
            <h3>${t(titleKey)}</h3>
            <p>${t(bodyKey)}</p>
          </article>
        `
      )}
    </div>
  `;
}

/* Inside authenticated shell (#/privacy). */
export async function renderPrivacy() {
  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("priv_eyebrow")}</p>
        <h1 class="page-title">${t("priv_title")}</h1>
        <p class="page-sub">${t("priv_sub")}</p>
      </div>
      <div class="page-actions">
        <a class="btn" href="#/dashboard">${ui.icon("arrow-left")} ${t("priv_back")}</a>
      </div>
    </div>

    <section class="card">
      <div class="card-body">${policyBodyHtml()}</div>
    </section>
  `;
  return { html };
}

/* Public unauthenticated view (#/privacy). */
export function renderPublicPrivacy(root, { config, onBack }) {
  const siteName = config?.site_name || "TicketsFix";
  ui.render(
    root,
    ui.html`
      <div class="login login-solo">
        <section class="login-side" style="padding-top:36px;padding-bottom:48px">
          <div class="auth-card privacy-card">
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
            <span class="auth-eyebrow">${ui.icon("shield", "icon-sm")}${t("priv_eyebrow")}</span>
            <h2>${t("priv_title")}</h2>
            <p class="auth-sub">${t("priv_sub")}</p>
            ${policyBodyHtml()}
            <div style="margin-top:24px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
              <a class="btn" href="#/login" id="back-login">${ui.icon("arrow-left")} ${t("priv_back")}</a>
              <span class="auth-credit" style="margin:0">Powered by <a href="https://makotech.ch" target="_blank" rel="noopener noreferrer">makotech.ch</a></span>
            </div>
          </div>
        </section>
      </div>
    `
  );
  root.querySelector("#auth-lang")?.addEventListener("change", (e) => setLang(e.target.value));
  root.querySelector("#back-login")?.addEventListener("click", (e) => {
    e.preventDefault();
    onBack();
  });
}

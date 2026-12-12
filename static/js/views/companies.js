/* Panel de superadmin: gestionar empresas de la plataforma. */

import { api, apiDelete, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { state } from "../store.js";

function companyRow(company, myCompanyId) {
  const isOwn = company.id === myCompanyId;
  return ui.html`
    <tr data-company="${company.id}">
      <td>
        <div class="user-cell">
          <span class="avatar" style="--av:var(--primary)">${ui.initials(company.name)}</span>
          <div style="min-width:0">
            <div class="name">
              ${company.name}
              ${isOwn ? ui.html`<span class="role-chip admin">${t("co_your_company")}</span>` : ""}
            </div>
            <div class="email">/${company.slug}</div>
          </div>
        </div>
      </td>
      <td>
        <div style="min-width:0">
          <div style="font-weight:520">${company.admin_name || "—"}</div>
          <div class="muted-text" style="font-size:12px">${company.admin_email || t("co_no_admin")}</div>
        </div>
      </td>
      <td class="nowrap">${company.users_count}</td>
      <td class="nowrap">
        <strong>${company.open_tickets}</strong>
        <span class="muted-text">/ ${company.tickets_count}</span>
      </td>
      <td>
        <span class="status-dot ${company.is_active ? "" : "off"}">
          ${company.is_active ? t("common_active_f") : t("common_suspended_f")}
        </span>
      </td>
      <td class="nowrap"><span class="muted-text">${ui.fmtRelative(company.created_at)}</span></td>
      <td class="nowrap" style="text-align:right">
        <button class="icon-btn" data-rename-company="${company.id}" title="${t("co_rename")}" aria-label="${t("co_rename")} ${company.name}">
          ${ui.icon("edit")}
        </button>
        ${!isOwn
          ? ui.html`
              ${company.is_active
                ? ui.html`<button class="icon-btn" data-suspend-company="${company.id}" title="${t("co_suspend")}" aria-label="${t("co_suspend")} ${company.name}">${ui.icon("x-circle")}</button>`
                : ui.html`<button class="icon-btn" data-activate-company="${company.id}" title="${t("co_reactivate")}" aria-label="${t("co_reactivate")} ${company.name}">${ui.icon("check-circle")}</button>`}
              <button class="icon-btn" data-delete-company="${company.id}" title="${t("co_delete")}" aria-label="${t("co_delete")} ${company.name}" style="color:var(--danger)">${ui.icon("trash")}</button>
            `
          : ""}
      </td>
    </tr>
  `;
}

function openCreateCompanyModal(onSaved) {
  const modal = ui.openModal({
    title: t("co_modal_new_title"),
    subtitle: t("co_modal_new_sub"),
    size: "modal-lg",
    body: ui.html`
      <form id="company-create-form" class="settings-form" style="max-width:none">
        <div class="field">
          <label for="co-name">${t("co_name_label")}</label>
          <input class="input" id="co-name" maxlength="80" placeholder="${t("co_name_ph")}" required>
        </div>
        <div class="field-row">
          <div class="field">
            <label for="co-admin-name">${t("co_admin_name_label")}</label>
            <input class="input" id="co-admin-name" maxlength="80" placeholder="${t("reg_name_placeholder")}" required>
          </div>
          <div class="field">
            <label for="co-admin-email">${t("co_admin_email_label")}</label>
            <input class="input" id="co-admin-email" type="email" maxlength="254" placeholder="${t("reg_email_placeholder")}" required>
          </div>
        </div>
        <div class="field">
          <label for="co-admin-pass">${t("co_admin_pass_label")}</label>
          <input class="input" id="co-admin-pass" type="password" minlength="8" maxlength="200" placeholder="${t("co_admin_pass_ph")}">
          <span class="hint">${t("co_admin_pass_hint")}</span>
        </div>
        <div class="auth-error" id="co-error" role="alert">${ui.icon("alert")}<span></span></div>
      </form>
    `,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-company">${t("co_create_btn")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#company-create-form");
      const error = root.querySelector("#co-error");
      const showError = (msg) => {
        error.querySelector("span").textContent = msg;
        error.classList.add("show");
      };
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#save-company").addEventListener("click", async () => {
        error.classList.remove("show");
        const name = form.querySelector("#co-name").value.trim();
        const adminName = form.querySelector("#co-admin-name").value.trim();
        const adminEmail = form.querySelector("#co-admin-email").value.trim();
        const adminPassword = form.querySelector("#co-admin-pass").value;

        if (name.length < 2) return showError(t("co_err_name"));
        if (adminName.length < 2) return showError(t("co_err_admin_name"));
        if (!adminEmail.includes("@")) return showError(t("usr_err_email"));
        if (adminPassword && adminPassword.length < 8) return showError(t("usr_err_pass"));

        const payload = { name, admin_name: adminName, admin_email: adminEmail };
        if (adminPassword) payload.admin_password = adminPassword;

        try {
          const result = await apiPost("/platform/companies", payload);
          modal.close();
          ui.toast(t("co_created_toast", { name }));
          onSaved?.();
          if (result.generated_password) {
            ui.openModal({
              title: t("co_creds_title"),
              subtitle: t("co_creds_sub", { name: adminName }),
              body: ui.html`
                <div class="settings-form" style="max-width:none">
                  <div class="field">
                    <label>${t("field_email")}</label>
                    <input class="input" value="${adminEmail}" readonly>
                  </div>
                  <div class="field">
                    <label>${t("co_creds_pass")}</label>
                    <input class="input" value="${result.generated_password}" readonly>
                  </div>
                </div>
              `,
              footer: ui.html`<button class="btn btn-primary" data-close>${t("common_understood")}</button>`,
              onMount(r, c) {
                r.querySelector("[data-close]").addEventListener("click", c);
              },
            });
          }
        } catch (err) {
          showError(err?.message || t("co_err_create"));
        }
      });
    },
  });
}

function openRenameModal(company, onSaved) {
  const modal = ui.openModal({
    title: t("co_rename_title"),
    subtitle: `/${company.slug}`,
    body: ui.html`
      <form id="rename-form" class="settings-form" style="max-width:none">
        <div class="field">
          <label for="rename-name">${t("field_name")}</label>
          <input class="input" id="rename-name" maxlength="80" value="${company.name}" required>
        </div>
        <div class="auth-error" id="rename-error" role="alert">${ui.icon("alert")}<span></span></div>
      </form>
    `,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-rename">${t("common_save")}</button>
    `,
    onMount(root, close) {
      const error = root.querySelector("#rename-error");
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#save-rename").addEventListener("click", async () => {
        const name = root.querySelector("#rename-name").value.trim();
        if (name.length < 2) {
          error.querySelector("span").textContent = t("set_cat_err_name");
          error.classList.add("show");
          return;
        }
        try {
          await apiPatch(`/platform/companies/${company.id}`, { name });
          modal.close();
          ui.toast(t("co_renamed_toast"));
          onSaved?.();
        } catch (err) {
          error.querySelector("span").textContent = err.message;
          error.classList.add("show");
        }
      });
    },
  });
}

export async function renderCompanies() {
  const data = await api("/platform/companies");
  const companies = data.items || [];
  const summary = data.summary || {
    companies_total: companies.length,
    companies_active: companies.filter((c) => c.is_active).length,
    users_total: 0,
    tickets_total: 0,
  };
  const myCompanyId = state.company?.id;

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("co_eyebrow")}</p>
        <h1 class="page-title">${t("co_title")}</h1>
        <p class="page-sub">${t("co_sub")}</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" id="new-company">${ui.icon("plus")} ${t("co_new")}</button>
      </div>
    </div>

    <div class="kpi-grid">
      <article class="kpi" style="--kpi-color:var(--primary)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("building")}</span></div>
        <p class="kpi-value">${summary.companies_active}</p>
        <p class="kpi-label">${t("co_kpi_active")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--info)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("layers")}</span></div>
        <p class="kpi-value">${summary.companies_total}</p>
        <p class="kpi-label">${t("co_kpi_total")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--success)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("users")}</span></div>
        <p class="kpi-value">${summary.users_total}</p>
        <p class="kpi-label">${t("co_kpi_users")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--warning)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("ticket")}</span></div>
        <p class="kpi-value">${summary.tickets_total}</p>
        <p class="kpi-label">${t("co_kpi_tickets")}</p>
      </article>
    </div>

    <section class="card table-card">
      <div class="toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="company-search" type="search" placeholder="${t("co_search")}" aria-label="${t("common_search")}">
        </div>
        <div class="toolbar-spacer"></div>
        <span class="muted-text" id="company-count">${t(companies.length === 1 ? "co_count_one" : "co_count_many", { n: companies.length })}</span>
      </div>
      <div style="overflow-x:auto">
        <table class="table">
          <thead>
            <tr>
              <th>${t("co_col_company")}</th>
              <th>${t("co_col_admin")}</th>
              <th>${t("co_col_users")}</th>
              <th>${t("co_col_tickets")}</th>
              <th>${t("co_col_status")}</th>
              <th>${t("co_col_created")}</th>
              <th style="text-align:right">${t("co_col_actions")}</th>
            </tr>
          </thead>
          <tbody>
            ${companies.map((c) => companyRow(c, myCompanyId))}
          </tbody>
        </table>
      </div>
    </section>
  `;

  return {
    html,
    mount(view) {
      const search = view.querySelector("#company-search");
      const count = view.querySelector("#company-count");

      const filter = () => {
        const term = search.value.trim().toLowerCase();
        let visible = 0;
        view.querySelectorAll("tbody tr[data-company]").forEach((row) => {
          const show = !term || row.textContent.toLowerCase().includes(term);
          row.hidden = !show;
          if (show) visible += 1;
        });
        count.textContent = t(visible === 1 ? "co_count_one" : "co_count_many", { n: visible });
      };
      search.addEventListener("input", ui.debounce(filter, 180));

      view.querySelector("#new-company")?.addEventListener("click", () => {
        openCreateCompanyModal(() => window.dispatchEvent(new Event("tf:refresh")));
      });

      view.querySelectorAll("[data-rename-company]").forEach((button) => {
        button.addEventListener("click", () => {
          const company = companies.find((c) => String(c.id) === button.dataset.renameCompany);
          openRenameModal(company, () => window.dispatchEvent(new Event("tf:refresh")));
        });
      });

      view.querySelectorAll("[data-suspend-company]").forEach((button) => {
        button.addEventListener("click", async () => {
          const company = companies.find((c) => String(c.id) === button.dataset.suspendCompany);
          const ok = await ui.confirmDialog({
            title: t("co_confirm_suspend_title"),
            message: t("co_confirm_suspend_msg", { name: company.name }),
            confirmLabel: t("co_suspend"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiPatch(`/platform/companies/${company.id}`, { is_active: false });
            ui.toast(t("co_suspended_toast", { name: company.name }));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (err) {
            ui.toast(err.message, "error");
          }
        });
      });

      view.querySelectorAll("[data-activate-company]").forEach((button) => {
        button.addEventListener("click", async () => {
          const company = companies.find((c) => String(c.id) === button.dataset.activateCompany);
          try {
            await apiPatch(`/platform/companies/${company.id}`, { is_active: true });
            ui.toast(t("co_reactivated_toast", { name: company.name }));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (err) {
            ui.toast(err.message, "error");
          }
        });
      });

      view.querySelectorAll("[data-delete-company]").forEach((button) => {
        button.addEventListener("click", async () => {
          const company = companies.find((c) => String(c.id) === button.dataset.deleteCompany);
          const ok = await ui.confirmDialog({
            title: t("co_confirm_delete_title"),
            message: t("co_confirm_delete_msg", { name: company.name }),
            confirmLabel: t("co_delete"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiDelete(`/platform/companies/${company.id}`);
            ui.toast(t("co_deleted_toast", { name: company.name }));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (err) {
            ui.toast(err.message, "error");
          }
        });
      });
    },
  };
}

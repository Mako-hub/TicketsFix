/* Clientes del técnico: personas o empresas con sus equipos y tickets.
 *
 * La empresa es el servicio técnico (puede ser una sola persona). Cada cliente
 * pertenece a esa empresa y puede tener uno o varios equipos (hardware).
 */

import { api, apiDelete, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { refreshView } from "../store.js";
// openTicketComposer dinámico

function clientLabel(item) {
  return item?.name || t("cli_unnamed");
}

export function clientSubtitle(item) {
  if (!item) return "";
  return [item.contact_name, item.phone].filter(Boolean).join(" · ");
}

/* --------------------------------------------------------------- alta / edición */

export function openClientModal({ item = null, onSaved = null } = {}) {
  const isNew = !item;
  const body = ui.html`
    <form id="client-form" class="settings-form" style="max-width:none">
      <div class="field-row">
        <div class="field">
          <label for="cli-name">${t("cli_field_name")}</label>
          <input class="input" id="cli-name" maxlength="120" value="${item?.name || ""}" placeholder="${t("cli_name_ph")}" required>
        </div>
        <div class="field">
          <label for="cli-contact">${t("cli_field_contact")}</label>
          <input class="input" id="cli-contact" maxlength="120" value="${item?.contact_name || ""}" placeholder="${t("cli_contact_ph")}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="cli-phone">${t("cli_field_phone")}</label>
          <input class="input" id="cli-phone" type="tel" maxlength="40" value="${item?.phone || ""}" placeholder="${t("cli_phone_ph")}">
        </div>
        <div class="field">
          <label for="cli-email">${t("cli_field_email")}</label>
          <input class="input" id="cli-email" type="email" maxlength="254" value="${item?.email || ""}" placeholder="${t("cli_email_ph")}">
        </div>
      </div>
      <div class="field">
        <label for="cli-address">${t("cli_field_address")}</label>
        <input class="input" id="cli-address" maxlength="200" value="${item?.address || ""}" placeholder="${t("cli_address_ph")}">
      </div>
      <div class="field">
        <label for="cli-notes">${t("cli_field_notes")}</label>
        <textarea class="textarea" id="cli-notes" rows="3" maxlength="2000" placeholder="${t("cli_notes_ph")}">${item?.notes || ""}</textarea>
      </div>
      <div class="auth-error" id="cli-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;

  const modal = ui.openModal({
    title: isNew ? t("cli_modal_new_title") : t("cli_modal_edit_title"),
    subtitle: isNew ? t("cli_modal_new_sub") : item.name,
    size: "modal-lg",
    body,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-client">${isNew ? t("cli_create_btn") : t("common_save_changes")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#client-form");
      const error = root.querySelector("#cli-error");
      const showError = (message) => {
        error.querySelector("span").textContent = message;
        error.classList.add("show");
      };
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#save-client").addEventListener("click", async () => {
        error.classList.remove("show");
        const payload = {
          name: form.querySelector("#cli-name").value.trim(),
          contact_name: form.querySelector("#cli-contact").value.trim() || null,
          phone: form.querySelector("#cli-phone").value.trim() || null,
          email: form.querySelector("#cli-email").value.trim() || null,
          address: form.querySelector("#cli-address").value.trim() || null,
          notes: form.querySelector("#cli-notes").value.trim() || null,
        };
        if (payload.name.length < 2) return showError(t("cli_err_name"));
        try {
          const result = isNew
            ? await apiPost("/clients", payload)
            : await apiPatch(`/clients/${item.id}`, payload);
          const saved = result.client || result;
          modal.close();
          ui.toast(t("cli_saved"));
          onSaved?.(saved);
        } catch (err) {
          showError(err?.message || t("err_unexpected"));
        }
      });
    },
  });
  return modal;
}

/* --------------------------------------------------------------------- ficha */

function detailRow(label, value) {
  return ui.html`
    <div class="equip-detail-row">
      <span class="equip-detail-label">${label}</span>
      <span class="equip-detail-value">${value || "—"}</span>
    </div>
  `;
}

export function openClientDetail(client, { onChanged = null } = {}) {
  const modal = ui.openModal({
    title: t("cli_detail_title"),
    subtitle: clientLabel(client),
    size: "modal-lg",
    body: ui.html`
      <div class="equip-detail-head">
        <div>
          <h3 class="equip-detail-name">${ui.escapeHtml(clientLabel(client))}</h3>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px">
            <span class="badge st-open no-dot">${t("cli_equipment_n", { n: client.equipment_count || 0 })}</span>
            <span class="badge st-waiting no-dot">${t("cli_open_tickets_n", { n: client.open_tickets || 0 })}</span>
          </div>
        </div>
      </div>
      <div class="equip-detail-grid">
        ${detailRow(t("cli_field_contact"), client.contact_name)}
        ${detailRow(t("cli_field_phone"), client.phone)}
        ${detailRow(t("cli_field_email"), client.email)}
        ${detailRow(t("cli_field_address"), client.address)}
      </div>
      ${client.notes ? ui.html`<div class="equip-detail-notes"><p class="muted-text" style="font-size:12px;margin:0 0 4px">${t("cli_field_notes")}</p><p style="margin:0;white-space:pre-wrap">${ui.escapeHtml(client.notes)}</p></div>` : ""}
      <div class="client-detail-section" id="client-detail-body">
        <p class="muted-text" style="font-size:12px">${t("common_loading")}</p>
      </div>
    `,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_close")}</button>
      <button class="btn" id="client-new-equip">${ui.icon("plus")} ${t("cli_new_equipment")}</button>
      <button class="btn" id="client-new-ticket">${ui.icon("ticket")} ${t("cli_open_ticket")}</button>
      <button class="btn btn-primary" id="client-edit">${ui.icon("edit")} ${t("common_edit")}</button>
    `,
    onMount(root, close) {
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#client-edit").addEventListener("click", () => {
        close();
        openClientModal({ item: client, onSaved: () => onChanged?.() });
      });
      root.querySelector("#client-new-ticket").addEventListener("click", async () => {
        close();
        const { openTicketComposer } = await import("./compose.js");
        openTicketComposer(null, { clientId: client.id });
      });
      root.querySelector("#client-new-equip").addEventListener("click", async () => {
        close();
        const { openEquipmentModal } = await import("./equipment.js");
        openEquipmentModal({ initial: { client_id: client.id }, onSaved: () => onChanged?.() });
      });

      const body = root.querySelector("#client-detail-body");
      api(`/clients/${client.id}`)
        .then((data) => {
          const equipment = data.equipment || [];
          const tickets = data.tickets || [];
          body.innerHTML = ui.html`
            <h4 class="client-detail-title">${t("cli_detail_equipment")}</h4>
            ${equipment.length
              ? ui.html`<ul class="client-list">
                  ${equipment.map(
                    (eq) => {
                      const pfUrl = ui.prontofixUrl(eq.prontofix_id);
                      return ui.html`
                        <li>
                          <span class="equip-tag">${eq.asset_tag || `#${eq.id}`}</span>
                          <span class="grow">${ui.escapeHtml(eq.name)}</span>
                          ${pfUrl
                            ? ui.html`<a class="btn btn-sm btn-prontofix" href="${pfUrl}" title="${t("pf_connect_title", { id: eq.prontofix_id })}">${ui.icon("zap")}${eq.prontofix_id}</a>`
                            : ""}
                          <button type="button" class="icon-btn" data-edit-client-equip="${eq.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${ui.escapeHtml(eq.name)}">${ui.icon("edit")}</button>
                        </li>`;
                    }
                  )}
                </ul>`
              : ui.html`<p class="muted-text" style="font-size:13px">${t("cli_detail_no_equipment")}</p>`}
            <h4 class="client-detail-title">${t("cli_detail_tickets")}</h4>
            ${tickets.length
              ? ui.html`<ul class="client-list">
                  ${tickets.map(
                    (ticket) => ui.html`
                      <li>
                        <a class="ref" href="#/tickets/${ticket.id}">${ui.escapeHtml(ticket.ref)}</a>
                        <span class="grow">${ui.escapeHtml(ticket.subject)}</span>
                        ${ui.statusBadge(ticket.status)}
                      </li>`
                  )}
                </ul>`
              : ui.html`<p class="muted-text" style="font-size:13px">${t("cli_detail_no_tickets")}</p>`}
          `.value;
          body.querySelectorAll("[data-edit-client-equip]").forEach((btn) => {
            btn.addEventListener("click", async () => {
              const eqId = btn.dataset.editClientEquip;
              const full = await api(`/equipment/${eqId}`).then((r) => r.equipment).catch(() => null);
              if (!full) return;
              close();
              const { openEquipmentModal } = await import("./equipment.js");
              openEquipmentModal({ item: full, onSaved: () => onChanged?.() });
            });
          });
        })
        .catch(() => {
          body.innerHTML = ui.html`<p class="muted-text" style="font-size:13px">${t("err_unexpected")}</p>`.value;
        });
    },
  });
  return modal;
}

/* --------------------------------------------------------------------- vista */

function clientRow(item) {
  return ui.html`
    <tr data-client="${item.id}">
      <td>
        <div style="min-width:0">
          <button class="equip-name-btn" data-view-client="${item.id}">${ui.escapeHtml(item.name)}</button>
          ${item.contact_name ? ui.html`<div class="muted-text" style="font-size:12px">${ui.escapeHtml(item.contact_name)}</div>` : ""}
        </div>
      </td>
      <td><span class="muted-text">${item.phone || "—"}</span></td>
      <td><span class="muted-text">${item.email || "—"}</span></td>
      <td><span class="badge st-open no-dot">${item.equipment_count || 0}</span></td>
      <td><span class="badge ${ui.raw((item.open_tickets || 0) > 0 ? "st-waiting" : "st-closed")} no-dot">${item.open_tickets || 0}</span></td>
      <td class="nowrap" style="text-align:right">
        <button class="icon-btn" data-client-ticket="${item.id}" title="${t("cli_open_ticket")}" aria-label="${t("cli_open_ticket")} ${ui.escapeHtml(item.name)}">${ui.icon("ticket")}</button>
        <button class="icon-btn" data-edit-client="${item.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${ui.escapeHtml(item.name)}">${ui.icon("edit")}</button>
        <button class="icon-btn" data-delete-client="${item.id}" title="${t("common_delete")}" aria-label="${t("common_delete")} ${ui.escapeHtml(item.name)}" style="color:var(--danger)">${ui.icon("trash")}</button>
      </td>
    </tr>
  `;
}

export async function renderClients(route) {
  const search = route.query?.q || "";
  const params = new URLSearchParams();
  if (search) params.set("q", search);

  const data = await api(`/clients${params.toString() ? `?${params.toString()}` : ""}`);
  const items = data.items || [];
  const counts = items.reduce(
    (acc, item) => {
      acc.equipment += item.equipment_count || 0;
      acc.open += item.open_tickets || 0;
      if (item.email) acc.withEmail += 1;
      return acc;
    },
    { equipment: 0, open: 0, withEmail: 0 }
  );

  const refresh = () => refreshView();
  const findItem = (id) => items.find((item) => String(item.id) === String(id));

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("nav_workspace")}</p>
        <h1 class="page-title">${t("cli_title")}</h1>
        <p class="page-sub">${t("cli_sub")}</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" id="new-client">${ui.icon("plus")} ${t("cli_new_btn")}</button>
      </div>
    </div>

    <div class="kpi-grid">
      <article class="kpi" style="--kpi-color:var(--primary)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("users")}</span></div>
        <p class="kpi-value">${items.length}</p>
        <p class="kpi-label">${t("cli_kpi_total")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--info, #0ea5e9)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("device")}</span></div>
        <p class="kpi-value">${counts.equipment}</p>
        <p class="kpi-label">${t("cli_kpi_equipment")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--warning)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("ticket")}</span></div>
        <p class="kpi-value">${counts.open}</p>
        <p class="kpi-label">${t("cli_kpi_open")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--success)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("mail")}</span></div>
        <p class="kpi-value">${counts.withEmail}</p>
        <p class="kpi-label">${t("cli_kpi_email")}</p>
      </article>
    </div>

    <section class="card table-card">
      <div class="toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="client-search" type="search" value="${search}" placeholder="${t("cli_search_ph")}" aria-label="${t("cli_search_ph")}">
        </div>
        <div class="toolbar-spacer"></div>
        <span class="muted-text" id="client-count">${t("cli_count", { n: items.length })}</span>
      </div>
      <div style="overflow-x:auto">
        ${items.length
          ? ui.html`
            <table class="table">
              <thead>
                <tr>
                  <th>${t("cli_col_name")}</th>
                  <th>${t("cli_col_phone")}</th>
                  <th>${t("cli_col_email")}</th>
                  <th>${t("cli_col_equipment")}</th>
                  <th>${t("cli_col_open")}</th>
                  <th style="text-align:right">${t("common_actions")}</th>
                </tr>
              </thead>
              <tbody>${items.map((item) => clientRow(item))}</tbody>
            </table>`
          : ui.emptyState({
              iconName: "users",
              title: t("cli_empty"),
              message: t("cli_sub"),
              action: ui.html`<button class="btn btn-primary" id="empty-new-client">${ui.icon("plus")} ${t("cli_new_btn")}</button>`,
            })}
      </div>
    </section>
  `;

  return {
    html,
    mount(view) {
      const searchInput = view.querySelector("#client-search");
      const applySearch = () => {
        const value = searchInput?.value.trim() || "";
        window.location.hash = `#/clients${value ? `?q=${encodeURIComponent(value)}` : ""}`;
      };
      searchInput?.addEventListener("input", ui.debounce(applySearch, 380));

      const openNew = () =>
        openClientModal({
          onSaved: (saved) => {
            refresh();
            if (saved?.id) openClientDetail(saved, { onChanged: refresh });
          },
        });
      view.querySelector("#new-client")?.addEventListener("click", openNew);
      view.querySelector("#empty-new-client")?.addEventListener("click", openNew);

      view.querySelectorAll("[data-view-client]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = findItem(btn.dataset.viewClient);
          if (item) openClientDetail(item, { onChanged: refresh });
        });
      });
      view.querySelectorAll("[data-edit-client]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = findItem(btn.dataset.editClient);
          if (item) openClientModal({ item, onSaved: refresh });
        });
      });
      view.querySelectorAll("[data-client-ticket]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = findItem(btn.dataset.clientTicket);
          if (!item) return;
          const { openTicketComposer } = await import("./compose.js");
          openTicketComposer(null, { clientId: item.id });
        });
      });
      view.querySelectorAll("[data-delete-client]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = findItem(btn.dataset.deleteClient);
          if (!item) return;
          const ok = await ui.confirmDialog({
            title: t("common_delete"),
            message: t("cli_confirm_delete", { name: item.name }),
            confirmLabel: t("common_delete"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiDelete(`/clients/${item.id}`);
            ui.toast(t("cli_deleted"));
            refresh();
          } catch (err) {
            ui.toast(err?.message || t("err_unexpected"), "error");
          }
        });
      });
    },
  };
}

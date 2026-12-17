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
          <h3 class="equip-detail-name">${clientLabel(client)}</h3>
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
      ${client.notes ? ui.html`<div class="equip-detail-notes"><p class="muted-text" style="font-size:12px;margin:0 0 4px">${t("cli_field_notes")}</p><p style="margin:0;white-space:pre-wrap">${client.notes}</p></div>` : ""}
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
                          <span class="grow">${eq.name}</span>
                          ${pfUrl
                            ? ui.html`<a class="btn btn-sm btn-prontofix" href="${pfUrl}" title="${t("pf_connect_title", { id: eq.prontofix_id })}">${ui.icon("zap")}${eq.prontofix_id}</a>`
                            : ""}
                          <button type="button" class="icon-btn" data-edit-client-equip="${eq.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${eq.name}">${ui.icon("edit")}</button>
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
                        <a class="ref" href="#/tickets/${ticket.id}">${ticket.ref}</a>
                        <span class="grow">${ticket.subject}</span>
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
  const eqCount = item.equipment_count || 0;
  const openCount = item.open_tickets || 0;
  return ui.html`
    <tr class="clickable" data-client="${item.id}" data-open="${openCount}" data-has-email="${item.email ? "1" : "0"}" tabindex="0">
      <td class="sc-name" title="${item.name}">
        <span class="s-name">${item.name}</span>
      </td>
      <td class="sc-contact" title="${item.contact_name || ""}">${item.contact_name || "—"}</td>
      <td class="sc-phone s-mono" title="${item.phone || ""}">${item.phone || "—"}</td>
      <td class="sc-email s-mono" title="${item.email || ""}">${item.email || "—"}</td>
      <td class="sc-equip"><span class="s-num ${eqCount ? "is-accent" : "is-zero"}">${eqCount}</span></td>
      <td class="sc-open"><span class="s-num ${openCount ? "is-hot" : "is-zero"}">${openCount}</span></td>
      <td class="sc-actions">
        <span class="s-actions">
          <button type="button" class="s-act-btn" data-client-ticket="${item.id}" title="${t("cli_open_ticket")}" aria-label="${t("cli_open_ticket")} ${item.name}">${ui.icon("ticket")}</button>
          <button type="button" class="s-act-btn" data-edit-client="${item.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${item.name}">${ui.icon("edit")}</button>
          <button type="button" class="s-act-btn danger" data-delete-client="${item.id}" title="${t("common_delete")}" aria-label="${t("common_delete")} ${item.name}">${ui.icon("trash")}</button>
        </span>
      </td>
    </tr>
  `;
}

export async function renderClients(route) {
  const search = route.query?.q || "";
  const quick = route.query?.filter || "";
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

  const visibleItems = items.filter((item) => {
    if (quick === "open") return (item.open_tickets || 0) > 0;
    if (quick === "email") return Boolean(item.email);
    if (quick === "equipment") return (item.equipment_count || 0) > 0;
    return true;
  });

  const refresh = () => refreshView();
  const findItem = (id) => items.find((item) => String(item.id) === String(id));
  const setQuick = (next) => {
    const p = new URLSearchParams();
    if (search) p.set("q", search);
    if (next && next !== quick) p.set("filter", next);
    const qs = p.toString();
    window.location.hash = `#/clients${qs ? `?${qs}` : ""}`;
  };

  const html = ui.html`
    <div class="sheet-head">
      <div class="sheet-title-wrap">
        <h1 class="sheet-title">${t("cli_title")}</h1>
        <span class="sheet-count" id="client-count">${t("cli_count", { n: visibleItems.length })}</span>
      </div>
      <div class="sheet-actions">
        <button class="btn btn-primary btn-sm" id="new-client">${ui.icon("plus")} ${t("cli_new_btn")}</button>
      </div>
    </div>

    <section class="tracker-strip tracker-strip-4" aria-label="${t("dash_kpis_aria")}">
      <button type="button" class="tracker-cell st-open ${!quick ? "active" : ""}" data-cli-filter="">
        <span class="tracker-num">${items.length}</span>
        <span class="tracker-lbl">${t("cli_kpi_total")}</span>
      </button>
      <button type="button" class="tracker-cell st-info ${quick === "equipment" ? "active" : ""}" data-cli-filter="equipment">
        <span class="tracker-num">${counts.equipment}</span>
        <span class="tracker-lbl">${t("cli_kpi_equipment")}</span>
      </button>
      <button type="button" class="tracker-cell st-waiting ${quick === "open" ? "active" : ""}" data-cli-filter="open">
        <span class="tracker-num">${counts.open}</span>
        <span class="tracker-lbl">${t("cli_kpi_open")}</span>
      </button>
      <button type="button" class="tracker-cell st-resolved ${quick === "email" ? "active" : ""}" data-cli-filter="email">
        <span class="tracker-num">${counts.withEmail}</span>
        <span class="tracker-lbl">${t("cli_kpi_email")}</span>
      </button>
    </section>

    <section class="card sheet-card">
      <div class="sheet-toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="client-search" type="search" value="${search}" placeholder="${t("cli_search_ph")}" aria-label="${t("cli_search_ph")}">
        </div>
        <button class="icon-btn sheet-reset" id="clear-clients" title="${t("tk_clear_filters")}" aria-label="${t("tk_clear_filters")}"${search || quick ? "" : " disabled"}>
          ${ui.icon("refresh")}
        </button>
        <span class="sheet-tb-count">${t("cli_count", { n: visibleItems.length })}</span>
      </div>
      <div class="sheet-wrap">
        ${visibleItems.length
          ? ui.html`
            <table class="sheet-table sheet-clients">
              <thead>
                <tr>
                  <th class="sc-name">${t("cli_col_name")}</th>
                  <th class="sc-contact">${t("cli_field_contact")}</th>
                  <th class="sc-phone">${t("cli_col_phone")}</th>
                  <th class="sc-email">${t("cli_col_email")}</th>
                  <th class="sc-equip">${t("cli_col_equipment")}</th>
                  <th class="sc-open">${t("cli_col_open")}</th>
                  <th class="sc-actions">${t("common_actions")}</th>
                </tr>
              </thead>
              <tbody>${visibleItems.map((item) => clientRow(item))}</tbody>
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
        const p = new URLSearchParams();
        if (value) p.set("q", value);
        if (quick) p.set("filter", quick);
        const qs = p.toString();
        window.location.hash = `#/clients${qs ? `?${qs}` : ""}`;
      };
      searchInput?.addEventListener("input", ui.debounce(applySearch, 380));

      view.querySelectorAll("[data-cli-filter]").forEach((btn) => {
        btn.addEventListener("click", () => setQuick(btn.dataset.cliFilter || ""));
      });
      view.querySelector("#clear-clients")?.addEventListener("click", () => {
        window.location.hash = "#/clients";
      });

      const openNew = () =>
        openClientModal({
          onSaved: (saved) => {
            refresh();
            if (saved?.id) openClientDetail(saved, { onChanged: refresh });
          },
        });
      view.querySelector("#new-client")?.addEventListener("click", openNew);
      view.querySelector("#empty-new-client")?.addEventListener("click", openNew);

      view.querySelectorAll("tr[data-client]").forEach((row) => {
        row.addEventListener("click", (event) => {
          if (event.target.closest("button, a")) return;
          const item = findItem(row.dataset.client);
          if (item) openClientDetail(item, { onChanged: refresh });
        });
        row.addEventListener("keydown", (event) => {
          if (event.target.closest("button, a")) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            const item = findItem(row.dataset.client);
            if (item) openClientDetail(item, { onChanged: refresh });
          }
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

/* Equipos de los clientes (hardware que el técnico repara o mantiene).
 *
 * Un equipo pertenece a un cliente de la empresa: monitor, impresora, escáner,
 * portátil, servidor… El lector de códigos (cámara o pistola USB) busca por
 * etiqueta, número de serie o código de barras y sugiere datos de bases
 * abiertas cuando el código no está registrado.
 */

import { api, apiDelete, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { isAdmin, refreshView } from "../store.js";
import {
  cameraSupported,
  listenHardwareScanner,
  openScanner,
  qrSvg,
  scanUrl,
} from "../scanner.js";
// openClientModal dinámico si se requiere
// openTicketComposer se importa dinamicamente

const EAN_RE = /^\d{8,14}$/;

export const EQUIPMENT_KINDS = [
  "laptop", "desktop", "printer", "scanner", "monitor", "server", "network", "phone", "other",
];

function kindMap() {
  const map = {
    laptop: t("equip_kind_laptop"),
    desktop: t("equip_kind_desktop"),
    printer: t("equip_kind_printer"),
    scanner: t("equip_kind_scanner"),
    monitor: t("equip_kind_monitor"),
    server: t("equip_kind_server"),
    network: t("equip_kind_network"),
    phone: t("equip_kind_phone"),
    other: t("equip_kind_other"),
  };
  return map;
}

function statusMeta() {
  return {
    active: { label: t("equip_status_active"), cls: "st-resolved" },
    in_repair: { label: t("equip_status_in_repair"), cls: "st-waiting" },
    lost: { label: t("equip_status_lost"), cls: "pri-urgent" },
    retired: { label: t("equip_status_retired"), cls: "st-closed" },
  };
}

function statusBadge(status) {
  const meta = statusMeta()[status] || { label: status, cls: "st-closed" };
  return ui.html`<span class="badge ${ui.raw(meta.cls)}">${meta.label}</span>`;
}

function tagChip(tag) {
  if (!tag) return "";
  return ui.html`<span class="equip-tag" title="${t("equip_col_tag")}">${tag}</span>`;
}

function kindLabel(kind) {
  const km = kindMap(); return km[kind] || kind || "—";
}

function brandModel(item) {
  const text = [item.brand, item.model].filter(Boolean).join(" ");
  return text || "—";
}

function clientCell(item) {
  if (!item.client_name) return ui.html`<span class="muted-text">${t("cli_unassigned")}</span>`;
  return ui.html`
    <div style="min-width:0">
      <div style="font-weight:520">${item.client_name}</div>
      ${item.client_phone ? ui.html`<div class="muted-text" style="font-size:12px">${item.client_phone}</div>` : ""}
    </div>
  `;
}

function equipRow(item) {
  const st = statusMeta()[item.status] || { label: item.status, cls: "st-closed" };
  const tickets = item.tickets_count || 0;
  return ui.html`
    <tr class="clickable" data-equip="${item.id}" data-status="${item.status}" tabindex="0">
      <td class="sc-name" title="${item.name}${item.serial_number ? ` · ${item.serial_number}` : ""}">
        <span class="s-name">${item.name}</span>
        ${item.asset_tag ? ui.html` <span class="s-mono">${item.asset_tag}</span>` : ""}
      </td>
      <td class="sc-client" title="${item.client_name || ""}">${item.client_name || ui.html`<span class="muted-text">${t("cli_unassigned")}</span>`}</td>
      <td class="sc-kind s-mono">${kindLabel(item.kind)}</td>
      <td class="sc-brand" title="${brandModel(item)}">${brandModel(item)}</td>
      <td class="sc-status"><span class="s-tag ${ui.raw(st.cls)}">${st.label}</span></td>
      <td class="sc-tickets"><span class="s-num ${tickets ? "is-accent" : "is-zero"}">${tickets}</span></td>
      <td class="sc-actions">
        <span class="s-actions">
          <button type="button" class="s-act-btn" data-label-equip="${item.id}" title="${t("equip_label_btn")}" aria-label="${t("equip_label_btn")} ${item.name}">${ui.icon("qr")}</button>
          <button type="button" class="s-act-btn" data-edit-equip="${item.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${item.name}">${ui.icon("edit")}</button>
          ${isAdmin() ? ui.html`
            <button type="button" class="s-act-btn danger" data-delete-equip="${item.id}" title="${t("common_delete")}" aria-label="${t("common_delete")} ${item.name}">${ui.icon("trash")}</button>` : ""}
        </span>
      </td>
    </tr>
  `;
}

/* ------------------------------------------------------------------ etiquetas */

function labelCard(item) {
  const code = item.asset_tag || `ID-${item.id}`;
  return ui.html`
    <div class="label-card">
      <div class="label-qr">${ui.raw(qrSvg(scanUrl(code), { cellSize: 4, margin: 1 }))}</div>
      <div class="label-meta">
        <span class="equip-tag">${code}</span>
        <strong>${item.name}</strong>
        ${item.client_name ? ui.html`<small>${item.client_name}</small>` : ""}
        ${item.serial_number ? ui.html`<small>${item.serial_number}</small>` : ""}
      </div>
    </div>
  `;
}

function printLabels(items) {
  if (!items.length) return;
  const win = window.open("", "_blank", "width=900,height=720");
  if (!win) {
    ui.toast(t("equip_print_blocked"), "error");
    return;
  }
  const cards = items
    .map((item) => {
      const raw = item.asset_tag || `ID-${item.id}`;
      const code = ui.escapeHtml(raw);
      return `<div class="label">
        <div class="qr">${qrSvg(scanUrl(raw), { cellSize: 4, margin: 1 })}</div>
        <div class="meta">
          <div class="tag">${code}</div>
          <div class="name">${ui.escapeHtml(item.name)}</div>
          ${item.client_name ? `<div class="serial">${ui.escapeHtml(item.client_name)}</div>` : ""}
          ${item.serial_number ? `<div class="serial">${ui.escapeHtml(item.serial_number)}</div>` : ""}
        </div>
      </div>`;
    })
    .join("");
  win.document.write(`<!doctype html><html><head><meta charset="utf-8">
    <title>${t("equip_label_title")} · TicketsFix</title>
    <style>
      *{box-sizing:border-box}
      body{font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;padding:14mm}
      .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8mm}
      .label{display:flex;gap:4mm;align-items:center;border:1px solid #d9d9e3;border-radius:4mm;padding:4mm;break-inside:avoid}
      .qr svg{display:block;width:26mm;height:26mm}
      .tag{font:600 9pt ui-monospace,monospace;letter-spacing:.06em;color:#4b4b63}
      .name{font-size:11pt;font-weight:650;line-height:1.25;margin-top:1mm}
      .serial{font-size:8.5pt;color:#6b6b80;margin-top:.8mm}
      @media print{body{padding:8mm}.grid{gap:6mm}}
    </style></head><body><div class="grid">${cards}</div></body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => win.print(), 400);
}

function openLabelModal(item) {
  ui.openModal({
    title: t("equip_label_title"),
    subtitle: item.name,
    size: "modal-sm",
    body: ui.html`
      <div class="label-preview">${labelCard(item)}</div>
      <p class="hint" style="margin-top:12px">${t("equip_label_hint")}</p>
    `,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="print-label">${ui.icon("print")} ${t("equip_print")}</button>
    `,
    onMount(root, close) {
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#print-label").addEventListener("click", () => printLabels([item]));
    },
  });
}

/* --------------------------------------------------------------- ficha equipo */

function detailRow(label, value) {
  return ui.html`
    <div class="equip-detail-row">
      <span class="equip-detail-label">${label}</span>
      <span class="equip-detail-value">${value || "—"}</span>
    </div>
  `;
}

function openEquipDetail(item, { onChanged }) {
  const modal = ui.openModal({
    title: t("equip_detail_title"),
    subtitle: item.name,
    size: "modal-lg",
    body: ui.html`
      <div class="equip-detail-head">
        <div>
          <h3 class="equip-detail-name">${item.name}</h3>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px">
            ${tagChip(item.asset_tag)}
            ${statusBadge(item.status)}
            <span class="muted-text" style="font-size:12px">${t("equip_tickets_open", { n: item.tickets_count || 0 })}</span>
          </div>
        </div>
      </div>
      <div class="equip-detail-grid">
        ${detailRow(t("equip_col_client"), item.client_name)}
        ${detailRow(t("equip_col_kind"), kindLabel(item.kind))}
        ${detailRow(t("equip_field_brand"), item.brand)}
        ${detailRow(t("equip_field_model"), item.model)}
        ${detailRow(t("equip_field_serial"), item.serial_number)}
        ${detailRow(t("equip_field_barcode"), item.barcode)}
        ${detailRow(t("equip_col_purchase"), item.purchase_date ? ui.fmtDate(item.purchase_date) : null)}
        ${detailRow(t("equip_col_warranty"), item.warranty_until ? ui.fmtDate(item.warranty_until) : null)}
      </div>
      ${item.client_name ? ui.html`
        <div class="equip-detail-notes">
          <p class="muted-text" style="font-size:12px;margin:0 0 4px">${t("equip_col_client")}</p>
          <p style="margin:0">${item.client_name}${item.client_phone ? ` · ${item.client_phone}` : ""}</p>
        </div>` : ""}
      ${item.notes ? ui.html`<div class="equip-detail-notes"><p class="muted-text" style="font-size:12px;margin:0 0 4px">${t("equip_field_notes")}</p><p style="margin:0;white-space:pre-wrap">${item.notes}</p></div>` : ""}
    `,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_close")}</button>
      <button class="btn" id="detail-label">${ui.icon("qr")} ${t("equip_label_btn")}</button>
      <button class="btn" id="detail-ticket">${ui.icon("ticket")} ${t("equip_open_ticket")}</button>
      <button class="btn btn-primary" id="detail-edit">${ui.icon("edit")} ${t("common_edit")}</button>
    `,
    onMount(root, close) {
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#detail-label").addEventListener("click", () => {
        close();
        openLabelModal(item);
      });
      root.querySelector("#detail-ticket").addEventListener("click", async () => {
        close();
        const { openTicketComposer } = await import("./compose.js");
        openTicketComposer(null, {
          clientId: item.client_id,
          equipmentId: item.id,
          subject: `${item.name}${item.asset_tag ? ` (${item.asset_tag})` : ""}`,
        });
      });
      root.querySelector("#detail-edit").addEventListener("click", () => {
        close();
        openEquipmentModal({ item, onSaved: onChanged });
      });
    },
  });
  return modal;
}

/* ------------------------------------------------------------- alta / edición */

function equipForm(item, clients, lockClient = false) {
  const currentStatus = item?.status || "active";
  const currentClient = item?.client_id ? String(item.client_id) : "";
  const currentKind = item?.kind || "";
  return ui.html`
    <form id="equip-form" class="settings-form" style="max-width:none">
      <div class="field-row">
        <div class="field">
          <label for="equip-client">${t("equip_field_client")}</label>
          <select class="select" id="equip-client" required${lockClient ? " disabled" : ""}>
            <option value="">${t("equip_client_ph")}</option>
            ${clients.map(
              (client) => ui.html`<option value="${client.id}"${ui.raw(String(client.id) === currentClient ? " selected" : "")}>${client.name}</option>`
            )}
          </select>
          <span class="hint">${t("equip_client_hint")}</span>
        </div>
        <div class="field">
          <label for="equip-kind">${t("equip_field_kind")}</label>
          <select class="select" id="equip-kind">
            <option value="">${t("equip_kind_none")}</option>
            ${ui.options(kindMap(), currentKind)}
          </select>
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-brand">${t("equip_field_brand")}</label>
          <input class="input" id="equip-brand" maxlength="60" value="${item?.brand || ""}" placeholder="${t("equip_brand_ph")}">
        </div>
        <div class="field">
          <label for="equip-model">${t("equip_field_model")}</label>
          <input class="input" id="equip-model" maxlength="60" value="${item?.model || ""}" placeholder="${t("equip_model_ph")}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-name">${t("equip_field_name")}</label>
          <input class="input" id="equip-name" maxlength="100" value="${item?.name || ""}" placeholder="${t("equip_name_ph")}">
        </div>
        <div class="field">
          <label for="equip-tag">${t("equip_field_tag")}</label>
          <input class="input" id="equip-tag" maxlength="40" value="${item?.asset_tag || ""}" placeholder="${t("equip_tag_ph")}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-serial">${t("equip_field_serial")}</label>
          <div class="scan-field">
            <input class="input" id="equip-serial" type="text" maxlength="100" value="${item?.serial_number || ""}" placeholder="${t("equip_serial_ph")}">
            <button type="button" class="btn btn-icon-scan" id="scan-serial" title="${t("equip_scan_btn")}" aria-label="${t("equip_scan_btn")}">${ui.icon("camera")}</button>
          </div>
        </div>
        <div class="field">
          <label for="equip-barcode">${t("equip_field_barcode")}</label>
          <input class="input" id="equip-barcode" type="text" maxlength="40" value="${item?.barcode || ""}" placeholder="${t("equip_barcode_ph")}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-status">${t("equip_field_status")}</label>
          <select class="select" id="equip-status">
            ${ui.options(statusMeta(), currentStatus)}
          </select>
        </div>
        <div class="field">
          <label for="equip-purchase">${t("equip_field_purchase")}</label>
          <input class="input" id="equip-purchase" type="date" value="${item?.purchase_date || ""}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-prontofix">${t("equip_field_prontofix")}</label>
          <input class="input mono" id="equip-prontofix" type="text" inputmode="numeric" maxlength="11" value="${item?.prontofix_id || ""}" placeholder="${t("equip_prontofix_ph")}">
          <span class="hint">${t("equip_prontofix_hint")}</span>
        </div>
        <div class="field">
          <label for="equip-warranty">${t("equip_field_warranty")}</label>
          <input class="input" id="equip-warranty" type="date" value="${item?.warranty_until || ""}">
        </div>
      </div>
      <div class="field">
        <label for="equip-notes">${t("equip_field_notes")}</label>
        <textarea class="textarea" id="equip-notes" rows="3" maxlength="1000" placeholder="${t("equip_notes_ph")}">${item?.notes || ""}</textarea>
      </div>
      <div class="auth-error" id="equip-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;
}

export async function openEquipmentModal({
  item = null,
  initial = null,
  clients = null,
  lockClient = false,
  notice = null,
  onSaved = null,
} = {}) {
  const isNew = !item;
  const seed = item || initial || null;
  const clientList = clients || (await api("/clients").then((data) => data.items || []).catch(() => []));
  const suggested = notice?.suggestion;
  const body = ui.html`
    ${notice ? ui.html`<div class="equip-notice" role="status">
      <p>${notice.message}</p>
      ${suggested
        ? ui.html`<p class="equip-notice-suggest"><strong>${ui.escapeHtml(suggested.name)}</strong>${
            suggested.brand ? ui.html` · <span>${ui.escapeHtml(suggested.brand)}</span>` : ""
          }</p>`
        : ""}
      ${notice.code ? ui.html`<div class="equip-notice-actions">
        <code class="equip-notice-code">${ui.escapeHtml(notice.code)}</code>
        <button type="button" class="btn btn-sm" id="notice-web">${ui.icon("globe")} ${t("equip_lookup_web")}</button>
      </div>` : ""}
    </div>` : ""}
    ${equipForm(seed, clientList, lockClient)}
  `;

  const modal = ui.openModal({
    title: isNew ? t("equip_modal_new_title") : t("equip_modal_edit_title"),
    subtitle: isNew ? t("equip_modal_new_sub") : item.name,
    size: "modal-lg",
    body,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-equip">${isNew ? t("equip_create_btn") : t("common_save_changes")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#equip-form");
      const error = root.querySelector("#equip-error");
      const tagInput = form.querySelector("#equip-tag");
      const nameInput = form.querySelector("#equip-name");
      const serialInput = form.querySelector("#equip-serial");
      const barcodeInput = form.querySelector("#equip-barcode");

      const showError = (msg) => {
        error.querySelector("span").textContent = msg;
        error.classList.add("show");
      };

      const applyCode = (code) => {
        if (!code) return;
        if (EAN_RE.test(code) && !barcodeInput.value.trim()) barcodeInput.value = code;
        else serialInput.value = code;
      };

      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#notice-web")?.addEventListener("click", () => {
        window.open(
          `https://duckduckgo.com/?q=${encodeURIComponent(notice.code)}`,
          "_blank",
          "noopener,noreferrer"
        );
      });

      root.querySelector("#scan-serial")?.addEventListener("click", async () => {
        const code = await openScanner();
        if (!code) return;
        applyCode(code);
        if (tagInput && !tagInput.value.trim() && /^EQ-/i.test(code)) tagInput.value = code.toUpperCase();
      });

      root.querySelector("#save-equip").addEventListener("click", async () => {
        error.classList.remove("show");
        const payload = {
          client_id: form.querySelector("#equip-client").value
            ? Number(form.querySelector("#equip-client").value)
            : null,
          kind: form.querySelector("#equip-kind").value || null,
          brand: form.querySelector("#equip-brand").value.trim() || null,
          model: form.querySelector("#equip-model").value.trim() || null,
          name: nameInput.value.trim() || null,
          asset_tag: tagInput.value.trim() || null,
          serial_number: serialInput.value.trim() || null,
          barcode: barcodeInput.value.trim() || null,
          prontofix_id: form.querySelector("#equip-prontofix")?.value.trim() || null,
          status: form.querySelector("#equip-status").value,
          purchase_date: form.querySelector("#equip-purchase").value || null,
          warranty_until: form.querySelector("#equip-warranty").value || null,
          notes: form.querySelector("#equip-notes").value.trim() || null,
        };
        if (!payload.client_id) return showError(t("equip_client_required"));
        if (!(payload.name || payload.brand || payload.model || payload.kind)) {
          return showError(t("equip_label_required"));
        }
        try {
          const result = isNew
            ? await apiPost("/equipment", payload)
            : await apiPatch(`/equipment/${item.id}`, payload);
          modal.close();
          ui.toast(t("td_changes_saved"));
          onSaved?.(result.equipment || result);
        } catch (err) {
          showError(err?.message || t("err_unexpected"));
        }
      });
    },
  });
  return modal;
}

/* --------------------------------------------------------------------- vista */

export async function renderEquipment(route) {
  const admin = isAdmin();
  const statusFilter = route.query?.status || "";
  const clientFilter = route.query?.client || "";
  const search = route.query?.q || "";

  const params = new URLSearchParams();
  if (statusFilter) params.set("status", statusFilter);
  if (clientFilter) params.set("client_id", clientFilter);
  if (search) params.set("q", search);

  const [data, clientsData, summaryData] = await Promise.all([
    api(`/equipment${params.toString() ? `?${params.toString()}` : ""}`),
    api("/clients").catch(() => ({ items: [] })),
    statusFilter || clientFilter || search ? api("/equipment").catch(() => null) : Promise.resolve(null),
  ]);

  const items = data.items || [];
  const allItems = summaryData?.items || items;
  const clients = clientsData.items || [];
  const counts = {
    active: allItems.filter((i) => i.status === "active").length,
    in_repair: allItems.filter((i) => i.status === "in_repair").length,
    lost: allItems.filter((i) => i.status === "lost").length,
    retired: allItems.filter((i) => i.status === "retired").length,
  };

  const refresh = () => refreshView();
  const findItem = (id) => items.find((i) => String(i.id) === String(id));

  const statusCells = [
    ["active", counts.active, "st-resolved"],
    ["in_repair", counts.in_repair, "st-waiting"],
    ["lost", counts.lost, "st-danger"],
    ["retired", counts.retired, "st-muted"],
  ];

  const html = ui.html`
    <div class="sheet-head equip-sheet-head">
      <div class="sheet-title-wrap">
        <h1 class="sheet-title">${t("equip_title")}</h1>
        <span class="sheet-count" id="equip-count">${t("equip_count", { n: items.length })}</span>
      </div>
      <div class="sheet-actions">
        ${cameraSupported() ? ui.html`<button class="btn btn-sm" id="scan-equip">${ui.icon("camera")} ${t("equip_scan_btn")}</button>` : ""}
        ${items.length ? ui.html`<button class="btn btn-sm" id="print-all-labels">${ui.icon("print")} ${t("equip_labels_all")}</button>` : ""}
        <button class="btn btn-primary btn-sm" id="new-equip">${ui.icon("plus")} ${t("equip_new_btn")}</button>
      </div>
    </div>

    <section class="tracker-strip tracker-strip-4" aria-label="${t("dash_kpis_aria")}">
      ${statusCells.map(([key, count, cls]) => {
        const meta = statusMeta()[key] || { label: key };
        return ui.html`
          <button type="button" class="tracker-cell ${ui.raw(cls)} ${statusFilter === key ? "active" : ""}" data-equip-status="${key}">
            <span class="tracker-num">${count}</span>
            <span class="tracker-lbl">${meta.label}</span>
          </button>
        `;
      })}
    </section>

    <section class="card sheet-card">
      <div class="sheet-toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="equip-search" type="search" value="${search}" placeholder="${t("equip_search_ph")}" aria-label="${t("equip_filter_search")}">
        </div>
        <select class="select" id="equip-client-filter" aria-label="${t("equip_filter_client")}">
          <option value="">${t("equip_all_clients")}</option>
          ${clients.map(
            (client) => ui.html`<option value="${client.id}"${ui.raw(String(client.id) === clientFilter ? " selected" : "")}>${client.name}</option>`
          )}
        </select>
        <select class="select" id="equip-status-filter" aria-label="${t("equip_filter_status")}">
          ${ui.options(statusMeta(), statusFilter, { includeEmpty: t("equip_all_statuses") })}
        </select>
        <button class="icon-btn sheet-reset" id="clear-equip" title="${t("tk_clear_filters")}" aria-label="${t("tk_clear_filters")}"${statusFilter || clientFilter || search ? "" : " disabled"}>
          ${ui.icon("refresh")}
        </button>
        <span class="equip-scanner-hint" title="${t("equip_scan_mode")}">${ui.icon("qr")} ${t("equip_scan_mode")}</span>
        <span class="sheet-tb-count" id="equip-count-tb">${t("equip_count", { n: items.length })}</span>
      </div>
      <div class="sheet-wrap">
        ${items.length
          ? ui.html`
            <table class="sheet-table sheet-equipment">
              <thead>
                <tr>
                  <th class="sc-name">${t("equip_col_name")}</th>
                  <th class="sc-client">${t("equip_col_client")}</th>
                  <th class="sc-kind">${t("equip_col_kind")}</th>
                  <th class="sc-brand">${t("equip_col_brand_model")}</th>
                  <th class="sc-status">${t("equip_col_status")}</th>
                  <th class="sc-tickets">${t("equip_col_tickets")}</th>
                  <th class="sc-actions">${t("common_actions")}</th>
                </tr>
              </thead>
              <tbody>${items.map((item) => equipRow(item))}</tbody>
            </table>`
          : ui.emptyState({
              iconName: "device",
              title: t("equip_empty"),
              message: t("equip_sub"),
              action: ui.html`<button class="btn btn-primary" id="empty-new-equip">${ui.icon("plus")} ${t("equip_new_btn")}</button>`,
            })}
      </div>
    </section>
  `;

  return {
    html,
    mount(view) {
      const searchInput = view.querySelector("#equip-search");
      const statusSelect = view.querySelector("#equip-status-filter");
      const clientSelect = view.querySelector("#equip-client-filter");

      const applyFilters = () => {
        const next = new URLSearchParams();
        if (statusSelect?.value) next.set("status", statusSelect.value);
        if (clientSelect?.value) next.set("client", clientSelect.value);
        if (searchInput?.value.trim()) next.set("q", searchInput.value.trim());
        const qs = next.toString();
        window.location.hash = `#/equipment${qs ? `?${qs}` : ""}`;
      };

      searchInput?.addEventListener("input", ui.debounce(applyFilters, 380));
      statusSelect?.addEventListener("change", applyFilters);
      clientSelect?.addEventListener("change", applyFilters);
      view.querySelector("#clear-equip")?.addEventListener("click", () => {
        window.location.hash = "#/equipment";
      });
      view.querySelectorAll("[data-equip-status]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = btn.dataset.equipStatus;
          const next = new URLSearchParams();
          if (searchInput?.value.trim()) next.set("q", searchInput.value.trim());
          if (clientSelect?.value) next.set("client", clientSelect.value);
          if (val && val !== statusFilter) next.set("status", val);
          const qs = next.toString();
          window.location.hash = `#/equipment${qs ? `?${qs}` : ""}`;
        });
      });

      const openNew = () => openEquipmentModal({ clients, onSaved: refresh });
      view.querySelector("#new-equip")?.addEventListener("click", openNew);
      view.querySelector("#empty-new-equip")?.addEventListener("click", openNew);

      view.querySelector("#print-all-labels")?.addEventListener("click", () => {
        printLabels(items);
      });

      const handleCode = async (rawCode) => {
        const code = String(rawCode || "").trim();
        if (!code) return;
        let result;
        try {
          result = await api(`/equipment/lookup?code=${encodeURIComponent(code)}`);
        } catch (err) {
          ui.toast(err?.message || t("err_unexpected"), "error");
          return;
        }
        if (result.equipment) {
          ui.toast(t("equip_scan_found", { tag: result.equipment.asset_tag || code }));
          openEquipDetail(result.equipment, { onChanged: refresh });
          return;
        }
        const suggestion = result.suggestion;
        const prefill = {
          brand: suggestion?.brand || null,
          name: suggestion?.name || "",
          kind: suggestion?.category ? null : null,
          barcode: EAN_RE.test(code) ? code : null,
          serial_number: EAN_RE.test(code) ? null : code,
          client_id: clientFilter ? Number(clientFilter) : null,
        };
        ui.toast(t("equip_lookup_not_found"), "info");
        openEquipmentModal({
          initial: prefill,
          clients,
          notice: {
            message: suggestion ? t("equip_lookup_suggestion") : t("equip_lookup_not_found"),
            code,
            suggestion,
          },
          onSaved: refresh,
        });
      };

      view.querySelector("#scan-equip")?.addEventListener("click", async () => {
        const code = await openScanner();
        if (code) handleCode(code);
      });

      view.querySelectorAll("tr[data-equip]").forEach((row) => {
        row.addEventListener("click", (event) => {
          if (event.target.closest("button, a, input")) return;
          const item = findItem(row.dataset.equip);
          if (item) openEquipDetail(item, { onChanged: refresh });
        });
        row.addEventListener("keydown", (event) => {
          if (event.target.closest("button, a, input")) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            const item = findItem(row.dataset.equip);
            if (item) openEquipDetail(item, { onChanged: refresh });
          }
        });
      });

      view.querySelectorAll("[data-label-equip]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = findItem(btn.dataset.labelEquip);
          if (item) openLabelModal(item);
        });
      });

      view.querySelectorAll("[data-edit-equip]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = findItem(btn.dataset.editEquip);
          if (item) openEquipmentModal({ item, clients, onSaved: refresh });
        });
      });

      view.querySelectorAll("[data-delete-equip]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = findItem(btn.dataset.deleteEquip);
          if (!item) return;
          const ok = await ui.confirmDialog({
            title: t("common_delete"),
            message: t("equip_confirm_delete"),
            confirmLabel: t("common_delete"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiDelete(`/equipment/${item.id}`);
            ui.toast(t("td_changes_saved"));
            refresh();
          } catch (err) {
            ui.toast(err.message || t("err_unexpected"), "error");
          }
        });
      });

      // Pistola USB/Bluetooth: escucha global, solo activa en esta vista.
      window.__tfEquipScanOff?.();
      window.__tfEquipScanOff = listenHardwareScanner((code) => {
        if (!window.location.hash.startsWith("#/equipment")) return;
        if (document.querySelector(".modal-backdrop")) return;
        handleCode(code);
      });

      // Enlace QR: #/equipment?scan=EQ-00001
      const pendingScan = route.query?.scan;
      if (pendingScan) {
        const clean = new URLSearchParams();
        if (statusFilter) clean.set("status", statusFilter);
        if (clientFilter) clean.set("client", clientFilter);
        if (search) clean.set("q", search);
        const qs = clean.toString();
        window.history.replaceState(null, "", `#/equipment${qs ? `?${qs}` : ""}`);
        handleCode(pendingScan);
      }
    },
  };
}

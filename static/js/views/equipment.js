/* Equipment / assets view. Staff can view; admin can create, edit and delete. */

import { api, apiDelete, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { isAdmin } from "../store.js";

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

function equipRow(item, admin) {
  const assigned = item.assigned_name
    ? ui.html`
      <div style="min-width:0">
        <div style="font-weight:520">${item.assigned_name}</div>
        <div class="muted-text" style="font-size:12px">${item.assigned_email || ""}</div>
      </div>`
    : ui.html`<span class="muted-text">${t("equip_unassigned")}</span>`;

  return ui.html`
    <tr data-equip="${item.id}" data-status="${item.status}">
      <td>
        <div style="min-width:0">
          <div class="name" style="font-weight:560">${item.name}</div>
          ${item.serial_number ? ui.html`<div class="muted-text" style="font-size:12px">${item.serial_number}</div>` : ""}
        </div>
      </td>
      <td><span class="muted-text">${item.category || "—"}</span></td>
      <td>${statusBadge(item.status)}</td>
      <td>${assigned}</td>
      <td class="nowrap"><span class="muted-text">${item.purchase_date || "—"}</span></td>
      <td class="nowrap"><span class="muted-text">${item.warranty_until || "—"}</span></td>
      ${admin ? ui.html`
        <td class="nowrap" style="text-align:right">
          <button class="icon-btn" data-edit-equip="${item.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${item.name}">${ui.icon("edit")}</button>
          <button class="icon-btn" data-delete-equip="${item.id}" title="${t("common_delete")}" aria-label="${t("common_delete")} ${item.name}" style="color:var(--danger)">${ui.icon("trash")}</button>
        </td>` : ""}
    </tr>
  `;
}

function equipForm(item, users) {
  const currentStatus = item?.status || "active";
  const currentAssigned = item?.assigned_to ? String(item.assigned_to) : "";
  return ui.html`
    <form id="equip-form" class="settings-form" style="max-width:none">
      <div class="field-row">
        <div class="field">
          <label for="equip-name">${t("equip_field_name")}</label>
          <input class="input" id="equip-name" maxlength="100" value="${item?.name || ""}" required>
        </div>
        <div class="field">
          <label for="equip-serial">${t("equip_field_serial")}</label>
          <input class="input" id="equip-serial" type="text" maxlength="100" value="${item?.serial_number || ""}" placeholder="${t("equip_serial_ph")}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-category">${t("equip_field_category")}</label>
          <input class="input" id="equip-category" maxlength="60" value="${item?.category || ""}" placeholder="${t("equip_category_ph")}">
        </div>
        <div class="field">
          <label for="equip-status">${t("equip_field_status")}</label>
          <select class="select" id="equip-status">
            ${ui.options(statusMeta(), currentStatus)}
          </select>
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-assigned">${t("equip_field_assigned")}</label>
          <select class="select" id="equip-assigned">
            <option value="">${t("equip_unassigned")}</option>
            ${users.map(
              (u) => ui.html`<option value="${u.id}"${ui.raw(String(u.id) === currentAssigned ? " selected" : "")}>${u.name} (${u.email})</option>`
            )}
          </select>
        </div>
        <div class="field">
          <label for="equip-purchase">${t("equip_field_purchase")}</label>
          <input class="input" id="equip-purchase" type="date" value="${item?.purchase_date || ""}">
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="equip-warranty">${t("equip_field_warranty")}</label>
          <input class="input" id="equip-warranty" type="date" value="${item?.warranty_until || ""}">
        </div>
        <div class="field"></div>
      </div>
      <div class="field">
        <label for="equip-notes">${t("equip_field_notes")}</label>
        <textarea class="textarea" id="equip-notes" rows="3" maxlength="1000" placeholder="${t("equip_notes_ph")}">${item?.notes || ""}</textarea>
      </div>
      <div class="auth-error" id="equip-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;
}

function openEquipModal({ item = null, users = [], onSaved }) {
  const isNew = !item;
  const modal = ui.openModal({
    title: isNew ? t("equip_modal_new_title") : t("equip_modal_edit_title"),
    subtitle: isNew ? t("equip_modal_new_sub") : item.name,
    size: "modal-lg",
    body: equipForm(item, users),
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-equip">${isNew ? t("equip_create_btn") : t("common_save_changes")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#equip-form");
      const error = root.querySelector("#equip-error");
      const showError = (msg) => {
        error.querySelector("span").textContent = msg;
        error.classList.add("show");
      };
      root.querySelector("[data-cancel]").addEventListener("click", close);

      root.querySelector("#save-equip").addEventListener("click", async () => {
        error.classList.remove("show");
        const name = form.querySelector("#equip-name").value.trim();
        if (name.length < 2) return showError(t("usr_err_name"));

        const payload = {
          name,
          serial_number: form.querySelector("#equip-serial").value.trim() || null,
          category: form.querySelector("#equip-category").value.trim() || null,
          status: form.querySelector("#equip-status").value,
          assigned_to: form.querySelector("#equip-assigned").value
            ? Number(form.querySelector("#equip-assigned").value)
            : null,
          purchase_date: form.querySelector("#equip-purchase").value || null,
          warranty_until: form.querySelector("#equip-warranty").value || null,
          notes: form.querySelector("#equip-notes").value.trim() || null,
        };
        try {
          if (isNew) await apiPost("/equipment", payload);
          else await apiPatch(`/equipment/${item.id}`, payload);
          modal.close();
          ui.toast(t("td_changes_saved"));
          onSaved?.();
        } catch (err) {
          showError(err?.message || t("err_unexpected"));
        }
      });
    },
  });
  return modal;
}

export async function renderEquipment(route) {
  const admin = isAdmin();
  const statusFilter = route.query?.status || "";
  const search = route.query?.q || "";

  const params = new URLSearchParams();
  if (statusFilter) params.set("status", statusFilter);
  if (search) params.set("q", search);

  const [data, usersData] = await Promise.all([
    api(`/equipment${params.toString() ? `?${params.toString()}` : ""}`),
    admin ? api("/users?active=1").catch(() => ({ items: [] })) : Promise.resolve({ items: [] }),
  ]);

  const items = data.items || [];
  const users = usersData.items || [];
  const counts = {
    active: items.filter((i) => i.status === "active").length,
    in_repair: items.filter((i) => i.status === "in_repair").length,
    lost: items.filter((i) => i.status === "lost").length,
    retired: items.filter((i) => i.status === "retired").length,
  };

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("nav_workspace")}</p>
        <h1 class="page-title">${t("equip_title")}</h1>
        <p class="page-sub">${t("equip_sub")}</p>
      </div>
      <div class="page-actions">
        ${admin ? ui.html`<button class="btn btn-primary" id="new-equip">${ui.icon("plus")} ${t("equip_new_btn")}</button>` : ""}
      </div>
    </div>

    <div class="kpi-grid">
      <article class="kpi" style="--kpi-color:var(--success)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("device")}</span></div>
        <p class="kpi-value">${counts.active}</p>
        <p class="kpi-label">${t("equip_status_active")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--warning)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("clock")}</span></div>
        <p class="kpi-value">${counts.in_repair}</p>
        <p class="kpi-label">${t("equip_status_in_repair")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--danger)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("alert")}</span></div>
        <p class="kpi-value">${counts.lost}</p>
        <p class="kpi-label">${t("equip_status_lost")}</p>
      </article>
      <article class="kpi" style="--kpi-color:var(--muted-2)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("layers")}</span></div>
        <p class="kpi-value">${counts.retired}</p>
        <p class="kpi-label">${t("equip_status_retired")}</p>
      </article>
    </div>

    <section class="card table-card">
      <div class="toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="equip-search" type="search" value="${search}" placeholder="${t("equip_search_ph")}" aria-label="${t("equip_filter_search")}">
        </div>
        <select class="select" id="equip-status-filter" aria-label="${t("equip_filter_status")}">
          ${ui.options(statusMeta(), statusFilter, { includeEmpty: t("equip_all_statuses") })}
        </select>
        <div class="toolbar-spacer"></div>
        <span class="muted-text" id="equip-count">${items.length}</span>
      </div>
      <div style="overflow-x:auto">
        ${items.length
          ? ui.html`
            <table class="table">
              <thead>
                <tr>
                  <th>${t("equip_col_name")}</th>
                  <th>${t("equip_col_category")}</th>
                  <th>${t("equip_col_status")}</th>
                  <th>${t("equip_col_assigned")}</th>
                  <th>${t("equip_col_purchase")}</th>
                  <th>${t("equip_col_warranty")}</th>
                  ${admin ? ui.html`<th style="text-align:right">${t("common_actions")}</th>` : ""}
                </tr>
              </thead>
              <tbody>
                ${items.map((item) => equipRow(item, admin))}
              </tbody>
            </table>`
          : ui.emptyState({
              iconName: "device",
              title: t("equip_empty"),
              message: t("equip_sub"),
              action: admin
                ? ui.html`<button class="btn btn-primary" id="empty-new-equip">${ui.icon("plus")} ${t("equip_new_btn")}</button>`
                : null,
            })}
      </div>
    </section>
  `;

  return {
    html,
    mount(view) {
      const searchInput = view.querySelector("#equip-search");
      const statusSelect = view.querySelector("#equip-status-filter");

      const applyFilters = () => {
        const next = new URLSearchParams();
        if (statusSelect?.value) next.set("status", statusSelect.value);
        if (searchInput?.value.trim()) next.set("q", searchInput.value.trim());
        const qs = next.toString();
        window.location.hash = `#/equipment${qs ? `?${qs}` : ""}`;
      };

      searchInput?.addEventListener("input", ui.debounce(applyFilters, 380));
      statusSelect?.addEventListener("change", applyFilters);

      const openNew = () =>
        openEquipModal({ users, onSaved: () => window.dispatchEvent(new Event("tf:refresh")) });
      view.querySelector("#new-equip")?.addEventListener("click", openNew);
      view.querySelector("#empty-new-equip")?.addEventListener("click", openNew);

      view.querySelectorAll("[data-edit-equip]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = items.find((i) => String(i.id) === btn.dataset.editEquip);
          if (item) {
            openEquipModal({
              item,
              users,
              onSaved: () => window.dispatchEvent(new Event("tf:refresh")),
            });
          }
        });
      });

      view.querySelectorAll("[data-delete-equip]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const item = items.find((i) => String(i.id) === btn.dataset.deleteEquip);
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
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (err) {
            ui.toast(err.message || t("err_unexpected"), "error");
          }
        });
      });
    },
  };
}

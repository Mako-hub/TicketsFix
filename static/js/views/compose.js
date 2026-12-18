/* "New ticket" modal shared by dashboard, list and detail views.
 *
 * La empresa es el servicio técnico. El ticket se abre para un cliente (persona
 * o empresa) y, si el problema es de hardware, se vincula uno de sus equipos.
 * Cliente y equipo se pueden crear sin salir del formulario.
 */

import { api, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { state, isStaff, loadMeta } from "../store.js";
// Clientes y equipos se importan dinámicamente cuando el usuario pulsa '+' para evitar ciclos

const NEW_CLIENT = "__new_client__";
const NEW_EQUIPMENT = "__new_equipment__";

export async function openTicketComposer(onCreated, options = {}) {
  if (!state.meta) {
    try {
      await loadMeta();
    } catch (_) {
      /* fall through with empty metadata */
    }
  }
  const meta = state.meta || { categories: [], agents: [] };
  const staff = isStaff();
  const categories = meta.categories || [];
  const agents = meta.agents || [];

  let clients = [];
  let ownClient = null;
  if (staff) {
    clients = (await api("/clients").catch(() => ({ items: [] }))).items || [];
  } else {
    ownClient = (await api("/clients/me").catch(() => null))?.client || null;
  }

  const initialClient = options.clientId
    ? String(options.clientId)
    : staff
      ? ""
      : String(ownClient?.id || "");
  let equipment = initialClient
    ? (await api(`/equipment?client_id=${encodeURIComponent(initialClient)}`)
        .catch(() => ({ items: [] }))).items || []
    : [];

  const clientOptions = () =>
    clients.map(
      (client) =>
        `<option value="${client.id}"${String(client.id) === initialClient ? " selected" : ""}>${ui.escapeHtml(client.name)}</option>`
    ).join("");

  const equipmentOptions = (selected = "") =>
    equipment
      .map(
        (eq) =>
          `<option value="${eq.id}"${String(eq.id) === String(selected || options.equipmentId || "") ? " selected" : ""}>${eq.asset_tag ? `${ui.escapeHtml(eq.asset_tag)} · ` : ""}${ui.escapeHtml(eq.name)}</option>`
      )
      .join("");

  const body = ui.html`
    <form id="ticket-form" class="compose-form">
      <div class="field">
        <label for="tk-subject">${t("field_subject")}</label>
        <input class="input" id="tk-subject" name="subject" maxlength="200" placeholder="${t("comp_subject_placeholder")}" required>
      </div>

      <div class="compose-grid">
        <div class="compose-col">
          <div class="field compose-desc-field">
            <label for="tk-description">${t("field_description")}</label>
            <textarea class="textarea compose-desc" id="tk-description" name="description" maxlength="20000" placeholder="${t("comp_desc_placeholder")}" required></textarea>
            <span class="hint">${t("comp_desc_hint")}</span>
          </div>
        </div>

        <div class="compose-col">
          ${staff ? ui.html`
            <div class="field">
              <label for="tk-client">${t("comp_client")}</label>
              <div class="compose-inline">
                <select class="select" id="tk-client" name="client_id">
                  <option value="">${t("comp_client_none")}</option>
                  ${ui.raw(clientOptions())}
                  <option value="${NEW_CLIENT}">${t("comp_new_client")}</option>
                </select>
                <button type="button" class="btn" id="tk-new-client" title="${t("comp_new_client")}" aria-label="${t("comp_new_client")}">${ui.icon("plus")}</button>
              </div>
              <span class="hint">${t("comp_client_hint")}</span>
            </div>` : ""}

          <div class="field">
            <label for="tk-equipment">${t("comp_equipment")}</label>
            <div class="compose-inline">
              <select class="select" id="tk-equipment" name="equipment_id"${!initialClient ? " disabled" : ""}>
                <option value="">${t("comp_equipment_none")}</option>
                ${ui.raw(equipmentOptions())}
                <option value="${NEW_EQUIPMENT}">${t("comp_new_equipment")}</option>
              </select>
              <button type="button" class="btn" id="tk-new-equipment" title="${t("comp_new_equipment")}" aria-label="${t("comp_new_equipment")}"${!initialClient ? " disabled" : ""}>${ui.icon("plus")}</button>
            </div>
            <span class="hint" id="tk-equipment-hint">${initialClient ? t("comp_equipment_hint") : t("comp_client_required")}</span>
          </div>

          <div class="compose-pair">
            <div class="field">
              <label for="tk-category">${t("tk_category_fallback")}</label>
              <select class="select" id="tk-category" name="category_id">
                <option value="">${t("comp_no_category")}</option>
                ${categories.map((c) => ui.html`<option value="${c.id}">${c.name}</option>`)}
              </select>
            </div>
            <div class="field">
              <label for="tk-priority">${t("tk_col_priority")}</label>
              <select class="select" id="tk-priority" name="priority">
                ${ui.options(ui.priorityMap(), "normal")}
              </select>
            </div>
          </div>

          ${staff ? ui.html`
            <div class="compose-pair">
              <div class="field">
                <label for="tk-assignee">${t("tk_assignee_fallback")}</label>
                <select class="select" id="tk-assignee" name="assignee_id">
                  <option value="">${t("comp_unassigned")}</option>
                  ${agents.map((a) => ui.html`<option value="${a.id}">${a.name}</option>`)}
                </select>
              </div>
              <div class="field">
                <label for="tk-source">${t("comp_source")}</label>
                <select class="select" id="tk-source" name="source">
                  ${ui.options(ui.sourceMap(), "web")}
                </select>
              </div>
            </div>` : ""}

          <div class="field">
            <label for="tk-tags">${t("comp_tags")}</label>
            <input class="input" id="tk-tags" name="tags" placeholder="${t("comp_tags_placeholder")}">
            <span class="hint">${t("comp_tags_hint")}</span>
          </div>
        </div>
      </div>
      <div class="auth-error" id="tk-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;

  const modal = ui.openModal({
    title: t("comp_title"),
    subtitle: staff ? t("comp_sub_staff") : t("comp_sub_client"),
    size: "modal-compose",
    body,
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="tk-submit">${ui.icon("send")} ${t("comp_submit")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#ticket-form");
      const error = root.querySelector("#tk-error");
      const submit = root.querySelector("#tk-submit");
      const subject = root.querySelector("#tk-subject");
      const clientSelect = root.querySelector("#tk-client");
      const equipmentSelect = root.querySelector("#tk-equipment");
      const newEquipmentBtn = root.querySelector("#tk-new-equipment");
      const equipmentHint = root.querySelector("#tk-equipment-hint");
      let selectedClient = initialClient;

      if (options.subject && !subject.value) subject.value = options.subject;
      subject.focus();
      subject.select();

      const showError = (message) => {
        error.querySelector("span").textContent = message;
        error.classList.add("show");
      };

      const reloadEquipment = async (clientId, selected = "") => {
        if (!clientId) {
          equipment = [];
          selectedClient = "";
          equipmentSelect.innerHTML = `<option value="">${t("comp_equipment_none")}</option><option value="${NEW_EQUIPMENT}">${t("comp_new_equipment")}</option>`;
          equipmentSelect.disabled = true;
          newEquipmentBtn.disabled = true;
          equipmentHint.textContent = t("comp_client_required");
          return;
        }
        selectedClient = String(clientId);
        equipment = (await api(`/equipment?client_id=${encodeURIComponent(clientId)}`)
          .catch(() => ({ items: [] }))).items || [];
        equipmentSelect.innerHTML = `
          <option value="">${t("comp_equipment_none")}</option>
          ${equipmentOptions(selected)}
          <option value="${NEW_EQUIPMENT}">${t("comp_new_equipment")}</option>`;
        equipmentSelect.disabled = false;
        newEquipmentBtn.disabled = false;
        equipmentHint.textContent = t("comp_equipment_hint");
      };

      root.querySelector("[data-cancel]").addEventListener("click", close);

      clientSelect?.addEventListener("change", async () => {
        if (clientSelect.value === NEW_CLIENT) {
          clientSelect.value = selectedClient || "";
          const { openClientModal } = await import("./clients.js");
          openClientModal({
            onSaved: async (saved) => {
              clients = (await api("/clients").catch(() => ({ items: [] }))).items || [];
              clientSelect.innerHTML = `
                <option value="">${t("comp_client_none")}</option>
                ${clients.map((client) => `<option value="${client.id}"${String(client.id) === String(saved.id) ? " selected" : ""}>${ui.escapeHtml(client.name)}</option>`).join("")}
                <option value="${NEW_CLIENT}">${t("comp_new_client")}</option>`;
              await reloadEquipment(saved.id);
            },
          });
          return;
        }
        await reloadEquipment(clientSelect.value);
      });

      const newEquipment = async () => {
        const clientId = selectedClient;
        if (!clientId) return showError(t("comp_client_required"));
        const client = clients.find((item) => String(item.id) === String(clientId)) || ownClient;
        const { openEquipmentModal } = await import("./equipment.js");
        openEquipmentModal({
          initial: { client_id: Number(clientId) },
          clients: client ? [client] : [],
          lockClient: true,
          onSaved: async (saved) => {
            await reloadEquipment(clientId, saved?.id || "");
          },
        });
      };
      newEquipmentBtn?.addEventListener("click", newEquipment);
      root.querySelector("#tk-new-client")?.addEventListener("click", () => {
        if (clientSelect) {
          clientSelect.value = NEW_CLIENT;
          clientSelect.dispatchEvent(new Event("change"));
        }
      });

      equipmentSelect?.addEventListener("change", () => {
        if (equipmentSelect.value === NEW_EQUIPMENT) {
          equipmentSelect.value = "";
          newEquipment();
        }
      });

      form.addEventListener("submit", (event) => {
        event.preventDefault();
        create();
      });
      submit.addEventListener("click", (event) => {
        event.preventDefault();
        create();
      });

      async function create() {
        error.classList.remove("show");
        const payload = {
          subject: form.subject.value.trim(),
          description: form.description.value.trim(),
          priority: form.priority.value,
          category_id: form.category_id.value ? Number(form.category_id.value) : null,
          tags: form.tags.value
            .split(",")
            .map((tag) => tag.trim())
            .filter(Boolean),
        };
        if (staff) {
          payload.assignee_id = form.assignee_id?.value ? Number(form.assignee_id.value) : null;
          payload.source = form.source?.value || "web";
          payload.client_id = selectedClient ? Number(selectedClient) : null;
          payload.equipment_id = equipmentSelect?.value ? Number(equipmentSelect.value) : null;
        } else {
          payload.equipment_id = equipmentSelect?.value ? Number(equipmentSelect.value) : null;
        }
        if (payload.subject.length < 3) return showError(t("comp_err_subject"));
        if (!payload.description) return showError(t("comp_err_desc"));
        if (staff && !payload.client_id) return showError(t("comp_client_required"));

        submit.disabled = true;
        submit.innerHTML = ui.html`${ui.icon("refresh")} ${t("comp_submitting")}`.value;
        try {
          const ticket = await apiPost("/tickets", payload);
          modal.close();
          ui.toast(t("comp_toast_created", { ref: ticket.ref }));
          await loadMeta().catch(() => {});
          if (onCreated) onCreated(ticket);
          else window.location.hash = `#/tickets/${ticket.id}`;
        } catch (err) {
          showError(err?.message || t("comp_err_failed"));
          submit.disabled = false;
          submit.innerHTML = ui.html`${ui.icon("send")} ${t("comp_submit")}`.value;
        }
      }
    },
  });
  return modal;
}

/* "New ticket" modal shared by dashboard and list views. */

import { api, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { state, isStaff, loadMeta } from "../store.js";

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
  const equipmentChoices = staff
    ? (await api("/equipment").catch(() => ({ items: [] }))).items || []
    : [];

  const body = ui.html`
    <form id="ticket-form" class="settings-form" style="max-width:none">
      <div class="field">
        <label for="tk-subject">${t("field_subject")}</label>
        <input class="input" id="tk-subject" name="subject" maxlength="200" placeholder="${t("comp_subject_placeholder")}" required>
      </div>
      <div class="field">
        <label for="tk-description">${t("field_description")}</label>
        <textarea class="textarea" id="tk-description" name="description" maxlength="20000" placeholder="${t("comp_desc_placeholder")}" required></textarea>
        <span class="hint">${t("comp_desc_hint")}</span>
      </div>
      <div class="field-row">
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
        <div class="field-row">
          <div class="field">
            <label for="tk-equipment">${t("comp_equipment")}</label>
            <select class="select" id="tk-equipment" name="equipment_id">
              <option value="">${t("comp_equipment_none")}</option>
              ${equipmentChoices.map((eq) => ui.html`<option value="${eq.id}"${ui.raw(
                String(eq.id) === String(options.equipmentId || "") ? " selected" : ""
              )}>${eq.asset_tag ? `${eq.asset_tag} · ` : ""}${eq.name}</option>`)}
            </select>
          </div>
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
      <div class="auth-error" id="tk-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;

  const modal = ui.openModal({
    title: t("comp_title"),
    subtitle: staff ? t("comp_sub_staff") : t("comp_sub_client"),
    size: "modal-lg",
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
      if (options.subject && !subject.value) subject.value = options.subject;
      subject.focus();
      subject.select();

      const showError = (message) => {
        error.querySelector("span").textContent = message;
        error.classList.add("show");
      };

      root.querySelector("[data-cancel]").addEventListener("click", close);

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
          payload.equipment_id = form.equipment_id?.value ? Number(form.equipment_id.value) : null;
        }
        if (payload.subject.length < 3) return showError(t("comp_err_subject"));
        if (!payload.description) return showError(t("comp_err_desc"));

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

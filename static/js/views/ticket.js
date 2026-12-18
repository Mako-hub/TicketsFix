/* Ticket detail view. */

import { api, apiPatch, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { state, isStaff, loadMeta, refreshView } from "../store.js";

const TRANSITIONS = {
  open: ["in_progress", "waiting", "resolved", "closed"],
  in_progress: ["open", "waiting", "resolved", "closed"],
  waiting: ["open", "in_progress", "resolved", "closed"],
  resolved: ["closed", "open"],
  closed: ["open"],
};

function eventLabel(event) {
  const actor = event.actor?.name || t("common_system");
  switch (event.type) {
    case "created":
      return t("ev_created", { actor });
    case "status_changed":
      return t("ev_status_changed", { actor, value: ui.statusLabel(event.new_value) });
    case "priority_changed":
      return t("ev_priority_changed", { actor, value: ui.priorityLabel(event.new_value) });
    case "assignee_changed":
      return event.new_value
        ? t("ev_assignee_set", { actor, value: event.new_value })
        : t("ev_assignee_cleared", { actor });
    case "category_changed":
      return event.new_value
        ? t("ev_category_set", { actor, value: event.new_value })
        : t("ev_category_cleared", { actor });
    case "client_changed":
      return event.new_value
        ? t("ev_client_set", { actor, value: event.new_value })
        : t("ev_client_cleared", { actor });
    case "equipment_changed":
      return event.new_value
        ? t("ev_equipment_set", { actor, value: event.new_value })
        : t("ev_equipment_cleared", { actor });
    case "tag_added":
      return t("ev_tag_added", { actor, value: event.new_value });
    case "tag_removed":
      return t("ev_tag_removed", { actor, value: event.old_value });
    case "comment":
    case "comment_added":
      return event.meta?.internal ? t("ev_internal_note", { actor }) : t("ev_comment", { actor });
    case "internal_note":
      return t("ev_internal_note", { actor });
    case "attachment_added":
      return t("ev_attachment_added", {
        actor,
        value: event.meta?.filename || t("ev_attachment_default"),
      });
    default:
      return t("ev_updated", { actor, value: event.field || t("ev_ticket_default") });
  }
}

function eventTone(event) {
  if (event.type === "status_changed") {
    if (["resolved", "closed"].includes(event.new_value)) return "success";
    if (event.new_value === "waiting") return "warn";
    return "accent";
  }
  if (event.type === "created" || event.type === "attachment_added") return "accent";
  return "";
}

function fmtClock(totalSeconds) {
  const total = Math.max(0, Math.round(totalSeconds));
  const days = Math.floor(total / 86400);
  const h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n) => String(n).padStart(2, "0");
  const clock = `${pad(h)}:${pad(m)}:${pad(s)}`;
  return days ? `${days}d ${clock}` : clock;
}

export async function renderTicket(route) {
  const ticketId = Number(route.segments[1]);
  if (!ticketId) {
    window.location.hash = "#/tickets";
    return { html: "" };
  }
  if (!state.meta) await loadMeta();
  const ticket = await api(`/tickets/${ticketId}`);
  const staff = isStaff();
  const categories = state.meta?.categories || [];
  const agents = state.meta?.agents || [];
  const statusOptions = [ticket.status, ...(TRANSITIONS[ticket.status] || [])];
  const [clientsData, equipData] = await Promise.all([
    staff ? api("/clients").catch(() => ({ items: [] })) : Promise.resolve({ items: [] }),
    ticket.client
      ? api(`/equipment?client_id=${ticket.client.id}`).catch(() => ({ items: [] }))
      : Promise.resolve({ items: [] }),
  ]);
  const clients = clientsData.items || [];
  const clientEquipments = equipData.items || [];
  const priorities = ui.priorityMap();
  const slaStateLabels = ui.slaStateMap();
  const slaParts = {
    response: { label: t("td_sla_response"), icon: "message" },
    resolution: { label: t("td_sla_resolution"), icon: "check-circle" },
  };

  const slaCard = (extraClass = "") => ui.html`
    <section class="card sla-card ${ui.raw(extraClass)}">
      <div class="props-head"><span>${t("td_sla_title")}</span>${ui.slaBadge(ticket)}</div>
      <div class="card-body">
        ${["response", "resolution"].map((part) => {
          const detail = ticket.sla?.[part];
          if (!detail) return "";
          const created = new Date(ticket.created_at).getTime();
          const due = detail.due_at ? new Date(detail.due_at).getTime() : null;
          const met = detail.met_at ? new Date(detail.met_at).getTime() : null;
          const targetSeconds = due ? Math.max(0, (due - created) / 1000) : null;
          const elapsedSeconds = met ? Math.max(0, (met - created) / 1000) : null;
          const progress = due
            ? Math.max(0, Math.min(100, ((Date.now() - created) / (due - created)) * 100))
            : 0;
          const pct = Math.round(progress);
          return ui.html`
            <div class="sla-line">
              <div class="sla-line-top">
                <span class="label">${ui.icon(slaParts[part].icon)}${slaParts[part].label}</span>
                <span class="value ${ui.raw(detail.state)}">${slaStateLabels[detail.state] || detail.state}</span>
              </div>
              <div class="sla-progress"><span class="${ui.raw(detail.state)}" style="width:${pct}%"></span></div>
              ${["on_track", "at_risk"].includes(detail.state) && detail.remaining_seconds != null ? ui.html`
                <span class="sla-countdown ${ui.raw(detail.state)}" data-sla-remaining="${Math.max(0, Math.round(detail.remaining_seconds))}">
                  <span class="sla-countdown-label">${t("td_sla_live_label")}</span>
                  <strong data-sla-clock>${fmtClock(detail.remaining_seconds)}</strong>
                </span>
              ` : ""}
              <span class="sla-note">
                ${detail.met_at
                  ? t("td_sla_met_in", { elapsed: ui.fmtDuration(elapsedSeconds), target: ui.fmtDuration(targetSeconds) })
                  : detail.state === "breached"
                    ? t("td_sla_breached_ago", { ago: ui.fmtDuration(-(detail.remaining_seconds || 0)), target: ui.fmtDuration(targetSeconds) })
                    : detail.remaining_seconds != null
                      ? t("td_sla_remaining_of", { rem: ui.fmtDuration(detail.remaining_seconds), target: ui.fmtDuration(targetSeconds) })
                      : t("td_sla_target", { target: ui.fmtDuration(targetSeconds) })}
              </span>
            </div>
          `;
        })}
        <p class="sla-note">${t("td_sla_footnote")}</p>
      </div>
    </section>
  `;

  const html = ui.html`
    <a class="back-link" href="#/tickets">${ui.icon("arrow-left")} ${t("td_back")}</a>

    <header class="detail-head">
      <div class="detail-title-row">
        <h1 class="detail-title">${ticket.subject}</h1>
        <button class="icon-btn" id="edit-subject" title="${t("td_edit_subject")}" aria-label="${t("td_edit_subject")}">${ui.icon("edit")}</button>
      </div>
      <div class="detail-meta">
        <button class="copy-ref" id="copy-ref" title="${t("td_copy_ref")}">${ui.icon("copy")}${ticket.ref}</button>
        <span class="sep">•</span>
        ${ui.statusBadge(ticket.status)}
        ${ui.priorityBadge(ticket.priority)}
        ${ui.slaBadge(ticket)}
        <span class="sep">•</span>
        <span>${t("td_created", { date: ui.fmtDateTime(ticket.created_at) })}</span>
        <span class="sep">•</span>
        <span>${t("td_source", { source: ui.sourceLabel(ticket.source) })}</span>
      </div>
    </header>

    ${staff ? ui.html`
      <div class="ticket-quickbar" aria-label="${t("td_properties")}">
        <label class="tqb-field">
          <span>${t("tk_col_status")}</span>
          <select class="select" data-quick-prop="status" aria-label="${t("tk_col_status")}">
            ${statusOptions.map(
              (status) => ui.html`<option value="${status}"${ui.raw(status === ticket.status ? " selected" : "")}>${ui.statusLabel(status)}</option>`
            )}
          </select>
        </label>
        <label class="tqb-field">
          <span>${t("tk_col_priority")}</span>
          <select class="select" data-quick-prop="priority" aria-label="${t("tk_col_priority")}">
            ${ui.options(priorities, ticket.priority)}
          </select>
        </label>
        <label class="tqb-field">
          <span>${t("tk_assignee_fallback")}</span>
          <select class="select" data-quick-prop="assignee" aria-label="${t("tk_assignee_fallback")}">
            <option value="">${t("comp_unassigned")}</option>
            ${agents.map(
              (agent) => ui.html`<option value="${agent.id}"${ui.raw(String(agent.id) === String(ticket.assignee?.id || "") ? " selected" : "")}>${agent.name}</option>`
            )}
          </select>
        </label>
      </div>
    ` : ""}

    <div class="detail-grid">
      <div class="detail-main">
        ${slaCard("sla-card-mobile")}

        <section class="card description-card">
          <header class="card-head">
            <h2 class="card-title">${t("field_description")}</h2>
            ${staff ? ui.html`<button class="card-link" id="edit-description">${ui.icon("edit", "icon-sm")}${t("common_edit")}</button>` : ""}
          </header>
          <div class="card-body" id="description-body">${ticket.description}</div>
        </section>

        <section class="card conversation">
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("td_conversation")}</h2>
              <p class="card-sub">${t(ticket.comments.length === 1 ? "td_msg_one" : "td_msg_many", { n: ticket.comments.length })}${staff ? t("td_internal_note_hint") : ""}</p>
            </div>
            ${ui.avatar(ticket.requester, "avatar-sm")}
          </header>

          <div class="timeline" id="comments">
            ${ticket.comments.length
              ? ticket.comments.map(
                  (comment) => ui.html`
                    <article class="comment ${comment.is_internal ? "internal" : ""}">
                      ${ui.avatar(comment.author)}
                      <div class="comment-body">
                        <div class="comment-head">
                          <strong>${comment.author.name}</strong>
                          ${comment.author.role !== "requester" ? ui.roleChip(comment.author.role) : ""}
                          ${comment.is_internal ? ui.html`<span class="internal-chip">${ui.icon("lock")}${t("td_internal_note")}</span>` : ""}
                          <time datetime="${comment.created_at}" title="${ui.fmtDateTime(comment.created_at)}">${ui.fmtRelative(comment.created_at)}</time>
                        </div>
                        <div class="comment-text">${comment.body}</div>
                      </div>
                    </article>
                  `
                )
              : ui.html`<div class="empty" style="padding:34px 12px">
                  <div class="empty-art">${ui.icon("message", "icon-lg")}</div>
                  <h3>${t("td_no_msgs_title")}</h3>
                  <p>${staff ? t("td_no_msgs_staff") : t("td_no_msgs_client")}</p>
                </div>`}
          </div>

          ${staff || !["closed"].includes(ticket.status) ? ui.html`
            <div class="composer" id="composer">
              ${staff ? ui.html`
                <div class="composer-tabs" role="tablist">
                  <button class="composer-tab active" data-mode="public" role="tab" aria-selected="true">${ui.icon("message")}${t("td_reply_client")}</button>
                  <button class="composer-tab internal" data-mode="internal" role="tab" aria-selected="false">${ui.icon("lock")}${t("td_internal_note")}</button>
                </div>` : ""}
              <textarea id="comment-body" placeholder="${staff ? t("td_placeholder_reply") : t("td_placeholder_client")}" aria-label="${t("field_body")}"></textarea>
              <div class="composer-foot">
                <label class="attach-btn" title="${t("td_attach_title")}">
                  ${ui.icon("paperclip")}
                  <input type="file" id="attach-input" multiple hidden>
                </label>
                <span class="hint" id="attach-hint">${t("td_attach_hint")}</span>
                <span class="spacer"></span>
                <button class="btn btn-ghost btn-sm" id="clear-attach" hidden>${ui.icon("close")} ${t("td_clear_attach")}</button>
                <button class="btn btn-primary" id="send-comment">${ui.icon("send")} ${t("td_send")}</button>
              </div>
              <div id="attach-list" class="row wrap mt-8" style="gap:6px"></div>
            </div>
          ` : ""}
        </section>

        ${ticket.attachments.length ? ui.html`
          <section class="card">
            <header class="card-head">
              <div>
                <h2 class="card-title">${t("td_attachments")}</h2>
                <p class="card-sub">${t(ticket.attachments.length === 1 ? "td_file_one" : "td_file_many", { n: ticket.attachments.length })}</p>
              </div>
            </header>
            <div class="attachments">
              ${ticket.attachments.map(
                (file) => ui.html`
                  <div class="attachment-row">
                    <span class="attachment-icon">${ui.icon("paperclip")}</span>
                    <span class="grow">
                      <strong>${file.filename}</strong>
                      <small>${ui.fmtBytes(file.size)} · ${file.uploaded_by?.name || "—"} · ${ui.fmtRelative(file.created_at)}</small>
                    </span>
                    <a class="btn btn-sm" href="/api/attachments/${file.id}" download>${ui.icon("download")} ${t("td_download")}</a>
                  </div>
                `
              )}
            </div>
          </section>
        ` : ""}
      </div>

      <aside class="detail-side">
        <section class="card props">
          <div class="props-head">
            <span>${t("td_properties")}</span>
            ${staff ? ui.html`<span class="badge st-open no-dot">${ui.roleLabel(state.user.role)}</span>` : ""}
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("activity")}${t("tk_col_status")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-status" aria-label="${t("tk_col_status")}">
                  ${statusOptions.map(
                    (status) => ui.html`<option value="${status}"${ui.raw(status === ticket.status ? " selected" : "")}>${ui.statusLabel(status)}</option>`
                  )}
                </select>
              ` : ui.statusBadge(ticket.status)}
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("zap")}${t("tk_col_priority")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-priority" aria-label="${t("tk_col_priority")}">
                  ${ui.options(ui.priorityMap(), ticket.priority)}
                </select>
              ` : ui.priorityBadge(ticket.priority)}
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("user")}${t("tk_assignee_fallback")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-assignee" aria-label="${t("tk_assignee_fallback")}">
                  <option value="">${t("comp_unassigned")}</option>
                  ${agents.map(
                    (agent) => ui.html`<option value="${agent.id}"${ui.raw(String(agent.id) === String(ticket.assignee?.id || "") ? " selected" : "")}>${agent.name}</option>`
                  )}
                </select>
              ` : ui.html`
                <div class="person">
                  ${ticket.assignee ? ui.html`${ui.avatar(ticket.assignee, "avatar-sm")}<span class="name">${ticket.assignee.name}</span>` : ui.html`<span class="name muted">${t("comp_unassigned")}</span>`}
                </div>`}
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("user")}${t("tk_col_requester")}</span>
            <span class="prop-value">
              <div class="person">
                ${ui.avatar(ticket.requester, "avatar-sm")}
                <span class="name">${ticket.requester?.name || "—"}</span>
              </div>
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("users")}${t("td_client")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-client" aria-label="${t("td_client")}">
                  <option value="">${t("comp_client_none")}</option>
                  ${clients.map(
                    (client) => ui.html`<option value="${client.id}"${ui.raw(String(client.id) === String(ticket.client?.id || "") ? " selected" : "")}>${client.name}</option>`
                  )}
                </select>
              ` : (ticket.client
                  ? ui.html`<span class="name">${ticket.client.name}</span>`
                  : ui.html`<span class="muted-text">${t("td_no_client")}</span>`)}
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("tag")}${t("tk_category_fallback")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-category" aria-label="${t("tk_category_fallback")}">
                  <option value="">${t("comp_no_category")}</option>
                  ${categories.map(
                    (category) => ui.html`<option value="${category.id}"${ui.raw(String(category.id) === String(ticket.category?.id || "") ? " selected" : "")}>${category.name}</option>`
                  )}
                </select>
              ` : (ticket.category
                  ? ui.html`<span class="tag"><span class="color-dot" style="background:${ticket.category.color}"></span>${ticket.category.name}</span>`
                  : ui.html`<span class="muted-text">—</span>`)}
            </span>
          </div>

          <div class="prop">
            <span class="prop-label">${ui.icon("device")}${t("tk_equipment")}</span>
            <span class="prop-value">
              ${staff ? ui.html`
                <select class="select" id="prop-equipment" aria-label="${t("tk_equipment")}"${ticket.client ? "" : " disabled"}>
                  <option value="">${t("comp_equipment_none")}</option>
                  ${clientEquipments.map(
                    (eq) => ui.html`<option value="${eq.id}"${ui.raw(String(eq.id) === String(ticket.equipment?.id || "") ? " selected" : "")}>${eq.asset_tag ? `${eq.asset_tag} · ` : ""}${eq.name}</option>`
                  )}
                </select>
              ` : (ticket.equipment
                  ? ui.html`<span class="equip-prop">
                      <span class="equip-tag">${ticket.equipment.asset_tag || `#${ticket.equipment.id}`}</span>
                      <span class="name">${ticket.equipment.name || ""}</span>
                    </span>`
                  : ui.html`<span class="muted-text">${t("comp_equipment_none")}</span>`)}
            </span>
          </div>

          ${staff && ticket.equipment ? (() => {
            const pfId = ticket.equipment.prontofix_id;
            const pfUrl = ui.prontofixUrl(pfId, ticket.ref);
            return ui.html`
              <div class="prontofix-panel">
                <div class="prontofix-panel-head">
                  <span class="prontofix-label">${ui.icon("zap")}ProntoFix</span>
                  ${pfId
                    ? ui.html`<button type="button" class="copy-ref" id="copy-pf-id" title="${t("pf_copy_id")}">${ui.icon("copy")}${pfId}</button>`
                    : ui.html`<button type="button" class="tag-add" id="set-pf-id">${t("pf_add_id")}</button>`}
                </div>
                ${pfUrl ? ui.html`
                  <div class="prontofix-panel-actions">
                    <a class="btn btn-primary btn-sm btn-block" href="${pfUrl}" id="launch-prontofix">${ui.icon("zap")}${t("pf_connect_btn")}</a>
                    <button type="button" class="icon-btn" id="set-pf-id" title="${t("common_edit")}" aria-label="${t("common_edit")}">${ui.icon("edit")}</button>
                  </div>` : ""}
              </div>`;
          })() : ""}

          <div class="prop">
            <span class="prop-label">${ui.icon("tag")}${t("comp_tags")}</span>
            <span class="prop-value">
              <div class="tag-editor" id="tag-editor">
                ${ticket.tags.map(
                  (tag) => ui.html`
                    <span class="tag">#${tag}${staff ? ui.raw(`<button data-remove-tag="${ui.escapeHtml(tag)}" aria-label="${ui.escapeHtml(tag)}">${ui.icon("close").value}</button>`) : ""}</span>
                  `
                )}
                ${staff ? ui.html`<button class="tag-add" id="tag-add">${t("td_add_tag_btn")}</button>` : (!ticket.tags.length ? ui.html`<span class="muted-text">—</span>` : "")}
              </div>
            </span>
          </div>

          ${!staff && ticket.status !== "closed" ? ui.html`
            <div class="prop">
              <span class="prop-label">${ui.icon("edit")}${t("td_actions")}</span>
              <span class="prop-value" style="justify-content:flex-end;gap:6px">
                <button class="btn btn-sm" id="requester-edit">${ui.icon("edit")}${t("common_edit")}</button>
                ${ticket.status === "resolved" ? ui.html`<button class="btn btn-sm btn-primary" id="requester-reopen">${ui.icon("refresh")}${t("td_reopen")}</button>` : ""}
              </span>
            </div>` : ""}
        </section>

        ${slaCard("sla-card-desktop")}

        ${staff && ticket.events.length ? ui.html`
          <section class="card">
            <div class="props-head"><span>${t("td_history")}</span><span class="muted-text">${ticket.events.length}</span></div>
            <div class="timeline-mini">
              ${ticket.events.slice().reverse().map(
                (event) => ui.html`
                  <div class="event">
                    <span class="event-dot ${ui.raw(eventTone(event))}"></span>
                    <div class="event-text">
                      <strong>${eventLabel(event)}</strong>
                      <time datetime="${event.created_at}">${ui.fmtDateTime(event.created_at)}</time>
                    </div>
                  </div>
                `
              )}
            </div>
          </section>` : ""}
      </aside>
    </div>
  `;

  return {
    html,
    mount(view) {
      const clocks = [...view.querySelectorAll("[data-sla-remaining]")].map((node) => ({
        node,
        clock: node.querySelector("[data-sla-clock]"),
        initial: Number(node.dataset.slaRemaining) || 0,
        start: Date.now(),
      }));
      if (clocks.length) {
        const timer = setInterval(() => {
          if (!clocks[0].node.isConnected) {
            clearInterval(timer);
            return;
          }
          const elapsed = Math.floor((Date.now() - clocks[0].start) / 1000);
          clocks.forEach(({ node, clock, initial }) => {
            const left = Math.max(0, initial - elapsed);
            if (clock) clock.textContent = fmtClock(left);
            node.classList.toggle("expired", left <= 0);
          });
        }, 1000);
      }

      view.querySelector("#copy-ref")?.addEventListener("click", async () => {
        if (await ui.copyText(ticket.ref)) ui.toast(t("td_ref_copied", { ref: ticket.ref }), "info");
      });

      async function patch(payload, message) {
        try {
          const updated = await apiPatch(`/tickets/${ticket.id}`, payload);
          ui.toast(message);
          await loadMeta().catch(() => {});
          refreshView();
          return updated;
        } catch (error) {
          ui.toast(error.message, "error");
          refreshView();
        }
      }

      const handleStatus = (next) => {
        if (next === ticket.status) return;
        patch({ status: next }, t("td_status_updated", { status: ui.statusLabel(next) }));
      };
      const handlePriority = (value) => {
        patch({ priority: value }, t("td_priority_updated"));
      };
      const handleAssignee = (value) => {
        patch(
          { assignee_id: value ? Number(value) : null },
          value ? t("td_assignee_updated") : t("td_assignee_removed")
        );
      };

      view.querySelector("#prop-status")?.addEventListener("change", (event) => handleStatus(event.target.value));
      view.querySelector("#prop-priority")?.addEventListener("change", (event) => handlePriority(event.target.value));
      view.querySelector("#prop-assignee")?.addEventListener("change", (event) => handleAssignee(event.target.value));
      view.querySelectorAll("[data-quick-prop]").forEach((select) => {
        select.addEventListener("change", (event) => {
          const kind = select.dataset.quickProp;
          if (kind === "status") handleStatus(event.target.value);
          else if (kind === "priority") handlePriority(event.target.value);
          else if (kind === "assignee") handleAssignee(event.target.value);
        });
      });
      view.querySelector("#prop-client")?.addEventListener("change", (event) => {
        patch(
          {
            client_id: event.target.value ? Number(event.target.value) : null,
            equipment_id: null,
          },
          t("td_client_updated")
        );
      });
      view.querySelector("#prop-equipment")?.addEventListener("change", (event) => {
        patch(
          { equipment_id: event.target.value ? Number(event.target.value) : null },
          t("td_equipment_updated")
        );
      });
      view.querySelector("#copy-pf-id")?.addEventListener("click", async () => {
        const pfId = ticket.equipment?.prontofix_id;
        if (pfId && (await ui.copyText(pfId))) {
          ui.toast(t("pf_id_copied", { id: pfId }), "info");
        }
      });
      view.querySelector("#set-pf-id")?.addEventListener("click", () => {
        if (!ticket.equipment) return;
        ui.openModal({
          title: t("equip_field_prontofix"),
          subtitle: ticket.equipment.name || "",
          size: "modal-sm",
          body: ui.html`
            <div class="field">
              <label for="pf-id-input">${t("equip_field_prontofix")}</label>
              <input class="input mono" id="pf-id-input" type="text" inputmode="numeric" maxlength="11" value="${ticket.equipment.prontofix_id || ""}" placeholder="${t("equip_prontofix_ph")}">
              <span class="hint">${t("equip_prontofix_hint")}</span>
            </div>
            <div class="auth-error" id="pf-error" role="alert">${ui.icon("alert")}<span></span></div>
          `,
          footer: ui.html`
            <button class="btn" data-cancel>${t("common_cancel")}</button>
            <button class="btn btn-primary" id="save-pf-id">${t("common_save")}</button>
          `,
          onMount(root, close) {
            const input = root.querySelector("#pf-id-input");
            const err = root.querySelector("#pf-error");
            root.querySelector("[data-cancel]").addEventListener("click", close);
            const save = async () => {
              err.classList.remove("show");
              try {
                await apiPatch(`/equipment/${ticket.equipment.id}`, {
                  prontofix_id: input.value.trim() || null,
                });
                close();
                ui.toast(t("td_changes_saved"));
                refreshView();
              } catch (e) {
                err.querySelector("span").textContent = e?.message || t("err_unexpected");
                err.classList.add("show");
              }
            };
            root.querySelector("#save-pf-id").addEventListener("click", save);
            input.addEventListener("keydown", (e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                save();
              }
            });
          },
        });
      });
      view.querySelector("#prop-category")?.addEventListener("change", (event) => {
        patch(
          { category_id: event.target.value ? Number(event.target.value) : null },
          t("td_category_updated")
        );
      });

      view.querySelectorAll("[data-remove-tag]").forEach((button) => {
        button.addEventListener("click", () => {
          const next = ticket.tags.filter((tag) => tag !== button.dataset.removeTag);
          patch({ tags: next }, t("td_tag_removed"));
        });
      });
      view.querySelector("#tag-add")?.addEventListener("click", () => {
        ui.openModal({
          title: t("td_add_tag_title"),
          body: ui.html`
            <div class="field">
              <label for="new-tag">${t("td_tag_label")}</label>
              <input class="input" id="new-tag" maxlength="30" placeholder="${t("td_tag_placeholder")}">
              <span class="hint">${t("td_tag_hint")}</span>
            </div>
          `,
          footer: ui.html`<button class="btn" data-cancel>${t("common_cancel")}</button><button class="btn btn-primary" id="save-tag">${t("td_tag_add")}</button>`,
          onMount(root, close) {
            const input = root.querySelector("#new-tag");
            const save = async () => {
              const value = input.value.trim();
              if (!value) return input.focus();
              const next = [...new Set([...ticket.tags, value.replace(/\s+/g, "-").toLowerCase()])];
              close();
              await patch({ tags: next }, t("td_tag_added"));
            };
            root.querySelector("[data-cancel]").addEventListener("click", close);
            root.querySelector("#save-tag").addEventListener("click", save);
            input.addEventListener("keydown", (event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                save();
              }
            });
            setTimeout(() => input.focus(), 40);
          },
        });
      });

      function editField({ title, value, field, maxlength, textarea }) {
        ui.openModal({
          title,
          body: ui.html`
            <div class="field">
              <label for="edit-field">${title}</label>
              ${textarea
                ? ui.html`<textarea class="textarea" id="edit-field" maxlength="${maxlength}">${value}</textarea>`
                : ui.html`<input class="input" id="edit-field" maxlength="${maxlength}" value="${value}">`}
            </div>
          `,
          footer: ui.html`<button class="btn" data-cancel>${t("common_cancel")}</button><button class="btn btn-primary" id="save-field">${t("common_save")}</button>`,
          onMount(root, close) {
            const input = root.querySelector("#edit-field");
            root.querySelector("[data-cancel]").addEventListener("click", close);
            root.querySelector("#save-field").addEventListener("click", async () => {
              const next = input.value.trim();
              if (!next) {
                input.focus();
                return;
              }
              close();
              await patch({ [field]: next }, t("td_changes_saved"));
            });
            setTimeout(() => input.focus(), 40);
          },
        });
      }

      view.querySelector("#edit-subject")?.addEventListener("click", () =>
        editField({ title: t("td_edit_subject"), value: ticket.subject, field: "subject", maxlength: 200 })
      );
      view.querySelector("#edit-description")?.addEventListener("click", () =>
        editField({ title: t("td_edit_description"), value: ticket.description, field: "description", maxlength: 20000, textarea: true })
      );
      view.querySelector("#requester-edit")?.addEventListener("click", () =>
        editField({ title: t("td_edit_description"), value: ticket.description, field: "description", maxlength: 20000, textarea: true })
      );
      view.querySelector("#requester-reopen")?.addEventListener("click", () => {
        patch({ status: "open" }, t("td_reopened"));
      });

      let mode = "public";
      const composer = view.querySelector("#composer");
      if (composer) {
        const textarea = view.querySelector("#comment-body");
        const attachInput = view.querySelector("#attach-input");
        const attachList = view.querySelector("#attach-list");
        const clearAttach = view.querySelector("#clear-attach");
        const send = view.querySelector("#send-comment");
        let files = [];

        view.querySelectorAll(".composer-tab").forEach((tab) => {
          tab.addEventListener("click", () => {
            mode = tab.dataset.mode;
            view.querySelectorAll(".composer-tab").forEach((node) => {
              const active = node === tab;
              node.classList.toggle("active", active);
              node.setAttribute("aria-selected", String(active));
            });
            composer.classList.toggle("internal-mode", mode === "internal");
            textarea.placeholder =
              mode === "internal" ? t("td_placeholder_internal") : t("td_placeholder_reply");
            textarea.focus();
          });
        });

        function renderFiles() {
          attachList.innerHTML = files
            .map(
              (file, index) => ui.html`
                <span class="tag">${ui.icon("paperclip")}${file.name}
                  <button data-file="${index}" aria-label="${file.name}">${ui.icon("close")}</button>
                </span>
              `
            ).value;
          clearAttach.hidden = files.length === 0;
          attachList.querySelectorAll("[data-file]").forEach((button) => {
            button.addEventListener("click", () => {
              files.splice(Number(button.dataset.file), 1);
              renderFiles();
            });
          });
        }

        attachInput.addEventListener("change", () => {
          files = [...files, ...Array.from(attachInput.files || [])].slice(0, 5);
          renderFiles();
          attachInput.value = "";
        });
        clearAttach.addEventListener("click", () => {
          files = [];
          renderFiles();
        });

        async function submit() {
          const body = textarea.value.trim();
          if (!body && !files.length) {
            textarea.focus();
            return;
          }
          send.disabled = true;
          send.innerHTML = ui.html`${ui.icon("refresh")} ${t("td_sending")}`.value;
          try {
            if (body) {
              await apiPost(`/tickets/${ticket.id}/comments`, {
                body,
                is_internal: staff && mode === "internal",
              });
            }
            if (files.length) {
              const data = new FormData();
              files.forEach((file) => data.append("files", file));
              await api(`/tickets/${ticket.id}/attachments`, { method: "POST", body: data });
            }
            ui.toast(files.length ? t("td_sent_with_files") : t("td_sent"));
            await loadMeta().catch(() => {});
            refreshView();
          } catch (error) {
            ui.toast(error.message, "error");
            send.disabled = false;
            send.innerHTML = ui.html`${ui.icon("send")} ${t("td_send")}`.value;
          }
        }

        send.addEventListener("click", submit);
        textarea.addEventListener("keydown", (event) => {
          if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
            event.preventDefault();
            submit();
          }
        });
      }
    },
  };
}

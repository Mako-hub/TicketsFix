/* Tickets list view with filters, bulk actions and pagination. */

import { api, apiPost } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { state, isStaff, loadMeta, refreshView } from "../store.js";
import { openTicketComposer } from "./compose.js";

function sortMap() {
  return {
    updated: t("tk_sort_updated"),
    created: t("tk_sort_created"),
    oldest: t("tk_sort_oldest"),
    priority: t("tk_sort_priority"),
    due: t("tk_sort_due"),
  };
}

function viewLabel(view) {
  return { mine: t("nav_mine"), unassigned: t("nav_unassigned") }[view] || view;
}

function currentQuery() {
  return Object.fromEntries(
    new URLSearchParams((window.location.hash.split("?")[1] || "").toString())
  );
}

function go(params) {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value != null)
  );
  const query = new URLSearchParams(clean).toString();
  window.location.hash = `#/tickets${query ? `?${query}` : ""}`;
}

function setFilter(key, value) {
  const query = currentQuery();
  if (value) query[key] = value;
  else delete query[key];
  delete query.page;
  go(query);
}

export async function renderTickets(route) {
  const query = route.query || {};
  const page = Math.max(1, Number(query.page) || 1);
  const staff = isStaff();

  if (!state.meta) await loadMeta();
  const data = await api(
    "/tickets?" +
      new URLSearchParams({
        ...Object.fromEntries(Object.entries(query).filter(([, v]) => v)),
        page: String(page),
        per_page: "15",
      }).toString()
  );

  const categories = state.meta?.categories || [];
  const agents = state.meta?.agents || [];
  const statuses = ui.statusMap();
  const priorities = ui.priorityMap();
  const activeFilters = [];
  const addChip = (key, label) => activeFilters.push({ key, label });

  if (query.q) addChip("q", `“${query.q}”`);
  if (query.status) addChip("status", ui.statusLabel(query.status));
  if (query.priority) addChip("priority", ui.priorityLabel(query.priority));
  if (query.category_id) {
    const category = categories.find((c) => String(c.id) === String(query.category_id));
    addChip("category_id", category?.name || t("tk_category_fallback"));
  }
  if (query.assignee) {
    const agent = agents.find((a) => String(a.id) === String(query.assignee));
    addChip("assignee", agent?.name || t("tk_assignee_fallback"));
  }
  if (query.tag) addChip("tag", `#${query.tag}`);
  if (query.sla) {
    addChip(
      "sla",
      { breached: t("tk_sla_breached_chip"), at_risk: t("tk_sla_at_risk_chip") }[query.sla] || query.sla
    );
  }
  if (query.view) addChip("view", viewLabel(query.view));

  const exportParams = new URLSearchParams(
    Object.fromEntries(Object.entries(query).filter(([k, v]) => v && k !== "page"))
  ).toString();
  const exportUrl = `/api/tickets/export.csv${exportParams ? `?${exportParams}` : ""}`;

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${query.view === "mine" ? t("tk_eyebrow_mine") : query.view === "unassigned" ? t("tk_eyebrow_unassigned") : t("tk_eyebrow_default")}</p>
        <h1 class="page-title">${query.view ? viewLabel(query.view) : t("nav_tickets")}</h1>
        <p class="page-sub">
          ${data.total} ${data.total === 1 ? t("tk_count_one") : t("tk_count_many")}
          ${query.q ? t("tk_count_query", { q: query.q }) : staff ? t("tk_count_total") : t("tk_count_yours")}
        </p>
      </div>
      <div class="page-actions">
        <a class="btn" href="${exportUrl}" download>${ui.icon("download")} ${t("tk_export_csv")}</a>
        <a class="btn" href="#/dashboard">${ui.icon("grid")} ${t("nav_dashboard")}</a>
        <button class="btn btn-primary" id="new-ticket">${ui.icon("plus")} ${t("dash_new_ticket")}</button>
      </div>
    </div>

    <section class="card table-card">
      <div class="toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="filter-q" type="search" value="${query.q || ""}" placeholder="${t("tk_search_placeholder")}" aria-label="${t("nav_search_aria")}">
        </div>
        <select class="select" id="filter-status" aria-label="${t("tk_col_status")}">
          ${ui.options(statuses, query.status || "", { includeEmpty: t("tk_all_statuses") })}
        </select>
        <select class="select" id="filter-priority" aria-label="${t("tk_col_priority")}">
          ${ui.options(priorities, query.priority || "", { includeEmpty: t("tk_all_priorities") })}
        </select>
        <select class="select" id="filter-category" aria-label="${t("tk_category_fallback")}">
          <option value="">${t("tk_all_categories")}</option>
          ${categories.map(
            (category) => ui.html`<option value="${category.id}"${ui.raw(String(category.id) === String(query.category_id || "") ? " selected" : "")}>${category.name}</option>`
          )}
        </select>
        ${staff ? ui.html`
          <select class="select" id="filter-assignee" aria-label="${t("tk_assignee_fallback")}">
            <option value="">${t("tk_all_team")}</option>
            ${agents.map(
              (agent) => ui.html`<option value="${agent.id}"${ui.raw(String(agent.id) === String(query.assignee || "") ? " selected" : "")}>${agent.name}</option>`
            )}
          </select>` : ""}
        <div class="toolbar-spacer"></div>
        <select class="select" id="filter-sort" aria-label="${t("tk_sort_updated")}">
          ${ui.options(sortMap(), query.sort || "updated")}
        </select>
        <button class="icon-btn" id="clear-filters" title="${t("tk_clear_filters")}" aria-label="${t("tk_clear_filters")}"${activeFilters.length ? "" : " disabled"}>
          ${ui.icon("refresh")}
        </button>
      </div>

      ${activeFilters.length ? ui.html`
        <div class="active-filters">
          ${activeFilters.map(
            (chip) => ui.html`
              <span class="filter-chip">
                ${chip.label}
                <button data-remove="${chip.key}" aria-label="${t("tk_remove_filter", { label: chip.label })}">${ui.icon("close")}</button>
              </span>
            `
          )}
          <button class="btn btn-ghost btn-sm" id="clear-all">${t("common_clear_all")}</button>
        </div>
      ` : ""}

      ${staff ? ui.html`
        <div class="bulk-bar" id="bulk-bar" hidden>
          <strong id="bulk-label">${t("tk_selected", { n: 0 })}</strong>
          <button class="btn btn-sm" data-bulk="assign_me">${ui.icon("user")} ${t("tk_bulk_assign_me")}</button>
          <button class="btn btn-sm" data-bulk="unassign">${ui.icon("layers")} ${t("tk_bulk_unassign")}</button>
          <select class="select" id="bulk-status" aria-label="${t("tk_bulk_status")}">
            <option value="">${t("tk_bulk_status")}</option>
            ${ui.options(statuses, "")}
          </select>
          <select class="select" id="bulk-priority" aria-label="${t("tk_bulk_priority")}">
            <option value="">${t("tk_bulk_priority")}</option>
            ${ui.options(priorities, "")}
          </select>
          <button class="btn btn-ghost btn-sm" id="bulk-clear">${t("common_cancel")}</button>
        </div>
      ` : ""}

      <div style="overflow-x:auto">
        ${data.items.length
          ? ui.html`
            <table class="table">
              <thead>
                <tr>
                  ${staff ? ui.html`<th class="col-check"><input type="checkbox" id="select-all" aria-label="${t("tk_select_all")}"></th>` : ""}
                  <th class="col-ref">${t("tk_col_ref")}</th>
                  <th class="col-subject">${t("tk_col_subject")}</th>
                  <th class="col-person">${t("tk_col_requester")}</th>
                  <th class="col-pri">${t("tk_col_priority")}</th>
                  <th class="col-status">${t("tk_col_status")}</th>
                  <th class="col-sla">${t("tk_col_sla")}</th>
                  <th class="col-date">${t("tk_col_updated")}</th>
                </tr>
              </thead>
              <tbody>
                ${data.items.map(
                  (ticket) => ui.html`
                    <tr class="clickable" data-ticket="${ticket.id}" tabindex="0">
                      ${staff ? ui.html`<td class="col-check"><input type="checkbox" class="row-check" value="${ticket.id}" aria-label="${ticket.ref}"></td>` : ""}
                      <td><span class="ref-code">${ticket.ref}</span></td>
                      <td>
                        <div class="ticket-subject">
                          <strong>${ticket.subject}</strong>
                          <div class="tags">
                            ${ticket.category ? ui.html`<span class="tag">${ticket.category.name}</span>` : ""}
                            ${ticket.tags.slice(0, 3).map((tag) => ui.html`<span class="tag">#${tag}</span>`)}
                            ${ticket.comments_count ? ui.html`<span class="tag">${ui.icon("message")}${ticket.comments_count}</span>` : ""}
                            ${ticket.attachments_count ? ui.html`<span class="tag">${ui.icon("paperclip")}${ticket.attachments_count}</span>` : ""}
                          </div>
                        </div>
                      </td>
                      <td>
                        <div class="person">
                          ${ui.avatar(ticket.requester, "avatar-sm")}
                          <span class="name">${ticket.requester?.name || "—"}</span>
                        </div>
                      </td>
                      <td>${ui.priorityBadge(ticket.priority)}</td>
                      <td>${ui.statusBadge(ticket.status)}</td>
                      <td>${ui.slaBadge(ticket)}</td>
                      <td><span class="muted-text">${ui.fmtRelative(ticket.last_activity_at)}</span></td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          `
          : ui.emptyState({
              iconName: "search",
              title: t("tk_empty_title"),
              message: activeFilters.length ? t("tk_empty_filtered") : t("tk_empty_fresh"),
              action: ui.html`<button class="btn btn-primary" id="empty-new">${ui.icon("plus")} ${t("dash_new_ticket")}</button>`,
            })}
      </div>

      ${data.pages > 1 ? ui.html`
        <nav class="pagination" aria-label="Pagination">
          <span>${t("tk_pagination", { from: (data.page - 1) * data.per_page + 1, to: Math.min(data.total, data.page * data.per_page), total: data.total })}</span>
          <div class="pages">
            <button class="page-btn" data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""} aria-label="${t("tk_prev_page")}">${ui.icon("chevron-left", "icon-sm")}</button>
            ${ui.pageNumbers(data.page, data.pages).map((n) =>
              n === "…"
                ? ui.html`<span class="muted-text" style="padding:0 4px">…</span>`
                : ui.html`<button class="page-btn ${n === data.page ? "active" : ""}" data-page="${n}">${n}</button>`
            )}
            <button class="page-btn" data-page="${data.page + 1}" ${data.page >= data.pages ? "disabled" : ""} aria-label="${t("tk_next_page")}">${ui.icon("chevron-right", "icon-sm")}</button>
          </div>
        </nav>
      ` : ""}
    </section>
  `;

  return {
    html,
    mount(view) {
      view.querySelector("#new-ticket")?.addEventListener("click", () => openTicketComposer());
      view.querySelector("#empty-new")?.addEventListener("click", () => openTicketComposer());

      view.querySelector("#filter-q")?.addEventListener(
        "input",
        ui.debounce((event) => setFilter("q", event.target.value.trim()), 420)
      );

      [
        ["filter-status", "status"],
        ["filter-priority", "priority"],
        ["filter-category", "category_id"],
        ["filter-assignee", "assignee"],
        ["filter-sort", "sort"],
      ].forEach(([id, key]) => {
        view.querySelector(`#${id}`)?.addEventListener("change", (event) => {
          if (key === "sort" && event.target.value === "updated") setFilter(key, "");
          else setFilter(key, event.target.value);
        });
      });

      view.querySelectorAll("[data-remove]").forEach((button) => {
        button.addEventListener("click", () => setFilter(button.dataset.remove, ""));
      });
      view.querySelector("#clear-all")?.addEventListener("click", () => go({}));
      view.querySelector("#clear-filters")?.addEventListener("click", () => go({}));

      view.querySelectorAll("[data-page]").forEach((button) => {
        button.addEventListener("click", () => {
          const target = Number(button.dataset.page);
          if (!target || target < 1 || target > data.pages) return;
          const next = currentQuery();
          if (target === 1) delete next.page;
          else next.page = String(target);
          go(next);
        });
      });

      view.querySelectorAll("tr[data-ticket]").forEach((row) => {
        row.addEventListener("click", (event) => {
          if (event.target.closest("input, button, a")) return;
          window.location.hash = `#/tickets/${row.dataset.ticket}`;
        });
        row.addEventListener("keydown", (event) => {
          if (event.target.closest("input, button, a")) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            window.location.hash = `#/tickets/${row.dataset.ticket}`;
          }
        });
      });

      if (!staff) return;

      const checks = [...view.querySelectorAll(".row-check")];
      const bar = view.querySelector("#bulk-bar");
      const labelNode = view.querySelector("#bulk-label");
      const selectAll = view.querySelector("#select-all");

      const selected = () => [...view.querySelectorAll(".row-check:checked")].map((c) => Number(c.value));

      function syncBulk() {
        const ids = selected();
        if (labelNode) labelNode.textContent = t("tk_selected", { n: ids.length });
        bar.hidden = ids.length === 0;
        if (selectAll) {
          selectAll.checked = ids.length > 0 && ids.length === checks.length;
          selectAll.indeterminate = ids.length > 0 && ids.length < checks.length;
        }
      }

      checks.forEach((check) => check.addEventListener("change", syncBulk));
      selectAll?.addEventListener("change", () => {
        checks.forEach((check) => {
          check.checked = selectAll.checked;
        });
        syncBulk();
      });

      async function runBulk(action, value = null, label = t("tk_bulk_updated")) {
        const ids = selected();
        if (!ids.length) return;
        try {
          const result = await apiPost("/tickets/bulk", { ids, action, value });
          if (result.errors?.length) {
            ui.toast(t("tk_bulk_partial_err", { ok: result.updated, err: result.errors.length }), "error");
          } else {
            ui.toast(label);
          }
          refreshView();
        } catch (error) {
          ui.toast(error.message, "error");
        }
      }

      view.querySelectorAll("[data-bulk]").forEach((button) => {
        button.addEventListener("click", () => {
          const action = button.dataset.bulk;
          const label = action === "assign_me" ? t("tk_bulk_assigned_me") : t("tk_bulk_unassigned");
          runBulk(action, null, label);
        });
      });

      view.querySelector("#bulk-status")?.addEventListener("change", (event) => {
        if (event.target.value) runBulk("status", event.target.value, t("tk_bulk_status_ok"));
      });
      view.querySelector("#bulk-priority")?.addEventListener("change", (event) => {
        if (event.target.value) runBulk("priority", event.target.value, t("tk_bulk_priority_ok"));
      });
      view.querySelector("#bulk-clear")?.addEventListener("click", () => {
        checks.forEach((check) => (check.checked = false));
        syncBulk();
      });
    },
  };
}

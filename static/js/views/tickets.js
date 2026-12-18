/* Tickets list view — compact spreadsheet/tracker layout with summary strip,
   single-line rows, inline filters, bulk actions and pagination. */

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

function slaText(ticket) {
  const sla = ticket.sla || {};
  const closed = ["resolved", "closed"].includes(ticket.status);
  const st = closed ? (sla.resolution?.state || "none") : sla.overall || "none";
  if (st === "none") return { cls: "none", label: "—" };
  if (st === "breached") {
    const cands = [sla.response, sla.resolution]
      .filter((p) => p && p.state === "breached" && typeof p.remaining_seconds === "number")
      .map((p) => -p.remaining_seconds);
    return {
      cls: "breached",
      label: cands.length ? t("sla_breached_dur", { dur: ui.fmtDuration(Math.min(...cands)) }) : t("sla_breached"),
    };
  }
  if (st === "at_risk") {
    const cands = [sla.resolution, sla.response]
      .filter((p) => p && typeof p.remaining_seconds === "number" && p.remaining_seconds > 0)
      .map((p) => p.remaining_seconds);
    return {
      cls: "at_risk",
      label: cands.length ? t("sla_remaining", { dur: ui.fmtDuration(Math.min(...cands)) }) : t("sla_at_risk"),
    };
  }
  if (st === "met") return { cls: "met", label: t("sla_met") };
  return { cls: "on_track", label: t("sla_on_track") };
}

export async function renderTickets(route) {
  const query = route.query || {};
  const page = Math.max(1, Number(query.page) || 1);
  const staff = isStaff();

  if (!state.meta) await loadMeta();
  const [data, summary] = await Promise.all([
    api(
      "/tickets?" +
        new URLSearchParams({
          ...Object.fromEntries(Object.entries(query).filter(([, v]) => v)),
          page: String(page),
          per_page: "30",
        }).toString()
    ),
    api("/dashboard").catch(() => null),
  ]);

  const categories = state.meta?.categories || [];
  const agents = state.meta?.agents || [];
  const statuses = ui.statusMap();
  const priorities = ui.priorityMap();
  const activeFilters = [];
  const addChip = (key, label) => activeFilters.push({ key, label });
  const panelFilterCount =
    ["status", "priority", "category_id", "assignee", "tag", "sla", "view"].filter((k) => query[k]).length +
    (query.sort && query.sort !== "updated" ? 1 : 0);
  const panelOpen = panelFilterCount > 0;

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

  // Summary strip metrics (total, priority bars, 4 key statuses)
  const sc = summary?.status_counts || {};
  const pc = summary?.priority_counts || {};
  const totalAll = summary
    ? Object.values(sc).reduce((sum, n) => sum + (Number(n) || 0), 0)
    : data.total;
  const priKeys = ["urgent", "high", "normal", "low"];
  const priMax = Math.max(1, ...priKeys.map((k) => Number(pc[k]) || 0));
  const stripStatuses = ["in_progress", "open", "waiting", "resolved"];

  const html = ui.html`
    <div class="sheet-head">
      <div class="sheet-title-wrap">
        <h1 class="sheet-title">${query.view ? viewLabel(query.view) : t("nav_tickets")}</h1>
        <span class="sheet-count">
          ${data.total} ${data.total === 1 ? t("tk_count_one") : t("tk_count_many")}
          ${query.q ? t("tk_count_query", { q: query.q }) : ""}
        </span>
      </div>
      <div class="sheet-actions">
        <a class="btn btn-sm" href="${exportUrl}" download>${ui.icon("download")} ${t("tk_export_csv")}</a>
        <a class="btn btn-sm" href="#/dashboard">${ui.icon("grid")} ${t("nav_dashboard")}</a>
        <button class="btn btn-primary btn-sm" id="new-ticket">${ui.icon("plus")} ${t("dash_new_ticket")}</button>
      </div>
    </div>

    ${summary ? ui.html`
      <section class="tracker-strip tracker-strip-tickets" aria-label="${t("dash_kpis_aria")}">
        <button type="button" class="tracker-cell tracker-total ${!query.status && !query.priority && !query.view && !query.sla ? "active" : ""}" data-strip-reset>
          <span class="tracker-num">${totalAll}</span>
          <span class="tracker-lbl">${t("tk_total_label")}</span>
        </button>

        <div class="tracker-chart" role="group" aria-label="${t("tk_col_priority")}">
          ${priKeys.map((p) => {
            const count = Number(pc[p]) || 0;
            const pct = count ? Math.max(16, Math.round((count / priMax) * 100)) : 6;
            const active = query.priority === p;
            return ui.html`
              <button type="button" class="tracker-bar-col ${active ? "active" : ""}" data-strip-priority="${p}" title="${priorities[p].label}: ${count}">
                <span class="tracker-bar-val">${count}</span>
                <span class="tracker-bar-track"><span class="tracker-bar-fill pri-${p}" style="height:${pct}%"></span></span>
                <span class="tracker-bar-lbl">${priorities[p].label}</span>
              </button>
            `;
          })}
        </div>

        <div class="tracker-statuses" role="group" aria-label="${t("tk_col_status")}">
          ${stripStatuses.map((st) => {
            const count = Number(sc[st]) || 0;
            const active = query.status === st;
            return ui.html`
              <button type="button" class="tracker-cell tracker-st st-${st} ${active ? "active" : ""}" data-strip-status="${st}">
                <span class="tracker-num">${count}</span>
                <span class="tracker-lbl">${statuses[st].label}</span>
              </button>
            `;
          })}
        </div>
      </section>
    ` : ""}

    <section class="card sheet-card">
      <div class="sheet-toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="filter-q" type="search" value="${query.q || ""}" placeholder="${t("tk_search_placeholder")}" aria-label="${t("nav_search_aria")}">
        </div>
        <button type="button" class="btn btn-sm sheet-mobile-filter-btn" id="toggle-filters" aria-expanded="${panelOpen}" aria-controls="sheet-filter-panel">
          ${ui.icon("filter")} ${t("tk_filters")}${panelFilterCount ? ui.raw(`<span class="filter-count">${panelFilterCount}</span>`) : ""}
        </button>
        <div class="sheet-filter-controls${panelOpen ? " is-open" : ""}" id="sheet-filter-panel">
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
          <select class="select" id="filter-sort" aria-label="${t("tk_sort_updated")}">
            ${ui.options(sortMap(), query.sort || "updated")}
          </select>
          <button class="icon-btn sheet-reset" id="clear-filters" title="${t("tk_clear_filters")}" aria-label="${t("tk_clear_filters")}"${activeFilters.length ? "" : " disabled"}>
            ${ui.icon("refresh")}
          </button>
        </div>
      </div>

      ${activeFilters.length ? ui.html`
        <div class="active-filters sheet-filters">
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

      <div class="sheet-wrap">
        ${data.items.length
          ? ui.html`
            <table class="sheet-table">
              <thead>
                <tr>
                  ${staff ? ui.html`<th class="sc-check"><input type="checkbox" id="select-all" aria-label="${t("tk_select_all")}"></th>` : ""}
                  <th class="sc-ref">${t("tk_col_ref")}</th>
                  <th class="sc-date">${t("tk_col_opened")}</th>
                  <th class="sc-req">${t("tk_col_requester")}</th>
                  <th class="sc-subj">${t("tk_col_subject")}</th>
                  ${staff ? ui.html`<th class="sc-agent">${t("tk_assignee_fallback")}</th>` : ""}
                  <th class="sc-status">${t("tk_col_status")}</th>
                  <th class="sc-pri">${t("tk_col_priority")}</th>
                  <th class="sc-sla">${t("tk_col_sla")}</th>
                </tr>
              </thead>
              <tbody>
                ${data.items.map((ticket) => {
                  const st = statuses[ticket.status] || statuses.open;
                  const pri = priorities[ticket.priority] || priorities.normal;
                  const sla = slaText(ticket);
                  const requester = ticket.client?.name || ticket.requester?.name || "—";
                  const assignee = ticket.assignee?.name || "—";
                  return ui.html`
                    <tr class="clickable" data-ticket="${ticket.id}" tabindex="0">
                      ${staff ? ui.html`<td class="sc-check"><input type="checkbox" class="row-check" value="${ticket.id}" aria-label="${ticket.ref}"></td>` : ""}
                      <td class="sc-ref"><span class="s-ref">${ticket.ref}</span></td>
                      <td class="sc-date" title="${ui.fmtDateTime(ticket.created_at)}">${ui.fmtShortDate(ticket.created_at)}</td>
                      <td class="sc-req" title="${requester}">${requester}</td>
                      <td class="sc-subj" title="${ticket.subject}">
                        <span class="s-subj-line"><span class="s-subj">${ticket.subject}</span>${ticket.comments_count ? ui.html`<span class="s-meta"> (${ticket.comments_count})</span>` : ""}</span>
                        <span class="s-mobile-meta">
                          <span class="s-tag ${ui.raw(pri.cls)}">${pri.label}</span>
                          <span class="s-sla ${ui.raw(sla.cls)}">${sla.label}</span>
                        </span>
                      </td>
                      ${staff ? ui.html`<td class="sc-agent ${ticket.assignee ? "" : "is-empty"}" title="${assignee}">${assignee}</td>` : ""}
                      <td class="sc-status"><span class="s-tag ${ui.raw(st.cls)}">${st.label}</span></td>
                      <td class="sc-pri"><span class="s-tag ${ui.raw(pri.cls)}">${pri.label}</span></td>
                      <td class="sc-sla"><span class="s-sla ${ui.raw(sla.cls)}">${sla.label}</span></td>
                    </tr>
                  `;
                })}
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
        <nav class="pagination sheet-pagination" aria-label="Pagination">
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

      const filterToggle = view.querySelector("#toggle-filters");
      filterToggle?.addEventListener("click", () => {
        const panel = view.querySelector("#sheet-filter-panel");
        const open = panel?.classList.toggle("is-open");
        filterToggle.setAttribute("aria-expanded", String(Boolean(open)));
      });

      view.querySelector("[data-strip-reset]")?.addEventListener("click", () => go({}));
      view.querySelectorAll("[data-strip-status]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = btn.dataset.stripStatus;
          setFilter("status", query.status === val ? "" : val);
        });
      });
      view.querySelectorAll("[data-strip-priority]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = btn.dataset.stripPriority;
          setFilter("priority", query.priority === val ? "" : val);
        });
      });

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

/* Dashboard view. */

import { api } from "../api.js";
import * as ui from "../ui.js";
import { getLocale, t } from "../i18n.js";
import { state, isStaff } from "../store.js";

function quickTicket(ticket) {
  return ui.html`
    <a class="mini-ticket" href="#/tickets/${ticket.id}">
      ${ui.priorityBadge(ticket.priority)}
      <span class="mini-body">
        <strong>${ticket.subject}</strong>
        <small class="ref">${ticket.ref} · ${ticket.category?.name || t("common_general")}</small>
      </span>
      ${ui.avatar(ticket.assignee, "avatar-sm")}
    </a>
  `;
}

export async function renderDashboard() {
  const data = await api("/dashboard");
  const staff = isStaff();
  const k = data.kpis;
  const volumeMax = Math.max(1, ...data.volume.map((d) => Math.max(d.created, d.resolved)));

  const statusTotal = Object.values(data.status_counts).reduce((sum, n) => sum + n, 0) || 1;
  const statusColors = {
    open: "var(--primary)",
    in_progress: "var(--info)",
    waiting: "var(--warning)",
    resolved: "var(--success)",
    closed: "var(--muted-2)",
  };
  let acc = 0;
  const segments = Object.entries(data.status_counts)
    .filter(([, n]) => n > 0)
    .map(([status, n]) => {
      const start = (acc / statusTotal) * 100;
      acc += n;
      const end = (acc / statusTotal) * 100;
      return `${statusColors[status]} ${start}% ${end}%`;
    });

  const shortDateFmt = new Intl.DateTimeFormat(getLocale(), { day: "2-digit", month: "short" });
  const dayLabels = data.volume.map((d) => {
    const date = new Date(`${d.date}T12:00:00`);
    return shortDateFmt.format(date);
  });
  const statuses = ui.statusMap();
  const priorities = ui.priorityMap();

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${data.scope === "team" ? t("dash_eyebrow_team") : t("dash_eyebrow_personal")}</p>
        <h1 class="page-title">${t("dash_hello", { name: state.user.name.split(" ")[0] })}</h1>
        <p class="page-sub">${data.scope === "team" ? t("dash_sub_team") : t("dash_sub_personal")}</p>
      </div>
      <div class="page-actions">
        <a class="btn" href="#/tickets?view=${staff ? "unassigned" : "mine"}">
          ${ui.icon(staff ? "layers" : "inbox")} ${staff ? t("nav_unassigned") : t("nav_mine")}
        </a>
        <button class="btn btn-primary" id="new-ticket">
          ${ui.icon("plus")} ${t("dash_new_ticket")}
        </button>
      </div>
    </div>

    ${k.at_risk ? ui.html`
      <a class="risk-banner" href="#/tickets?sla=at_risk">
        <span class="risk-banner-icon" aria-hidden="true">${ui.icon("alert")}</span>
        <span class="risk-banner-text">
          <strong>${t("dash_risk_title")}</strong>
          <span>${t(k.at_risk === 1 ? "dash_risk_one" : "dash_risk_many", { n: k.at_risk })}</span>
        </span>
        <span class="risk-banner-cta">${t("dash_risk_cta")} ${ui.icon("chevron-right")}</span>
      </a>
    ` : ""}

    <section class="kpi-grid" aria-label="${t("dash_kpis_aria")}">
      <article class="kpi" style="--kpi-color:${staff ? "var(--primary)" : "var(--info)"}">
        <div class="kpi-top">
          <span class="kpi-icon">${ui.icon("inbox")}</span>
        </div>
        <p class="kpi-value">${k.open}</p>
        <p class="kpi-label">${staff ? t("dash_kpi_open_team") : t("dash_kpi_open_personal")}</p>
        <div class="kpi-foot">
          ${ui.icon("activity", "icon-sm")}${t("dash_kpi_resolved_7d", { n: k.resolved_7d })}
          ${data.kpis.created_7d ? ui.html`<span class="badge st-open no-dot kpi-week">${t("dash_this_week", { n: data.kpis.created_7d })}</span>` : ""}
        </div>
      </article>

      ${staff ? ui.html`
        <article class="kpi" style="--kpi-color:var(--info)">
          <div class="kpi-top"><span class="kpi-icon">${ui.icon("layers")}</span></div>
          <p class="kpi-value">${k.unassigned}</p>
          <p class="kpi-label">${t("dash_kpi_unassigned")}</p>
          <div class="kpi-foot"><a class="card-link" href="#/tickets?view=unassigned">${t("dash_kpi_assign_queue")} ${ui.icon("arrow-up-right", "icon-sm")}</a></div>
        </article>` : ""}

      <article class="kpi" style="--kpi-color:var(--danger)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("alert")}</span></div>
        <p class="kpi-value">${k.overdue}</p>
        <p class="kpi-label">${t("dash_kpi_overdue")}</p>
        <div class="kpi-foot"><a class="card-link" href="#/tickets?sla=breached">${t("dash_kpi_review")} ${ui.icon("arrow-up-right", "icon-sm")}</a></div>
      </article>

      <article class="kpi" style="--kpi-color:var(--warning)">
        <div class="kpi-top"><span class="kpi-icon">${ui.icon("clock")}</span></div>
        <p class="kpi-value">${k.at_risk}</p>
        <p class="kpi-label">${t("dash_kpi_at_risk")}</p>
        <div class="kpi-foot">
          ${k.sla_compliance_pct == null
            ? ui.html`<span class="text-muted">${t("dash_kpi_no_compliance")}</span>`
            : ui.html`${t("dash_kpi_compliance", { pct: k.sla_compliance_pct })}`}
        </div>
      </article>
    </section>

    <div class="dash-grid">
      <section class="card">
        <header class="card-head">
          <div>
            <h2 class="card-title">${t("dash_volume_title")}</h2>
            <p class="card-sub">${t("dash_volume_sub")}</p>
          </div>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:var(--primary)"></span>${t("dash_volume_created")}</span>
            <span><span class="legend-dot" style="background:var(--success)"></span>${t("dash_volume_resolved")}</span>
          </div>
        </header>
        <div class="card-body">
          <div class="chart">
            <div class="chart-body" role="img" aria-label="${t("dash_volume_aria")}">
              ${data.volume.map(
                (day, index) => ui.html`
                  <div class="chart-col" title="${t("dash_volume_tooltip", { date: day.date, created: day.created, resolved: day.resolved })}">
                    <div class="chart-pair">
                      <div class="chart-bar created" style="height:${Math.max(2, (day.created / volumeMax) * 100)}%"></div>
                      <div class="chart-bar resolved" style="height:${Math.max(2, (day.resolved / volumeMax) * 100)}%"></div>
                    </div>
                    <span class="chart-x">${index % 2 === 0 ? dayLabels[index] : ""}</span>
                  </div>
                `
              )}
            </div>
          </div>
        </div>
      </section>

      <section class="card">
        <header class="card-head">
          <h2 class="card-title">${t("dash_by_status")}</h2>
        </header>
        <div class="card-body">
          <div class="donut-wrap">
            <div class="donut" style="--segments:${ui.raw(segments.join(", ") || "var(--surface-3) 0% 100%")}">
              <div class="donut-center">
                <strong>${statusTotal === 1 && !Object.values(data.status_counts).some(Boolean) ? 0 : statusTotal}</strong>
                <span>${t("dash_tickets_unit")}</span>
              </div>
            </div>
            <div class="legend">
              ${["open", "in_progress", "waiting", "resolved", "closed"].map(
                (status) => ui.html`
                  <a class="legend-row" href="#/tickets?status=${status}">
                    <span class="dot" style="background:${statusColors[status]}"></span>
                    <span>${statuses[status].label}</span>
                    <strong>${data.status_counts[status] || 0}</strong>
                  </a>
                `
              )}
            </div>
          </div>
        </div>
      </section>
    </div>

    <div class="dash-grid ${staff ? "" : "equal"}">
      <section class="card" style="overflow:hidden">
        <header class="card-head">
          <div>
            <h2 class="card-title">${staff ? t("dash_recent_team") : t("dash_recent_personal")}</h2>
            <p class="card-sub">${staff ? t("dash_recent_sub_team") : t("dash_recent_sub_personal")}</p>
          </div>
          <a class="card-link" href="#/tickets">${t("common_view_all")} ${ui.icon("chevron-right", "icon-sm")}</a>
        </header>
        <div class="list">
          ${data.recent.length
            ? data.recent.map(
                (ticket) => ui.html`
                  <a class="list-row" href="#/tickets/${ticket.id}">
                    ${ui.statusBadge(ticket.status)}
                    <span class="grow">
                      <strong>${ticket.subject}</strong>
                      <small>${ticket.ref} · ${ui.fmtRelative(ticket.last_activity_at)} · ${ticket.requester?.name || ""}</small>
                    </span>
                    ${ui.slaBadge(ticket)}
                  </a>
                `
              )
            : ui.html`<div class="empty"><p>${t("dash_no_activity")}</p></div>`}
        </div>
      </section>

      ${staff ? ui.html`
        <section class="card">
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("dash_workload_title")}</h2>
              <p class="card-sub">${t("dash_workload_sub")}</p>
            </div>
          </header>
          <div>
            ${data.workload.map((person) => {
              const max = Math.max(1, ...data.workload.map((p) => p.active));
              const pct = Math.round((person.active / max) * 100);
              return ui.html`
                <div class="workload-row">
                  <div class="workload-top">
                    ${ui.avatar(person, "avatar-sm")}
                    <span class="name">${person.name}</span>
                    <span class="count">${t("dash_workload_active", { n: person.active })}</span>
                  </div>
                  <div class="load-bar"><span class="${person.overdue ? "warn" : ""}" style="width:${Math.max(4, pct)}%"></span></div>
                  ${person.overdue ? ui.html`<p style="font-size:11px;color:var(--danger);margin-top:5px">${t(person.overdue === 1 ? "dash_workload_overdue_one" : "dash_workload_overdue_many", { n: person.overdue })}</p>` : ""}
                </div>
              `;
            })}
          </div>
        </section>
      ` : ui.html`
        <section class="card">
          <header class="card-head">
            <h2 class="card-title">${t("dash_priority_title")}</h2>
          </header>
          <div class="card-body">
            <div class="legend">
              ${["urgent", "high", "normal", "low"].map(
                (priority) => ui.html`
                  <div class="legend-row">
                    <span class="dot" style="background:${priority === "urgent" ? "var(--danger)" : priority === "high" ? "var(--warning)" : priority === "normal" ? "var(--info)" : "var(--muted-2)"}"></span>
                    <span>${priorities[priority].label}</span>
                    <strong>${data.priority_counts[priority] || 0}</strong>
                  </div>
                `
              )}
            </div>
            <div class="divider"></div>
            <p class="text-sm text-muted">${t("dash_avg_first_response")} <strong style="color:var(--ink)">${ui.fmtMinutes(k.avg_first_response_minutes)}</strong></p>
            <p class="text-sm text-muted mt-8">${t("dash_avg_resolution")} <strong style="color:var(--ink)">${ui.fmtMinutes(k.avg_resolution_minutes)}</strong></p>
          </div>
        </section>
      `}
    </div>

    <div class="dash-grid equal">
      <section class="card" style="overflow:hidden">
        <header class="card-head">
          <div>
            <h2 class="card-title">${t("dash_my_queue")}</h2>
            <p class="card-sub">${staff ? t("dash_my_queue_team") : t("dash_my_queue_personal")}</p>
          </div>
          <a class="card-link" href="#/tickets?view=mine">${t("common_open")} ${ui.icon("chevron-right", "icon-sm")}</a>
        </header>
        ${data.my_queue.length ? ui.html`<div class="list">${data.my_queue.map(quickTicket)}</div>` : ui.emptyState({ iconName: "check-circle", title: t("dash_all_caught_up"), message: t("dash_no_pending_queue") })}
      </section>

      <section class="card" style="overflow:hidden">
        <header class="card-head">
          <div>
            <h2 class="card-title">${staff ? t("nav_unassigned") : t("dash_categories_title")}</h2>
            <p class="card-sub">${staff ? t("dash_unassigned_sub") : t("dash_categories_sub")}</p>
          </div>
          <a class="card-link" href="#/tickets?${staff ? "view=unassigned" : ""}">${t("common_view")} ${ui.icon("chevron-right", "icon-sm")}</a>
        </header>
        ${staff
          ? (data.unassigned_preview.length
              ? ui.html`<div class="list">${data.unassigned_preview.map(quickTicket)}</div>`
              : ui.emptyState({ iconName: "layers", title: t("dash_all_assigned"), message: t("dash_no_unassigned") }))
          : (data.categories.length
              ? ui.html`
                  <div>
                    ${data.categories.map(
                      (category) => ui.html`
                        <a class="category-row" href="#/tickets?category_id=${category.id}">
                          <span class="dot" style="background:${category.color}"></span>
                          <span>${category.name}</span>
                          <strong>${category.count}</strong>
                        </a>
                      `
                    )}
                  </div>`
              : ui.emptyState({ iconName: "tag", title: t("dash_no_categories"), message: t("dash_no_categories_msg") }))}
      </section>
    </div>
  `;

  return {
    html,
    mount(view) {
      view.querySelector("#new-ticket")?.addEventListener("click", async () => {
        const { openTicketComposer } = await import("./compose.js");
        openTicketComposer();
      });
    },
  };
}

/* Admin settings: general, categories, SLA, outbox and activity. */

import { api, apiPatch, apiPost, apiPut, apiDelete } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";

function getTabs() {
  return [
    { id: "general", label: t("set_tab_general"), icon: "settings" },
    { id: "categories", label: t("set_tab_categories"), icon: "tag" },
    { id: "sla", label: t("set_tab_sla"), icon: "clock" },
    { id: "outbox", label: t("set_tab_outbox"), icon: "mail" },
    { id: "activity", label: t("set_tab_activity"), icon: "activity" },
  ];
}

function categoryModal(category, onSaved) {
  const isNew = !category;
  const modal = ui.openModal({
    title: isNew ? t("set_cat_modal_new") : t("set_cat_modal_edit"),
    body: ui.html`
      <form id="category-form" class="settings-form" style="max-width:none">
        <div class="field">
          <label for="cat-name">${t("field_name")}</label>
          <input class="input" id="cat-name" maxlength="60" value="${category?.name || ""}" placeholder="${t("set_cat_name_ph")}">
        </div>
        <div class="field">
          <label for="cat-description">${t("field_description")}</label>
          <input class="input" id="cat-description" maxlength="300" value="${category?.description || ""}" placeholder="${t("set_cat_desc_ph")}">
        </div>
        <div class="field-row">
          <div class="field">
            <label for="cat-color">${t("field_color")}</label>
            <input class="input" id="cat-color" type="color" value="${category?.color || "#6366f1"}" style="height:40px;padding:3px">
          </div>
          <div class="field">
            <label for="cat-order">${t("set_cat_order")}</label>
            <input class="input" id="cat-order" type="number" min="0" max="999" value="${category?.sort_order ?? 0}">
          </div>
        </div>
        <label class="checkbox"><input type="checkbox" id="cat-active" ${category?.is_active === false ? "" : "checked"}> ${t("set_cat_active_check")}</label>
        <div class="auth-error" id="cat-error" role="alert">${ui.icon("alert")}<span></span></div>
      </form>
    `,
    footer: ui.html`<button class="btn" data-cancel>${t("common_cancel")}</button><button class="btn btn-primary" id="save-category">${isNew ? t("common_create") : t("common_save")}</button>`,
    onMount(root, close) {
      const form = root.querySelector("#category-form");
      const error = root.querySelector("#cat-error");
      root.querySelector("[data-cancel]").addEventListener("click", close);
      root.querySelector("#save-category").addEventListener("click", async () => {
        const payload = {
          name: form.querySelector("#cat-name").value.trim(),
          description: form.querySelector("#cat-description").value.trim() || null,
          color: form.querySelector("#cat-color").value,
          sort_order: Number(form.querySelector("#cat-order").value) || 0,
          is_active: form.querySelector("#cat-active").checked,
        };
        if (payload.name.length < 2) {
          error.querySelector("span").textContent = t("set_cat_err_name");
          error.classList.add("show");
          return;
        }
        try {
          if (isNew) await apiPost("/categories", payload);
          else await apiPatch(`/categories/${category.id}`, payload);
          modal.close();
          ui.toast(isNew ? t("set_cat_created") : t("set_cat_updated"));
          onSaved();
        } catch (err) {
          error.querySelector("span").textContent = err.message;
          error.classList.add("show");
        }
      });
    },
  });
}

export async function renderSettings(route) {
  const results = await Promise.allSettled([
    api("/settings"),
    api("/categories"),
    api("/sla-policies"),
    api("/admin/outbox?limit=30"),
    api("/admin/activity?limit=30"),
  ]);
  if (results[0].status === "rejected") throw results[0].reason;
  const val = (i, fallback) => (results[i].status === "fulfilled" ? results[i].value : fallback);
  const settingsData = val(0, {});
  const categoriesData = val(1, { items: [] });
  const slaData = val(2, { items: [] });
  const outboxData = val(3, { items: [] });
  const activityData = val(4, { items: [] });

  const TABS = getTabs();
  const settings = settingsData;
  const categories = categoriesData.items || [];
  const policies = slaData.items || [];
  const outbox = outboxData.items || [];
  const activity = activityData.items || [];
  const activeTab = TABS.some((tab) => tab.id === route.query?.tab) ? route.query.tab : "general";

  const html = ui.html`
    <div class="page-head">
      <div>
        <p class="page-eyebrow">${t("set_eyebrow")}</p>
        <h1 class="page-title">${t("set_title")}</h1>
        <p class="page-sub">${t("set_sub")}</p>
      </div>
    </div>

    <div class="settings-grid">
      <nav class="card settings-nav" role="tablist" aria-label="${t("set_title")}">
        ${TABS.map(
          (tab) => ui.html`
            <button role="tab" aria-selected="${tab.id === activeTab ? "true" : "false"}" data-tab="${tab.id}" class="${tab.id === activeTab ? "active" : ""}">
              ${ui.icon(tab.icon)}${tab.label}
            </button>
          `
        )}
      </nav>

      <div class="settings-panel">
        <section class="card" data-panel="general" ${activeTab === "general" ? "" : "hidden"}>
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("set_gen_title")}</h2>
              <p class="card-sub">${t("set_gen_sub")}</p>
            </div>
          </header>
          <div class="card-body">
            <form class="settings-form" id="general-form">
              <div class="field">
                <label for="set-site">${t("set_site_label")}</label>
                <input class="input" id="set-site" maxlength="60" value="${settings.site_name}" required>
              </div>
              <div class="field">
                <label for="set-email">${t("set_email_label")}</label>
                <input class="input" id="set-email" type="email" maxlength="254" value="${settings.support_email}" required>
                <span class="hint">${t("set_email_hint")}</span>
              </div>
              <div class="switch-row">
                <div class="text">
                  <strong>${t("set_auto_title")}</strong>
                  <small>${t("set_auto_sub")}</small>
                </div>
                <button type="button" class="switch" id="set-auto" role="switch" aria-checked="${settings.auto_assign ? "true" : "false"}"></button>
              </div>
              <div class="switch-row">
                <div class="text">
                  <strong>${t("set_email_notif_title")}</strong>
                  <small>${t("set_email_notif_sub")}</small>
                </div>
                <button type="button" class="switch" id="set-email-notif" role="switch" aria-checked="${settings.email_notifications !== false ? "true" : "false"}"></button>
              </div>
              <div class="switch-row">
                <div class="text">
                  <strong>${t("set_client_signup_title")}</strong>
                  <small>${t("set_client_signup_sub")}</small>
                </div>
                <button type="button" class="switch" id="set-client-signup" role="switch" aria-checked="${settings.allow_client_signup !== false ? "true" : "false"}"></button>
              </div>
              ${settings.company_slug ? ui.html`
                <div class="field">
                  <label for="portal-link">${t("set_portal_link_label")}</label>
                  <div class="row" style="gap:8px">
                    <input class="input" id="portal-link" value="${window.location.origin}/#/join/${settings.company_slug}" readonly>
                    <button type="button" class="btn" id="copy-portal-link">${ui.icon("copy")} ${t("set_portal_copy")}</button>
                  </div>
                </div>` : ""}
              <div class="auth-error" id="general-error" role="alert">${ui.icon("alert")}<span></span></div>
              <div><button class="btn btn-primary" type="submit">${ui.icon("check")} ${t("common_save_changes")}</button></div>
            </form>
            <div class="divider"></div>
            <div class="switch-row" style="border-top:0;padding-top:4px">
              <div class="text">
                <strong>${t("set_export_title")}</strong>
                <small>${t("set_export_sub")}</small>
              </div>
              <a class="btn" href="/api/admin/export" download>${ui.icon("download")} ${t("set_export_btn")}</a>
            </div>
          </div>
        </section>

        <section class="card table-card" data-panel="categories" ${activeTab === "categories" ? "" : "hidden"}>
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("set_cat_title")}</h2>
              <p class="card-sub">${t("set_cat_sub")}</p>
            </div>
            <button class="btn btn-primary btn-sm" id="new-category">${ui.icon("plus")} ${t("set_cat_new")}</button>
          </header>
          <div>
            ${categories.map(
              (category) => ui.html`
                <div class="list-row" data-category="${category.id}">
                  <span class="color-dot" style="width:12px;height:12px;background:${category.color}"></span>
                  <span class="grow">
                    <strong>${category.name}</strong>
                    <small>${category.description || t("set_cat_no_desc")} · ${t("set_cat_order_label", { n: category.sort_order })}</small>
                  </span>
                  ${category.is_active
                    ? ui.html`<span class="badge st-resolved no-dot">${t("common_active_f")}</span>`
                    : ui.html`<span class="badge st-closed no-dot">${t("common_inactive_f")}</span>`}
                  <button class="icon-btn" data-edit-category="${category.id}" aria-label="${t("common_edit")} ${category.name}">${ui.icon("edit")}</button>
                  ${category.is_active
                    ? ui.html`<button class="icon-btn" data-disable-category="${category.id}" aria-label="${t("usr_deactivate")} ${category.name}">${ui.icon("x-circle")}</button>`
                    : ""}
                </div>
              `
            )}
          </div>
        </section>

        <section class="card table-card" data-panel="sla" ${activeTab === "sla" ? "" : "hidden"}>
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("set_sla_title")}</h2>
              <p class="card-sub">${t("set_sla_sub")}</p>
            </div>
            <button class="btn btn-primary btn-sm" id="save-sla">${ui.icon("check")} ${t("set_sla_save")}</button>
          </header>
          <div style="overflow-x:auto">
            <table class="table sla-table">
              <thead>
                <tr>
                  <th>${t("tk_col_priority")}</th>
                  <th>${t("td_sla_response")}</th>
                  <th>${t("td_sla_resolution")}</th>
                  <th>${t("common_active_f")}</th>
                </tr>
              </thead>
              <tbody>
                ${policies.map(
                  (policy) => ui.html`
                    <tr data-policy="${policy.priority}">
                      <td>${ui.priorityBadge(policy.priority)}</td>
                      <td>
                        <div class="sla-minutes">
                          <input class="input" type="number" min="5" max="100000" data-field="first" value="${policy.first_response_minutes}" aria-label="${t("td_sla_response")} ${policy.priority}">
                          <span>min</span>
                        </div>
                      </td>
                      <td>
                        <div class="sla-minutes">
                          <input class="input" type="number" min="5" max="100000" data-field="resolution" value="${policy.resolution_minutes}" aria-label="${t("td_sla_resolution")} ${policy.priority}">
                          <span>min</span>
                        </div>
                      </td>
                      <td>
                        <button class="switch" data-active role="switch" aria-checked="${policy.is_active ? "true" : "false"}" aria-label="${t("common_active_f")}"></button>
                      </td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section class="card" data-panel="outbox" ${activeTab === "outbox" ? "" : "hidden"}>
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("set_outbox_title")}</h2>
              <p class="card-sub">${t("set_outbox_sub")}</p>
            </div>
            <span class="badge st-open no-dot">${t("set_outbox_count", { n: outbox.length })}</span>
          </header>
          <div>
            ${outbox.length
              ? outbox.map(
                  (mail) => ui.html`
                    <button class="outbox-item" data-mail="${mail.id}">
                      <span class="attachment-icon">${ui.icon("mail")}</span>
                      <span class="grow">
                        <strong>${mail.subject}</strong>
                        <small>${t("set_outbox_to", { email: mail.to_email })} · ${ui.fmtRelative(mail.created_at)}</small>
                      </span>
                      <span class="outbox-status ${mail.status === "sent" ? "" : "queued"}">${mail.status}</span>
                    </button>
                  `
                )
              : ui.html`<div class="empty"><p>${t("set_outbox_empty")}</p></div>`}
          </div>
        </section>

        <section class="card" data-panel="activity" ${activeTab === "activity" ? "" : "hidden"}>
          <header class="card-head">
            <div>
              <h2 class="card-title">${t("set_act_title")}</h2>
              <p class="card-sub">${t("set_act_sub")}</p>
            </div>
          </header>
          <div class="activity-feed">
            ${activity.length
              ? activity.map(
                  (event) => ui.html`
                    <div class="activity-item">
                      ${ui.avatar({ name: event.actor_name || t("common_system"), avatar_color: event.actor_color || "#64748b" }, "avatar-sm")}
                      <span class="grow">
                        <p><strong>${event.actor_name || t("common_system")}</strong> · ${event.type.replaceAll("_", " ")}
                          ${event.field ? ui.html` <span class="muted-text">(${event.field})</span>` : ""}
                        </p>
                        <small>
                          <a href="#/tickets/${event.ticket_id}">${event.ticket_ref}</a>
                          · ${ui.fmtRelative(event.created_at)}
                        </small>
                      </span>
                    </div>
                  `
                )
              : ui.html`<div class="empty"><p>${t("set_act_empty")}</p></div>`}
          </div>
        </section>
      </div>
    </div>
  `;

  return {
    html,
    mount(view) {
      const settingsNav = view.querySelector(".settings-nav");
      const syncNavFade = () => {
        if (!settingsNav) return;
        settingsNav.classList.toggle(
          "scrolled-end",
          settingsNav.scrollLeft + settingsNav.clientWidth >= settingsNav.scrollWidth - 2
        );
      };
      settingsNav?.addEventListener("scroll", syncNavFade, { passive: true });
      syncNavFade();
      view.querySelector(".settings-nav button.active")?.scrollIntoView({ inline: "center", block: "nearest" });

      view.querySelectorAll("[data-tab]").forEach((button) => {
        button.addEventListener("click", () => {
          view.querySelectorAll("[data-tab]").forEach((node) => {
            const selected = node === button;
            node.classList.toggle("active", selected);
            node.setAttribute("aria-selected", selected ? "true" : "false");
          });
          view.querySelectorAll("[data-panel]").forEach((panel) => {
            panel.hidden = panel.dataset.panel !== button.dataset.tab;
          });
          const query = new URLSearchParams(window.location.hash.split("?")[1] || "");
          query.set("tab", button.dataset.tab);
          history.replaceState(null, "", `#/settings?${query}`);
          button.scrollIntoView({ inline: "center", block: "nearest" });
          syncNavFade();
        });
      });

      const autoSwitch = view.querySelector("#set-auto");
      const emailNotifSwitch = view.querySelector("#set-email-notif");
      const clientSignupSwitch = view.querySelector("#set-client-signup");
      [autoSwitch, emailNotifSwitch, clientSignupSwitch].forEach((sw) => {
        sw?.addEventListener("click", () => {
          sw.setAttribute("aria-checked", sw.getAttribute("aria-checked") === "true" ? "false" : "true");
        });
      });

      view.querySelector("#copy-portal-link")?.addEventListener("click", async () => {
        const input = view.querySelector("#portal-link");
        if (input && (await ui.copyText(input.value))) {
          ui.toast(t("set_portal_copied"), "info");
        }
      });

      view.querySelector("#general-form")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = view.querySelector("#general-error");
        error.classList.remove("show");
        try {
          const data = await apiPut("/settings", {
            site_name: view.querySelector("#set-site").value.trim(),
            support_email: view.querySelector("#set-email").value.trim(),
            auto_assign: autoSwitch.getAttribute("aria-checked") === "true",
            email_notifications: emailNotifSwitch?.getAttribute("aria-checked") === "true",
            allow_client_signup: clientSignupSwitch?.getAttribute("aria-checked") === "true",
          });
          ui.toast(t("set_saved"));
          if (data.settings) window.dispatchEvent(new CustomEvent("tf:settings", { detail: data.settings }));
        } catch (err) {
          error.querySelector("span").textContent = err.message;
          error.classList.add("show");
        }
      });

      view.querySelector("#new-category")?.addEventListener("click", () => {
        categoryModal(null, () => window.dispatchEvent(new Event("tf:refresh")));
      });
      view.querySelectorAll("[data-edit-category]").forEach((button) => {
        button.addEventListener("click", () => {
          const category = categories.find((c) => String(c.id) === button.dataset.editCategory);
          categoryModal(category, () => window.dispatchEvent(new Event("tf:refresh")));
        });
      });
      view.querySelectorAll("[data-disable-category]").forEach((button) => {
        button.addEventListener("click", async () => {
          const category = categories.find((c) => String(c.id) === button.dataset.disableCategory);
          const ok = await ui.confirmDialog({
            title: t("set_cat_disable_title"),
            message: t("set_cat_disable_msg", { name: category.name }),
            confirmLabel: t("usr_deactivate"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiDelete(`/categories/${category.id}`);
            ui.toast(t("set_cat_disabled"));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (error) {
            ui.toast(error.message, "error");
          }
        });
      });

      view.querySelectorAll("[data-active]").forEach((button) => {
        button.addEventListener("click", () => {
          button.setAttribute("aria-checked", button.getAttribute("aria-checked") === "true" ? "false" : "true");
        });
      });

      view.querySelector("#save-sla")?.addEventListener("click", async () => {
        const rows = [...view.querySelectorAll("tr[data-policy]")];
        let ok = 0;
        let failed = 0;
        for (const row of rows) {
          const priority = row.dataset.policy;
          const first = Number(row.querySelector('[data-field="first"]').value);
          const resolution = Number(row.querySelector('[data-field="resolution"]').value);
          const active = row.querySelector("[data-active]").getAttribute("aria-checked") === "true";
          if (!first || !resolution || resolution < first) {
            failed += 1;
            continue;
          }
          try {
            await apiPut(`/sla-policies/${priority}`, {
              first_response_minutes: first,
              resolution_minutes: resolution,
              is_active: active,
            });
            ok += 1;
          } catch (_) {
            failed += 1;
          }
        }
        if (failed) ui.toast(t("set_sla_partial_err", { ok, err: failed }), "error");
        else ui.toast(t("set_sla_saved"));
      });

      view.querySelectorAll("[data-mail]").forEach((button) => {
        button.addEventListener("click", () => {
          const mail = outbox.find((m) => String(m.id) === button.dataset.mail);
          if (!mail) return;
          ui.openModal({
            title: mail.subject,
            subtitle: t("set_outbox_to", { email: mail.to_email }),
            body: ui.html`
              <div class="row wrap" style="gap:8px">
                <span class="badge st-closed no-dot">${mail.status}</span>
                <span class="muted-text">${ui.fmtDateTime(mail.created_at)}</span>
              </div>
              <div class="mail-preview">${mail.body}</div>
            `,
            footer: ui.html`<button class="btn" data-close>${ui.icon("close")} ${t("common_close")}</button>`,
            onMount(root, close) {
              root.querySelector("[data-close]").addEventListener("click", close);
            },
          });
        });
      });
    },
  };
}

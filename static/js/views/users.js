/* Team / users view. */

import { api, apiPatch, apiPost, apiDelete } from "../api.js";
import * as ui from "../ui.js";
import { t } from "../i18n.js";
import { isAdmin, state } from "../store.js";

const PALETTE = [
  "#6366f1", "#f97316", "#10b981", "#ec4899", "#0ea5e9",
  "#8b5cf6", "#eab308", "#14b8a6", "#ef4444", "#84cc16",
];

function roleTagCls(role) {
  return role === "admin" ? "st-open" : role === "agent" ? "st-in_progress" : "st-closed";
}

function userRow(user, admin) {
  const load = user.assigned_active || 0;
  return ui.html`
    <tr class="${admin ? "clickable" : ""}" data-user="${user.id}" data-role="${user.role}" data-active="${user.is_active ? "1" : "0"}" tabindex="${admin ? "0" : "-1"}">
      <td class="sc-name" title="${user.name}"><span class="s-name">${user.name}</span></td>
      <td class="sc-email s-mono" title="${user.email}">${user.email}</td>
      <td class="sc-role"><span class="s-tag ${ui.raw(roleTagCls(user.role))}">${ui.roleLabel(user.role)}</span></td>
      <td class="sc-title" title="${user.title || ""}">${user.title || "—"}</td>
      <td class="sc-status"><span class="s-tag ${user.is_active ? "st-resolved" : "st-closed"}">${user.is_active ? t("common_active") : t("common_inactive")}</span></td>
      <td class="sc-load"><span class="s-num ${load ? "is-accent" : "is-zero"}">${t("usr_active_load", { n: load })}</span></td>
      <td class="sc-login s-mono">${user.last_login_at ? ui.fmtRelative(user.last_login_at) : t("common_never")}</td>
      ${admin ? ui.html`
        <td class="sc-actions">
          <span class="s-actions">
            <button type="button" class="s-act-btn" data-edit-user="${user.id}" title="${t("common_edit")}" aria-label="${t("common_edit")} ${user.name}">${ui.icon("edit")}</button>
            ${user.is_active
              ? ui.html`<button type="button" class="s-act-btn danger" data-disable-user="${user.id}" title="${t("usr_deactivate")}" aria-label="${t("usr_deactivate")} ${user.name}">${ui.icon("x-circle")}</button>`
              : ui.html`<button type="button" class="s-act-btn" data-enable-user="${user.id}" title="${t("usr_reactivate")}" aria-label="${t("usr_reactivate")} ${user.name}">${ui.icon("check-circle")}</button>`}
          </span>
        </td>` : ""}
    </tr>
  `;
}

function userForm(user) {
  const isNew = !user;
  return ui.html`
    <form id="user-form" class="settings-form" style="max-width:none">
      <div class="field-row">
        <div class="field">
          <label for="user-name">${t("field_name")}</label>
          <input class="input" id="user-name" maxlength="80" value="${user?.name || ""}" required>
        </div>
        <div class="field">
          <label for="user-email">${t("field_email")}</label>
          <input class="input" id="user-email" type="email" maxlength="254" value="${user?.email || ""}" required>
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="user-role">${t("field_role")}</label>
          <select class="select" id="user-role">
            ${ui.options(ui.roleMap(), user?.role || "requester")}
          </select>
        </div>
        <div class="field">
          <label for="user-title">${t("field_title")}</label>
          <input class="input" id="user-title" maxlength="100" value="${user?.title || ""}" placeholder="Soporte N2">
        </div>
      </div>
      <div class="field">
        <label for="user-password">${isNew ? t("usr_pass_optional") : t("usr_pass_new")}</label>
        <input class="input" id="user-password" type="password" minlength="8" maxlength="200" placeholder="${isNew ? t("usr_pass_invite_ph") : t("usr_pass_new_ph")}">
        <span class="hint">${t("usr_pass_hint")}</span>
      </div>
      <div class="field">
        <label>${t("usr_avatar_color")}</label>
        <div class="row wrap" style="gap:8px" id="color-picker">
          ${PALETTE.map(
            (color) => ui.html`
              <button type="button" class="color-option" data-color="${color}" aria-label="${color}"
                style="width:30px;height:30px;border-radius:99px;border:2px solid ${user?.avatar_color === color ? "var(--ink)" : "transparent"};background:${color}"></button>
            `
          )}
        </div>
      </div>
      <div class="auth-error" id="user-error" role="alert">${ui.icon("alert")}<span></span></div>
    </form>
  `;
}

function openUserModal({ user = null, onSaved }) {
  let selectedColor = user?.avatar_color || PALETTE[Math.floor(Math.random() * PALETTE.length)];
  const isNew = !user;

  const modal = ui.openModal({
    title: isNew ? t("usr_modal_new_title") : t("usr_modal_edit_title"),
    subtitle: isNew ? t("usr_modal_new_sub") : user.email,
    size: "modal-lg",
    body: userForm(user),
    footer: ui.html`
      <button class="btn" data-cancel>${t("common_cancel")}</button>
      <button class="btn btn-primary" id="save-user">${isNew ? t("usr_create_btn") : t("common_save_changes")}</button>
    `,
    onMount(root, close) {
      const form = root.querySelector("#user-form");
      const error = root.querySelector("#user-error");
      const showError = (message) => {
        error.querySelector("span").textContent = message;
        error.classList.add("show");
      };
      root.querySelector("[data-cancel]").addEventListener("click", close);

      root.querySelectorAll("[data-color]").forEach((button) => {
        button.addEventListener("click", () => {
          selectedColor = button.dataset.color;
          root.querySelectorAll("[data-color]").forEach((node) => {
            node.style.borderColor = node.dataset.color === selectedColor ? "var(--ink)" : "transparent";
          });
        });
      });

      root.querySelector("#save-user").addEventListener("click", async () => {
        error.classList.remove("show");
        const payload = {
          name: form.querySelector("#user-name").value.trim(),
          email: form.querySelector("#user-email").value.trim(),
          role: form.querySelector("#user-role").value,
          title: form.querySelector("#user-title").value.trim() || null,
          avatar_color: selectedColor,
        };
        const password = form.querySelector("#user-password").value;
        if (payload.name.length < 2) return showError(t("usr_err_name"));
        if (!payload.email.includes("@")) return showError(t("usr_err_email"));
        if (password && password.length < 8) return showError(t("usr_err_pass"));
        if (password) payload.password = password;

        try {
          if (isNew) {
            const res = await apiPost("/users", payload);
            modal.close();
            ui.toast(res.invited_by_link ? t("usr_invited_toast") : t("usr_created"));
          } else {
            await apiPatch(`/users/${user.id}`, payload);
            modal.close();
            ui.toast(t("usr_updated"));
          }
          onSaved?.();
        } catch (err) {
          showError(err?.message || t("usr_err_save"));
        }
      });
    },
  });
}

export async function renderUsers() {
  const admin = isAdmin();
  const data = await api("/users");
  const users = data.items || [];
  const counts = {
    total: users.length,
    staff: users.filter((u) => u.role !== "requester" && u.is_active).length,
    requesters: users.filter((u) => u.role === "requester" && u.is_active).length,
    inactive: users.filter((u) => !u.is_active).length,
  };

  const html = ui.html`
    <div class="sheet-head">
      <div class="sheet-title-wrap">
        <h1 class="sheet-title">${t("usr_title")}</h1>
        <span class="sheet-count">${t("usr_sub", { staff: counts.staff, req: counts.requesters, inactive: counts.inactive })}</span>
      </div>
      <div class="sheet-actions">
        ${state.company?.slug ? ui.html`<button class="btn btn-sm" id="copy-join-link">${ui.icon("copy")} ${t("usr_copy_portal")}</button>` : ""}
        ${admin ? ui.html`<button class="btn btn-primary btn-sm" id="new-user">${ui.icon("plus")} ${t("usr_new")}</button>` : ""}
      </div>
    </div>

    <section class="tracker-strip tracker-strip-4" aria-label="${t("dash_kpis_aria")}">
      <button type="button" class="tracker-cell active" data-usr-bucket="">
        <span class="tracker-num">${counts.total}</span>
        <span class="tracker-lbl">${t("tk_total_label")}</span>
      </button>
      <button type="button" class="tracker-cell st-open" data-usr-bucket="staff">
        <span class="tracker-num">${counts.staff}</span>
        <span class="tracker-lbl">${t("usr_kpi_staff")}</span>
      </button>
      <button type="button" class="tracker-cell st-info" data-usr-bucket="requester">
        <span class="tracker-num">${counts.requesters}</span>
        <span class="tracker-lbl">${t("usr_kpi_requesters")}</span>
      </button>
      <button type="button" class="tracker-cell st-muted" data-usr-bucket="inactive">
        <span class="tracker-num">${counts.inactive}</span>
        <span class="tracker-lbl">${t("usr_kpi_inactive")}</span>
      </button>
    </section>

    <section class="card sheet-card">
      <div class="sheet-toolbar">
        <div class="search-field">
          ${ui.icon("search")}
          <input class="input" id="user-search" type="search" placeholder="${t("usr_search")}" aria-label="${t("common_search")}">
        </div>
        <select class="select" id="user-role-filter" aria-label="${t("field_role")}">
          <option value="">${t("usr_all_roles")}</option>
          ${ui.options(ui.roleMap(), "")}
        </select>
        <button class="icon-btn sheet-reset" id="clear-users" title="${t("tk_clear_filters")}" aria-label="${t("tk_clear_filters")}" disabled>
          ${ui.icon("refresh")}
        </button>
        <span class="sheet-tb-count" id="user-count">${t(users.length === 1 ? "usr_count_one" : "usr_count_many", { n: users.length })}</span>
      </div>
      <div class="sheet-wrap">
        <table class="sheet-table sheet-users" id="users-table">
          <thead>
            <tr>
              <th class="sc-name">${t("field_name")}</th>
              <th class="sc-email">${t("field_email")}</th>
              <th class="sc-role">${t("usr_col_role")}</th>
              <th class="sc-title">${t("usr_col_title")}</th>
              <th class="sc-status">${t("usr_col_status")}</th>
              <th class="sc-load">${t("usr_col_load")}</th>
              <th class="sc-login">${t("usr_col_last_login")}</th>
              ${admin ? ui.html`<th class="sc-actions">${t("usr_col_actions")}</th>` : ""}
            </tr>
          </thead>
          <tbody>
            ${users.map((user) => userRow(user, admin))}
          </tbody>
        </table>
      </div>
    </section>
  `;

  return {
    html,
    mount(view) {
      const search = view.querySelector("#user-search");
      const role = view.querySelector("#user-role-filter");
      const count = view.querySelector("#user-count");
      const clearBtn = view.querySelector("#clear-users");
      let bucket = "";

      function syncTiles() {
        view.querySelectorAll("[data-usr-bucket]").forEach((btn) => {
          btn.classList.toggle("active", (btn.dataset.usrBucket || "") === bucket);
        });
      }

      function filter() {
        const term = search.value.trim().toLowerCase();
        const wanted = role.value;
        let visible = 0;
        view.querySelectorAll("tbody tr[data-user]").forEach((row) => {
          const text = row.textContent.toLowerCase();
          const isAct = row.dataset.active === "1";
          const r = row.dataset.role;
          let matchBucket = true;
          if (bucket === "staff") matchBucket = r !== "requester" && isAct;
          else if (bucket === "requester") matchBucket = r === "requester" && isAct;
          else if (bucket === "inactive") matchBucket = !isAct;
          const show = matchBucket && (!term || text.includes(term)) && (!wanted || r === wanted);
          row.hidden = !show;
          if (show) visible += 1;
        });
        count.textContent = t(visible === 1 ? "usr_count_one" : "usr_count_many", { n: visible });
        if (clearBtn) clearBtn.disabled = !term && !wanted && !bucket;
      }
      search.addEventListener("input", ui.debounce(filter, 180));
      role.addEventListener("change", () => {
        if (role.value && bucket) {
          bucket = "";
          syncTiles();
        }
        filter();
      });
      view.querySelectorAll("[data-usr-bucket]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const next = btn.dataset.usrBucket || "";
          bucket = next && bucket === next ? "" : next;
          if (bucket) role.value = "";
          syncTiles();
          filter();
        });
      });
      clearBtn?.addEventListener("click", () => {
        search.value = "";
        role.value = "";
        bucket = "";
        syncTiles();
        filter();
      });

      if (admin) {
        view.querySelectorAll("tbody tr[data-user]").forEach((row) => {
          row.addEventListener("click", (event) => {
            if (event.target.closest("button, a")) return;
            const user = users.find((u) => String(u.id) === row.dataset.user);
            if (user) openUserModal({ user, onSaved: () => window.dispatchEvent(new Event("tf:refresh")) });
          });
          row.addEventListener("keydown", (event) => {
            if (event.target.closest("button, a")) return;
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              const user = users.find((u) => String(u.id) === row.dataset.user);
              if (user) openUserModal({ user, onSaved: () => window.dispatchEvent(new Event("tf:refresh")) });
            }
          });
        });
      }

      view.querySelector("#copy-join-link")?.addEventListener("click", async () => {
        const url = `${window.location.origin}/#/join/${state.company.slug}`;
        if (await ui.copyText(url)) ui.toast(t("set_portal_copied"), "info");
      });

      view.querySelector("#new-user")?.addEventListener("click", () => {
        openUserModal({ onSaved: () => window.dispatchEvent(new Event("tf:refresh")) });
      });

      view.querySelectorAll("[data-edit-user]").forEach((button) => {
        button.addEventListener("click", () => {
          const user = users.find((u) => String(u.id) === button.dataset.editUser);
          openUserModal({ user, onSaved: () => window.dispatchEvent(new Event("tf:refresh")) });
        });
      });

      view.querySelectorAll("[data-disable-user]").forEach((button) => {
        button.addEventListener("click", async () => {
          const user = users.find((u) => String(u.id) === button.dataset.disableUser);
          const ok = await ui.confirmDialog({
            title: t("usr_confirm_disable_title"),
            message: t("usr_confirm_disable_msg", { name: user.name }),
            confirmLabel: t("usr_deactivate"),
            danger: true,
          });
          if (!ok) return;
          try {
            await apiDelete(`/users/${user.id}`);
            ui.toast(t("usr_disabled"));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (error) {
            ui.toast(error.message, "error");
          }
        });
      });

      view.querySelectorAll("[data-enable-user]").forEach((button) => {
        button.addEventListener("click", async () => {
          const user = users.find((u) => String(u.id) === button.dataset.enableUser);
          try {
            await apiPatch(`/users/${user.id}`, { is_active: true });
            ui.toast(t("usr_enabled"));
            window.dispatchEvent(new Event("tf:refresh"));
          } catch (error) {
            ui.toast(error.message, "error");
          }
        });
      });
    },
  };
}

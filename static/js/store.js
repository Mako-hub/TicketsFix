/* Shared client state. */

import { api } from "./api.js";

export const state = {
  user: null,
  company: null,
  csrf: null,
  config: null,
  meta: null,
  notifications: { items: [], unread: 0 },
};

export function isStaff() {
  return state.user && ["admin", "agent"].includes(state.user.role);
}

export function isAdmin() {
  return state.user?.role === "admin";
}

export function isSuperAdmin() {
  return Boolean(state.user?.is_superadmin);
}

export async function loadMeta() {
  state.meta = await api("/meta");
  window.dispatchEvent(new CustomEvent("tf:meta", { detail: state.meta }));
  return state.meta;
}

export async function loadNotifications() {
  state.notifications = await api("/notifications");
  window.dispatchEvent(new CustomEvent("tf:notifications", { detail: state.notifications }));
  return state.notifications;
}

export async function markNotificationsRead(ids = null) {
  const payload = ids ? { ids } : { all: true };
  const result = await api("/notifications/read", { method: "POST", body: payload });
  state.notifications.unread = result.unread;
  state.notifications.items = state.notifications.items.map((item) =>
    !ids || ids.includes(item.id) ? { ...item, is_read: true } : item
  );
  window.dispatchEvent(new CustomEvent("tf:notifications", { detail: state.notifications }));
  return result;
}

export function refreshView() {
  window.dispatchEvent(new Event("tf:refresh"));
}

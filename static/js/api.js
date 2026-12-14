/* Thin fetch wrapper with CSRF handling, Accept-Language and friendly errors. */

import { getLang, t } from "./i18n.js";

let csrfToken = "";

export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

export function setCsrf(token) {
  csrfToken = token || "";
}

export function getCsrf() {
  return csrfToken;
}

function describeError(data, status) {
  if (data && typeof data.detail === "string") {
    if (data.detail.startsWith("err_")) {
      const translated = t(data.detail);
      if (translated !== data.detail) return translated;
    }
    return data.detail;
  }
  if (data && Array.isArray(data.detail)) {
    return data.detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
        const key = `field_${field}`;
        const translated = t(key);
        const label = translated !== key ? translated : field;
        const message = String(item.msg || "").replace(/^Value error,\s*/i, "");
        return label ? `${label}: ${message}` : message;
      })
      .join(" · ");
  }
  if (status === 401) return t("err_401");
  if (status === 403) return t("err_403");
  if (status === 404) return t("err_404");
  if (status === 429) return t("err_429");
  if (status >= 500) return t("err_500");
  return t("err_unexpected");
}

export async function api(path, { method = "GET", body, headers = {}, signal } = {}) {
  const options = {
    method,
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      "Accept-Language": getLang(),
      ...headers,
    },
    signal,
  };

  if (body !== undefined) {
    if (body instanceof FormData) {
      options.body = body;
    } else {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
  }

  if (!["GET", "HEAD"].includes(method.toUpperCase())) {
    options.headers["X-CSRF-Token"] = csrfToken;
  }

  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError(t("err_connect"), 0, null);
  }

  let data = null;
  const type = response.headers.get("content-type") || "";
  if (type.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401) {
      window.dispatchEvent(new CustomEvent("tf:unauthorized"));
    }
    throw new ApiError(describeError(data, response.status), response.status, data);
  }
  return data;
}

export const apiGet = (path, options) => api(path, { ...options, method: "GET" });
export const apiPost = (path, body, options) => api(path, { ...options, method: "POST", body });
export const apiPatch = (path, body, options) => api(path, { ...options, method: "PATCH", body });
export const apiPut = (path, body, options) => api(path, { ...options, method: "PUT", body });
export const apiDelete = (path, options) => api(path, { ...options, method: "DELETE" });

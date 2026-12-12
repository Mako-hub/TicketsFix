/* Internationalization (ES, EN, IT, DE) — auto-detects system language. */

import es from "./locales/es.js";
import en from "./locales/en.js";
import fr from "./locales/fr.js";
import it from "./locales/it.js";
import de from "./locales/de.js";

export const LANGS = {
  es: { code: "es", short: "ES", name: "Español", locale: "es-ES", dict: es },
  en: { code: "en", short: "EN", name: "English", locale: "en-US", dict: en },
  fr: { code: "fr", short: "FR", name: "Français", locale: "fr-FR", dict: fr },
  it: { code: "it", short: "IT", name: "Italiano", locale: "it-IT", dict: it },
  de: { code: "de", short: "DE", name: "Deutsch", locale: "de-DE", dict: de },
};

const STORAGE_KEY = "tf-lang";

export function detectSystemLang() {
  const candidates = [];
  if (Array.isArray(navigator.languages)) candidates.push(...navigator.languages);
  if (navigator.language) candidates.push(navigator.language);
  try {
    const intlLocale = Intl.DateTimeFormat().resolvedOptions().locale;
    if (intlLocale) candidates.push(intlLocale);
  } catch (_) {
    /* ignore */
  }
  for (const raw of candidates) {
    const prefix = String(raw || "").toLowerCase().split(/[-_]/)[0];
    if (LANGS[prefix]) return prefix;
  }
  return "es";
}

function savedOverride() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && LANGS[saved]) return saved;
  } catch (_) {
    /* ignore */
  }
  return null;
}

let manualLang = savedOverride();
let currentLang = manualLang || detectSystemLang();
document.documentElement.lang = currentLang;

export function getLang() {
  return currentLang;
}

export function isAutoLang() {
  return manualLang === null;
}

export function getLocale() {
  return LANGS[currentLang]?.locale || "es-ES";
}

function applyLang(next) {
  const changed = next !== currentLang;
  currentLang = next;
  document.documentElement.lang = next;
  const skip = document.querySelector(".skip-link");
  if (skip) skip.textContent = t("common_skip_content");
  if (changed) {
    window.dispatchEvent(new CustomEvent("tf:lang", { detail: next }));
  }
  return currentLang;
}

export function setLang(code) {
  if (code === "auto") {
    manualLang = null;
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (_) {
      /* ignore */
    }
    const resolved = detectSystemLang();
    const prev = currentLang;
    applyLang(resolved);
    if (resolved === prev) {
      window.dispatchEvent(new CustomEvent("tf:lang", { detail: resolved }));
    }
    return currentLang;
  }
  if (!LANGS[code]) return currentLang;
  manualLang = code;
  try {
    localStorage.setItem(STORAGE_KEY, code);
  } catch (_) {
    /* ignore */
  }
  return applyLang(code);
}

export function t(key, vars = null) {
  const dict = LANGS[currentLang]?.dict || es;
  let text = dict[key] ?? es[key] ?? key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, String(v ?? ""));
    }
  }
  return text;
}

export function langOptionsHtml(selected = currentLang, includeAuto = false) {
  const sys = detectSystemLang();
  const autoLabel = includeAuto
    ? t("common_lang_auto", { lang: LANGS[sys].name })
    : `Auto (${LANGS[sys].short})`;
  const useAuto = isAutoLang();
  const autoOption = `<option value="auto"${useAuto ? " selected" : ""}>${autoLabel}</option>`;
  const langOptions = Object.values(LANGS)
    .map(
      (l) =>
        `<option value="${l.code}"${!useAuto && l.code === selected ? " selected" : ""}>${l.name}</option>`
    )
    .join("");
  return includeAuto ? autoOption + langOptions : langOptions + autoOption;
}

// Si el usuario cambia el idioma del sistema/navegador, actualizar al instante
// salvo que haya elegido un idioma fijo manualmente.
window.addEventListener("languagechange", () => {
  if (manualLang === null) {
    applyLang(detectSystemLang());
  }
});

// Sincroniza el enlace "Saltar al contenido" al arrancar.
const initialSkip = document.querySelector(".skip-link");
if (initialSkip) initialSkip.textContent = t("common_skip_content");

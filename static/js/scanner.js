/* Lector de códigos (cámara) y generador de etiquetas QR.
 *
 * Usa la API nativa BarcodeDetector cuando existe (Chrome/Edge/Android) y cae
 * a ZXing (vendorizado) en Safari/iOS/Firefox. Sin dependencias de build.
 */

import * as ui from "./ui.js";
import { t } from "./i18n.js";

const COMMON_FORMATS = [
  "qr_code",
  "code_128",
  "code_39",
  "ean_13",
  "ean_8",
  "upc_a",
  "upc_e",
  "itf",
  "data_matrix",
];

export function cameraSupported() {
  return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
}

export function beep(ok = true) {
  try {
    if (navigator.vibrate) navigator.vibrate(ok ? 35 : [40, 60, 40]);
  } catch (_) {
    /* vibración no disponible */
  }
}

/* ------------------------------------------------------------------ etiquetas */

export function scanUrl(code) {
  const base =
    typeof window !== "undefined" ? `${window.location.origin}${window.location.pathname}` : "";
  return `${base}#/equipment?scan=${encodeURIComponent(code || "")}`;
}

export function qrSvg(text, { cellSize = 3, margin = 2 } = {}) {
  if (typeof window === "undefined" || typeof window.qrcode !== "function") return "";
  try {
    const qr = window.qrcode(0, "M");
    qr.addData(String(text || ""));
    qr.make();
    return qr.createSvgTag({ cellSize, margin, scalable: true });
  } catch (_) {
    return "";
  }
}

/* ------------------------------------------------------------------- escáner */

function pickDetectorFormats() {
  const Detector = window.BarcodeDetector;
  if (!Detector || typeof Detector.getSupportedFormats !== "function") return COMMON_FORMATS;
  return COMMON_FORMATS;
}

export function openScanner({ title, hint } = {}) {
  return new Promise((resolve) => {
    if (!cameraSupported()) {
      ui.toast(t("scan_unsupported"), "error");
      resolve(null);
      return;
    }

    let settled = false;
    let stream = null;
    let timer = null;
    let zxing = null;

    const body = ui.html`
      <div class="scan-wrap">
        <video id="scan-video" class="scan-video" playsinline muted autoplay></video>
        <div class="scan-frame" aria-hidden="true"></div>
      </div>
      <p class="hint" style="text-align:center;margin-top:10px">${hint || t("scan_hint")}</p>
      <div class="auth-error" id="scan-error" role="alert">${ui.icon("alert")}<span></span></div>
    `;

    const modal = ui.openModal({
      title: title || t("scan_title"),
      subtitle: t("scan_sub"),
      size: "modal-sm",
      body,
      footer: ui.html`<button class="btn" data-cancel>${t("common_cancel")}</button>`,
      onMount(root, close) {
        const video = root.querySelector("#scan-video");
        const error = root.querySelector("#scan-error");
        const showError = (message) => {
          error.querySelector("span").textContent = message;
          error.classList.add("show");
        };

        root.querySelector("[data-cancel]").addEventListener("click", () => finish(null));

        function finish(value) {
          if (settled) return;
          settled = true;
          cleanup();
          close();
          resolve(value);
        }

        function cleanup() {
          if (timer) clearTimeout(timer);
          timer = null;
          try {
            zxing?.reset();
          } catch (_) {
            /* ignore */
          }
          zxing = null;
          if (stream) {
            stream.getTracks().forEach((track) => track.stop());
            stream = null;
          }
          video.srcObject = null;
        }

        const onDetected = (raw) => {
          const code = String(raw || "").trim();
          if (!code) return;
          beep(true);
          finish(code);
        };

        start();

        async function start() {
          try {
            stream = await navigator.mediaDevices.getUserMedia({
              video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
              audio: false,
            });
          } catch (_) {
            showError(t("scan_error_camera"));
            return;
          }
          if (settled) {
            cleanup();
            return;
          }
          video.srcObject = stream;
          await video.play().catch(() => {});

          if ("BarcodeDetector" in window) {
            try {
              const detector = new window.BarcodeDetector({
                formats: pickDetectorFormats(),
              });
              const tick = async () => {
                if (settled) return;
                try {
                  const found = await detector.detect(video);
                  if (found && found.length) {
                    onDetected(found[0].rawValue);
                    return;
                  }
                } catch (_) {
                  /* frame no listo */
                }
                timer = setTimeout(tick, 220);
              };
              tick();
              return;
            } catch (_) {
              /* fallback a ZXing */
            }
          }

          const ZXing = window.ZXing;
          if (!ZXing || !ZXing.BrowserMultiFormatReader) {
            showError(t("scan_error_engine"));
            return;
          }
          try {
            zxing = new ZXing.BrowserMultiFormatReader();
            const hints = new Map();
            hints.set(ZXing.DecodeHintType.TRY_HARDER, true);
            zxing.hints = hints;
            zxing.decodeFromVideoElement(video, (result) => {
              if (result) onDetected(result.getText());
            });
          } catch (_) {
            showError(t("scan_error_engine"));
          }
        }
      },
    });

    modal.root.addEventListener("click", (event) => {
      if (event.target === modal.root && !settled) {
        settled = true;
        if (stream) stream.getTracks().forEach((track) => track.stop());
        if (timer) clearTimeout(timer);
        try {
          zxing?.reset();
        } catch (_) {}
        resolve(null);
      }
    });
  });
}

/* ------------------------------------------------- pistola USB / Bluetooth */

/**
 * Escucha lectores que escriben como teclado. Detecta ráfagas de teclas
 * (< 45 ms entre pulsaciones) terminadas en Enter y devuelve el código.
 */
export function listenHardwareScanner(onCode) {
  let buffer = "";
  let last = 0;

  const handler = (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const target = event.target;
    const typingInField =
      target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);

    if (event.key === "Enter") {
      if (buffer.length >= 3 && Date.now() - last < 220) {
        const code = buffer;
        buffer = "";
        if (!typingInField) event.preventDefault();
        beep(true);
        onCode(code);
      }
      buffer = "";
      return;
    }
    if (event.key.length !== 1) return;

    const now = Date.now();
    buffer = now - last < 45 ? buffer + event.key : event.key;
    last = now;
  };

  document.addEventListener("keydown", handler, true);
  return () => document.removeEventListener("keydown", handler, true);
}

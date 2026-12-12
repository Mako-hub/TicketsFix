// Applied before styles paint to avoid a theme flash.
try {
  const stored = localStorage.getItem("tf-theme");
  const preferred = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.dataset.theme = stored === "dark" || stored === "light" ? stored : preferred;
} catch (_) {
  document.documentElement.dataset.theme = "light";
}

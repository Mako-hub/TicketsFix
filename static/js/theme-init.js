// Applied before styles paint to avoid a theme flash.
// Suite ProntoFix / TicketsFix defaults to the amber phosphor console (dark)
// unless the user saved "green" (phosphor variant) or "light" (paper).
try {
  const stored = localStorage.getItem("tf-theme");
  document.documentElement.dataset.theme =
    stored === "light" || stored === "green" ? stored : "dark";
} catch (_) {
  document.documentElement.dataset.theme = "dark";
}

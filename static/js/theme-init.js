// Applied before styles paint to avoid a theme flash.
// Suite ProntoFix / TicketsFix defaults to dark mode unless the user switches.
try {
  const stored = localStorage.getItem("tf-theme");
  document.documentElement.dataset.theme = stored === "light" ? "light" : "dark";
} catch (_) {
  document.documentElement.dataset.theme = "dark";
}

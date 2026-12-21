/* Apply theme before first paint; local preference overrides device setting. */
(function () {
  "use strict";
  var root = document.documentElement;
  var key = "plantguard-theme";
  var media = window.matchMedia("(prefers-color-scheme: dark)");
  var preference = null;
  try {
    var saved = localStorage.getItem(key);
    if (saved === "light" || saved === "dark") preference = saved;
  } catch (_) {}
  function current() {
    return preference || (media.matches ? "dark" : "light");
  }
  function apply() {
    var theme = current();
    root.dataset.theme = theme;
    document.querySelectorAll("[data-theme-value]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.dataset.themeValue === theme));
    });
  }
  apply();
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-theme-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        var selected = button.dataset.themeValue;
        if (selected !== "light" && selected !== "dark") return;
        preference = selected;
        try { localStorage.setItem(key, preference); } catch (_) {}
        apply();
      });
    });
    apply();
  });
  if (media.addEventListener) media.addEventListener("change", function () { if (!preference) apply(); });
  window.addEventListener("storage", function (event) {
    if (event.key === key || event.key === null) {
      preference = event.newValue === "light" || event.newValue === "dark" ? event.newValue : null;
      apply();
    }
  });
}());

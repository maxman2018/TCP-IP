/* Shared presentation preference. No session, account or API data is stored. */
(() => {
  "use strict";
  const root = document.documentElement;
  const toggle = document.getElementById("theme-toggle");
  if (!toggle) return;
  const key = "tcpip-workstation-theme";
  let theme = "dark";
  try {
    const saved = window.localStorage.getItem(key);
    if (saved === "light" || saved === "dark") theme = saved;
  } catch {
    // Storage may be blocked. Theme still works for the current page.
  }
  const apply = () => {
    root.dataset.theme = theme;
    toggle.setAttribute("aria-pressed", String(theme === "light"));
  };
  apply();
  toggle.hidden = false;
  toggle.addEventListener("click", () => {
    theme = theme === "dark" ? "light" : "dark";
    apply();
    try {
      window.localStorage.setItem(key, theme);
    } catch {
      // Do not fail or expose storage details.
    }
  });
})();

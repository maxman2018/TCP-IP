/** Presentation-only navigation: fixed local fragments, never an authorization decision. */
const VIEWS = Object.freeze(["overview", "knowledge", "chat", "password-tools"]);

export function viewFromHash(hash) {
  return VIEWS.find(id => hash === "#" + id) || "overview";
}

export function createWorkspaceNavigation(root, onLeave = () => {}) {
  const panels = new Map(VIEWS.map(id => [id, root.querySelector("#" + id)]));
  const links = [...root.querySelectorAll(".sidebar-nav a")];
  let enabled = false;
  let selected = "overview";

  function render(next, focus = false) {
    const previous = selected;
    selected = next;
    if (previous !== next) onLeave(previous);
    for (const [id, panel] of panels) panel.hidden = id !== selected;
    for (const link of links) {
      if (link.getAttribute("href") === "#" + selected)
        link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    if (focus) panels.get(selected).querySelector("h2")?.focus();
  }

  function sync(focus = false) {
    if (!enabled || window.location.hash === "#main-content") return;
    render(viewFromHash(window.location.hash), focus);
  }

  window.addEventListener("hashchange", () => sync(true));
  render("overview");
  return {
    setEnabled(value) {
      if (value === enabled) return;
      enabled = value;
      if (enabled) sync();
      else render("overview");
    },
    home() {
      window.history.replaceState(window.history.state, "", "#overview");
      render("overview");
    },
    current() { return selected; }
  };
}

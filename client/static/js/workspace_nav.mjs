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
    if (focus) panels.get(selected).querySelector("h2")?.focus({preventScroll: true});
  }

  function sync(focus = false) {
    if (!enabled || window.location.hash === "#main-content") return;
    render(viewFromHash(window.location.hash), focus);
  }

  // Handle intentional local navigation synchronously, before a user can
  // interact with the newly visible form. Native hash scrolling and delayed
  // focus changes must not compete with a subsequent field or submit click.
  root.addEventListener("click", event => {
    const link = event.target.closest("a");
    if (!enabled || !link || event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const href = link.getAttribute("href");
    if (!VIEWS.some(id => href === "#" + id)) return;
    event.preventDefault();
    if (window.location.hash !== href)
      window.history.pushState(window.history.state, "", href);
    render(viewFromHash(href), true);
  });
  // History traversal or external fragment changes only update presentation.
  // They must not steal focus from an input or an in-flight operation.
  window.addEventListener("hashchange", () => sync());
  window.addEventListener("popstate", () => sync());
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

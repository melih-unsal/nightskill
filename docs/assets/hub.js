/* Search on the Hub page: filters the app cards by every word typed (app, tool, description, contributor).
   Material for MkDocs loads pages without a full reload (navigation.instant), so it is set up on every page. */
(function () {
  function setup() {
    const root = document.querySelector("[data-ns-hub]");
    if (!root || root.dataset.ready) return;
    root.dataset.ready = "1";
    const input = root.querySelector(".ns-hub-search");
    const count = root.querySelector(".ns-hub-count");
    const cards = Array.from(root.querySelectorAll(".ns-hub-card"));
    function apply() {
      const words = (input.value || "").toLowerCase().replace(/@/g, "").split(/\s+/).filter(Boolean);
      let shown = 0;
      for (const c of cards) {
        const ok = words.every((w) => c.dataset.text.includes(w));
        c.hidden = !ok;
        if (ok) shown += 1;
      }
      count.textContent = words.length ? `${shown} of ${cards.length} apps match` : `${cards.length} apps`;
    }
    input.addEventListener("input", apply);
    const q = new URLSearchParams(location.search).get("q");
    if (q) input.value = q;
    apply();
  }
  if (typeof document$ !== "undefined") document$.subscribe(setup);
  else document.addEventListener("DOMContentLoaded", setup);
})();

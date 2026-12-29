/* The page a shared job opens on. The job is in the address after the #, which a browser does not send to any server: it is
   unpacked here and shown. Its words come from whoever made the link, so they are only ever set as text, never as HTML. */
(function () {
  const MAX = 200000;

  async function unpack(text) {
    const raw = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
    const bytes = Uint8Array.from(raw, (c) => c.charCodeAt(0));
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
    const parts = [];
    let size = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > MAX) throw new Error("too large");
      parts.push(value);
    }
    return JSON.parse(await new Blob(parts).text());
  }

  function add(to, tag, text, cls) {
    const el = document.createElement(tag);
    if (text) el.textContent = String(text).replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]+/g, " ");
    if (cls) el.className = cls;
    to.append(el);
    return el;
  }

  function copies(to, text, label) {
    const button = add(to, "button", label, "md-button md-button--primary");
    button.type = "button";
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied";
      setTimeout(() => { button.textContent = label; }, 1500);
    });
  }

  function command(to, text) {
    const row = add(to, "div", "", "ns-share-cmd");
    add(row, "code", text);
    copies(row, text, "Copy");
  }

  function hosts(steps) {
    const found = steps.map((s) => /^\s*(?:await )?page\.goto\(\s*['"`]https?:\/\/([^/'"`?#]+)/.exec(s)).filter(Boolean).map((m) => m[1]);
    return [...new Set(found)];
  }

  function show(box, job) {
    const steps = job.steps.map(String);
    const inputs = Object.entries(job.inputs || {});
    const link = location.origin + location.pathname + location.hash;
    add(box, "p", "Somebody shared this with you", "ns-share-top");
    add(box, "h2", job.title || job.description || job.name);
    if (job.title && job.description && job.description !== job.title) add(box, "p", job.description, "ns-share-says");
    const facts = add(box, "dl");
    const fact = (what, said) => { add(facts, "dt", what); add(facts, "dd", said); };
    fact("Opens", hosts(steps).join(", ") || "nothing");
    if (job.acts) fact("Changes", "It sends or saves something on the site");
    if (steps.some((s) => s.includes("<<login."))) fact("Login", `Uses your own login of ${job.site}, which is not in the link`);
    if (inputs.length) {
      add(facts, "dt", "You give it");
      const list = add(facts, "dd");
      for (const [name, v] of inputs) {
        const line = add(list, "div");
        add(line, "b", v.label || name.replace(/_/g, " "));
        const example = Array.isArray(v.example) ? v.example.join(", ") : v.example;
        const about = v.description && v.description !== v.label ? v.description : "";
        add(line, "span", ` ${about}${example && !String(v.description).includes(example) ? ` (${example})` : ""}`);
      }
    }
    add(box, "h3", "In the nightskill app");
    const how = add(box, "ol");
    const get = add(how, "li", "Get the app, if you do not have it yet: ");
    add(get, "a", "nightskill.web.app").href = "https://nightskill.web.app/";
    copies(add(how, "li", "", "ns-share-copy"), link, "Copy the link");
    add(how, "li", "In the app, press New flow, then Open a link, and paste it. You see what it does before you keep it.");
    add(box, "h3", "Or in a terminal");
    // Somebody will paste this into a shell, and a stranger wrote the values: only plain ones get in, and of the address only the job.
    const quote = (s) => (/^[\w@+:,./-]+$/.test(s) ? s : /^[\w@+:,./ -]+$/.test(s) ? `"${s}"` : "...");
    const given = inputs.flatMap(([n, v]) => (Array.isArray(v.example) ? v.example : [v.example || "..."]).map((e) => `${n}=${quote(String(e))}`));
    add(box, "p", "Once, to install nightskill:");
    command(box, 'uv tool install "nightskill[lite]"');
    add(box, "p", "Then the job, with your own values:");
    command(box, ["nightskill run", link, ...given].join(" "));
    add(box, "p", "It needs no agent, no API key and no account with us, and no model is asked. It shows what the job does and asks you before the first run. " +
      "After that its name is enough: " + `nightskill run ${job.name}`, "ns-share-small");
    const more = add(box, "details");
    add(more, "summary", `Its ${steps.length} step${steps.length === 1 ? "" : "s"}`);
    const list = add(more, "ol");
    for (const s of steps) add(add(list, "li"), "code", s.replace(/^\s*await page\./, "").replace(/;\s*$/, ""));
    add(box, "p", "The words above come from whoever made this link. We have not checked them, and nothing about it was sent to us.", "ns-share-small");
  }

  async function setup() {
    const box = document.querySelector("[data-ns-share]");
    if (!box) return;
    const rest = document.querySelector("[data-ns-share-docs]");
    const m = /^#(\d+)\.([A-Za-z0-9_-]+)$/.exec(location.hash);
    box.replaceChildren();
    box.hidden = !m;
    rest.hidden = !!m;
    document.body.classList.toggle("ns-share-open", !!m);
    if (!m) return;
    try {
      if (m[1] !== "1") throw new Error("another version");
      const job = await unpack(m[2]);
      const plain = [job.name, ...Object.keys(job.inputs || {})].every((n) => /^[A-Za-z0-9][\w-]*$/.test(n));
      if (!plain || !Array.isArray(job.steps)) throw new Error("no job");
      box.replaceChildren();
      show(box, job);
    } catch {
      box.replaceChildren();
      add(box, "h2", "This link is not whole");
      add(box, "p", "Copy all of it, also what comes after the #. Some chats cut long links off.");
    }
  }

  if (typeof document$ !== "undefined") document$.subscribe(setup);
  else document.addEventListener("DOMContentLoaded", setup);
  window.addEventListener("hashchange", setup);
})();

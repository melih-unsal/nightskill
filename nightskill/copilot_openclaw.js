// nightskill beside OpenClaw. `nightskill copilot on` puts this file here, `nightskill copilot off` takes it away.
// Before a request goes to the model, it asks the hook of nightskill what is known about the project and where in the code the request belongs,
// and lets the small model of your provider look twice, with your own login. That one can read files and nothing else.
import { spawn } from "node:child_process";
import { homedir } from "node:os";

const HOOK = "HOOK_COMMAND";
const SMALL = { anthropic: "claude-haiku-5-5", openai: "gpt-6-luna", google: "gemini-3.5-flash-lite" };
const LOOKS = 45_000; // milliseconds for the searches. The whole hook has 60 seconds
const searches = new Set();

// Runs the hook of nightskill with one event. It says nothing when anything goes wrong, and a request never waits for it longer than 10 seconds.
const nightskill = event => new Promise(done => {
  const child = spawn(HOOK, { shell: true, windowsHide: true, stdio: ["pipe", "pipe", "ignore"] });
  const late = setTimeout(() => { child.kill(); done({}); }, 10_000);
  let out = "";
  child.stdout.on("data", x => { out += x; });
  child.on("error", () => { clearTimeout(late); done({}); });
  child.on("close", () => { clearTimeout(late); try { done(JSON.parse(out || "{}")); } catch { done({}); } });
  child.stdin.on("error", () => {});
  child.stdin.end(JSON.stringify(event));
});

// The utility model that you set up, or the small one of the provider. Nothing when it is turned off or not known.
const small = (config, ctx) => {
  const agents = config.agents || {};
  const set = agents.entries?.[ctx.agentId]?.utilityModel ?? agents.defaults?.utilityModel;
  const name = typeof set === "object" ? set?.primary : set;
  if (name === undefined) return SMALL[ctx.modelProviderId] && { provider: ctx.modelProviderId, model: SMALL[ctx.modelProviderId] };
  const cut = name.indexOf("/");
  return cut > 0 ? { provider: name.slice(0, cut), model: name.slice(cut + 1) } : undefined;
};

// The folder that is worked in. The workspace is the home of the agent, and your settings may send it to a project elsewhere.
const folder = (config, ctx) => {
  const project = (ctx.activeProjectKeys || []).filter(x => x.startsWith("path:")).map(x => x.slice(5)).find(x => x !== ctx.workspaceDir);
  const set = config.agents?.entries?.[ctx.agentId]?.cwd || config.agents?.defaults?.cwd;
  return project || (set ? set.replace(/^~(?=[\\/]|$)/, homedir()) : ctx.workspaceDir);
};

// A search was ours and is not one of your conversations. Your request does not wait for this.
const forget = async (agentId, sessionKey, config) => {
  try {
    const store = await import("openclaw/plugin-sdk/session-store-runtime");
    await store.cleanupSessionLifecycleArtifacts({ agentId, sessionKey, storePath: store.resolveStorePath(config.session?.store, { agentId }) });
  } catch { /* it stays in the list */ }
};

const search = async (api, ctx, model, prompt, cwd) => {
  const id = `nightskill-${crypto.randomUUID()}`, config = api.runtime.config.current();
  searches.add(id);
  try {
    const ran = await api.runtime.agent.runEmbeddedAgent({
      sessionId: id, runId: id, agentId: ctx.agentId, config, workspaceDir: cwd, prompt, ...model, lane: id, timeoutMs: LOOKS, trigger: "manual",
      toolsAllow: ["read", "ls"], disableMessageTool: true, bootstrapContextMode: "lightweight", verboseLevel: "off", thinkLevel: "low", silentExpected: true,
    });
    const used = ran.meta?.agentMeta?.usage || {};
    return { text: (ran.payloads || []).filter(x => !x.isError).map(x => x.text || "").join("\n"), tokens: used.total || 0, usd: used.cost?.total || 0 };
  } catch {
    return { text: "", tokens: 0, usd: 0 };
  } finally {
    searches.delete(id);
    void forget(ctx.agentId, `agent:${ctx.agentId}:${id}`, config);
  }
};

export default {
  id: "nightskill-copilot",
  name: "nightskill copilot",
  description: "Tells the agent what is known about a project, and where in the code a request belongs",
  register(api) {
    api.on("before_prompt_build", async (event, ctx) => {
      if (searches.has(ctx.sessionId) || ctx.trigger === "heartbeat") return;
      const config = api.runtime.config.current(), cwd = folder(config, ctx), model = small(config, ctx), began = Date.now();
      const mine = { cwd, session_id: ctx.sessionId, model: ctx.modelId || "" };
      const said = await nightskill({ ...mine, hook_event_name: "before_prompt_build", first: !(event.messages || []).length, prompt: event.currentUserMessage ?? event.prompt, small: model?.model });
      let place = said.place;
      if (said.asks?.length) {
        const answers = await Promise.all(said.asks.map(ask => search(api, ctx, model, ask, cwd)));
        place = (await nightskill({ ...mine, hook_event_name: "searched", answers, seconds: (Date.now() - began) / 1000 })).place || place;
      }
      const text = [said.notes, place].filter(Boolean).join("\n\n");
      if (text) return { prependContext: `<hook_context>${text}</hook_context>` };
    });
  },
};

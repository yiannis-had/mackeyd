const api = globalThis.browser || chrome;

function hostOf(url) {
  try { const u = new URL(url); return /^https?:$/.test(u.protocol) ? u.hostname : null; }
  catch { return null; }
}

// Last Cmd+Left/Right outcome per tab, for the popup.
const mem = new Map();
const sess = api.storage.session;
async function setLast(tabId, status) {
  mem.set(tabId, status);
  if (sess) await sess.set({ ["last-" + tabId]: status }).catch(() => {});
}
async function getLast(tabId) {
  if (mem.has(tabId)) return mem.get(tabId);
  if (sess) { const r = await sess.get("last-" + tabId).catch(() => ({})); return r["last-" + tabId] || null; }
  return null;
}

api.runtime.onMessage.addListener((msg, sender, reply) => {
  const tabId = sender.tab && sender.tab.id;
  if (msg.type === "getMode") {
    const host = hostOf(sender.tab && sender.tab.url);
    api.storage.sync.get("modes").then(r => reply({ host, mode: ((r.modes || {})[host]) || "auto" }));
    return true;
  }
  if (msg.type === "nav") {
    const go = msg.dir === "back" ? api.tabs.goBack(tabId) : api.tabs.goForward(tabId);
    Promise.resolve(go).catch(() => {});
    setLast(tabId, msg.status);
    reply({ ok: true });
    return;
  }
  if (msg.type === "report") { setLast(tabId, msg.status); return; }
  if (msg.type === "getLast") { getLast(msg.tabId).then(reply); return true; }
});

api.tabs.onRemoved.addListener(id => { mem.delete(id); if (sess) sess.remove("last-" + id).catch(() => {}); });

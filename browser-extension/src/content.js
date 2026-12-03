// Cmd+Left/Right -> Back/Forward, except in text fields (per-site adjustable).
//
// In browsers keyd sends Cmd+Left/Right as a Right Ctrl tap + Home/End (see
// ~/.config/keyd/app.conf). The tap marks it, so the real Home/End keys are
// never touched. Runs in every frame; navigation is done by the browser
// itself (tabs.goBack), so pages can't block it.
const api = globalThis.browser || chrome;

const TEXT_INPUT_TYPES = new Set([
  "text", "search", "email", "url", "tel", "password", "number",
  "date", "datetime-local", "month", "time", "week", ""
]);

function deepActive() {
  let el = document.activeElement;
  while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement;
  return el;
}

function isEditable(el) {
  if (!el) return false;
  if (el.isContentEditable) return true;
  const tag = el.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") return TEXT_INPUT_TYPES.has((el.type || "").toLowerCase());
  const role = el.getAttribute && el.getAttribute("role");
  return role === "textbox" || role === "searchbox" || role === "combobox";
}

function describe(el) {
  if (!el) return "nothing";
  const role = el.getAttribute && el.getAttribute("role");
  return el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") +
    (role ? `[role=${role}]` : "") + (el.isContentEditable ? "[contenteditable]" : "");
}

// Per-site mode, looked up by the background script (it knows the tab's
// top-level site even inside cross-origin frames).
let mode = "auto";
function loadMode() {
  api.runtime.sendMessage({ type: "getMode" }).then(r => { if (r) mode = r.mode; }, () => {});
}
loadMode();
api.storage.onChanged.addListener((c, area) => { if (area === "sync" && c.modes) loadMode(); });
api.runtime.onMessage.addListener((msg, _s, reply) => { if (msg.type === "ping") reply({ ok: true }); });

function report(status) {
  api.runtime.sendMessage({ type: "report", status: { ...status, time: Date.now() } }).catch(() => {});
}

let markedAt = 0; // time of the last Right Ctrl tap from keyd

// Capture phase on window: runs before any page handler.
window.addEventListener("keydown", (e) => {
  if (e.code === "ControlRight") { markedAt = e.timeStamp; return; }

  const marked = markedAt > 0 && e.timeStamp - markedAt < 200;
  markedAt = 0; // a marker only applies to the very next key
  if (!marked || (e.key !== "Home" && e.key !== "End")) return;
  if (e.shiftKey) return; // Cmd+Shift+Left/Right: text selection

  const key = e.key === "Home" ? "⌘+Left" : "⌘+Right";
  const el = deepActive();
  const editable = isEditable(el);
  const base = { key, mode, focus: describe(el), editable, frame: window === top ? "page" : "frame " + location.hostname };

  if (e.ctrlKey || e.altKey || e.metaKey) {
    return report({ ...base, action: "ignored: a modifier was still held (keyd problem)" });
  }
  if (mode === "off") return report({ ...base, action: "start/end of line (off for this site)" });
  if (mode === "auto" && editable) return report({ ...base, action: "start/end of line (text field)" });

  e.preventDefault();
  e.stopImmediatePropagation();
  const dir = e.key === "Home" ? "back" : "forward";
  api.runtime.sendMessage({ type: "nav", dir, status: { ...base, action: "went " + dir, time: Date.now() } })
    .catch(() => { dir === "back" ? history.back() : history.forward(); });
}, true);

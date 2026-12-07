/**
 * Home Assistant WebSocket one-shot command runner with a payload from a file.
 *
 * Use this instead of ha_ws.js when the JSON payload is large (e.g. a full
 * Lovelace config), because Windows command-line length limits would break it.
 *
 * Usage:
 *   node scripts/ha_ws_payload.js <type> <payload.json> [out.json]
 *
 * Token/URL come from HA_TOKEN / HA_URL environment variables, or from
 * local/private/ha.env (gitignored).
 */

const fs = require("fs");
const path = require("path");

function loadEnv() {
  const file = path.join(__dirname, "..", "local", "private", "ha.env");
  const out = {};
  if (fs.existsSync(file)) {
    for (const line of fs.readFileSync(file, "utf8").split(/\r?\n/)) {
      const m = line.match(/^([A-Z_]+)=(.*)$/);
      if (m) out[m[1]] = m[2].trim();
    }
  }
  return out;
}

const env = loadEnv();
const url = (process.env.HA_URL || env.HA_URL || "").replace(/\/+$/, "");
const token = process.env.HA_TOKEN || env.HA_TOKEN;
const type = process.argv[2];
const payloadFile = process.argv[3];
const outFile = process.argv[4];

if (!url) { console.error("No HA_URL (set HA_URL or create local/private/ha.env)"); process.exit(2); }
if (!token) { console.error("No HA_TOKEN (set HA_TOKEN or create local/private/ha.env)"); process.exit(2); }
if (!type || !payloadFile) {
  console.error("Usage: node scripts/ha_ws_payload.js <type> <payload.json> [out.json]");
  process.exit(2);
}

const payload = JSON.parse(fs.readFileSync(payloadFile, "utf8"));
const ws = new WebSocket(url.replace(/^http/, "ws") + "/api/websocket");
let id = 1;

ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.type === "auth_required") {
    ws.send(JSON.stringify({ type: "auth", access_token: token }));
    return;
  }
  if (msg.type === "auth_invalid") { console.error("AUTH FAILED"); process.exit(1); }
  if (msg.type === "auth_ok") {
    ws.send(JSON.stringify({ id: id++, type, ...payload }));
    return;
  }
  if (msg.type === "result") {
    const text = JSON.stringify(msg.success ? msg.result : msg.error, null, 2);
    if (outFile) {
      fs.writeFileSync(outFile, text, "utf8");
      console.log(msg.success ? `ok -> ${outFile}` : `FAILED: ${text}`);
    } else {
      console.log(text);
    }
    ws.close();
    process.exit(msg.success ? 0 : 1);
  }
};

ws.onerror = () => { console.error("WS ERROR"); process.exit(1); };
setTimeout(() => { console.error("TIMEOUT"); process.exit(1); }, 60000);

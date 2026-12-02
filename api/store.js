// Shared history for the deployed app: invoice runs, payment batches, policy and
// config documents, so every device sees the same desk.
//
// Backed by Upstash Redis over its REST API (free tier, connected through the
// Vercel Storage integration, which sets KV_REST_API_URL / KV_REST_API_TOKEN).
// Without those variables the endpoint answers 503 and the page keeps history in
// the browser instead.
//
// GET  /api/store?since=<rev>  -> { changed:false, rev } or the full snapshot
// POST /api/store { op, ... }  -> { ok:true, rev }

const URL_ = process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
const TOKEN = process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
const P = "invoice-desk:";
const DOCS = ["config/vendors", "config/coding", "config/eval"];
const MAX_BODY = 2_000_000;
const RATE = { windowMs: 10 * 60 * 1000, max: 400 };
const hits = new Map();

function limited(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter(t => now - t < RATE.windowMs);
  list.push(now); hits.set(ip, list);
  return list.length > RATE.max;
}
function sameOrigin(req) {
  const origin = req.headers.origin;
  if (!origin) return true;
  try { return new URL(origin).host === req.headers.host; } catch { return false; }
}
function bad(res, status, code, message) { res.status(status).json({ code, message }); }

async function redis(cmds) {
  const r = await fetch(URL_.replace(/\/$/, "") + "/pipeline", {
    method: "POST",
    headers: { authorization: "Bearer " + TOKEN, "content-type": "application/json" },
    body: JSON.stringify(cmds),
  });
  if (!r.ok) throw new Error("store HTTP " + r.status);
  const out = await r.json();
  for (const x of out) if (x && x.error) throw new Error(x.error);
  return out.map(x => x.result);
}
const parse = s => { try { return s == null ? null : JSON.parse(s); } catch { return null; } };
const hashToList = flat => { const a = []; for (let i = 0; flat && i < flat.length; i += 2) { const v = parse(flat[i + 1]); if (v) a.push(v); } return a; };
const validId = id => typeof id === "string" && /^[\w.:-]{1,80}$/.test(id);

async function snapshot() {
  const [runs, batches, policy, rev, ...docs] = await redis([
    ["HGETALL", P + "runs"], ["HGETALL", P + "batches"], ["GET", P + "policy"], ["GET", P + "rev"],
    ...DOCS.map(d => ["GET", P + "doc:" + d]),
  ]);
  return {
    changed: true, rev: Number(rev || 0),
    runs: hashToList(runs), batches: hashToList(batches), policy: parse(policy),
    docs: Object.fromEntries(DOCS.map((d, i) => [d, parse(docs[i])])),
  };
}
async function patchHash(key, id, patch) {
  const [cur] = await redis([["HGET", key, id]]);
  const obj = parse(cur); if (!obj) return;
  await redis([["HSET", key, id, JSON.stringify({ ...obj, ...patch })]]);
}

export default async function handler(req, res) {
  res.setHeader("cache-control", "no-store");
  if (!URL_ || !TOKEN) return bad(res, 503, "not_configured", "No shared database is connected.");
  if (!sameOrigin(req)) return bad(res, 403, "forbidden", "Requests must come from the Invoice Desk page.");

  try {
    if (req.method === "GET") {
      const since = Number(req.query.since);
      if (Number.isFinite(since) && since >= 0) {
        const [rev] = await redis([["GET", P + "rev"]]);
        if (Number(rev || 0) === since) return res.status(200).json({ changed: false, rev: since });
      }
      return res.status(200).json(await snapshot());
    }
    if (req.method !== "POST") return bad(res, 405, "method_not_allowed", "Use GET or POST.");

    const ip = String(req.headers["x-forwarded-for"] || "").split(",")[0].trim() || "unknown";
    if (limited(ip)) return bad(res, 429, "rate_limited", "Too many changes. Try again in a few minutes.");
    const body = typeof req.body === "string" ? parse(req.body) : req.body;
    if (!body || typeof body !== "object") return bad(res, 400, "bad_request", "Expected JSON.");
    if (JSON.stringify(body).length > MAX_BODY) return bad(res, 413, "too_large", "That change is too large.");

    const { op } = body;
    if (op === "saveRun" || op === "saveBatch") {
      const x = op === "saveRun" ? body.run : body.batch;
      if (!x || !validId(x.id)) return bad(res, 400, "bad_request", "Missing id.");
      await redis([["HSET", P + (op === "saveRun" ? "runs" : "batches"), x.id, JSON.stringify(x)]]);
    } else if (op === "updateRun" || op === "updateBatch") {
      if (!validId(body.id) || !body.patch || typeof body.patch !== "object") return bad(res, 400, "bad_request", "Missing id or patch.");
      await patchHash(P + (op === "updateRun" ? "runs" : "batches"), body.id, body.patch);
    } else if (op === "savePolicy") {
      await redis([["SET", P + "policy", JSON.stringify(body.policy || {})]]);
    } else if (op === "setDoc") {
      if (!DOCS.includes(body.path)) return bad(res, 400, "bad_request", "Unknown document.");
      await redis([body.doc == null ? ["DEL", P + "doc:" + body.path] : ["SET", P + "doc:" + body.path, JSON.stringify(body.doc)]]);
    } else if (op === "clear") {
      await redis([["DEL", P + "runs", P + "batches", ...DOCS.map(d => P + "doc:" + d)]]);
    } else if (op === "import") {
      // first device to connect brings its history, only into an empty store
      const [n] = await redis([["HLEN", P + "runs"]]);
      if (Number(n) === 0) {
        const cmds = [];
        for (const r of (body.runs || []).slice(0, 200)) if (r && validId(r.id)) cmds.push(["HSET", P + "runs", r.id, JSON.stringify(r)]);
        for (const b of (body.batches || []).slice(0, 100)) if (b && validId(b.id)) cmds.push(["HSET", P + "batches", b.id, JSON.stringify(b)]);
        if (body.policy) cmds.push(["SET", P + "policy", JSON.stringify(body.policy)]);
        for (const d of DOCS) if (body.docs && body.docs[d]) cmds.push(["SET", P + "doc:" + d, JSON.stringify(body.docs[d])]);
        if (cmds.length) await redis(cmds);
      }
    } else return bad(res, 400, "bad_request", "Unknown operation.");

    const [rev] = await redis([["INCR", P + "rev"]]);
    return res.status(200).json({ ok: true, rev: Number(rev) });
  } catch (e) {
    return bad(res, 502, "store_error", "The shared database did not respond.");
  }
}

const { setCors, extractTargets, parseSingle } = require("./_douyin");

module.exports = async (req, res) => {
  setCors(res);
  if (req.method === "OPTIONS") return res.status(204).end();

  let text = String(req.query?.url || "");
  let preferH264 = req.query?.prefer_h264 === "1";
  let cookie = String(req.headers["x-yingxia-cookie"] || "");

  if (req.method === "POST") {
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    text = String(body.text || body.url || text);
    preferH264 = Boolean(body.prefer_h264);
    cookie = String(body.cookie || cookie);
  }

  const targets = extractTargets(text);
  if (!targets.length) {
    return res.status(400).json({ ok: false, error: "请输入有效的抖音分享链接或作品 ID" });
  }

  const items = [];
  const errors = [];
  for (let i = 0; i < targets.length; i++) {
    if (i > 0) await new Promise((r) => setTimeout(r, 850));
    try {
      items.push(await parseSingle(targets[i], preferH264, cookie));
    } catch (err) {
      errors.push({ target: targets[i], error: err.message || String(err) });
    }
  }
  return res.status(items.length ? 200 : 400).json({
    ok: items.length > 0,
    items,
    errors,
    error: errors[0]?.error || "",
  });
};

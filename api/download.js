const { Readable } = require("stream");
const { MOBILE_UA, setCors, isAllowedMediaUrl } = require("./_douyin");

module.exports = async (req, res) => {
  setCors(res);
  if (req.method === "OPTIONS") return res.status(204).end();

  const target = String(req.query?.url || "");
  const filename = String(req.query?.filename || "yingxia_douyin.mp4").replace(/[\\/:*?"<>|\r\n]+/g, "_");
  if (!isAllowedMediaUrl(target)) {
    return res.status(403).json({ ok: false, error: "禁止代理该域名" });
  }

  const headers = { "User-Agent": MOBILE_UA, Referer: "https://www.douyin.com/" };
  if (req.headers.range) headers.Range = req.headers.range;

  try {
    const upstream = await fetch(target, { headers, redirect: "follow" });
    res.status(upstream.status);
    for (const h of ["content-type", "content-length", "content-range", "accept-ranges"]) {
      if (upstream.headers.get(h)) res.setHeader(h, upstream.headers.get(h));
    }
    res.setHeader(
      "Content-Disposition",
      `attachment; filename="yingxia_media"; filename*=UTF-8''${encodeURIComponent(filename)}`
    );
    if (!upstream.body) return res.end();
    Readable.fromWeb(upstream.body).pipe(res);
  } catch (err) {
    res.status(502).json({ ok: false, error: `下载流代理失败：${err.message}` });
  }
};

const { setCors } = require("./_douyin");

module.exports = (req, res) => {
  setCors(res);
  if (req.method === "OPTIONS") return res.status(204).end();
  res.status(200).json({ ok: true, app: "影匣 YingXia Cloud API", version: "1.0.1", engine: "vercel" });
};

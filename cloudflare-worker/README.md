# 影匣 Cloudflare Worker 私有专线（30 秒免费部署）

如果你想让影匣网页版（GitHub Pages）拥有 **100% 稳定、高速且支持直接点击弹出原生下载** 的解析体验，可以将本目录下的 `worker.js` 部署到 Cloudflare Workers（免费额度每天 100,000 次请求，完全够个人长期使用）。

## 部署步骤

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create Worker**。
2. 将 `worker.js` 的全部代码粘贴覆盖默认代码，点击 **Deploy**。
3. 复制生成的 `https://<你的名字>.workers.dev` 地址。
4. 打开影匣网页版右上角 **「⚙ 引擎设置」**，将地址粘贴到「自定义 Cloudflare Worker 地址」并保存即可。

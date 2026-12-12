# 影匣 YingXia — 抖音最高画质无水印下载工具

> 🎬 **4K / 2K / 1080P60 原画优选 · 零残留绿色单文件 Windows `.exe` · 支持一键部署同源网页版**

- 🌐 **官方展示与下载网站**：https://nplmshjtr.github.io/yingxia-windows/
- ⚡ **在线网页版入口**：https://nplmshjtr.github.io/yingxia-windows/app.html
- ☁️ **一键免费部署独立云端网页版（Vercel 同源，0 跨域报错）**：
  [![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FNPLMSHJTR%2Fyingxia-windows)
- 📦 **Windows `.exe` 最新下载**：https://github.com/NPLMSHJTR/yingxia-windows/releases/latest

---

## 核心特性

- **真 · 最高画质优选引擎**：自动提取抖音作品的全部 `bit_rate` 流，按分辨率面积、码率、帧率与编码（HEVC / H.264）排序，默认锁定最高画质无水印原画流，并支持切换所有可用档位。
- **全能媒体提取**：支持无水印视频（MP4）、抖音图文/图集全部高清原图（优先非 WebP 原始格式）、原图封面与背景音频提取。
- **真正可用的网页版（三种零门槛运行方式）**：
  1. **Vercel 免费一键部署（推荐）**：点击上方按钮 20 秒免费部署到自己的 `*.vercel.app`，前端页面与 `/api/parse` + `/api/download` 同源运行，彻底告别 `Failed to fetch` 与跨域限制。
  2. **本地桌面端网页模式**：运行 `YingXia-Windows-x64-Portable.exe --web` 或点击桌面端「启动网页版」，打开 `http://127.0.0.1:18920/app.html`（或直接打开 GitHub Pages 网页版自动直连本地引擎）。
  3. **Cloudflare Worker 免费私有专线**：30 秒粘贴 [`cloudflare-worker/worker.js`](cloudflare-worker/worker.js) 部署后填入网页版设置即可。
- **零残留绿色运行**：
  - 提供单文件版 **`YingXia-Windows-x64-Portable.exe`** 和零临时目录解压版 **`YingXia-Windows-x64-Green.zip`**。
  - 不写 Windows 注册表、不在系统目录堆积垃圾缓存；下载中断自动删除 `.part` 临时文件；可选 Cookie 仅保存在内存中，关闭程序即销毁。
- **合规低频防风控**：内置 10 分钟内存去重缓存、批量解析随机退避间隔与最小化流探测，遇安全验证页立即停止提示，不绕过验证码。

---

## 免责声明
本工具仅用于解析公开分享链接以供个人学习与合规收藏，不绕过任何登录鉴权或人机验证码。请尊重原创作者知识产权，切勿用于侵权或商业搬运。

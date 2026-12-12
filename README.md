# 影匣 YingXia — 抖音最高画质无水印下载工具

> 🎬 **4K / 2K / 1080P60 原画优选 · 零残留绿色单文件 Windows `.exe` · 打开即用的在线网页版**

- 🌐 **官方展示与下载网站**：https://nplmshjtr.github.io/yingxia-windows/
- ⚡ **在线网页版（打开直接用）**：https://nplmshjtr.github.io/yingxia-windows/app.html
- 📦 **Windows `.exe` 最新下载**：https://github.com/NPLMSHJTR/yingxia-windows/releases/latest

---

## 核心特性

- **真 · 最高画质优选引擎**：自动提取抖音作品的全部 `bit_rate` 流，按分辨率面积、码率、帧率与编码（HEVC / H.264）排序，默认锁定最高画质无水印原画流，并支持切换所有可用档位。
- **全能媒体提取**：支持无水印视频（MP4）、抖音图文/图集全部高清原图（优先非 WebP 原始格式）、原图封面与背景音频提取。
- **在线网页版即开即用**：直接打开 GitHub Pages 网页版即可解析、预览、下载；支持自动连接本地桌面端引擎、内置云端中继，或 30 秒免费部署 [`cloudflare-worker/worker.js`](cloudflare-worker/worker.js) 私有高速专线。
- **零残留绿色运行**：
  - 提供单文件版 **`YingXia-Windows-x64-Portable.exe`** 和零临时目录解压版 **`YingXia-Windows-x64-Green.zip`**。
  - 不写 Windows 注册表、不在系统目录堆积垃圾缓存；下载中断自动删除 `.part` 临时文件；可选 Cookie 仅保存在内存中，关闭程序即销毁。
- **批量与效率增强**：支持一次粘贴多条分享口令批量解析、剪贴板自动监听、内置一键启动本地网页版（`YingXia.exe --web`）。
- **透明云端构建**：所有 `.exe` 与 `.zip` 产物均由 GitHub Actions `windows-latest` 自动运行单元测试、打包、执行 `--self-test` 自检并生成 `SHA256SUMS.txt`。

---

## 快速使用

### 1. 直接使用网页版（免安装）
直接访问：https://nplmshjtr.github.io/yingxia-windows/app.html

### 2. 下载 Windows 桌面端（免安装、零残留）
前往 [GitHub Releases](https://github.com/NPLMSHJTR/yingxia-windows/releases/latest) 下载：
- `YingXia-Windows-x64-Portable.exe`（单文件便携版，双击即用）
- `YingXia-Windows-x64-Green.zip`（绿色文件夹版，零 `%TEMP%` 释放）

命令行也支持直接以本地网页版模式运行：
```powershell
.\YingXia-Windows-x64-Portable.exe --web
```

### 3. 从源码运行（可选）
```bash
pip install -r requirements.txt
python -m yingxia         # 启动 Windows 桌面端
python -m yingxia --web   # 仅启动本地网页版服务 (http://127.0.0.1:18920)
```

---

## 免责声明
本工具仅用于解析公开分享链接以供个人学习与合规收藏，不绕过任何登录鉴权或人机验证码。请尊重原创作者知识产权，切勿用于侵权或商业搬运。

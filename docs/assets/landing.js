/* Live GitHub Releases synchronization for YingXia Landing Page */
(() => {
  const REPO = "NPLMSHJTR/yingxia-windows";
  const API_URL = `https://api.github.com/repos/${REPO}/releases/latest`;
  const FALLBACK_URL = `https://github.com/${REPO}/releases`;

  function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "";
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  async function hydrateLatestRelease() {
    try {
      const resp = await fetch(API_URL, { headers: { Accept: "application/vnd.github+json" } });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const rel = await resp.json();
      const tag = rel.tag_name || "v1.0.0";
      const assets = Array.isArray(rel.assets) ? rel.assets : [];

      const portable = assets.find((a) => /portable.*\.exe$/i.test(a.name)) || assets.find((a) => /\.exe$/i.test(a.name));
      const green = assets.find((a) => /green.*\.zip$/i.test(a.name)) || assets.find((a) => /\.zip$/i.test(a.name));
      const sha = assets.find((a) => /sha256/i.test(a.name));

      const navVer = document.getElementById("nav-version");
      if (navVer) navVer.textContent = tag;

      const sub = document.getElementById("release-subtitle");
      if (sub) {
        const pubDate = rel.published_at ? new Date(rel.published_at).toLocaleDateString("zh-CN") : "";
        sub.textContent = `当前最新版本 ${tag}${pubDate ? ` · 发布于 ${pubDate}` : ""} · GitHub Actions 自动编译签名校验`;
      }

      const heroMeta = document.getElementById("hero-release-meta");
      if (heroMeta) {
        const sizeNote = portable ? ` · 单文件仅 ${formatBytes(portable.size)}` : "";
        heroMeta.textContent = `最新版本 ${tag}${sizeNote} · 支持 Windows 10 / 11 (x64) · 零残留绿色运行`;
      }

      if (portable) {
        const heroBtn = document.getElementById("hero-exe-btn");
        const navBtn = document.getElementById("nav-download-btn");
        const portBtn = document.getElementById("portable-dl-btn");
        const portMeta = document.getElementById("portable-meta");
        if (heroBtn) heroBtn.href = portable.browser_download_url;
        if (navBtn) navBtn.href = portable.browser_download_url;
        if (portBtn) {
          portBtn.href = portable.browser_download_url;
          portBtn.textContent = `⬇ 下载 ${portable.name}`;
        }
        if (portMeta) {
          portMeta.textContent = `${tag} · ${formatBytes(portable.size)} · 下载次数 ${portable.download_count ?? 0}`;
        }
      }

      if (green) {
        const greenBtn = document.getElementById("green-dl-btn");
        const greenMeta = document.getElementById("green-meta");
        if (greenBtn) {
          greenBtn.href = green.browser_download_url;
          greenBtn.textContent = `📦 下载 ${green.name}`;
        }
        if (greenMeta) {
          greenMeta.textContent = `${tag} · ${formatBytes(green.size)} · 零临时释放目录`;
        }
      }

      const shaLink = document.getElementById("sha-link");
      if (shaLink) {
        shaLink.href = sha ? sha.browser_download_url : rel.html_url || FALLBACK_URL;
      }
    } catch {
      const sub = document.getElementById("release-subtitle");
      if (sub) sub.textContent = "点击下方按钮前往 GitHub Releases 获取最新自动构建的 Windows 安装包";
    }
  }

  hydrateLatestRelease();
})();

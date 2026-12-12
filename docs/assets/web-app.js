/* YingXia Web App v1.0.1 — Zero-CORS-Failure Multi-Backend Douyin Highest-Quality Engine */
(() => {
  const SAME_ORIGIN = window.location.origin;
  const LOCAL_BASE = "http://127.0.0.1:18920";
  const STORAGE_KEY_MODE = "yingxia_engine_mode";
  const STORAGE_KEY_API = "yingxia_custom_api";

  const state = {
    mode: localStorage.getItem(STORAGE_KEY_MODE) || "auto",
    customApi: (localStorage.getItem(STORAGE_KEY_API) || "").replace(/\/+$/, ""),
    sessionCookie: "",
    activeApiBase: "",
    activeEngineLabel: "检测中...",
    engineReady: false,
    items: [],
  };

  const els = {
    input: document.getElementById("share-input"),
    pasteParseBtn: document.getElementById("paste-parse-btn"),
    pasteBtn: document.getElementById("paste-btn"),
    clearBtn: document.getElementById("clear-btn"),
    preferH264: document.getElementById("prefer-h264"),
    parseBtn: document.getElementById("parse-btn"),
    feedback: document.getElementById("parse-feedback"),
    resultsArea: document.getElementById("results-area"),
    emptyPlaceholder: document.getElementById("empty-placeholder"),
    setupBanner: document.getElementById("backend-setup-banner"),
    bannerOpenSettings: document.getElementById("banner-open-settings"),
    bannerRecheckLocal: document.getElementById("banner-recheck-local"),
    enginePill: document.getElementById("engine-status-pill"),
    engineDot: document.getElementById("engine-status-dot"),
    engineText: document.getElementById("engine-status-text"),
    settingsBtn: document.getElementById("open-settings-btn"),
    settingsModal: document.getElementById("settings-modal"),
    closeSettingsBtn: document.getElementById("close-settings-btn"),
    modeSelect: document.getElementById("engine-mode-select"),
    customApiInput: document.getElementById("custom-api-input"),
    cookieInput: document.getElementById("session-cookie-input"),
    saveSettingsBtn: document.getElementById("save-settings-btn"),
    resetSettingsBtn: document.getElementById("reset-settings-btn"),
    workerPreview: document.getElementById("worker-code-preview"),
    copyWorkerBtn: document.getElementById("copy-worker-btn"),
    previewModal: document.getElementById("preview-modal"),
    closePreviewBtn: document.getElementById("close-preview-btn"),
    previewTitle: document.getElementById("preview-title"),
    previewVideo: document.getElementById("preview-video"),
    previewDownloadBtn: document.getElementById("preview-download-btn"),
    toast: document.getElementById("toast"),
  };

  let toastTimer = null;
  function showToast(msg, isError = false) {
    els.toast.textContent = msg;
    els.toast.classList.toggle("error", isError);
    els.toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => els.toast.classList.remove("show"), 3600);
  }

  function sanitizeFilename(name) {
    return (name || "yingxia_douyin")
      .replace(/[\\/:*?"<>|\r\n\t]+/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 72) || "yingxia_douyin";
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function extractTargets(text) {
    const urlRe = /https?:\/\/[^\s<>"'，。！？；：、\]）)]+/gi;
    const found = [];
    const seen = new Set();
    let m;
    while ((m = urlRe.exec(text)) !== null) {
      const clean = m[0].replace(/[.,;:!?)】》」'"]+$/, "");
      if (/(douyin\.com|iesdouyin\.com|snssdk\.com)/i.test(clean) && !seen.has(clean)) {
        seen.add(clean);
        found.push(clean);
      }
    }
    if (!found.length) {
      for (const line of text.split(/\r?\n/)) {
        const s = line.trim();
        if (/^\d{15,22}$/.test(s) && !seen.has(s)) {
          seen.add(s);
          found.push(s);
        }
      }
    }
    return found;
  }

  async function probeHealth(baseUrl, timeoutMs = 2200) {
    if (!baseUrl) return null;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const resp = await fetch(`${baseUrl}/api/health`, {
        method: "GET",
        signal: controller.signal,
        cache: "no-store",
      });
      clearTimeout(timer);
      if (!resp.ok) return null;
      const data = await resp.json().catch(() => null);
      if (data && data.ok) return data;
    } catch {
      clearTimeout(timer);
    }
    return null;
  }

  async function refreshEngineStatus() {
    els.engineText.textContent = "检测可用引擎...";
    state.activeApiBase = "";
    state.engineReady = false;

    const candidates = [];
    if (state.mode === "custom") {
      if (state.customApi) candidates.push({ base: state.customApi, label: "私有专线 · 已就绪" });
    } else if (state.mode === "local") {
      candidates.push({ base: LOCAL_BASE, label: "本地影匣引擎 · 极速直连" });
    } else {
      // Auto mode: 1) Same-origin backend (Vercel / Local YingXia --web) -> 2) Custom Worker/Vercel -> 3) Local Desktop Engine
      if (SAME_ORIGIN && !SAME_ORIGIN.includes("github.io") && !SAME_ORIGIN.startsWith("file:")) {
        candidates.push({ base: SAME_ORIGIN, label: "云端同源引擎 · 极速就绪" });
      }
      if (state.customApi) {
        candidates.push({ base: state.customApi, label: "私有专线 · 已就绪" });
      }
      if (SAME_ORIGIN !== LOCAL_BASE) {
        candidates.push({ base: LOCAL_BASE, label: "本地影匣引擎 · 极速直连" });
      }
    }

    for (const cand of candidates) {
      const info = await probeHealth(cand.base);
      if (info) {
        state.activeApiBase = cand.base;
        state.engineReady = true;
        state.activeEngineLabel = info.engine === "yingxia-local"
          ? "本地影匣引擎 · 极速直连"
          : (info.engine === "vercel" ? "Vercel 同源引擎 · 已就绪" : cand.label);
        break;
      }
    }

    if (state.engineReady) {
      els.engineDot.style.background = "var(--emerald)";
      els.engineDot.style.boxShadow = "0 0 10px var(--emerald)";
      els.engineText.textContent = state.activeEngineLabel;
      if (els.setupBanner) els.setupBanner.style.display = "none";
    } else {
      els.engineDot.style.background = "var(--amber)";
      els.engineDot.style.boxShadow = "0 0 10px var(--amber)";
      els.engineText.textContent = "待接入解析引擎（点此 30 秒开启）";
      if (els.setupBanner) els.setupBanner.style.display = "block";
    }
  }

  const MEMORY_CACHE = new Map();

  async function parseLinks() {
    const text = els.input.value.trim();
    if (!text) {
      showToast("请先粘贴抖音分享链接或口令", true);
      return;
    }

    const targets = extractTargets(text);
    if (!targets.length) {
      showToast("未识别到有效的抖音链接或作品 ID", true);
      return;
    }

    if (!state.engineReady) {
      // Try one quick re-probe in case user just started Desktop Web Mode
      await refreshEngineStatus();
    }

    if (!state.engineReady) {
      els.feedback.style.display = "block";
      els.feedback.style.color = "var(--amber)";
      els.feedback.innerHTML =
        `已识别 <strong>${targets.length}</strong> 条抖音链接，但当前 GitHub Pages 纯静态页尚未连接解析引擎。` +
        `请点击上方「<strong>☁️ 一键免费部署到 Vercel</strong>」或启动 Windows 桌面端「<strong>启动网页版</strong>」后重试。`;
      if (els.setupBanner) {
        els.setupBanner.style.display = "block";
        els.setupBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      showToast("请先接入 Vercel / Worker 或启动桌面端网页模式", true);
      return;
    }

    const preferH264 = els.preferH264.checked;
    const cacheKey = `${state.activeApiBase}|${preferH264 ? 1 : 0}|${targets.join(",")}`;
    const cached = MEMORY_CACHE.get(cacheKey);
    if (cached && Date.now() - cached.ts < 10 * 60 * 1000) {
      state.items = [...cached.items, ...state.items.filter((old) => !cached.items.some((n) => n.aweme_id === old.aweme_id))];
      renderResults();
      els.feedback.style.display = "block";
      els.feedback.style.color = "var(--emerald)";
      els.feedback.textContent = `✓ 已从内存缓存瞬间加载 ${cached.items.length} 条最高画质作品（0 重复请求）`;
      showToast("已命中内存缓存");
      return;
    }

    els.parseBtn.disabled = true;
    els.parseBtn.textContent = "正在优选最高画质...";
    els.feedback.style.display = "block";
    els.feedback.style.color = "var(--cyan)";
    els.feedback.textContent = `正在通过「${state.activeEngineLabel}」提取最高画质原画流...`;

    try {
      const headers = { "Content-Type": "application/json" };
      if (state.sessionCookie) headers["X-YingXia-Cookie"] = state.sessionCookie;
      const resp = await fetch(`${state.activeApiBase}/api/parse`, {
        method: "POST",
        headers,
        body: JSON.stringify({ text, prefer_h264: preferH264, cookie: state.sessionCookie }),
      });

      const data = await resp.json().catch(() => ({ ok: false, error: `后端返回异常状态 HTTP ${resp.status}` }));
      if (data.items && data.items.length) {
        MEMORY_CACHE.set(cacheKey, { ts: Date.now(), items: data.items });
        state.items = [...data.items, ...state.items.filter((old) => !data.items.some((n) => n.aweme_id === old.aweme_id))];
        renderResults();
        els.feedback.style.color = "var(--emerald)";
        els.feedback.textContent = `✓ 成功解析 ${data.items.length} 条作品，已自动锁定最高画质无水印流！`;
        showToast(`解析成功 ${data.items.length} 条作品`);
      } else {
        const msg = data.error || (data.errors && data.errors[0]?.error) || "未能解析到公开作品数据";
        els.feedback.style.color = "#ff6b8b";
        els.feedback.textContent = `解析提示：${msg}`;
        showToast(msg, true);
      }
    } catch (err) {
      const friendly =
        err.name === "TypeError"
          ? "无法连接到已配置的解析后端，请检查后端地址是否正确、或确认桌面端「本地网页版」仍在运行。"
          : err.message;
      els.feedback.style.color = "#ff6b8b";
      els.feedback.textContent = `连接异常：${friendly}`;
      showToast(friendly, true);
      await refreshEngineStatus();
    } finally {
      els.parseBtn.disabled = false;
      els.parseBtn.textContent = "✨ 解析最高画质";
    }
  }

  function buildDownloadUrl(mediaUrl, filename) {
    if (state.activeApiBase) {
      return `${state.activeApiBase}/api/download?url=${encodeURIComponent(mediaUrl)}&filename=${encodeURIComponent(filename)}`;
    }
    return mediaUrl;
  }

  function buildProxyUrl(mediaUrl) {
    if (state.activeApiBase && mediaUrl) {
      return `${state.activeApiBase}/api/proxy?url=${encodeURIComponent(mediaUrl)}`;
    }
    return mediaUrl;
  }

  function triggerDownload(url, filename) {
    const a = document.createElement("a");
    a.href = buildDownloadUrl(url, filename);
    a.download = filename;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function renderResults() {
    if (!state.items.length) {
      els.resultsArea.innerHTML = "";
      els.resultsArea.appendChild(els.emptyPlaceholder);
      return;
    }

    els.resultsArea.innerHTML = "";

    state.items.forEach((item) => {
      const card = document.createElement("article");
      card.className = "glass-card result-card";
      let selectedIdx = 0;

      const isImages = item.media_type === "images" && item.images && item.images.length > 0;
      const baseName = sanitizeFilename(`[${item.author_name}] ${item.title}`);

      const coverHtml = item.cover_url
        ? `<img src="${escapeHtml(buildProxyUrl(item.cover_url))}" alt="封面" referrerpolicy="no-referrer" />`
        : `<span style="color:var(--text-muted);font-size:13px;">无封面</span>`;

      card.innerHTML = `
        <div class="cover-box">
          ${coverHtml}
          <span class="cover-duration">${isImages ? `图集 ${item.images.length}P` : escapeHtml(item.duration_text || "00:00")}</span>
        </div>
        <div class="result-body">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="pill ${isImages ? "pill-cyan" : "pill-coral"}">${isImages ? "高清原图图集" : "最高画质无水印"}</span>
            <span class="pill">@${escapeHtml(item.author_name)}</span>
            ${item.stats?.digg_count ? `<span class="pill">❤ ${Number(item.stats.digg_count).toLocaleString()}</span>` : ""}
          </div>
          <h2 class="result-title">${escapeHtml(item.title)}</h2>
          ${!isImages && item.streams?.length ? `<div class="quality-grid"></div>` : ""}
          ${isImages ? `<div class="images-grid"></div>` : ""}
          <div class="action-bar"></div>
        </div>
      `;

      const qualityGrid = card.querySelector(".quality-grid");
      const actionBar = card.querySelector(".action-bar");

      const updateActions = () => {
        actionBar.innerHTML = "";
        if (!isImages && item.streams?.length) {
          const stream = item.streams[selectedIdx] || item.streams[0];

          const dlBtn = document.createElement("button");
          dlBtn.className = "btn btn-primary btn-sm";
          dlBtn.type = "button";
          dlBtn.textContent = `⬇ 下载 ${stream.tier_label} (.mp4)`;
          dlBtn.onclick = () => {
            triggerDownload(stream.url, `${baseName} [${stream.tier_label}].mp4`);
            showToast(`正在下载 ${stream.tier_label} 无水印原画`);
          };
          actionBar.appendChild(dlBtn);

          const previewBtn = document.createElement("button");
          previewBtn.className = "btn btn-cyan btn-sm";
          previewBtn.type = "button";
          previewBtn.textContent = "▶ 在线预览";
          previewBtn.onclick = () => openPreview(item.title, stream.url, `${baseName}.mp4`);
          actionBar.appendChild(previewBtn);

          const copyBtn = document.createElement("button");
          copyBtn.className = "btn btn-glass btn-sm";
          copyBtn.type = "button";
          copyBtn.textContent = "🔗 复制无水印直链";
          copyBtn.onclick = async () => {
            await navigator.clipboard.writeText(stream.url);
            showToast("已复制所选最高画质无水印直链");
          };
          actionBar.appendChild(copyBtn);
        }

        if (isImages) {
          const dlAllBtn = document.createElement("button");
          dlAllBtn.className = "btn btn-primary btn-sm";
          dlAllBtn.type = "button";
          dlAllBtn.textContent = `⬇ 逐张下载全部 ${item.images.length} 张原图`;
          dlAllBtn.onclick = () => {
            item.images.forEach((img, idx) => {
              setTimeout(() => triggerDownload(img.url, `${baseName}_${String(idx + 1).padStart(2, "0")}.jpg`), idx * 280);
            });
            showToast(`正在触发 ${item.images.length} 张高清原图下载`);
          };
          actionBar.appendChild(dlAllBtn);
        }

        if (item.cover_url) {
          const coverBtn = document.createElement("button");
          coverBtn.className = "btn btn-glass btn-sm";
          coverBtn.type = "button";
          coverBtn.textContent = "🖼 下载封面";
          coverBtn.onclick = () => triggerDownload(item.cover_url, `${baseName}_封面.jpg`);
          actionBar.appendChild(coverBtn);
        }

        if (item.music?.url) {
          const audioBtn = document.createElement("button");
          audioBtn.className = "btn btn-glass btn-sm";
          audioBtn.type = "button";
          audioBtn.textContent = "🎵 提取音频";
          audioBtn.onclick = () => triggerDownload(item.music.url, `${baseName}_音频.mp3`);
          actionBar.appendChild(audioBtn);
        }
      };

      if (qualityGrid && item.streams?.length) {
        item.streams.forEach((stream, idx) => {
          const pill = document.createElement("button");
          pill.type = "button";
          pill.className = `quality-pill${idx === 0 ? " selected" : ""}`;
          pill.textContent = `${idx === 0 ? "★ 最高 · " : ""}${stream.display_label}`;
          pill.onclick = () => {
            selectedIdx = idx;
            qualityGrid.querySelectorAll(".quality-pill").forEach((el, i) => el.classList.toggle("selected", i === idx));
            updateActions();
          };
          qualityGrid.appendChild(pill);
        });
      }

      const imgGrid = card.querySelector(".images-grid");
      if (imgGrid && isImages) {
        item.images.forEach((img) => {
          const cell = document.createElement("div");
          cell.className = "slide-thumb";
          const dlHref = buildDownloadUrl(img.url, `${baseName}_${String(img.index).padStart(2, "0")}.jpg`);
          cell.innerHTML = `
            <img src="${escapeHtml(buildProxyUrl(img.url))}" alt="图集 ${img.index}" referrerpolicy="no-referrer" loading="lazy" />
            <a href="${escapeHtml(dlHref)}" target="_blank" rel="noopener noreferrer" download>原图 #${img.index}</a>
          `;
          imgGrid.appendChild(cell);
        });
      }

      updateActions();
      els.resultsArea.appendChild(card);
    });
  }

  function openPreview(title, streamUrl, filename) {
    els.previewTitle.textContent = title.slice(0, 42);
    els.previewVideo.src = buildProxyUrl(streamUrl);
    els.previewDownloadBtn.href = buildDownloadUrl(streamUrl, filename);
    els.previewDownloadBtn.download = filename;
    els.previewModal.classList.add("open");
    els.previewVideo.play().catch(() => {});
  }

  function closePreview() {
    els.previewVideo.pause();
    els.previewVideo.removeAttribute("src");
    els.previewVideo.load();
    els.previewModal.classList.remove("open");
  }

  const WORKER_RAW_URL = "https://raw.githubusercontent.com/NPLMSHJTR/yingxia-windows/main/cloudflare-worker/worker.js";
  let workerSourceCache = "";

  async function loadWorkerTemplate() {
    if (workerSourceCache) return;
    try {
      const resp = await fetch(WORKER_RAW_URL);
      if (resp.ok) {
        workerSourceCache = await resp.text();
        els.workerPreview.textContent = workerSourceCache;
        return;
      }
    } catch {}
    els.workerPreview.textContent = "// 请前往 GitHub 仓库 cloudflare-worker/worker.js 复制完整代码\n// https://github.com/NPLMSHJTR/yingxia-windows/blob/main/cloudflare-worker/worker.js";
  }

  const openSettings = () => {
    els.modeSelect.value = state.mode;
    els.customApiInput.value = state.customApi;
    els.cookieInput.value = state.sessionCookie;
    els.settingsModal.classList.add("open");
    loadWorkerTemplate();
  };

  els.parseBtn.addEventListener("click", parseLinks);
  els.input.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") parseLinks();
  });

  if (els.pasteParseBtn) {
    els.pasteParseBtn.addEventListener("click", async () => {
      try {
        const clip = await navigator.clipboard.readText();
        if (clip && clip.trim()) {
          els.input.value = clip;
          await parseLinks();
        } else {
          showToast("剪贴板为空，请先复制抖音链接", true);
        }
      } catch {
        showToast("浏览器限制读取剪贴板，请按 Ctrl+V 粘贴后点击解析", true);
      }
    });
  }

  els.pasteBtn.addEventListener("click", async () => {
    try {
      const clip = await navigator.clipboard.readText();
      if (clip) {
        els.input.value = clip;
        showToast("已从剪贴板粘贴");
      } else {
        showToast("剪贴板为空", true);
      }
    } catch {
      showToast("浏览器限制读取剪贴板，请直接按 Ctrl+V 粘贴", true);
    }
  });

  els.clearBtn.addEventListener("click", () => {
    els.input.value = "";
    state.items = [];
    els.feedback.style.display = "none";
    renderResults();
  });

  els.settingsBtn.addEventListener("click", openSettings);
  els.enginePill.addEventListener("click", openSettings);
  if (els.bannerOpenSettings) els.bannerOpenSettings.addEventListener("click", openSettings);
  if (els.bannerRecheckLocal) {
    els.bannerRecheckLocal.addEventListener("click", async () => {
      await refreshEngineStatus();
      showToast(state.engineReady ? `已连接：${state.activeEngineLabel}` : "未检测到本地桌面端，请先点击桌面端「启动网页版」", !state.engineReady);
    });
  }

  els.closeSettingsBtn.addEventListener("click", () => els.settingsModal.classList.remove("open"));
  els.settingsModal.addEventListener("click", (e) => {
    if (e.target === els.settingsModal) els.settingsModal.classList.remove("open");
  });

  els.saveSettingsBtn.addEventListener("click", async () => {
    state.mode = els.modeSelect.value;
    state.customApi = els.customApiInput.value.trim().replace(/\/+$/, "");
    state.sessionCookie = els.cookieInput.value.trim();
    localStorage.setItem(STORAGE_KEY_MODE, state.mode);
    if (state.customApi) localStorage.setItem(STORAGE_KEY_API, state.customApi);
    else localStorage.removeItem(STORAGE_KEY_API);
    els.settingsModal.classList.remove("open");
    await refreshEngineStatus();
    showToast(state.engineReady ? `连通成功：${state.activeEngineLabel}` : "保存成功，但暂未检测到可用后端（请核对地址）", !state.engineReady);
  });

  els.resetSettingsBtn.addEventListener("click", async () => {
    state.mode = "auto";
    state.customApi = "";
    state.sessionCookie = "";
    localStorage.removeItem(STORAGE_KEY_MODE);
    localStorage.removeItem(STORAGE_KEY_API);
    els.modeSelect.value = "auto";
    els.customApiInput.value = "";
    els.cookieInput.value = "";
    await refreshEngineStatus();
    showToast("已恢复默认设置");
  });

  els.copyWorkerBtn.addEventListener("click", async () => {
    const code = workerSourceCache || els.workerPreview.textContent;
    await navigator.clipboard.writeText(code);
    showToast("已复制 Cloudflare Worker 专线代码");
  });

  els.closePreviewBtn.addEventListener("click", closePreview);
  els.previewModal.addEventListener("click", (e) => {
    if (e.target === els.previewModal) closePreview();
  });

  refreshEngineStatus();
})();

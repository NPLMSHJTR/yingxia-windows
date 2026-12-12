/* YingXia Web App — Multi-Engine Highest-Quality Douyin Parser & Downloader */
(() => {
  const LOCAL_BASE =
    window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost"
      ? window.location.origin
      : "http://127.0.0.1:18920";

  const STORAGE_KEY_MODE = "yingxia_engine_mode";
  const STORAGE_KEY_API = "yingxia_custom_api";

  const state = {
    mode: localStorage.getItem(STORAGE_KEY_MODE) || "auto",
    customApi: (localStorage.getItem(STORAGE_KEY_API) || "").replace(/\/+$/, ""),
    sessionCookie: "", // In-memory only, zero persistence
    localAvailable: false,
    activeEngineLabel: "检测中...",
    activeApiBase: "",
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
    toastTimer = setTimeout(() => els.toast.classList.remove("show"), 3200);
  }

  function formatSize(bytes) {
    if (!bytes || bytes <= 0) return "";
    const units = ["B", "KB", "MB", "GB"];
    let val = bytes;
    let i = 0;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return i >= 2 ? `${val.toFixed(2)} ${units[i]}` : `${Math.round(val)} ${units[i]}`;
  }

  function formatDuration(ms) {
    if (!ms || ms <= 0) return "00:00";
    const total = Math.round(ms / 1000);
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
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

  /* ---------------- Client-Side Highest-Quality Douyin Parser (Cloud Relay Mode) ---------------- */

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

  function extractAwemeId(str) {
    const patterns = [
      /\/(?:video|note|slides|share\/video|share\/note|share\/slides)\/(\d{15,22})/i,
      /[?&](?:modal_id|aweme_id|item_ids?)=(\d{15,22})/i,
      /(?<!\d)(\d{18,20})(?!\d)/,
    ];
    for (const re of patterns) {
      const match = str.match(re);
      if (match) return match[1];
    }
    return null;
  }

  function toWatermarkFree(url) {
    if (!url) return "";
    return url.replace(/\/playwm\//g, "/play/").replace(/playwm/g, "play");
  }

  function tierLabel(w, h, gear = "") {
    const s = Math.min(w || 0, h || 0);
    const l = Math.max(w || 0, h || 0);
    const g = String(gear || "").toLowerCase();
    if (s >= 2160 || l >= 3840 || g.includes("2160") || g.includes("4k")) return "4K 超清原画";
    if (s >= 1440 || l >= 2560 || g.includes("1440") || g.includes("2k")) return "2K 极清原画";
    if (s >= 1080 || l >= 1920 || g.includes("1080")) return "1080P 原画";
    if (s >= 720 || l >= 1280 || g.includes("720")) return "720P 高清";
    if (s >= 540 || g.includes("540")) return "540P 标清";
    return s > 0 ? `${s}P` : "原画无水印";
  }

  function extractBalancedJson(html, marker) {
    const idx = html.indexOf(marker);
    if (idx < 0) return null;
    const start = html.indexOf("{", idx + marker.length);
    if (start < 0) return null;
    let depth = 0;
    let inStr = false;
    let escaped = false;
    for (let i = start; i < html.length; i++) {
      const ch = html[i];
      if (inStr) {
        if (escaped) {
          escaped = false;
        } else if (ch === "\\") {
          escaped = true;
        } else if (ch === '"') {
          inStr = false;
        }
      } else {
        if (ch === '"') inStr = true;
        else if (ch === "{") depth++;
        else if (ch === "}") {
          depth--;
          if (depth === 0) {
            try {
              return JSON.parse(html.slice(start, i + 1));
            } catch {
              return null;
            }
          }
        }
      }
    }
    return null;
  }

  function findAwemeItem(routerData) {
    const loader = routerData && routerData.loaderData;
    if (!loader || typeof loader !== "object") return null;
    for (const val of Object.values(loader)) {
      if (!val || typeof val !== "object") continue;
      if (val.videoInfoRes && Array.isArray(val.videoInfoRes.item_list) && val.videoInfoRes.item_list.length) {
        return val.videoInfoRes.item_list[0];
      }
      if (val.aweme_detail) return val.aweme_detail;
      if (Array.isArray(val.item_list) && val.item_list.length) return val.item_list[0];
    }
    return null;
  }

  function pickBestImage(urlList) {
    const valid = (urlList || []).filter((u) => typeof u === "string" && u.startsWith("http"));
    if (!valid.length) return "";
    const nonWebp = valid.filter((u) => !u.toLowerCase().includes(".webp") && !u.toLowerCase().includes("~tplv-dy-resize"));
    return (nonWebp[0] || valid[0]);
  }

  function normalizeAwemeItem(item, awemeId, preferH264) {
    const id = String(item.aweme_id || awemeId || "");
    const author = item.author || {};
    const stats = item.statistics || {};
    const video = item.video || {};
    const music = item.music || {};

    let coverUrl = "";
    for (const k of ["origin_cover", "cover", "dynamic_cover"]) {
      if (video[k] && Array.isArray(video[k].url_list) && video[k].url_list.length) {
        coverUrl = pickBestImage(video[k].url_list);
        if (coverUrl) break;
      }
    }

    const images = [];
    if (Array.isArray(item.images)) {
      item.images.forEach((img, i) => {
        const u = pickBestImage(img.url_list || img.download_url_list || []);
        if (u) {
          images.push({
            index: i + 1,
            url: u,
            width: img.width || 0,
            height: img.height || 0,
          });
        }
      });
      if (!coverUrl && images.length) coverUrl = images[0].url;
    }

    const streams = [];
    const seen = new Set();
    const baseW = Number(video.width || 0);
    const baseH = Number(video.height || 0);

    const addStream = (urls, uri, w, h, bitrate, fps, isH265, gearName, dataSize) => {
      const cleanUrls = (urls || [])
        .filter((u) => typeof u === "string" && u.startsWith("http"))
        .map(toWatermarkFree);
      if (!cleanUrls.length && uri) {
        cleanUrls.push(`https://aweme.snssdk.com/aweme/v1/play/?video_id=${uri}&ratio=1080p&line=0`);
      }
      if (!cleanUrls.length) return;
      const key = `${uri || cleanUrls[0]}|${w}|${h}|${bitrate}|${isH265}`;
      if (seen.has(key)) return;
      seen.add(key);

      const tLabel = tierLabel(w, h, gearName);
      const resText = w && h ? `${w}×${h}` : "原始分辨率";
      const codec = isH265 ? "HEVC (H.265)" : "H.264";
      const brText = bitrate > 0 ? `${(bitrate / 1_000_000).toFixed(2)} Mbps` : "";
      const sizeText = formatSize(dataSize);
      const parts = [tLabel, resText, fps >= 45 ? `${fps}fps` : "", codec, brText, sizeText].filter(Boolean);

      streams.push({
        url: cleanUrls[0],
        backup_urls: cleanUrls.slice(1),
        uri,
        width: w,
        height: h,
        bitrate,
        fps,
        codec,
        is_h265: isH265,
        gear_name: gearName,
        data_size: dataSize,
        tier_label: tLabel,
        resolution_text: resText,
        bitrate_mbps: brText,
        size_text: sizeText,
        display_label: parts.join(" · "),
      });
    };

    for (const br of video.bit_rate || []) {
      const pa = br.play_addr || {};
      const w = Number(pa.width || baseW || 0);
      const h = Number(pa.height || baseH || 0);
      const gear = String(br.gear_name || "");
      const isH265 = Boolean(br.is_h265 || br.is_bytevc1 || gear.includes("265") || gear.includes("bytevc1"));
      addStream(pa.url_list, String(pa.uri || ""), w, h, Number(br.bit_rate || 0), Number(br.FPS || br.fps || 0), isH265, gear, Number(pa.data_size || 0));
    }

    for (const [k, h265, lbl] of [
      ["play_addr_265", true, "origin_265"],
      ["play_addr_h264", false, "origin_h264"],
      ["play_addr", false, "origin_play"],
    ]) {
      const pa = video[k];
      if (pa && typeof pa === "object") {
        addStream(pa.url_list, String(pa.uri || ""), Number(pa.width || baseW), Number(pa.height || baseH), 0, 0, h265, lbl, Number(pa.data_size || 0));
      }
    }

    streams.sort((a, b) => {
      const areaDiff = b.width * b.height - a.width * a.height;
      if (areaDiff !== 0) return areaDiff;
      if (b.bitrate !== a.bitrate) return b.bitrate - a.bitrate;
      if (b.fps !== a.fps) return b.fps - a.fps;
      if (b.data_size !== a.data_size) return b.data_size - a.data_size;
      const ca = preferH264 ? (a.is_h265 ? 0 : 1) : (a.is_h265 ? 1 : 0);
      const cb = preferH264 ? (b.is_h265 ? 0 : 1) : (b.is_h265 ? 1 : 0);
      return cb - ca;
    });

    const musicUrls = (music.play_url && music.play_url.url_list) || [];
    const mediaType = images.length && (!streams.length || item.aweme_type === 68) ? "images" : "video";
    let dur = Number(item.duration || video.duration || 0);
    if (dur > 0 && dur < 1000) dur *= 1000;

    return {
      aweme_id: id,
      media_type: mediaType,
      title: (item.desc || "").trim() || `抖音作品_${id}`,
      author_name: (author.nickname || "未知作者").trim(),
      cover_url: coverUrl,
      duration_ms: dur,
      duration_text: formatDuration(dur),
      stats: {
        digg_count: Number(stats.digg_count || 0),
        comment_count: Number(stats.comment_count || 0),
        collect_count: Number(stats.collect_count || 0),
      },
      music: {
        title: music.title || "",
        url: musicUrls.find((u) => typeof u === "string" && u.startsWith("http")) || "",
      },
      best_stream: streams[0] || null,
      streams,
      images,
    };
  }

  const RELAY_PROVIDERS = [
    (u) => `https://api.allorigins.win/raw?url=${encodeURIComponent(u)}`,
    (u) => `https://corsproxy.io/?url=${encodeURIComponent(u)}`,
    (u) => `https://api.codetabs.com/v1/proxy?quest=${encodeURIComponent(u)}`,
  ];

  async function fetchViaRelays(targetUrl) {
    let lastErr = "中继节点无响应";
    for (const build of RELAY_PROVIDERS) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 11000);
      try {
        const resp = await fetch(build(targetUrl), { signal: controller.signal });
        clearTimeout(timer);
        if (resp.ok) {
          const text = await resp.text();
          if (text && text.length > 200) return text;
        }
        lastErr = `HTTP ${resp.status}`;
      } catch (e) {
        clearTimeout(timer);
        lastErr = e.name === "AbortError" ? "请求超时" : e.message;
      }
    }
    throw new Error(lastErr);
  }

  const MEMORY_CACHE = new Map();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function parseViaCloudRelay(rawText, preferH264) {
    const targets = extractTargets(rawText);
    if (!targets.length) throw new Error("未检测到有效的抖音链接或作品 ID");

    const items = [];
    const errors = [];

    for (let idx = 0; idx < targets.length; idx++) {
      const target = targets[idx];
      if (idx > 0) {
        // Polite randomized spacing between batch links to avoid triggering rate limits
        await sleep(900 + Math.floor(Math.random() * 650));
      }
      try {
        let awemeId = extractAwemeId(target);
        if (!awemeId && target.startsWith("http")) {
          const shortHtml = await fetchViaRelays(target);
          awemeId = extractAwemeId(shortHtml);
        }
        if (!awemeId) {
          throw new Error("公共中继暂未能展开该短链，建议直接粘贴完整作品链接、配置免费 Cloudflare Worker 或使用本地桌面端。");
        }

        const cacheKey = `${awemeId}:${preferH264 ? "1" : "0"}`;
        const cached = MEMORY_CACHE.get(cacheKey);
        if (cached && Date.now() - cached.ts < 10 * 60 * 1000) {
          items.push(cached.item);
          continue;
        }

        const shareUrl = `https://www.iesdouyin.com/share/video/${awemeId}/`;
        const html = await fetchViaRelays(shareUrl);
        const lower = html.toLowerCase();
        if (lower.includes("captcha") || lower.includes("verifycenter") || lower.includes("secsdk-captcha")) {
          throw new Error("抖音当前返回了安全验证页（不绕过验证码），请稍后重试或使用本地桌面端 / 私有 Worker。");
        }
        const routerData = extractBalancedJson(html, "window._ROUTER_DATA");
        const aweme = findAwemeItem(routerData);
        if (!aweme) {
          throw new Error("公共中继未解析到作品数据（可能节点被限流或作品为私密）。点击右上角「引擎设置」可 30 秒配置免费私有 Worker。");
        }
        const normalized = normalizeAwemeItem(aweme, awemeId, preferH264);
        MEMORY_CACHE.set(cacheKey, { ts: Date.now(), item: normalized });
        items.push(normalized);
      } catch (err) {
        errors.push({ target, error: err.message || String(err) });
      }
    }

    return { ok: items.length > 0, items, errors, error: errors[0]?.error || "" };
  }

  /* ---------------- Engine Detection & Dispatch ---------------- */

  async function checkHealth(baseUrl) {
    if (!baseUrl) return false;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1800);
    try {
      const resp = await fetch(`${baseUrl}/api/health`, { signal: controller.signal });
      clearTimeout(timer);
      if (!resp.ok) return false;
      const data = await resp.json();
      return Boolean(data && data.ok);
    } catch {
      clearTimeout(timer);
      return false;
    }
  }

  async function refreshEngineStatus() {
    els.engineText.textContent = "检测解析引擎...";
    state.localAvailable = await checkHealth(LOCAL_BASE);

    let active = "relay";
    if (state.mode === "local") active = "local";
    else if (state.mode === "custom") active = "custom";
    else if (state.mode === "relay") active = "relay";
    else {
      if (state.localAvailable) active = "local";
      else if (state.customApi) active = "custom";
      else active = "relay";
    }

    if (active === "local") {
      state.activeApiBase = LOCAL_BASE;
      state.activeEngineLabel = state.localAvailable ? "本地影匣引擎 · 极速直连" : "本地引擎未启动";
      els.engineDot.style.background = state.localAvailable ? "var(--emerald)" : "var(--coral)";
    } else if (active === "custom") {
      state.activeApiBase = state.customApi;
      state.activeEngineLabel = state.customApi ? "私有 Worker 专线 · 就绪" : "未配置 Worker 地址";
      els.engineDot.style.background = state.customApi ? "var(--cyan)" : "var(--amber)";
    } else {
      state.activeApiBase = "";
      state.activeEngineLabel = "云端中继引擎 · 开箱即用";
      els.engineDot.style.background = "var(--cyan)";
    }
    els.engineText.textContent = state.activeEngineLabel;
  }

  async function parseLinks() {
    const text = els.input.value.trim();
    if (!text) {
      showToast("请先粘贴抖音分享链接或口令", true);
      return;
    }

    els.parseBtn.disabled = true;
    els.parseBtn.textContent = "正在优选最高画质...";
    els.feedback.style.display = "block";
    els.feedback.style.color = "var(--cyan)";
    els.feedback.textContent = `正在使用「${state.activeEngineLabel}」提取全部分辨率流...`;

    const preferH264 = els.preferH264.checked;

    try {
      let data;
      if (state.activeApiBase) {
        const headers = { "Content-Type": "application/json" };
        if (state.sessionCookie) headers["X-YingXia-Cookie"] = state.sessionCookie;
        const resp = await fetch(`${state.activeApiBase}/api/parse`, {
          method: "POST",
          headers,
          body: JSON.stringify({ text, prefer_h264: preferH264, cookie: state.sessionCookie }),
        });
        data = await resp.json();
        if (!resp.ok && !data.items) throw new Error(data.error || `HTTP ${resp.status}`);
      } else {
        data = await parseViaCloudRelay(text, preferH264);
      }

      if (data.items && data.items.length) {
        state.items = [...data.items, ...state.items.filter((old) => !data.items.some((n) => n.aweme_id === old.aweme_id))];
        renderResults();
        els.feedback.style.color = "var(--emerald)";
        els.feedback.textContent = `✓ 成功解析 ${data.items.length} 条作品，已自动选中最高画质原画流！`;
        showToast(`解析成功 ${data.items.length} 条作品`);
      } else {
        const msg = data.error || (data.errors && data.errors[0]?.error) || "未能解析该链接";
        els.feedback.style.color = "#ff6b8b";
        els.feedback.textContent = `解析提示：${msg}`;
        showToast(msg, true);
      }
    } catch (err) {
      els.feedback.style.color = "#ff6b8b";
      els.feedback.textContent = `解析失败：${err.message}`;
      showToast(err.message || "解析失败", true);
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

  function buildImageProxyUrl(imgUrl) {
    if (state.activeApiBase && imgUrl) {
      return `${state.activeApiBase}/api/proxy?url=${encodeURIComponent(imgUrl)}`;
    }
    return imgUrl;
  }

  function triggerDownload(url, filename) {
    const target = buildDownloadUrl(url, filename);
    const a = document.createElement("a");
    a.href = target;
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
        ? `<img src="${escapeHtml(buildImageProxyUrl(item.cover_url))}" alt="封面" referrerpolicy="no-referrer" />`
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
            showToast(state.activeApiBase ? "已开始最高画质文件下载" : "已打开最高画质直链，如未自动保存请右键另存为");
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
            showToast("已复制所选画质无水印直链");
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
            <img src="${escapeHtml(buildImageProxyUrl(img.url))}" alt="图集 ${img.index}" referrerpolicy="no-referrer" loading="lazy" />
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
    const playUrl = state.activeApiBase
      ? `${state.activeApiBase}/api/proxy?url=${encodeURIComponent(streamUrl)}`
      : streamUrl;
    els.previewVideo.src = playUrl;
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

  /* ---------------- Worker Template Loader ---------------- */
  const WORKER_FALLBACK_URL = "https://raw.githubusercontent.com/NPLMSHJTR/yingxia-windows/main/cloudflare-worker/worker.js";
  let workerSourceCache = "";

  async function loadWorkerTemplate() {
    if (workerSourceCache) return;
    try {
      const resp = await fetch(WORKER_FALLBACK_URL);
      if (resp.ok) {
        workerSourceCache = await resp.text();
        els.workerPreview.textContent = workerSourceCache;
        return;
      }
    } catch {}
    els.workerPreview.textContent = `// 请前往 GitHub 仓库 cloudflare-worker/worker.js 复制完整代码\n// https://github.com/NPLMSHJTR/yingxia-windows/blob/main/cloudflare-worker/worker.js`;
  }

  /* ---------------- Event Bindings ---------------- */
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

  const openSettings = () => {
    els.modeSelect.value = state.mode;
    els.customApiInput.value = state.customApi;
    els.cookieInput.value = state.sessionCookie;
    els.settingsModal.classList.add("open");
    loadWorkerTemplate();
  };

  els.settingsBtn.addEventListener("click", openSettings);
  els.enginePill.addEventListener("click", openSettings);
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
    showToast(`引擎已切换：${state.activeEngineLabel}`);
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
    showToast("已恢复默认设置并清除存储");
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

  // Boot
  refreshEngineStatus();
})();

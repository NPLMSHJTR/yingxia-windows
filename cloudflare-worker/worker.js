/**
 * YingXia (影匣) — Zero-Dependency Cloudflare Worker Backend (v1.0.1)
 * Deploy to Cloudflare Workers (Free Tier: 100,000 req/day) for ultra-fast,
 * CORS-free highest-quality Douyin parsing & direct attachment downloads.
 */

const MOBILE_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";

const ALLOWED_MEDIA_SUFFIXES = [
  "douyin.com",
  "iesdouyin.com",
  "snssdk.com",
  "douyinvod.com",
  "douyinpic.com",
  "byteimg.com",
  "bytedance.com",
  "bytevcloud.com",
  "zjcdn.com",
  "ixigua.com",
  "pstatp.com",
  "amemv.com",
  "ibytedtos.com",
  "muscdn.com",
];

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, X-YingXia-Cookie",
};

function jsonResp(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { ...CORS_HEADERS, "Content-Type": "application/json; charset=utf-8" },
  });
}

function isAllowedMediaUrl(raw) {
  try {
    const u = new URL(raw);
    if (u.protocol !== "http:" && u.protocol !== "https:") return false;
    const host = u.hostname.toLowerCase();
    return ALLOWED_MEDIA_SUFFIXES.some((s) => host === s || host.endsWith(`.${s}`));
  } catch {
    return false;
  }
}

function extractTargets(text) {
  const re = /https?:\/\/[^\s<>"'，。！？；：、\]）)]+/gi;
  const out = [];
  const seen = new Set();
  let m;
  while ((m = re.exec(String(text || ""))) !== null) {
    const u = m[0].replace(/[.,;:!?)】》」'"]+$/, "");
    if (/(douyin\.com|iesdouyin\.com|snssdk\.com)/i.test(u) && !seen.has(u)) {
      seen.add(u);
      out.push(u);
    }
  }
  if (!out.length) {
    for (const line of String(text || "").split(/\r?\n/)) {
      const s = line.trim();
      if (/^\d{15,22}$/.test(s) && !seen.has(s)) {
        seen.add(s);
        out.push(s);
      }
    }
  }
  return out;
}

function extractAwemeId(str) {
  const patterns = [
    /\/(?:video|note|slides|share\/video|share\/note|share\/slides)\/(\d{15,22})/i,
    /[?&](?:modal_id|aweme_id|item_ids?)=(\d{15,22})/i,
    /(?<!\d)(\d{18,20})(?!\d)/,
  ];
  for (const re of patterns) {
    const m = String(str || "").match(re);
    if (m) return m[1];
  }
  return null;
}

function extractBalancedJson(html, marker) {
  const idx = html.indexOf(marker);
  if (idx < 0) return null;
  const start = html.indexOf("{", idx + marker.length);
  if (start < 0) return null;
  let depth = 0, inStr = false, esc = false;
  for (let i = start; i < html.length; i++) {
    const c = html[i];
    if (inStr) {
      if (esc) esc = false;
      else if (c === "\\") esc = true;
      else if (c === '"') inStr = false;
    } else {
      if (c === '"') inStr = true;
      else if (c === "{") depth++;
      else if (c === "}") {
        depth--;
        if (depth === 0) {
          try { return JSON.parse(html.slice(start, i + 1)); } catch { return null; }
        }
      }
    }
  }
  return null;
}

function findAwemeItem(routerData) {
  const loader = routerData?.loaderData;
  if (!loader || typeof loader !== "object") return null;
  for (const v of Object.values(loader)) {
    if (v?.videoInfoRes?.item_list?.length) return v.videoInfoRes.item_list[0];
    if (v?.aweme_detail) return v.aweme_detail;
    if (v?.item_list?.length) return v.item_list[0];
  }
  return null;
}

function toWatermarkFree(u) {
  return String(u || "").replace(/\/playwm\//g, "/play/").replace(/playwm/g, "play");
}

function tierLabel(w, h, gear = "") {
  const s = Math.min(w || 0, h || 0);
  const l = Math.max(w || 0, h || 0);
  const g = String(gear || "").toLowerCase();
  if (s >= 2160 || l >= 3840 || g.includes("2160") || g.includes("4k")) return "4K 超清原画";
  if (s >= 1440 || l >= 2560 || g.includes("1440") || g.includes("2k")) return "2K 极清原画";
  if (s >= 1080 || l >= 1920 || g.includes("1080")) return "1080P 原画";
  if (s >= 720 || l >= 1280 || g.includes("720")) return "720P 高清";
  return s > 0 ? `${s}P` : "原画无水印";
}

function formatSize(bytes) {
  if (!bytes || bytes <= 0) return "";
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(2)} MB` : `${Math.round(bytes / 1024)} KB`;
}

function formatDuration(ms) {
  const sec = Math.round((ms || 0) / 1000);
  return `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;
}

function pickBestImg(list) {
  const valid = (list || []).filter((u) => typeof u === "string" && u.startsWith("http"));
  return valid.find((u) => !u.toLowerCase().includes(".webp")) || valid[0] || "";
}

async function parseSingle(target, preferH264, cookie) {
  const headers = {
    "User-Agent": MOBILE_UA,
    Accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
  };
  if (cookie) headers.Cookie = cookie;

  let awemeId = extractAwemeId(target);
  if (!awemeId) {
    const r = await fetch(target, { headers, redirect: "follow" });
    awemeId = extractAwemeId(r.url) || extractAwemeId(await r.text());
  }
  if (!awemeId) throw new Error("无法提取抖音作品 ID");

  let item = null;
  for (const path of [`/share/video/${awemeId}/`, `/share/slides/${awemeId}/`]) {
    const shareResp = await fetch(`https://www.iesdouyin.com${path}`, { headers, redirect: "follow" });
    const html = await shareResp.text();
    const router = extractBalancedJson(html, "window._ROUTER_DATA");
    item = findAwemeItem(router);
    if (item) break;
    if (/verifycenter|secsdk-captcha|baxia-dialog|请完成安全验证/i.test(html)) {
      throw new Error("抖音当前返回了安全验证页（不绕过验证码），请稍后重试");
    }
  }
  if (!item) throw new Error("未获取到作品公开数据（作品可能已删除或设为私密）");

  const video = item.video || {};
  const author = item.author || {};
  const stats = item.statistics || {};
  const music = item.music || {};

  const coverUrl =
    pickBestImg(video.origin_cover?.url_list) ||
    pickBestImg(video.cover?.url_list) ||
    pickBestImg(item.images?.[0]?.url_list);

  const images = (item.images || [])
    .map((img, i) => ({
      index: i + 1,
      url: pickBestImg(img.url_list || img.download_url_list),
      width: img.width || 0,
      height: img.height || 0,
    }))
    .filter((x) => x.url);

  const streams = [];
  const seen = new Set();
  const baseW = Number(video.width || 0);
  const baseH = Number(video.height || 0);

  const pushStream = (urls, uri, w, h, bitrate, fps, isH265, gear, size) => {
    const clean = (urls || []).filter((u) => typeof u === "string" && u.startsWith("http")).map(toWatermarkFree);
    if (!clean.length && uri) clean.push(`https://aweme.snssdk.com/aweme/v1/play/?video_id=${uri}&ratio=1080p&line=0`);
    if (!clean.length) return;
    const key = `${uri || clean[0]}|${w}|${h}|${bitrate}|${isH265}`;
    if (seen.has(key)) return;
    seen.add(key);
    const tl = tierLabel(w, h, gear);
    const res = w && h ? `${w}×${h}` : "原始分辨率";
    const codec = isH265 ? "HEVC (H.265)" : "H.264";
    const br = bitrate > 0 ? `${(bitrate / 1e6).toFixed(2)} Mbps` : "";
    const sz = formatSize(size);
    streams.push({
      url: clean[0],
      backup_urls: clean.slice(1),
      uri,
      width: w,
      height: h,
      bitrate,
      fps,
      codec,
      is_h265: isH265,
      data_size: size,
      tier_label: tl,
      resolution_text: res,
      display_label: [tl, res, fps >= 45 ? `${fps}fps` : "", codec, br, sz].filter(Boolean).join(" · "),
    });
  };

  for (const br of video.bit_rate || []) {
    const pa = br.play_addr || {};
    const gear = String(br.gear_name || "");
    const h265 = Boolean(br.is_h265 || br.is_bytevc1 || gear.includes("265") || gear.includes("bytevc1"));
    pushStream(pa.url_list, String(pa.uri || ""), Number(pa.width || baseW), Number(pa.height || baseH), Number(br.bit_rate || 0), Number(br.FPS || br.fps || 0), h265, gear, Number(pa.data_size || 0));
  }
  for (const [k, h265, g] of [["play_addr_265", true, "origin_265"], ["play_addr_h264", false, "origin_h264"], ["play_addr", false, "origin_play"]]) {
    const pa = video[k];
    if (pa) pushStream(pa.url_list, String(pa.uri || ""), Number(pa.width || baseW), Number(pa.height || baseH), 0, 0, h265, g, Number(pa.data_size || 0));
  }

  streams.sort((a, b) => {
    const d = b.width * b.height - a.width * a.height;
    if (d) return d;
    if (b.bitrate !== a.bitrate) return b.bitrate - a.bitrate;
    if (b.fps !== a.fps) return b.fps - a.fps;
    if (b.data_size !== a.data_size) return b.data_size - a.data_size;
    return preferH264 ? (a.is_h265 ? 1 : -1) : (b.is_h265 ? 1 : -1);
  });

  let dur = Number(item.duration || video.duration || 0);
  if (dur > 0 && dur < 1000) dur *= 1000;

  return {
    aweme_id: String(item.aweme_id || awemeId),
    media_type: images.length && (!streams.length || item.aweme_type === 68) ? "images" : "video",
    title: (item.desc || "").trim() || `抖音作品_${awemeId}`,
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
      url: (music.play_url?.url_list || []).find((u) => typeof u === "string" && u.startsWith("http")) || "",
    },
    best_stream: streams[0] || null,
    streams,
    images,
  };
}

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const u = new URL(request.url);
    if (u.pathname === "/api/health" || u.pathname === "/") {
      return jsonResp({ ok: true, app: "影匣 YingXia Worker", version: "1.0.1" });
    }

    if (u.pathname === "/api/parse") {
      let text = u.searchParams.get("url") || "";
      let preferH264 = u.searchParams.get("prefer_h264") === "1";
      let cookie = request.headers.get("X-YingXia-Cookie") || "";
      if (request.method === "POST") {
        const body = await request.json().catch(() => ({}));
        text = body.text || body.url || text;
        preferH264 = Boolean(body.prefer_h264);
        cookie = body.cookie || cookie;
      }
      const targets = extractTargets(text);
      if (!targets.length) return jsonResp({ ok: false, error: "请输入有效的抖音分享链接" }, 400);

      const items = [];
      const errors = [];
      for (const t of targets) {
        try {
          items.push(await parseSingle(t, preferH264, cookie));
        } catch (err) {
          errors.push({ target: t, error: err.message || String(err) });
        }
      }
      return jsonResp({ ok: items.length > 0, items, errors, error: errors[0]?.error || "" });
    }

    if (u.pathname === "/api/download" || u.pathname === "/api/proxy") {
      const target = u.searchParams.get("url") || "";
      const filename = (u.searchParams.get("filename") || "yingxia_douyin.mp4").replace(/[\\/:*?"<>|\r\n]+/g, "_");
      if (!isAllowedMediaUrl(target)) return jsonResp({ ok: false, error: "禁止代理该域名" }, 403);

      const reqHeaders = { "User-Agent": MOBILE_UA, Referer: "https://www.douyin.com/" };
      if (request.headers.get("Range")) reqHeaders.Range = request.headers.get("Range");

      const upstream = await fetch(target, { headers: reqHeaders, redirect: "follow" });
      const outHeaders = new Headers(CORS_HEADERS);
      for (const h of ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"]) {
        if (upstream.headers.get(h)) outHeaders.set(h, upstream.headers.get(h));
      }
      if (u.pathname === "/api/download") {
        outHeaders.set("Content-Disposition", `attachment; filename="yingxia_media"; filename*=UTF-8''${encodeURIComponent(filename)}`);
      }
      return new Response(upstream.body, { status: upstream.status, headers: outHeaders });
    }

    return jsonResp({ ok: false, error: "Not Found" }, 404);
  },
};

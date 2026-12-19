#!/usr/bin/env node
// video-reader 的统一转写入口（2026-12-19 重写自 bili-transcript/scripts/transcript.mjs）
// 输入：本地视频/音频文件 | BV 号 | av 号 | B站视频 URL | b23.tv 短链 | 其他 http(s) 视频链接 | B站 opus 图文
// 流程：缓存 → B站字幕(MCP) / yt-dlp 字幕轨 → 无字幕走 asr.py(faster-whisper) → 写缓存 <数据目录>\cache\<key>.txt
import { spawn, spawnSync } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const skillRoot = path.join(here, '..');

// ---------- CLI ----------
const argv = process.argv.slice(2);
function usage() {
  return [
    '用法: node video.mjs <输入> [选项]',
    '  输入  本地视频/音频路径 | BV号 | av号 | 视频URL | b23.tv短链 | opus链接',
    '  --force-asr         跳过字幕，直接 ASR（缓存仍优先）',
    '  --force-cpu         强制 CPU 跑 faster-whisper（默认 auto，GPU 不可用自动回 CPU）',
    '  --model <name>      faster-whisper 模型（默认 base）',
    '  --lang <code>       ASR 语言（默认 zh）',
    '  --help              本帮助',
    '强制重转：先删 <数据目录>\\cache\\<key>.txt 再跑。',
  ].join('\n');
}
if (argv.length === 0 || argv.includes('--help') || argv.includes('-h')) {
  console.log(usage());
  process.exit(argv.length === 0 ? 2 : 0);
}
const opts = {
  forceAsr: process.env.FORCE_ASR === '1',
  forceCpu: process.env.FORCE_CPU === '1',
  model: 'base',
  lang: 'zh',
};
const positional = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--force-asr') opts.forceAsr = true;
  else if (a === '--force-cpu') opts.forceCpu = true;
  else if (a === '--model') opts.model = argv[++i] || opts.model;
  else if (a === '--lang') opts.lang = argv[++i] || opts.lang;
  else positional.push(a);
}
const raw = (positional[0] || '').trim();
if (!raw) { console.error(usage()); process.exit(2); }
if (positional.length > 1) { console.error('一次只处理一个输入：' + positional.join(' | ')); console.error(usage()); process.exit(2); }

// ---------- 路径与依赖 ----------
// 技能内自包含：bili-mcp（含 node_modules 与 cookie.json）与 asr.py 都在 scripts\ 下。
const mcpDir = process.env.BILI_MCP_DIR || path.join(here, 'bili-mcp');
const serverEntry = path.join(mcpDir, 'node_modules', 'bilibili-mcp-server', 'dist', 'index.js');
const cookieFile = path.join(mcpDir, 'cookie.json');
const asrPy = path.join(here, 'asr.py');
const venvPy = process.env.VIDEO_PYTHON || process.env.BILI_VISION_PYTHON
  || path.join(process.env.USERPROFILE || process.env.HOME || '', '.dsh', 'bili-vision-venv', 'Scripts', 'python.exe');

function candidateToolsBin() {
  for (const d of [process.env.VIDEO_TOOLS_BIN, process.env.DSH_TOOLS_BIN, 'C:\\deepseek\\tools\\bin']) {
    if (d && fs.existsSync(path.join(d, 'yt-dlp.exe'))) return d;
  }
  return null;
}
const toolsBin = candidateToolsBin();
const ytdlp = process.env.VIDEO_YTDLP || process.env.DSH_YTDLP_PATH
  || (toolsBin ? path.join(toolsBin, 'yt-dlp.exe') : 'yt-dlp');

function childEnv(extra = {}) {
  const bins = [process.env.VIDEO_TOOLS_BIN, process.env.DSH_TOOLS_BIN, toolsBin].filter(Boolean);
  const parts = [...new Set(bins)];
  return { ...process.env, PATH: parts.join(';') + ';' + (process.env.PATH || ''), ...extra };
}

// 数据目录：默认 cwd\.video-reader；可用 VIDEO_READER_DATA（或旧名 BILI_READER_DATA）覆盖
function initDataRoot() {
  const roots = [];
  if (process.env.VIDEO_READER_DATA) roots.push(process.env.VIDEO_READER_DATA);
  if (process.env.BILI_READER_DATA) roots.push(process.env.BILI_READER_DATA);
  roots.push(path.join(process.cwd(), '.video-reader'));
  roots.push(path.join(here, 'data'));
  for (const r of roots) {
    const c = path.join(r, 'cache');
    const t = path.join(r, 'tmp');
    try {
      fs.mkdirSync(c, { recursive: true });
      fs.mkdirSync(t, { recursive: true });
      return { dataRoot: r, cacheDir: c, tmpDir: t };
    } catch { /* try next */ }
  }
  throw new Error('无法创建数据目录（cwd 与脚本目录都不可写？用 VIDEO_READER_DATA 指一个可写目录）');
}
const { dataRoot, cacheDir, tmpDir } = initDataRoot();

const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- 缓存 ----------
function readCacheFile(key) {
  const p = path.join(cacheDir, key + '.txt');
  if (fs.existsSync(p)) return { text: fs.readFileSync(p, 'utf8'), path: p };
  // 旧版数据目录兼容：<cwd>\.bili-transcript\cache 与 <scripts>\cache
  for (const d of [path.join(process.cwd(), '.bili-transcript', 'cache'), path.join(here, 'cache')]) {
    const legacy = path.join(d, key + '.txt');
    if (fs.existsSync(legacy)) {
      const text = fs.readFileSync(legacy, 'utf8');
      try { fs.writeFileSync(p, text, 'utf8'); } catch { /* read-only fallback */ }
      return { text, path: p };
    }
  }
  return null;
}

// ---------- 输入分类 ----------
async function expandShortLink(input) {
  let url = /^https?:\/\//i.test(input) ? input : 'https://' + input;
  for (let i = 0; i < 6; i++) {
    try {
      const r = await fetch(url, { redirect: 'manual', headers: { 'User-Agent': UA } });
      const loc = r.headers.get('location');
      if (!loc) break;
      url = new URL(loc, url).href;
      if (/BV[0-9A-Za-z]{10}/.test(url)) return url;
    } catch { break; }
  }
  return null;
}

async function resolveAv(aid) {
  try {
    const r = await fetch(`https://api.bilibili.com/x/web-interface/view?aid=${aid}`, {
      headers: { 'User-Agent': UA, Referer: 'https://www.bilibili.com/' },
    });
    const j = await r.json();
    return j?.data?.bvid || null;
  } catch { return null; }
}

async function classifyInput(input) {
  // 1) 本地文件（先于 URL 判定）
  try {
    if (fs.existsSync(input)) {
      const st = fs.statSync(input);
      if (st.isFile()) {
        const real = fs.realpathSync(input);
        const key = 'local-' + crypto.createHash('sha1')
          .update(real + '|' + st.size + '|' + Math.floor(st.mtimeMs)).digest('hex').slice(0, 12);
        return { kind: 'local', key, path: real };
      }
    }
  } catch { /* fall through */ }

  // 2) opus 图文
  const opus = (input.match(/\/opus\/(\d+)/) || [])[1];
  if (opus) return { kind: 'opus', id: opus };

  // 3) B 站短链展开 → BV
  let candidate = input;
  if (/^(https?:\/\/)?(b23\.tv|bili2233\.cn)\//i.test(input)) {
    const expanded = await expandShortLink(input);
    if (expanded) candidate = expanded;
  }
  const bv = (candidate.match(/BV[0-9A-Za-z]{10}/) || [])[0];
  if (bv) {
    return {
      kind: 'bili',
      key: bv,
      bvid: bv,
      url: /^https?:\/\//i.test(input) ? input : `https://www.bilibili.com/video/${bv}/`,
    };
  }

  // 4) av 号 → BV（失败则当普通 URL 走 yt-dlp）
  const avm = candidate.match(/^av(\d+)$/i) || candidate.match(/\/video\/av(\d+)/i);
  if (avm) {
    const bvid = await resolveAv(avm[1]);
    if (bvid) return { kind: 'bili', key: bvid, bvid, url: /^https?:\/\//i.test(input) ? input : `https://www.bilibili.com/video/${bvid}/` };
  }

  // 5) 其他 http(s) 链接 → yt-dlp 通用通道
  if (/^https?:\/\//i.test(candidate)) {
    return {
      kind: 'url',
      url: candidate,
      key: 'url-' + crypto.createHash('sha1').update(candidate).digest('hex').slice(0, 12),
    };
  }

  throw new Error(`无法识别输入：${input}（支持本地文件路径、BV 号、av 号、视频 URL、b23.tv 短链、opus 链接）`);
}

// ---------- opus 图文 ----------
function extractInitialState(html) {
  const i = html.indexOf('window.__INITIAL_STATE__');
  if (i < 0) throw new Error('页面没有 __INITIAL_STATE__（可能被风控/改版）');
  const start = html.indexOf('{', i);
  let depth = 0, end = -1, inStr = false, esc = false;
  for (let k = start; k < html.length; k++) {
    const ch = html[k];
    if (inStr) { if (esc) esc = false; else if (ch === '\\') esc = true; else if (ch === '"') inStr = false; continue; }
    if (ch === '"') { inStr = true; continue; }
    if (ch === '{') depth++;
    else if (ch === '}') { depth--; if (depth === 0) { end = k + 1; break; } }
  }
  return JSON.parse(html.slice(start, end));
}

async function readOpus(id) {
  const t0 = Date.now();
  const url = `https://www.bilibili.com/opus/${id}`;
  const res = await fetch(url, { headers: { 'User-Agent': UA, Referer: 'https://www.bilibili.com/' } });
  const html = await res.text();
  const state = extractInitialState(html);
  const modules = state.detail?.modules || [];
  const title = modules.find((m) => m.module_type === 'MODULE_TYPE_TITLE')?.module_title?.text || '';
  const author = modules.find((m) => m.module_type === 'MODULE_TYPE_AUTHOR')?.module_author?.name || '';
  const content = modules.find((m) => m.module_type === 'MODULE_TYPE_CONTENT');
  const paras = content?.module_content?.paragraphs || [];
  const lines = [];
  for (const p of paras) {
    const nodes = p?.text?.nodes || [];
    const text = nodes.map((n) => n.words || n.word?.words || n.rich?.orig_text || n.rich?.text || '').join('');
    if (text.trim()) lines.push(text.trim());
  }
  const pics = paras.filter((p) => p?.pic).length;
  const outPath = path.join(dataRoot, 'opus', id + '.txt');
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, lines.join('\n'), 'utf8');
  return {
    kind: 'opus',
    id,
    title,
    author,
    paragraphs: lines.length,
    chars: lines.join('\n').length,
    pics,
    source: 'opus',
    out: outPath,
    seconds: Math.round((Date.now() - t0) / 1000),
    head: lines.slice(0, 4),
  };
}

// ---------- 字幕 / ASR ----------
function cleanTmp(key) {
  try {
    for (const f of fs.readdirSync(tmpDir)) {
      if (f.startsWith(key)) fs.rmSync(path.join(tmpDir, f), { force: true });
    }
  } catch { /* ignore */ }
}

// spawnSync with stdout/stderr redirected to files (sandbox 下不能开 stdio pipe)。
function runQuiet(cmd, args, env, errPath, what) {
  const efd = fs.openSync(errPath, 'w');
  let r;
  try {
    r = spawnSync(cmd, args, { stdio: ['ignore', 'ignore', efd], env, windowsHide: true });
  } finally {
    try { fs.closeSync(efd); } catch { /* ignore */ }
  }
  if (r.error) throw new Error(`${what} 无法启动（${cmd}）：${r.error.message}`);
  if (r.status !== 0) {
    let err = '';
    try { err = fs.readFileSync(errPath, 'utf8').slice(-400); } catch { /* ignore */ }
    throw new Error(`${what} failed（exit ${r.status}）: ${err}`);
  }
}

// MCP over regular files instead of pipes: the Windows sandbox rejects
// stdio 'pipe' for child processes (spawn EPERM).
async function subtitleViaMcp(bvid) {
  if (!fs.existsSync(serverEntry)) throw new Error(`找不到 bili-mcp 服务端：${serverEntry}`);
  const inP = path.join(tmpDir, `mcp-${bvid}-${process.pid}.in.jsonl`);
  const outP = path.join(tmpDir, `mcp-${bvid}-${process.pid}.out.jsonl`);
  const reqs = [
    { jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'video-reader', version: '0.2' } } },
    { jsonrpc: '2.0', method: 'notifications/initialized' },
    { jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: 'bilibili_video_subtitle', arguments: { videoId: bvid } } },
  ];
  fs.writeFileSync(inP, reqs.map((r) => JSON.stringify(r)).join('\n') + '\n');
  const fdIn = fs.openSync(inP, 'r');
  const fdOut = fs.openSync(outP, 'w');
  const child = spawn(process.execPath, [serverEntry], {
    stdio: [fdIn, fdOut, 'ignore'],
    env: { ...process.env, BILIBILI_COOKIE_FILE: cookieFile },
    windowsHide: true,
  });
  fs.closeSync(fdIn);
  fs.closeSync(fdOut);
  const deadline = Date.now() + 30000;
  let response = null;
  while (Date.now() < deadline) {
    await sleep(150);
    let lines = [];
    try { lines = fs.readFileSync(outP, 'utf8').split('\n').filter(Boolean); } catch { break; }
    for (const line of lines) {
      try {
        const m = JSON.parse(line);
        if (m.id === 2) response = m;
      } catch { /* ignore logs */ }
    }
    if (response) break;
  }
  try { child.kill(); } catch { /* ignore */ }
  try { fs.rmSync(inP, { force: true }); fs.rmSync(outP, { force: true }); } catch { /* ignore */ }
  const text = response?.result?.content?.find((c) => c.type === 'text')?.text || '';
  if (response?.result?.isError) return null;
  return text.includes('📝 字幕') ? text : null;
}

function parseSubtitleText(text) {
  const lines = text.replace(/\r/g, '').split('\n');
  const rows = [];
  const parseTs = (ts) => {
    const m = ts.trim().match(/(?:(\d+):)?(\d+):(\d+)[.,](\d+)/);
    if (!m) return null;
    const h = m[1] ? +m[1] : 0, mm = +m[2], ss = +m[3];
    return h * 3600 + mm * 60 + ss + (+m[4]) / Math.pow(10, m[4].length);
  };
  let i = 0;
  while (i < lines.length) {
    const L = lines[i];
    if (L.includes('-->')) {
      const start = parseTs(L.split('-->')[0]);
      i++;
      const buf = [];
      while (i < lines.length && lines[i].trim() !== '') {
        const t = lines[i].replace(/<[^>]+>/g, '').replace(/\{\\[^}]+\}/g, '').trim();
        if (t) buf.push(t);
        i++;
      }
      const txt = buf.join(' ').trim();
      if (txt && start != null) rows.push({ start, text: txt });
    } else i++;
  }
  const out = [];
  for (const r of rows) {
    if (out.length && out[out.length - 1].text === r.text) continue;
    out.push(r);
  }
  return out;
}

const fmtTime = (sec) => {
  const s = Math.floor(sec || 0);
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
};

function subsViaYtdlp(url, key) {
  cleanTmp(key);
  const base = path.join(tmpDir, key);
  const err = path.join(tmpDir, key + '.subs.err');
  const langs = process.env.VIDEO_SUB_LANGS || 'zh-Hans,zh-Hant,zh,zh-CN,zh-TW,en,en-US,en-GB';
  try {
    runQuiet(ytdlp, ['--skip-download', '--write-subs', '--write-auto-subs', '--sub-langs', langs,
      '--sub-format', 'vtt/srt/best', '--no-playlist', '-o', base + '.%(ext)s', url], childEnv(), err, 'yt-dlp subtitles');
  } catch { return null; }
  const files = fs.readdirSync(tmpDir).filter((f) => f.startsWith(key + '.') && /\.(vtt|srt)$/i.test(f));
  let best = null;
  for (const f of files) {
    let txt = '';
    try { txt = fs.readFileSync(path.join(tmpDir, f), 'utf8'); } catch { continue; }
    const rows = parseSubtitleText(txt);
    if (rows.length && (!best || rows.length > best.rows.length)) best = { file: f, rows };
  }
  const result = best ? best.rows.map((r) => `[${fmtTime(r.start)}] ${r.text}`).join('\n') : null;
  cleanTmp(key);
  return result;
}

function downloadVideo(url, key) {
  const base = path.join(tmpDir, key);
  runQuiet(ytdlp, ['-f', 'bv*[height<=360]+ba/b[height<=360]/worst', '--no-playlist', '-o', base + '.%(ext)s', url],
    childEnv(), path.join(tmpDir, key + '.ytdlp.err'), 'yt-dlp');
  const f = fs.readdirSync(tmpDir).find((n) => n.startsWith(key + '.')
    && !/\.(jsonl|wav|err|vtt|srt|json|part|temp)$/i.test(n));
  if (!f) throw new Error('yt-dlp 没有产出视频文件');
  return path.join(tmpDir, f);
}

function asrTranscribe(videoPath, key) {
  if (!fs.existsSync(venvPy)) throw new Error(`找不到 ASR 用的 python：${venvPy}（bili-vision-venv 不在了，需重建或设 VIDEO_PYTHON / BILI_VISION_PYTHON）`);
  if (!fs.existsSync(asrPy)) throw new Error(`找不到 ${asrPy}（ASR 脚本随技能走）`);
  const env = childEnv({ HF_ENDPOINT: 'https://hf-mirror.com', HF_HUB_DISABLE_XET: '1' });
  const jsonl = path.join(tmpDir, key + '.jsonl');
  try { fs.rmSync(jsonl, { force: true }); } catch { /* ignore */ }
  const device = opts.forceCpu ? 'cpu' : 'auto';
  runQuiet(venvPy, [asrPy, '--video', videoPath, '--out', jsonl, '--model', opts.model, '--lang', opts.lang, '--device', device],
    env, path.join(tmpDir, key + '.asr.err'), 'asr');
  const rows = fs.readFileSync(jsonl, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
  const lines = rows.map((r) => `[${fmtTime(r.start)}] ${r.text}`);
  return `📝 字幕 (ASR ${opts.model} / ${device}):\n` + lines.join('\n');
}

// ---------- 主流程 ----------
try {
  const target = await classifyInput(raw);
  const t0 = Date.now();

  if (target.kind === 'opus') {
    const opus = await readOpus(target.id);
    console.log(JSON.stringify(opus, null, 2));
    process.exit(0);
  }

  const cached = readCacheFile(target.key);
  if (cached) {
    const lines = cached.text.split('\n').filter(Boolean);
    console.log(JSON.stringify({
      kind: target.kind, key: target.key, input: raw,
      ...(target.bvid ? { bvid: target.bvid } : {}),
      source: 'cache', seconds: Math.round((Date.now() - t0) / 1000),
      lines: lines.length, cache: cached.path, head: lines.slice(0, 6),
    }, null, 2));
    process.exit(0);
  }

  let text = null;
  let source = '';
  if (target.kind === 'bili') {
    if (opts.forceAsr) {
      cleanTmp(target.key);
      const v = downloadVideo(target.url, target.key);
      try { text = asrTranscribe(v, target.key); } finally { cleanTmp(target.key); }
      source = `ASR ${opts.model} (forced)`;
    } else {
      text = await subtitleViaMcp(target.bvid);
      if (text) source = 'B站字幕';
      else {
        cleanTmp(target.key);
        const v = downloadVideo(target.url, target.key);
        try { text = asrTranscribe(v, target.key); } finally { cleanTmp(target.key); }
        source = `ASR ${opts.model}`;
      }
    }
  } else if (target.kind === 'local') {
    cleanTmp(target.key);
    try { text = asrTranscribe(target.path, target.key); } finally { cleanTmp(target.key); }
    source = `ASR ${opts.model}`;
  } else if (target.kind === 'url') {
    if (!opts.forceAsr) {
      text = subsViaYtdlp(target.url, target.key);
      if (text) source = 'yt-dlp 字幕';
    }
    if (!text) {
      cleanTmp(target.key);
      const v = downloadVideo(target.url, target.key);
      try { text = asrTranscribe(v, target.key); } finally { cleanTmp(target.key); }
      source = `ASR ${opts.model}`;
    }
  }

  if (!text) throw new Error('没有拿到任何字幕或转写文本');
  const cachePath = path.join(cacheDir, target.key + '.txt');
  fs.writeFileSync(cachePath, text, 'utf8');
  const lines = text.split('\n').filter(Boolean);
  console.log(JSON.stringify({
    kind: target.kind, key: target.key, input: raw,
    ...(target.bvid ? { bvid: target.bvid } : {}),
    source, seconds: Math.round((Date.now() - t0) / 1000),
    lines: lines.length, cache: cachePath, head: lines.slice(0, 6),
  }, null, 2));
} catch (e) {
  console.error('ERROR ' + (e?.message || e));
  process.exit(1);
}

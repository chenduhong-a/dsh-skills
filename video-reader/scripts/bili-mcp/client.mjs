import { spawn } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const serverEntry = path.join(here, 'node_modules', 'bilibili-mcp-server', 'dist', 'index.js');
const tool = process.argv[2] || 'list';
const rawArgs = process.argv[3] || '{}';
const argsJson = rawArgs.startsWith('@') ? fs.readFileSync(rawArgs.slice(1), 'utf8') : rawArgs;

const child = spawn(process.execPath, [serverEntry], {
  stdio: ['pipe', 'pipe', 'inherit'],
  env: { ...process.env, BILIBILI_COOKIE_FILE: process.env.BILIBILI_COOKIE_FILE || path.join(here, 'cookie.json') },
});

let buf = '';
const pending = new Map();
let nextId = 0;

child.stdout.on('data', (d) => {
  buf += d.toString('utf8');
  let idx;
  while ((idx = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, idx).trim();
    buf = buf.slice(idx + 1);
    if (!line) continue;
    try {
      const msg = JSON.parse(line);
      if (msg.id && pending.has(msg.id)) {
        pending.get(msg.id)(msg);
        pending.delete(msg.id);
      }
    } catch { /* ignore non-JSON logs */ }
  }
});

function rpc(method, params) {
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('MCP timeout: ' + method)), 60000);
    pending.set(id, (msg) => { clearTimeout(timer); resolve(msg); });
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  });
}

try {
  await rpc('initialize', {
    protocolVersion: '2024-11-05',
    capabilities: {},
    clientInfo: { name: 'dsh-bili', version: '0.1.0' },
  });
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
  if (tool === 'list') {
    const r = await rpc('tools/list', {});
    console.log(JSON.stringify(r.result?.tools?.map((t) => ({ name: t.name, description: (t.description || '').slice(0, 80) })) ?? r, null, 2));
  } else {
    const r = await rpc('tools/call', { name: tool, arguments: JSON.parse(argsJson) });
    console.log(JSON.stringify(r, null, 2));
  }
} finally {
  child.stdin.end();
  child.kill();
}

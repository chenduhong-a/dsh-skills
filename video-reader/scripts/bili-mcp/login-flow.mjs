import { spawn } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';
import QR from 'qrcode';

const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const serverEntry = path.join(here, 'node_modules', 'bilibili-mcp-server', 'dist', 'index.js');
const cookieFile = path.join(here, 'cookie.json');

const child = spawn(process.execPath, [serverEntry], {
  stdio: ['pipe', 'pipe', 'inherit'],
  env: { ...process.env, BILIBILI_COOKIE_FILE: cookieFile },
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
      if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
    } catch {}
  }
});
function rpc(method, params) {
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('timeout ' + method)), 300000);
    pending.set(id, (m) => { clearTimeout(t); resolve(m); });
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  });
}
const textOf = (r) => r?.result?.content?.find((c) => c.type === 'text')?.text || JSON.stringify(r);

try {
  await rpc('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'dsh-bili-login', version: '0.1.0' } });
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
  const loginText = textOf(await rpc('tools/call', { name: 'bilibili_login', arguments: {} }));
  const url = (loginText.match(/https:\/\/account\.bilibili\.com\/[^\s]+/) || [])[0];
  const key = (loginText.match(/loginKey\\?"?\s*[:：]\s*\\?"?([0-9a-f]+)/i) || [])[1]
    || (url && (url.match(/qrcode_key=([0-9a-f]+)/) || [])[1]);
  if (!url || !key) { console.log('LOGIN_PARSE_FAIL\n' + loginText); process.exit(1); }
  const qrPath = path.join(process.cwd(), 'bili-login-qr.png');
  await QR.toFile(qrPath, url, { width: 360, margin: 2 });
  console.log('READY key=' + key + ' qr=' + qrPath);
  const poll = await rpc('tools/call', { name: 'bilibili_login_check', arguments: { loginKey: key, maxRetries: 120 } });
  console.log(textOf(poll));
  console.log('cookie_file_exists=' + fs.existsSync(cookieFile));
} catch (e) {
  console.log('ERROR ' + (e?.message || e));
  process.exit(1);
} finally {
  child.stdin.end();
  child.kill();
}

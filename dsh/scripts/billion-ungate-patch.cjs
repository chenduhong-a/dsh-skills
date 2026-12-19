// 让 billion-context 不再禁用内核压缩（恢复 /compact）
// 用法：node billion-ungate-patch.cjs [--check]
// 背景：billion-context 在接管压缩时，会把 @deepseek-ai/dsh-compaction-basic 与
// @deepseek-ai/dsh-command-compact 两行设成 disabled:true，导致 /compact 从命令面板消失。
// 0.1.219 起实现从 dist/agent/dsh-compaction-gate.js 挪进 dist/chunks/*.js 的
// disableBasicCompaction()；所以本脚本在 dist 下按内容找目标（不认文件名），
// 把 `if(r.name===DSH_COMPACTION_BASIC_PACKAGE||r.name===DSH_COMMAND_COMPACT_PACKAGE){...disabled:true}}`
// 改成 `if(false){...}`。
const fs = require('node:fs');
const path = require('node:path');

const distDir = process.env.BILLION_DIST || 'C:/Users/ZQY/.dsh/profiles/desktop/node_modules/billion-context/dist';
const from = 'if(r.name===DSH_COMPACTION_BASIC_PACKAGE||r.name===DSH_COMMAND_COMPACT_PACKAGE){return{...r,disabled:true}}';
const to = 'if(false){return{...r,disabled:true}}';
const checkOnly = process.argv.includes('--check');
const backupsDir = 'C:/deepseek/插件/backups';

if (!fs.existsSync(distDir)) {
  console.log('SKIP: dist 目录不存在（billion-context 可能没装）：' + distDir);
  process.exit(0);
}

function walk(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...walk(p));
    else if (e.name.endsWith('.js')) out.push(p);
  }
  return out;
}

const files = walk(distDir);
const need = [];
const done = [];
for (const f of files) {
  const src = fs.readFileSync(f, 'utf8');
  if (src.includes(from)) need.push(f);
  else if (src.includes(to)) done.push(f);
}

if (need.length === 0) {
  if (done.length > 0) {
    console.log('OK: 已经是启用内核压缩的状态，无需重打 (' + done.length + ' 个已打过补丁的文件)');
    process.exit(0);
  }
  console.log('WARN: 没找到预期的那段判断 —— billion-context 可能又改了实现，需人工看一下：');
  console.log('      ' + distDir);
  process.exit(1);
}

if (checkOnly) {
  console.log('NEED PATCH: gate 仍在禁用内核压缩（' + need.length + ' 个文件），运行不带 --check 即可修补');
  for (const f of need) console.log('      ' + f);
  process.exit(0);
}

const stamp = new Date().toISOString().slice(0, 10).replace(/-/g, '');
fs.mkdirSync(backupsDir, { recursive: true });
for (const f of need) {
  const src = fs.readFileSync(f, 'utf8');
  const bak = path.join(backupsDir, path.basename(f) + '.' + stamp + '.bak');
  if (!fs.existsSync(bak)) fs.writeFileSync(bak, src, 'utf8');
  fs.writeFileSync(f, src.split(from).join(to), 'utf8');
  console.log('PATCHED: ' + f + '  (backup: ' + bak + ')');
}
console.log('重启宿主后 /compact 应重新出现在命令面板');

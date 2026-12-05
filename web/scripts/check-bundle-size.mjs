#!/usr/bin/env node
// 主包体积门禁：读取 dist/index.html 首屏引用的 JS/CSS，逐个打印体积；
// 首屏合计超过 BUNDLE_MAX_KB（默认 800）时以退出码 1 失败，并打印实际体积。
// 退出码：0 = 未超阈值，1 = 超阈值，2 = 输入/产物缺失等配置问题。
import fs from 'node:fs';
import path from 'node:path';

const distDir = path.resolve(process.argv[2] ?? 'dist');
const limitKb = Number(process.env.BUNDLE_MAX_KB ?? '800');

if (!Number.isFinite(limitKb) || limitKb <= 0) {
  console.error('::error::BUNDLE_MAX_KB 不是有效数字：' + String(process.env.BUNDLE_MAX_KB));
  process.exit(2);
}

const indexPath = path.join(distDir, 'index.html');
if (!fs.existsSync(indexPath)) {
  console.error('::error::找不到 ' + indexPath + '，请先执行 pnpm build');
  process.exit(2);
}

const kb = (bytes) => (bytes / 1024).toFixed(1);
const html = fs.readFileSync(indexPath, 'utf8');
const refs = [...html.matchAll(/(?:src|href)="([^"]+\.(?:js|css))"/g)].map((m) => m[1]);
const entryFiles = [...new Set(refs)];

if (entryFiles.length === 0) {
  console.error('::error::index.html 里没有找到 js/css 引用，无法计算主包体积');
  process.exit(2);
}

const sizeOf = (url) => {
  const rel = url.replace(/^\//, '');
  const file = path.join(distDir, rel);
  if (!fs.existsSync(file)) {
    console.error('::error::index.html 引用了不存在的文件：' + rel);
    process.exit(2);
  }
  return fs.statSync(file).size;
};

console.log('主包（index.html 首屏引用）体积明细：');
let total = 0;
for (const url of entryFiles) {
  const size = sizeOf(url);
  total += size;
  console.log('  ' + url.replace(/^\//, '').padEnd(44) + kb(size).padStart(9) + ' KB');
}
console.log('  ' + '首屏合计'.padEnd(42) + kb(total).padStart(9) + ' KB / 阈值 ' + limitKb + ' KB');

const allFiles = [];
const walk = (dir) => {
  for (const name of fs.readdirSync(dir)) {
    const p = path.join(dir, name);
    const st = fs.statSync(p);
    if (st.isDirectory()) walk(p);
    else allFiles.push({ p, size: st.size });
  }
};
walk(distDir);
allFiles.sort((a, b) => b.size - a.size);

console.log('\n全部产物体积（降序，前 10）：');
for (const f of allFiles.slice(0, 10)) {
  console.log('  ' + path.relative(distDir, f.p).replace(/\\/g, '/').padEnd(44) + kb(f.size).padStart(9) + ' KB');
}

if (total > limitKb * 1024) {
  console.error('\n::error::主包体积 ' + kb(total) + ' KB 超过阈值 ' + limitKb + ' KB');
  console.error('实际体积：' + kb(total) + ' KB（阈值 ' + limitKb + ' KB，超出 ' + kb(total - limitKb * 1024) + ' KB）');
  process.exit(1);
}

console.log('\n主包体积 ' + kb(total) + ' KB 未超过阈值 ' + limitKb + ' KB');

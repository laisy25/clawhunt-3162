#!/usr/bin/env node
// appid 占位校验：仓库内 project.config.json 的 appid 必须是占位值 wx0000000000000000。
// 真实 appid 只在发布流程注入（CI secret / 平台侧构建变量），仓库里出现非占位值即判失败。
// 退出码：0 = 通过，1 = appid 非占位或缺失，2 = 文件缺失或解析失败。
import fs from 'node:fs';
import path from 'node:path';

const PLACEHOLDER = 'wx0000000000000000';
const cfgPath = path.resolve(process.argv[2] ?? 'project.config.json');

if (!fs.existsSync(cfgPath)) {
  console.error('::error::找不到 ' + cfgPath);
  process.exit(2);
}

let cfg;
try {
  cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
} catch (error) {
  console.error('::error::解析 ' + cfgPath + ' 失败：' + String(error.message));
  process.exit(2);
}

const appid = cfg.appid;
if (typeof appid !== 'string' || appid.length === 0) {
  console.error('::error::project.config.json 缺少 appid 字段（仓库内应为占位值 ' + PLACEHOLDER + '）');
  process.exit(1);
}

if (appid !== PLACEHOLDER) {
  console.error('::error::检测到非占位 appid：' + appid);
  console.error('仓库内 appid 必须为占位值 ' + PLACEHOLDER + '；真实 appid 只在发布流程注入。');
  process.exit(1);
}

console.log('appid 占位校验通过：' + appid + '（真实 appid 由发布流程注入）');

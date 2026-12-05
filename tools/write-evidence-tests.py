#!/usr/bin/env python3
"""生成本地证据文件 evidence/tests.txt：先跑两个工程的真实命令，最后跑完整 pytest。

汇总行固定是 `python -m pytest` 的输出，便于复核。
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'evidence' / 'tests.txt'


def run(command, cwd):
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    result = subprocess.run(
        command,
        cwd=str(cwd),
        env=env,
        shell=True,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    return result


def section(title, command, cwd):
    result = run(command, cwd)
    lines = [
        '=' * 78,
        f'# {title}',
        f'$ (cd {Path(cwd).name} && {command})',
        f'[exit {result.returncode}]',
        result.stdout.strip(),
    ]
    if result.stderr.strip():
        lines.append('[stderr]')
        lines.append(result.stderr.strip())
    lines.append('')
    return result, '\n'.join(lines)


def main():
    chunks = ['会员空间平台 · 前端 CI 本机复跑证据（Windows + Node 20 语义 + pnpm 9.15.4）', '']
    failures = 0
    steps = [
        ('工作台 ESLint', 'pnpm lint', ROOT / 'web'),
        ('工作台 TypeScript 类型检查', 'pnpm typecheck', ROOT / 'web'),
        ('工作台 Vitest 单测', 'pnpm run test --run', ROOT / 'web'),
        ('工作台 Vite 构建', 'pnpm build', ROOT / 'web'),
        ('工作台主包体积门禁（默认 800 KB）', 'pnpm bundle:check', ROOT / 'web'),
        ('小程序 TypeScript 类型检查', 'pnpm typecheck', ROOT / 'miniprogram'),
        ('小程序 ESLint', 'pnpm lint', ROOT / 'miniprogram'),
        ('小程序 appid 占位校验', 'pnpm check:appid', ROOT / 'miniprogram'),
    ]
    for title, command, cwd in steps:
        result, text = section(title, command, cwd)
        if result.returncode != 0:
            failures += 1
        chunks.append(text)

    result = run(f'"{sys.executable}" -m pytest', ROOT)
    if result.returncode != 0:
        failures += 1
    chunks.append('=' * 78)
    chunks.append('# python -m pytest（工作流契约 + 门禁脚本 + 本机复跑 + CI 运行证据）')
    chunks.append(result.stdout.strip())
    if result.stderr.strip():
        chunks.append('[stderr]')
        chunks.append(result.stderr.strip())
    chunks.append(f'[exit {result.returncode}]')

    OUT.write_text('\n'.join(chunks) + '\n', encoding='utf-8')
    print(f'写入 {OUT}（{OUT.stat().st_size} bytes），失败步骤：{failures}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())

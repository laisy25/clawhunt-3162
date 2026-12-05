#!/usr/bin/env python3
"""用 gh CLI 采集四次 GitHub Actions 运行的结论、失败步骤与关键日志，生成 evidence/ci-runs.json。

用法：
    python tools/collect-ci-evidence.py \
        --pr-success 1234567 \
        --type-error 1234568 \
        --bundle-oversize 1234569 \
        --appid-non-placeholder 1234570
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
LOGS = EVIDENCE / 'logs'
SHOTS = EVIDENCE / 'screenshots'

FIELDS = 'databaseId,conclusion,event,headBranch,url,displayTitle,createdAt,jobs'
KEYS = ('pr-success', 'type-error', 'bundle-oversize', 'appid-non-placeholder', 'web-only-path-filter')

# 成功运行时只保留关键步骤的输出，避免把整份安装日志塞进仓库
KEEP = (
    '首屏合计',
    '主包体积',
    '全部产物体积',
    'Test Files',
    'Tests ',
    'built in',
    'appid 占位校验通过',
    '::error::',
)


def gh(*args):
    result = subprocess.run(
        ['gh', *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    if result.returncode != 0:
        raise SystemExit(f'gh {" ".join(args)} 失败：{result.stderr.strip()}')
    return result.stdout


def run_info(run_id):
    data = json.loads(gh('run', 'view', str(run_id), '--json', FIELDS))
    jobs = {}
    for job in data.get('jobs', []):
        jobs[job['name'].lower()] = {
            'conclusion': job.get('conclusion'),
            'url': job.get('url'),
            'steps': [
                {'name': s['name'], 'conclusion': s.get('conclusion')}
                for s in job.get('steps', [])
            ],
        }
    return data, jobs


def failed_step(jobs):
    for name, job in jobs.items():
        for step in job['steps']:
            if step['conclusion'] == 'failure':
                return f"{name}: {step['name']}"
    return ''


ANSI = re.compile(r'(?:\x1b|\^\[)\[[0-9;]*[A-Za-z]')
MARKERS = ('error TS', '::error::', '实际体积', '非占位', 'ELIFECYCLE', 'Process completed with exit code')


def clean(line):
    """gh --log 每行是 `作业\\t步骤\\t时间戳 内容`：去掉 ANSI 转义与时间戳，保留可读内容。"""
    line = ANSI.sub('', line).replace('\ufeff', '').strip()
    parts = line.split('\t')
    if len(parts) >= 3:
        rest = ' '.join(parts[2:]).strip()
        rest = re.sub(r'^\d{4}-\d{2}-\d{2}T[\d:.]+Z\s*', '', rest)
        return f'{parts[0]} | {parts[1]} | {rest}'
    return line


def lines_of(output):
    return [cleaned for cleaned in (clean(line) for line in output.splitlines()) if cleaned]


def main():
    parser = argparse.ArgumentParser()
    for key in KEYS:
        parser.add_argument('--' + key, required=True, type=int)
    args = parser.parse_args()

    EVIDENCE.mkdir(exist_ok=True)
    LOGS.mkdir(exist_ok=True)

    runs = []
    for key in KEYS:
        run_id = getattr(args, key.replace('-', '_'))
        data, jobs = run_info(run_id)
        failure = data['conclusion'] != 'success'
        if failure:
            raw = lines_of(gh('run', 'view', str(run_id), '--log-failed'))
            log_lines = [line for line in raw if any(marker in line for marker in MARKERS)]
            if not log_lines:
                log_lines = raw[-20:]
            excerpt = log_lines[:24]
        else:
            full = lines_of(gh('run', 'view', str(run_id), '--log'))
            log_lines = [line for line in full if any(token in line for token in KEEP)]
            excerpt = log_lines[:24]

        (LOGS / f'{key}.log').write_text('\n'.join(log_lines) + '\n', encoding='utf-8')

        entry = {
            'key': key,
            'run_id': data['databaseId'],
            'url': data['url'],
            'event': data['event'],
            'head_branch': data.get('headBranch'),
            'title': data.get('displayTitle'),
            'created_at': data.get('createdAt'),
            'conclusion': data['conclusion'],
            'jobs': {
                'web': jobs.get('web', {'conclusion': None}),
                'miniprogram': jobs.get('miniprogram', {'conclusion': None}),
            },
            'failed_step': failed_step(jobs),
            'log_excerpt': excerpt,
            'log_file': f'evidence/logs/{key}.log',
        }
        runs.append(entry)
        print(f"{key}: run {run_id} {data['conclusion']} {data['url']}")

    shots = sorted(str(p.relative_to(ROOT)).replace('\\', '/') for p in SHOTS.glob('*.png'))
    payload = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'repo': 'laisy25/clawhunt-3162',
        'screenshots': shots,
        'runs': runs,
    }
    (EVIDENCE / 'ci-runs.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print(f'写入 {EVIDENCE / "ci-runs.json"}，截图 {len(shots)} 张')
    return 0


if __name__ == '__main__':
    sys.exit(main())

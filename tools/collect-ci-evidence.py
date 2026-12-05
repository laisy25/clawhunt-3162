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
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
SHOTS = EVIDENCE / 'screenshots'

FIELDS = 'databaseId,conclusion,event,headBranch,url,displayTitle,createdAt,jobs'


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


def failed_log(run_id, limit=24):
    out = gh('run', 'view', str(run_id), '--log-failed')
    lines = [line.rstrip() for line in out.splitlines() if line.strip()]
    return lines[:limit]


def main():
    parser = argparse.ArgumentParser()
    for key in ('pr-success', 'type-error', 'bundle-oversize', 'appid-non-placeholder'):
        parser.add_argument('--' + key, required=True, type=int)
    args = parser.parse_args()

    runs = []
    for key in ('pr-success', 'type-error', 'bundle-oversize', 'appid-non-placeholder'):
        run_id = getattr(args, key.replace('-', '_'))
        data, jobs = run_info(run_id)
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
            'log_excerpt': failed_log(run_id) if data['conclusion'] != 'success' else [],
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
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / 'ci-runs.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print(f'写入 {EVIDENCE / "ci-runs.json"}，截图 {len(shots)} 张')
    return 0


if __name__ == '__main__':
    sys.exit(main())

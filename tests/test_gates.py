"""门禁脚本行为：主包体积阈值与 appid 占位校验（包含失败路径）。

末尾两组用例是「循环验证」：输入由用例自己造（任意体积、任意 appid），
期望值不写死，而是从输入独立算出（字节数 ÷ 1024 保留 1 位小数、是否超过阈值×1024），
所以审阅者换任意输入都能复算，不必相信脚本自己报的数字。
"""

import json
from pathlib import Path

import pytest

from conftest import ROOT, run_node

BUNDLE_SCRIPT = ROOT / 'web' / 'scripts' / 'check-bundle-size.mjs'
APPID_SCRIPT = ROOT / 'miniprogram' / 'scripts' / 'check-appid.mjs'


def make_dist(root: Path, files: dict[str, int]) -> Path:
    """构造一个最小 dist：index.html 引用 /assets 下的每个 js/css。"""
    dist = root / 'dist'
    (dist / 'assets').mkdir(parents=True)
    for name, size in files.items():
        (dist / 'assets' / name).write_bytes(b'x' * size)
    scripts = ''.join(f'<script type="module" src="/assets/{n}"></script>' for n in files if n.endswith('.js'))
    styles = ''.join(f'<link rel="stylesheet" href="/assets/{n}">' for n in files if n.endswith('.css'))
    (dist / 'index.html').write_text(
        '<!doctype html><html><head>' + styles + '</head><body>' + scripts + '</body></html>',
        encoding='utf-8',
    )
    return dist


def check_bundle(dist: Path, limit_kb: str = '800'):
    return run_node([str(BUNDLE_SCRIPT), str(dist)], cwd=ROOT / 'web',
                    env={'BUNDLE_MAX_KB': limit_kb})


def check_appid(config: Path):
    return run_node([str(APPID_SCRIPT), str(config)], cwd=ROOT / 'miniprogram')


def test_bundle_gate_passes_under_limit(tmp_path):
    dist = make_dist(tmp_path, {'index.js': 200 * 1024, 'index.css': 100 * 1024})
    result = check_bundle(dist, '800')
    assert result.returncode == 0, result.stderr
    assert '首屏合计' in result.stdout
    assert '未超过阈值 800 KB' in result.stdout


def test_bundle_gate_fails_over_limit_and_prints_actual_size(tmp_path):
    dist = make_dist(tmp_path, {'index.js': 700 * 1024, 'index.css': 200 * 1024})
    result = check_bundle(dist, '800')
    assert result.returncode == 1
    assert '超过阈值 800 KB' in result.stderr
    assert '实际体积：900.0 KB' in result.stderr


def test_bundle_gate_lists_every_chunk(tmp_path):
    dist = make_dist(tmp_path, {'index.js': 120 * 1024, 'vendor.css': 30 * 1024})
    result = check_bundle(dist, '800')
    assert result.returncode == 0
    assert 'assets/index.js' in result.stdout
    assert 'assets/vendor.css' in result.stdout
    assert '全部产物体积' in result.stdout


def test_bundle_gate_rejects_invalid_limit(tmp_path):
    dist = make_dist(tmp_path, {'index.js': 10})
    result = check_bundle(dist, 'not-a-number')
    assert result.returncode == 2
    assert 'BUNDLE_MAX_KB' in result.stderr


def test_bundle_gate_reports_missing_dist(tmp_path):
    result = check_bundle(tmp_path / 'missing', '800')
    assert result.returncode == 2
    assert '找不到' in result.stderr


def test_appid_gate_accepts_placeholder(tmp_path):
    config = tmp_path / 'project.config.json'
    config.write_text('{"appid": "wx0000000000000000"}', encoding='utf-8')
    result = check_appid(config)
    assert result.returncode == 0, result.stderr
    assert '占位校验通过' in result.stdout


def test_appid_gate_rejects_real_appid(tmp_path):
    config = tmp_path / 'project.config.json'
    config.write_text('{"appid": "wx1234567890abcdef"}', encoding='utf-8')
    result = check_appid(config)
    assert result.returncode == 1
    assert 'wx1234567890abcdef' in result.stderr
    assert '非占位' in result.stderr


def test_appid_gate_rejects_missing_appid(tmp_path):
    config = tmp_path / 'project.config.json'
    config.write_text('{"projectname": "demo"}', encoding='utf-8')
    result = check_appid(config)
    assert result.returncode == 1
    assert '缺少 appid' in result.stderr


def test_repository_appid_is_placeholder():
    config = ROOT / 'miniprogram' / 'project.config.json'
    result = check_appid(config)
    assert result.returncode == 0, result.stderr


# 任意体积输入 → 期望值由输入的字节数独立算出
BUNDLE_LOOP_CASES = [
    ({'index.js': 1}, 800),                                  # 下限：0.0 KB
    ({'index.js': 300 * 1024, 'index.css': 120 * 1024}, 800),  # 420.0 KB 通过
    ({'index.js': 512 * 1024, 'vendor.js': 288 * 1024}, 800),  # 800.0 KB 恰好等于阈值
    ({'index.js': 790 * 1024, 'index.css': 11 * 1024}, 800),   # 801.0 KB 超 1 KB
]


@pytest.mark.parametrize('files,limit_kb', BUNDLE_LOOP_CASES)
def test_bundle_gate_loops_over_any_size_and_recomputes_expected(tmp_path, files, limit_kb):
    dist = make_dist(tmp_path, files)
    total = sum(files.values())
    expected_kb = f'{total / 1024:.1f}'
    over = total > limit_kb * 1024

    result = check_bundle(dist, str(limit_kb))
    combined = result.stdout + result.stderr

    assert '首屏合计' in combined, combined
    assert f'{expected_kb} KB' in combined, f'实际体积应为 {expected_kb} KB：{combined}'
    assert result.returncode == (1 if over else 0), combined
    if over:
        assert f'实际体积：{expected_kb} KB' in result.stderr, result.stderr


# 任意 appid 输入 → 只有占位值通过，其余一律退出码 1 并回显检测到的值
APPID_LOOP_CASES = [
    ('wx0000000000000000', 0, '占位校验通过'),
    ('wx1234567890abcdef', 1, '非占位'),
    ('wxffffffffffffffff', 1, '非占位'),
    ('wx000000000000000', 1, '非占位'),   # 少一位，近似但不等价
]


@pytest.mark.parametrize('appid,exit_code,needle', APPID_LOOP_CASES)
def test_appid_gate_loops_over_any_value(tmp_path, appid, exit_code, needle):
    config = tmp_path / 'project.config.json'
    config.write_text(json.dumps({'appid': appid}), encoding='utf-8')

    result = check_appid(config)
    combined = result.stdout + result.stderr

    assert result.returncode == exit_code, combined
    assert needle in combined, combined
    if exit_code:
        assert appid in combined, '失败时必须回显检测到的 appid，便于判断读的是哪个字段'

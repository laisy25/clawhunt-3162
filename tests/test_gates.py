"""门禁脚本行为：主包体积阈值与 appid 占位校验（包含失败路径）。"""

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

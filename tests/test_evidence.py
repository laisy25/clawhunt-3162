"""真实 CI 运行证据：GitHub Actions 四次运行（一次成功、三次按预期失败）的结论与关键日志。"""

from pathlib import Path

import pytest

from conftest import ROOT, load_evidence


@pytest.fixture(scope='module')
def evidence():
    return load_evidence()


@pytest.fixture(scope='module')
def runs(evidence):
    return {run['key']: run for run in evidence['runs']}


def test_evidence_lists_all_runs(evidence):
    keys = {run['key'] for run in evidence['runs']}
    assert keys == {
        'pr-success',
        'type-error',
        'bundle-oversize',
        'appid-non-placeholder',
        'web-only-path-filter',
    }
    assert evidence['repo'].count('/') == 1


def test_web_and_miniprogram_jobs_pass_on_pr(runs):
    run = runs['pr-success']
    assert run['event'] == 'pull_request'
    assert run['conclusion'] == 'success'
    assert run['jobs']['web']['conclusion'] == 'success'
    assert run['jobs']['miniprogram']['conclusion'] == 'success'
    assert run['url'].startswith('https://github.com/')


def test_type_error_run_fails_in_web_typecheck_step(runs):
    run = runs['type-error']
    assert run['conclusion'] == 'failure'
    assert run['jobs']['web']['conclusion'] == 'failure'
    assert 'Typecheck' in run['failed_step']
    assert any('TS2322' in line for line in run['log_excerpt'])


def test_bundle_oversize_run_fails_and_prints_actual_size(runs):
    run = runs['bundle-oversize']
    assert run['conclusion'] == 'failure'
    assert '主包体积门禁' in run['failed_step']
    assert any('实际体积' in line and 'KB' in line for line in run['log_excerpt'])


def test_non_placeholder_appid_run_fails(runs):
    run = runs['appid-non-placeholder']
    assert run['conclusion'] == 'failure'
    assert run['jobs']['miniprogram']['conclusion'] == 'failure'
    assert 'appid 占位校验' in run['failed_step']
    assert any('非占位' in line for line in run['log_excerpt'])


def test_web_only_pull_request_skips_miniprogram_steps(runs):
    """只改 web/ 的 PR：web 作业跑满，miniprogram 作业的步骤应被路径过滤跳过且作业仍成功。"""
    run = runs['web-only-path-filter']
    assert run['event'] == 'pull_request'
    assert run['conclusion'] == 'success'
    assert run['jobs']['web']['conclusion'] == 'success'
    assert run['jobs']['miniprogram']['conclusion'] == 'success'

    web_steps = {step['name']: step['conclusion'] for step in run['jobs']['web']['steps']}
    mp_steps = {step['name']: step['conclusion'] for step in run['jobs']['miniprogram']['steps']}
    assert web_steps['Lint（ESLint）'] == 'success'
    assert web_steps['主包体积门禁（BUNDLE_MAX_KB）'] == 'success'
    assert mp_steps['Typecheck（tsc --noEmit）'] == 'skipped'
    assert mp_steps['Lint（ESLint）'] == 'skipped'
    assert mp_steps['appid 占位校验'] == 'skipped'


def test_screenshots_are_present(evidence):
    shots = evidence['screenshots']
    assert len(shots) >= 4, '成功与三次失败运行都要有截图'
    for rel in shots:
        path = ROOT / rel
        assert path.exists(), f'缺少截图 {rel}'
        assert path.stat().st_size > 5_000, f'截图疑似空白：{rel}'

"""本机等价复跑：直接执行两个示例工程的真实命令；未安装依赖时 skip，不伪装通过。"""

import json
from pathlib import Path

import pytest

from conftest import ROOT, run_node, run_pnpm

WEB = ROOT / 'web'
MINI = ROOT / 'miniprogram'


def require_install(project: Path):
    if not (project / 'node_modules').exists():
        pytest.skip(f'{project.name} 未安装依赖，先执行 pnpm install')


def test_web_lint_passes():
    require_install(WEB)
    result = run_pnpm(['run', 'lint'], cwd=WEB)
    assert result.returncode == 0, result.stdout + result.stderr


def test_web_typecheck_passes():
    require_install(WEB)
    result = run_pnpm(['run', 'typecheck'], cwd=WEB)
    assert result.returncode == 0, result.stdout + result.stderr


def test_web_vitest_reports_passing_suite():
    require_install(WEB)
    result = run_pnpm(['run', 'test', '--run'], cwd=WEB)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Tests  5 passed' in result.stdout


def test_web_typecheck_fails_on_injected_type_error(tmp_path):
    require_install(WEB)
    project = tmp_path / 'injected'
    project.mkdir()
    (project / 'bad.ts').write_text(
        "const memberCount: number = 'three';\nexport default memberCount;\n",
        encoding='utf-8',
    )
    (project / 'tsconfig.json').write_text(
        json.dumps(
            {
                'compilerOptions': {
                    'target': 'ES2022',
                    'module': 'ESNext',
                    'moduleResolution': 'bundler',
                    'strict': True,
                    'noEmit': True,
                    'skipLibCheck': True,
                    'types': [],
                },
                'include': ['bad.ts'],
            },
            ensure_ascii=False,
        ),
        encoding='utf-8',
    )
    result = run_pnpm(['exec', 'tsc', '-p', str(project)], cwd=WEB)
    assert result.returncode != 0, '注入类型错误后 tsc 仍然通过'
    assert 'TS2322' in (result.stdout + result.stderr)


def test_web_build_and_bundle_gate_pass():
    require_install(WEB)
    build = run_pnpm(['run', 'build'], cwd=WEB, timeout=900)
    assert build.returncode == 0, build.stdout + build.stderr
    check = run_node(
        [str(WEB / 'scripts' / 'check-bundle-size.mjs'), 'dist'],
        cwd=WEB,
        env={'BUNDLE_MAX_KB': '800'},
    )
    assert check.returncode == 0, check.stderr
    assert '未超过阈值 800 KB' in check.stdout


def test_miniprogram_typecheck_passes():
    require_install(MINI)
    result = run_pnpm(['run', 'typecheck'], cwd=MINI)
    assert result.returncode == 0, result.stdout + result.stderr


def test_miniprogram_lint_passes():
    require_install(MINI)
    result = run_pnpm(['run', 'lint'], cwd=MINI)
    assert result.returncode == 0, result.stdout + result.stderr


def test_miniprogram_appid_gate_passes():
    require_install(MINI)
    result = run_pnpm(['run', 'check:appid'], cwd=MINI)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '占位校验通过' in result.stdout

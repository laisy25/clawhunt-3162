"""共享夹具：解析 GitHub Actions 工作流、定位仓库根目录、封装 node/pnpm 调用。

只使用标准库 + PyYAML；node/pnpm 缺失时相关用例自动 skip，保证在无 Node 的
评审机上「工作流契约」与「门禁脚本」两类用例仍可离线复跑。
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / '.github' / 'workflows' / 'frontend-ci.yml'


class _WorkflowLoader(yaml.SafeLoader):
    """YAML 1.1 会把裸 on/off/yes/no 解析成布尔值；GitHub 工作流里 on: 必须保持字符串。"""


_WorkflowLoader.yaml_implicit_resolvers = {
    ch: [(tag, regexp) for tag, regexp in resolvers if tag != 'tag:yaml.org,2002:bool']
    for ch, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_WorkflowLoader.add_implicit_resolver(
    'tag:yaml.org,2002:bool',
    re.compile(r'^(?:true|True|TRUE|false|False|FALSE)$'),
    list('tTfF'),
)


@pytest.fixture(scope='session')
def workflow_text():
    assert WORKFLOW_PATH.exists(), f'缺少 {WORKFLOW_PATH}'
    return WORKFLOW_PATH.read_text(encoding='utf-8')


@pytest.fixture(scope='session')
def workflow(workflow_text):
    data = yaml.load(workflow_text, Loader=_WorkflowLoader)
    assert isinstance(data, dict)
    return data


def steps_of(job):
    return job.get('steps', [])


def run_steps(job):
    return [s for s in steps_of(job) if 'run' in s]


def run_commands(job):
    return [s['run'] for s in run_steps(job)]


def step_named(job, fragment):
    for step in steps_of(job):
        if fragment in str(step.get('name', '')):
            return step
    raise AssertionError(f'找不到名称包含 {fragment!r} 的步骤')


def index_of_command(job, fragment):
    for index, step in enumerate(run_steps(job)):
        if fragment in step['run']:
            return index
    raise AssertionError(f'找不到命令包含 {fragment!r} 的步骤')


def node_bin():
    exe = shutil.which('node')
    if not exe:
        pytest.skip('本机没有 node，跳过依赖 Node 的用例')
    return exe


def pnpm_cmd():
    exe = shutil.which('pnpm')
    if exe:
        return [exe]
    corepack = shutil.which('corepack')
    if corepack:
        return [corepack, 'pnpm']
    pytest.skip('本机没有 pnpm/corepack，跳过依赖 pnpm 的用例')


def run_node(args, cwd, env=None, timeout=180):
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    return subprocess.run(
        [node_bin(), *args],
        cwd=str(cwd),
        env=full_env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=timeout,
    )


def run_pnpm(args, cwd, env=None, timeout=600):
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    return subprocess.run(
        [*pnpm_cmd(), *args],
        cwd=str(cwd),
        env=full_env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=timeout,
    )


def load_evidence():
    path = ROOT / 'evidence' / 'ci-runs.json'
    assert path.exists(), '缺少 evidence/ci-runs.json（运行 tools/collect-ci-evidence.py 生成）'
    return json.loads(path.read_text(encoding='utf-8'))

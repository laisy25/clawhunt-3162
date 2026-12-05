"""工作流静态契约：把「本单范围」逐条落成对 .github/workflows/frontend-ci.yml 的断言。"""

import re

from conftest import (
    index_of_command,
    run_commands,
    run_steps,
    step_named,
    steps_of,
)

SHA_RE = re.compile(r'^[0-9a-f]{40}$')


def _job(workflow, name):
    assert name in workflow['jobs'], f'缺少作业 {name}'
    return workflow['jobs'][name]


def _uses_steps(job):
    return [s for s in steps_of(job) if 'uses' in s]


def test_workflow_declares_exactly_two_jobs(workflow):
    assert set(workflow['jobs']) == {'web', 'miniprogram'}


def test_triggers_path_filter_covers_both_projects(workflow):
    on = workflow['on']
    assert 'pull_request' in on and 'push' in on and 'workflow_dispatch' in on
    for event in ('pull_request', 'push'):
        paths = on[event]['paths']
        assert 'web/**' in paths
        assert 'miniprogram/**' in paths
        assert '.github/workflows/frontend-ci.yml' in paths


def test_web_job_runs_required_steps_in_order(workflow):
    job = _job(workflow, 'web')
    order = [
        index_of_command(job, 'pnpm install'),
        index_of_command(job, 'pnpm lint'),
        index_of_command(job, 'pnpm typecheck'),
        index_of_command(job, 'pnpm run test --run'),
        index_of_command(job, 'pnpm build'),
        index_of_command(job, 'pnpm bundle:check'),
    ]
    assert order == sorted(order), f'步骤顺序不对：{order}'
    assert len(set(order)) == len(order), '同一命令出现了多次'


def test_web_job_is_scoped_to_web_directory_and_path_filter(workflow):
    job = _job(workflow, 'web')
    assert job['defaults']['run']['working-directory'] == 'web'
    filter_step = step_named(job, '路径过滤（web/**）')
    # 过滤步骤必须在仓库根目录跑，否则 `git diff -- web` 会变成 web/web
    assert filter_step['working-directory'] == '.'
    assert '-- web ' in filter_step['run']
    # 过滤步骤要排在第一个 run 步骤，后续所有 run 步骤按过滤结果门控
    assert run_steps(job)[0] is filter_step
    for step in run_steps(job):
        if '路径过滤' in str(step.get('name', '')):
            assert 'id' in step and step['id'] == 'filter'
            continue
        assert step.get('if') == "steps.filter.outputs.changed == 'true'", (
            f"步骤 {step.get('name')!r} 没有按 web/** 变更结果门控"
        )
    # 未变更时 pnpm/setup-node 也不执行，避免 setup-node 保存缓存时因目录缺失把作业判失败
    for uses_name in ('pnpm/action-setup@', 'actions/setup-node@'):
        candidates = [s for s in steps_of(job) if uses_name in str(s.get('uses', ''))]
        assert candidates and all(
            s.get('if') == "steps.filter.outputs.changed == 'true'" for s in candidates
        )


def test_miniprogram_job_typechecks_lints_and_checks_appid(workflow):
    job = _job(workflow, 'miniprogram')
    commands = run_commands(job)
    assert any('pnpm typecheck' in c for c in commands)
    assert any('pnpm lint' in c for c in commands)
    appid_step = step_named(job, 'appid 占位校验')
    assert 'pnpm check:appid' in appid_step['run']
    assert job['defaults']['run']['working-directory'] == 'miniprogram'
    filter_step = step_named(job, '路径过滤（miniprogram/**）')
    assert '-- miniprogram ' in filter_step['run']


def test_install_is_frozen_to_lockfile(workflow):
    for name in ('web', 'miniprogram'):
        job = _job(workflow, name)
        assert any('--frozen-lockfile' in c for c in run_commands(job)), f'{name} 未按 lockfile 安装'


def test_node_20_and_pnpm_lockfile_cache(workflow):
    for name in ('web', 'miniprogram'):
        job = _job(workflow, name)
        setup = [s for s in _uses_steps(job) if 'setup-node@' in s['uses']]
        assert len(setup) == 1, f'{name} 应只安装一次 Node'
        with_ = setup[0]['with']
        assert with_['node-version'] == '20'
        assert with_['cache'] == 'pnpm'
        assert with_['cache-dependency-path'] == f'{name}/pnpm-lock.yaml'
        pnpm_setup = [s for s in _uses_steps(job) if 'pnpm/action-setup@' in s['uses']]
        assert len(pnpm_setup) == 1
        assert str(pnpm_setup[0]['with']['version']) == '9.15.4'


def test_dist_artifact_is_kept_7_days(workflow):
    job = _job(workflow, 'web')
    upload = [s for s in _uses_steps(job) if 'upload-artifact@' in s['uses']]
    assert len(upload) == 1
    with_ = upload[0]['with']
    assert with_['name'] == 'web-dist'
    assert with_['path'] == 'web/dist'
    assert with_['retention-days'] == 7
    assert with_['if-no-files-found'] == 'error'


def test_bundle_budget_comes_from_variable_with_default_800(workflow):
    job = _job(workflow, 'web')
    budget = job['env']['BUNDLE_MAX_KB']
    assert 'github.event.inputs.bundle_max_kb' in budget
    assert "'800'" in budget
    dispatch = workflow['on']['workflow_dispatch']['inputs']['bundle_max_kb']
    assert str(dispatch['default']) == '800'


def test_permissions_are_read_only(workflow):
    assert workflow['permissions'] == {'contents': 'read'}
    for name in ('web', 'miniprogram'):
        assert 'permissions' not in _job(workflow, name), f'{name} 不应单独放开权限'


def test_third_party_actions_are_pinned_to_full_sha(workflow):
    for name in ('web', 'miniprogram'):
        for step in _uses_steps(_job(workflow, name)):
            uses = step['uses']
            assert '@' in uses, f'未固定版本：{uses}'
            ref = uses.rsplit('@', 1)[1]
            assert SHA_RE.match(ref), f'{uses} 未固定到 40 位提交 SHA'


def test_concurrency_cancels_older_runs_on_same_branch(workflow):
    concurrency = workflow['concurrency']
    assert concurrency['cancel-in-progress'] is True
    assert 'github.ref' in concurrency['group']


def test_workflow_never_dumps_environment(workflow_text):
    lowered = workflow_text.lower()
    forbidden = ['printenv', 'env |', 'set -x', 'echo $env', 'cat .env', 'env >>']
    hits = [item for item in forbidden if item in lowered]
    assert hits == [], f'工作流会打印环境变量：{hits}'

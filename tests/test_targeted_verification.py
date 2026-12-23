import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml


@pytest.mark.parametrize('selection,expected', [('', []),
    ('novita experiential-labs', ['novita', 'experiential-labs']),
    ('novita\nexperiential-labs', ['novita', 'experiential-labs']),
    ('novita --registry elsewhere', None), ('novita;exit', None), ('   ', None)])
def test_workflow_passes_exact_provider_ids_as_arguments(tmp_path, selection, expected):
    workflow = yaml.safe_load(Path('.github/workflows/update.yml').read_text())
    steps = workflow['jobs']['update']['steps']
    scope = next(step for step in steps if step.get('name') == 'Resolve provider scope')
    assert scope['env']['PROBE_IDS'] == '${{ inputs.provider_ids }}'
    github_env = tmp_path / 'env'
    summary = tmp_path / 'summary'
    env = {**os.environ, 'PROBE_IDS': selection, 'GITHUB_ENV': str(github_env),
           'PROBE_DRY_RUN': 'false', 'GITHUB_STEP_SUMMARY': str(summary)}
    result = subprocess.run(['bash', '-e', '-c', scope['run']], cwd=tmp_path,
                            env=env, capture_output=True, text=True)
    if expected is None:
        assert result.returncode != 0
        assert not github_env.exists()
        return
    assert result.returncode == 0, result.stderr
    selector, value = github_env.read_text().strip().split('=', 1)
    env[selector] = value

    stub = tmp_path / 'uv'
    receipt = tmp_path / 'arguments.json'
    stub.write_text('#!/usr/bin/env python3\nimport json, os, sys\n'
                    'with open(os.environ["ARG_RECEIPT"], "a") as receipt:\n'
                    '    print(json.dumps(sys.argv[1:]), file=receipt)\n'
                    'print(sys.argv[2])\n')
    stub.chmod(0o755)
    env.update(PATH=str(tmp_path) + os.pathsep + os.environ['PATH'], ARG_RECEIPT=str(receipt))
    names = ('Probe all entries', 'Report the models owed a family',
             'Read every quoted phrase back against its pages')
    scoped = [step for step in steps if step.get('name') in names]
    assert [step['name'] for step in scoped] == list(names)
    commit = next(i for i, step in enumerate(steps) if step.get('id') == 'commit')
    assert steps.index(scope) < steps.index(scoped[0]) < steps.index(scoped[-1]) < commit
    assert all('if' not in step for step in scoped)
    result = subprocess.run(['bash', '-e', '-c', '\n'.join(step['run'] for step in scoped)],
                            cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    ids_arg = ['--ids', *expected] if expected else []
    assert [json.loads(line) for line in receipt.read_text().splitlines()] == [
        ['run', 'freetier-probe', '--registry', 'registry.yaml', '--failures', 'failures', *ids_arg],
        ['run', 'freetier-bars', *ids_arg],
        ['run', 'freetier-quotes', '--report', *expected],
    ]
    assert summary.read_text().splitlines() == ['freetier-bars', 'freetier-quotes']


def test_targeted_workflow_does_not_start_unrelated_mutations_or_outreach():
    data = yaml.safe_load(Path('.github/workflows/update.yml').read_text())
    task = data['jobs']['scout']
    assert task['needs'] == 'update' and '!inputs.provider_ids' in task['if']
    steps = data['jobs']['update']['steps'] + task['steps']
    scout = next(step for step in steps if step.get('id') == 'scout')
    report_check = next(step for step in steps if step.get('id') == 'scout_checks')
    assert '!inputs.provider_ids' in scout['if']
    assert report_check['if'] == "steps.scout.outputs.changed == 'true'"
    for step in steps:
        name = step.get('name', '')
        if name == "Record the scout's changes and render every page":
            assert step['if'] == report_check['if']
        elif name == 'Open scout PR':
            assert all(clause in step['if'] for clause in (
                '!cancelled()', '!inputs.dry_run', '!inputs.provider_ids',
                "steps.scout_checks.outcome == 'success'",
                "steps.scout_checks.outputs.candidates_ready == 'true'",
            ))
        elif (step not in (scout, report_check) and
              ('scout' in name.lower() or name in ('Announce what changed',
               'Re-read tier marks from the Artificial Analysis index'))):
            assert '!inputs.provider_ids' in str(step.get('if', '')), name


@pytest.mark.parametrize('dry,changed', [(False, True), (True, True), (True, False)])
def test_scout_receives_exact_verified_tree_and_findings(tmp_path, dry, changed):
    jobs = yaml.safe_load(Path('.github/workflows/update.yml').read_text())['jobs']
    prepare = next(s for s in jobs['update']['steps'] if s.get('id') == 'handoff')
    restore = next(s for s in jobs['scout']['steps'] if s.get('id') == 'restore')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=tmp_path, text=True).strip()
    git('init', '-q')
    def commit(label):
        (tmp_path/'registry.yaml').write_text(label)
        git('add', 'registry.yaml')
        git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-qm', label)
        return git('rev-parse', 'HEAD')
    base = commit('base')
    head = commit('verified') if changed else base
    (tmp_path/'failures').mkdir()
    (tmp_path/'failures/failures.json').write_text('[{"id":"example","status":"fail"}]')
    env = dict(os.environ, START=base, DRY_RUN=str(dry).lower(), GITHUB_OUTPUT=str(tmp_path/'receipt'))
    subprocess.run(['bash','-e','-c', prepare['run']], cwd=tmp_path, env=env, check=True)
    values = dict(line.split('=', 1) for line in (tmp_path/'receipt').read_text().splitlines())
    assert values['checkout'] == (base if dry else head)
    git('switch', '-q', '--detach', values['checkout'])
    def replay(expected):
        return subprocess.run(['bash','-e','-c', restore['run']], cwd=tmp_path,
                              env=dict(env, EXPECTED=expected)).returncode
    assert replay(head) == 0 and git('rev-parse', 'HEAD') == head
    if not dry:
        git('remote', 'add', 'origin', str(tmp_path))
        steps = jobs['scout']['steps']
        guard = next(s for s in steps if s.get('id') == 'proposal_base')
        checks = next(s for s in steps if s.get('id') == 'scout_checks')
        assert steps.index(guard) < steps.index(checks)
        assert guard['if'] == "${{ !inputs.dry_run && steps.scout.outputs.changed == 'true' }}"
        for ref, sha in [('current', head), ('moved', base)]:
            git('branch', ref, sha)
            result = subprocess.run(['bash', '-e', '-c', guard['run']], cwd=tmp_path,
                                    env=dict(env, GITHUB_REF=f'refs/heads/{ref}'),
                                    capture_output=True, text=True)
            assert result.returncode == int(sha != head)
            assert ('base moved' in result.stdout) == (sha != head)
    assert replay('0' * 40) != 0
    (tmp_path/'failures/failures.json').unlink()
    assert replay(head) != 0


def test_failed_scout_keeps_a_replayable_patch_separate_from_verification(tmp_path):
    job = yaml.safe_load(Path('.github/workflows/update.yml').read_text())['jobs']['scout']
    steps = job['steps']
    archive = next(step for step in steps if step.get('id') == 'scout_proposal')
    upload = next(step for step in steps if step.get('with', {}).get('name') == 'scout-proposal')
    checked = next(step for step in steps if step.get('id') == 'scout_checks')
    assert steps.index(checked) < steps.index(archive) < steps.index(upload)
    assert 'always()' in archive['if'] and "steps.scout_checks.outcome != 'success'" in archive['if']
    assert upload['with']['path'] == '${{ env.SCOUT_PROPOSAL_DIR }}'

    def run(*cmd):
        return subprocess.check_output(cmd, cwd=tmp_path, text=True).strip()

    run('git', 'init', '-q')
    registry = tmp_path / 'registry.yaml'
    registry.write_text('verification\n')
    run('git', 'add', registry.name)
    run('git', '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', 'verification')
    registry.write_text('scout proposal\n')
    (tmp_path / 'scout-pr.md').write_text('Scout report\n')
    (tmp_path / 'history.jsonl').write_text('generated history\n')
    subprocess.run(['bash', '-e', '-c', archive['run']], cwd=tmp_path,
                   env={**os.environ, **job['env']}, check=True)

    evidence = tmp_path / job['env']['SCOUT_PROPOSAL_DIR']
    assert (evidence / 'base.txt').read_text().strip() == run('git', 'rev-parse', 'HEAD')
    assert (evidence / 'report.md').read_text() == 'Scout report\n'
    assert 'history.jsonl' not in (evidence / 'registry.patch').read_text()
    registry.write_text('verification\n')
    run('git', 'apply', str(evidence / 'registry.patch'))
    assert registry.read_text() == 'scout proposal\n'


@pytest.mark.parametrize('candidate_fails', [False, True])
def test_scout_rechecks_candidates_alone_when_a_repair_breaks_the_branch(tmp_path, candidate_fails):
    job = yaml.safe_load(Path('.github/workflows/update.yml').read_text())['jobs']['scout']
    check = next(step for step in job['steps'] if step.get('id') == 'scout_checks')
    (tmp_path / 'registry.yaml').write_text('verified row\n')
    (tmp_path / 'history.jsonl').write_text('verified history\n')
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                    'commit', '-qm', 'verification'], cwd=tmp_path, check=True)
    (tmp_path / 'registry.yaml').write_text('broken repair\nnew provider\n')
    (tmp_path / 'history.jsonl').write_text('verified history\nbad proposal event\n')
    (tmp_path / 'scout-pr.md').write_text('Full report\n')
    candidates = tmp_path / 'candidates'
    candidates.mkdir()
    (candidates / 'registry.yaml').write_text('verified row\nnew provider\n')
    (candidates / 'report.md').write_text('New provider only\n')
    output = tmp_path / 'github-output'
    fake_uv = f'''
uv() {{
    if [ "$2" = freetier-render ] && [ "${3:-}" != --check ]; then
        if [ "$(cat history.jsonl)" != "verified history" ]; then return 1; fi
        printf 'new provider event\\n' >> history.jsonl
    elif [ "$2" = freetier-check ]; then
        if [[ $(< registry.yaml) == *"broken repair"* ]] || [ "{int(candidate_fails)}" = 1 ]; then return 1; fi
    fi
}}
'''
    env = {**os.environ, **job['env'], 'SCOUT_CANDIDATE_DIR': str(candidates), 'GITHUB_OUTPUT': str(output)}
    done = subprocess.run(['bash','-eo','pipefail','-c',fake_uv+check['run']], cwd=tmp_path, env=env)
    assert done.returncode == 1
    assert (tmp_path / 'registry.yaml').read_text() == 'verified row\nnew provider\n'
    assert (tmp_path / 'history.jsonl').read_text() == 'verified history\nnew provider event\n'
    archive = tmp_path / job['env']['SCOUT_PROPOSAL_DIR']
    preserve = next(step for step in job['steps'] if step.get('id') == 'scout_proposal')
    subprocess.run(['bash','-eo','pipefail','-c',preserve['run']], cwd=tmp_path, env=env, check=True)
    assert '+broken repair' in (archive / 'registry.patch').read_text()
    assert 'Full report' in (archive / 'report.md').read_text()
    assert 'New provider only' in (tmp_path / 'scout-pr.md').read_text()
    assert output.exists() is not candidate_fails
    if not candidate_fails:
        assert output.read_text() == 'candidates_ready=true\n'


@pytest.mark.parametrize('partial', ['discovery_skipped', 'discovery_incomplete', None])
def test_scout_workflow_marks_incomplete_discovery_as_failed(tmp_path, partial):
    steps = yaml.safe_load(Path('.github/workflows/update.yml').read_text())['jobs']['scout']['steps']
    check = next(step for step in steps if step.get('name') == 'Check the scout actually had a backend')
    status = {'llm_outages': [], 'aborted': None, 'feed_warnings': []}
    if partial:
        status[partial] = True
    (tmp_path / 'scout-status.json').write_text(json.dumps(status))
    fake_uv = 'uv() { shift 2; "' + sys.executable + '" "$@"; }\n'
    done = subprocess.run(['bash','-eo','pipefail','-c',fake_uv+check['run']],
                          cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == int(partial is not None)
    assert ('::error::' in done.stdout) is (partial is not None)


@pytest.mark.parametrize('outcome', ['success', 'failure', 'cancelled', 'skipped'])
def test_targeted_dry_run_cannot_hide_a_failed_probe(outcome, tmp_path):
    data = yaml.safe_load(Path('.github/workflows/update.yml').read_text())
    steps = data['jobs']['update']['steps']
    assert next(s for s in steps if s.get('name') == 'Probe all entries')['id'] == 'probe'
    step = next(s for s in steps if s.get('name') == 'Require selected providers to verify')
    assert 'always()' in step['if'] and 'inputs.provider_ids' in step['if']
    assert step['env']['PROBE_OUTCOME'] == '${{ steps.probe.outcome }}'
    result = subprocess.run(['bash', '-e', '-c', step['run']], cwd=tmp_path,
        env={**os.environ, 'PROBE_OUTCOME': outcome}, capture_output=True)
    assert (result.returncode == 0) is (outcome == 'success')

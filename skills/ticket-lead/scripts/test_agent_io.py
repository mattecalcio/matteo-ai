import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


SCRIPT = Path(__file__).with_name('agent_io.py')


class AgentIOTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.checkout = self.root / 'checkout'
        self.checkout.mkdir()
        fake = self.root / 'hc'
        fake.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
with open(os.environ['CALLS'], 'a') as log:
    log.write(json.dumps(sys.argv[1:]) + '\\n')
defaults = {
    'get': '{"status":{"state":"idle"},"labels":{"herdr.space":"drover-gh-34"}}',
    'send': '{"turn":1,"started":true,"status":"idle"}',
    'wait': '{"ended":true,"reason":"status","status":"idle"}',
}
reply = json.loads(os.environ.get('REPLIES', '{}')).get(sys.argv[1], {})
if sys.argv[1] == 'run' and sys.argv[sys.argv.index('--name') + 1] in json.loads(os.environ.get('TAKEN', '[]')):
    reply = {'returncode': 1, 'stderr': '{"error":{"kind":"name_taken"}}'}
print(reply.get('stdout', defaults.get(sys.argv[1], '{}')))
print(reply.get('stderr', ''), file=sys.stderr)
sys.exit(reply.get('returncode', 0))
''')
        fake.chmod(0o755)
        app = self.root / 'herdr-app'
        app.write_text('#!/bin/sh\necho "$*" >>"$APP_CALLS"\necho \'{"ok":true}\'\n')
        app.chmod(0o755)
        self.log = self.root / 'calls'
        self.app_log = self.root / 'app-calls'
        self.env = dict(os.environ, HC_TERMINAL_ID='t3', CALLS=str(self.log), APP_CALLS=str(self.app_log), SHELL='/bin/zsh')
        self.env.pop('REX_SESSION', None)
        self.env['PATH'] = str(self.root) + os.pathsep + os.environ['PATH']
        self.env['TMPDIR'] = str(self.root)
        self.env['XDG_CONFIG_HOME'] = str(self.root / 'config')
        self.env.pop('TICKET_LEAD_ROSTER', None)
        created = self.run_helper('init', 'GH-34')
        self.assertEqual(created.returncode, 0, created.stderr)
        self.run_dir = Path(created.stdout.strip())

    def run_helper(self, *args, replies=None):
        self.env['REPLIES'] = json.dumps(replies or {})
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.checkout,
                              env=self.env, text=True, capture_output=True)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_send_preserves_literal_ticket_and_does_not_write_checkout(self):
        message = '$implement-no-review\r\n`touch unwanted` $(echo nope) "quoted"\n'
        prompt = self.run_dir / 'prompt with spaces.txt'
        prompt.write_text(message)
        result = self.run_helper('send', 'gh-34w', str(prompt))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [['send', 'gh-34w', message, '--json']])
        self.assertEqual(list(self.checkout.iterdir()), [])
        self.assertFalse(prompt.exists())

    def test_uncertain_delivery_is_never_retried(self):
        prompt = self.run_dir / 'prompt'
        prompt.write_text('ticket')
        result = self.run_helper('send', 'gh-34w', str(prompt), replies={
            'send': {'returncode': 9, 'stderr': '{"error":{"kind":"blocked"}}'}})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn('blocked', result.stdout)
        self.assertTrue(prompt.exists())

    def test_context_send_keeps_one_shared_file_until_run_cleanup(self):
        message = 'Review the full ticket.\r\n' + 'Requirement: café and 日本語.\r\n' * 3000 + 'FINAL REQUIREMENT\r\n'
        context = self.run_dir / 'review context.txt'
        payload = message.encode('utf-8')
        context.write_bytes(payload)
        for agent in ['gh-34rx', 'gh-34rc']:
            result = self.run_helper('send', agent, str(context), '--context')
            self.assertEqual(result.returncode, 0, result.stderr)
            output = json.loads(result.stdout)
            self.assertTrue(output['delivered'])
            self.assertFalse(output['content_verified'])
            self.assertEqual(output['context'], {
                'path': str(context.resolve()), 'bytes': len(payload),
                'lines': len(message.splitlines()), 'sha256': hashlib.sha256(payload).hexdigest()})
            pointer = self.calls()[-1][2]
            self.assertLess(len(pointer.encode('utf-8')), 1500)
            self.assertIn(str(context.resolve()), pointer)
            self.assertIn(output['context']['sha256'], pointer)
            self.assertNotIn('FINAL REQUIREMENT', pointer)
            self.assertEqual(context.read_bytes(), payload)
        self.assertEqual({p.name for p in self.run_dir.iterdir()}, {'.run.json', context.name})
        result = self.run_helper('cleanup', str(self.run_dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.run_dir.exists())

    def test_failed_context_submission_keeps_the_full_context(self):
        context = self.run_dir / 'review-context.txt'
        context.write_text('Full review task')
        result = self.run_helper('send', 'gh-34rc', str(context), '--context', replies={
            'send': {'returncode': 9, 'stderr': 'blocked'}})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)['content_verified'])
        self.assertEqual(context.read_text(), 'Full review task')
        self.assertEqual(len(self.calls()), 1)

    def test_context_send_rejects_unsafe_or_finished_sources_before_transport(self):
        outside = self.root / 'outside.txt'
        outside.write_text('Review task')
        link = self.run_dir / 'link.txt'
        link.symlink_to(outside)
        invalid = self.run_dir / 'invalid.txt'
        invalid.write_bytes(b'\xff')
        empty = self.run_dir / 'empty.txt'
        empty.write_text('  ')
        for path in [outside, link, invalid, empty, self.run_dir / 'missing.txt']:
            with self.subTest(path=path):
                result = self.run_helper('send', 'gh-34rc', str(path), '--context')
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(path.exists() or path.name == 'missing.txt')
        context = self.run_dir / 'context.txt'
        context.write_text('Review task')
        self.assertEqual(self.run_helper('cleanup', str(self.run_dir), '--retain-days', '7').returncode, 0)
        result = self.run_helper('send', 'gh-34rc', str(context), '--context')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_a_raw_submission_does_not_claim_complete_content_receipt(self):
        prompt = self.run_dir / 'prompt.txt'
        prompt.write_text('Review task')
        result = self.run_helper('send', 'gh-34rc', str(prompt))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)['content_verified'])

    def test_a_send_the_agent_never_started_on_is_not_delivered(self):
        for started in ['false', 'null']:
            with self.subTest(started=started):
                prompt = self.run_dir / 'prompt'
                prompt.write_text('ticket')
                result = self.run_helper('send', 'gh-34w', str(prompt), replies={
                    'send': {'stdout': '{"turn":1,"started":%s}' % started}})
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(json.loads(result.stdout)['delivered'])
                self.assertTrue(prompt.exists())

    def test_collection_retains_failed_wait_and_raw_state_and_report(self):
        for state in ['working', 'blocked', 'unknown', 'idle', 'done']:
            with self.subTest(state=state):
                state_output = json.dumps({'new_wire_shape': state})
                result = self.run_helper('collect', 'gh-34rx', replies={
                    'wait': {'returncode': 1, 'stderr': 'timeout'},
                    'get': {'stdout': state_output},
                    'read': {'stdout': 'possibly partial report'}})
                self.assertNotEqual(result.returncode, 0)
                observations = json.loads(result.stdout)['observations']
                self.assertEqual(observations['get']['stdout'].strip(), state_output)
                self.assertEqual(observations['read']['stdout'].strip(), 'possibly partial report')
                self.assertEqual(observations['wait']['returncode'], 1)

    def test_successful_collection_does_not_certify_report_complete(self):
        result = self.run_helper('collect', 'gh-34rx')
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)
        self.assertEqual(output['assessment'], 'caller_required')
        self.assertEqual([call[0] for call in self.calls()], ['wait', 'get', 'read'])
        self.assertEqual(self.calls()[0], ['wait', 'gh-34rx', '--timeout', '40', '--json'])

    def test_collecting_a_still_working_agent_skips_the_transcript(self):
        result = self.run_helper('collect', 'gh-34w', replies={
            'wait': {'stdout': '{"ended":false,"reason":"timeout","status":"working"}'},
            'get': {'stdout': '{"status":{"state":"working"}}'}})
        self.assertEqual(result.returncode, 0)
        self.assertEqual([call[0] for call in self.calls()], ['wait', 'get'])
        self.assertNotIn('read', json.loads(result.stdout)['observations'])

    def test_missing_agent_is_returned_without_launch_or_resubmit(self):
        replies = {verb: {'returncode': 1, 'stderr': 'agent_not_found'}
                   for verb in ['wait', 'get', 'read']}
        result = self.run_helper('collect', 'missing', replies=replies)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.calls()), 3)
        self.assertIn('agent_not_found', result.stdout)

    def test_missing_hc_binary_returns_diagnostics(self):
        self.env['PATH'] = ''
        result = self.run_helper('collect', 'gh-34w')
        self.assertNotEqual(result.returncode, 0)
        output = json.loads(result.stdout)['observations']
        self.assertTrue(all(item['returncode'] == 127 for item in output.values()))
        self.assertEqual(self.calls(), [])

    def test_outside_hc_is_refused_before_any_command(self):
        self.env.pop('HC_TERMINAL_ID')
        result = self.run_helper('collect', 'gh-34w')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_an_hc_terminal_inside_rex_still_drives_hc(self):
        self.env['REX_SESSION'] = 'session:s1'
        result = self.run_helper('collect', 'gh-34w')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['terminal'], 'hc')
        self.assertEqual([call[0] for call in self.calls()], ['wait', 'get', 'read'])

    def test_invalid_name_and_empty_prompt_are_refused(self):
        for name in ['--current', 'w1:p1', 'x' * 33]:
            with self.subTest(name=name):
                self.assertNotEqual(self.run_helper('collect', name).returncode, 0)
        prompt = self.run_dir / 'empty'
        prompt.write_text('  ')
        self.assertNotEqual(self.run_helper('send', 'gh-34w', str(prompt)).returncode, 0)
        self.assertEqual(self.calls(), [])

    def write_roster(self, text):
        path = self.root / 'config' / 'ticket-lead' / 'roster.toml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def roster(self):
        result = self.run_helper('roster')
        return result, (json.loads(result.stdout) if result.returncode == 0 else None)

    def test_a_machine_without_a_roster_runs_one_lead_that_builds_and_reviews(self):
        result, roster = self.roster()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(roster['source'], 'default')
        self.assertEqual(roster['builder'], {'mode': 'in-lead'})
        self.assertEqual(roster['review'], 'in-lead')
        self.assertEqual(roster['reviewers'], [])
        result = self.run_helper('start-role', 'GH-34', 'builder')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('puts the builder in the lead', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_a_roster_reports_each_commands_agent_kind(self):
        self.write_roster("""
builder = ["codex", "-m", "gpt-6.1-sol"]
review = "panes"
[[reviewers]]
suffix = "rx"
command = ["codex", "-m", "gpt-6.1-sol"]
[[reviewers]]
suffix = "rc"
command = ["claude", "--model", "opus"]
""")
        result, roster = self.roster()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(roster['builder'], {'mode': 'pane', 'kind': 'codex', 'command': ['codex', '-m', 'gpt-6.1-sol']})
        self.assertEqual([(r['suffix'], r['kind']) for r in roster['reviewers']], [('rx', 'codex'), ('rc', 'claude')])

    def test_an_invalid_roster_is_refused_rather_than_defaulted(self):
        cases = {
            'review = "both"': 'review must be one of',
            'review = "panes"': 'needs at least one reviewer',
            'builder = []': 'builder must be a nonempty list',
            'builder = "pane"': 'builder must be a command list or "in-lead"',
            'bilder = ["claude"]': 'unknown keys bilder',
            '[[reviewers]]\nsuffix = "rc"\ncommand = ["claude"]': 'apply only to review = "panes"',
            'review = "panes"\n[[reviewers]]\nsuffix = "x"\ncommand = ["claude"]': 'suffix must be r',
            'review = "panes"\n[[reviewers]]\nsuffix = "rc"\ncommand = ["claude"]\n[[reviewers]]\nsuffix = "rc"\ncommand = ["claude"]': 'unique',
            'builder = [': 'roster',
        }
        for text, error in cases.items():
            with self.subTest(text=text):
                self.write_roster(text)
                result, _ = self.roster()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)

    def hide_tomllib(self):
        shadow = self.root / 'no-tomllib'
        shadow.mkdir()
        (shadow / 'tomllib.py').write_text("raise ModuleNotFoundError(\"No module named 'tomllib'\")\n")
        self.env['PYTHONPATH'] = str(shadow)

    def test_the_default_roster_runs_on_a_python_without_tomllib(self):
        self.hide_tomllib()
        result, roster = self.roster()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(roster['source'], 'default')

    def test_a_roster_file_on_a_python_without_tomllib_is_refused_with_the_version_it_needs(self):
        self.hide_tomllib()
        self.write_roster('review = "in-lead"\n')
        result, _ = self.roster()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('needs Python 3.11 or newer', result.stderr)

    def test_a_named_roster_that_is_missing_is_refused(self):
        self.env['TICKET_LEAD_ROSTER'] = str(self.root / 'absent.toml')
        result, _ = self.roster()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('does not exist', result.stderr)

    def test_start_by_role_launches_the_rosters_command_for_that_role(self):
        self.write_roster("""
builder = ["codex", "-m", "gpt-6.1-sol"]
review = "panes"
[[reviewers]]
suffix = "rc"
command = ["claude", "--model", "opus"]
""")
        result = self.run_helper('start-role', 'GH-34', 'builder')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['role'], 'builder')
        self.assertEqual(self.calls()[1][-1], 'exec codex --no-daemon -m gpt-6.1-sol')
        result = self.run_helper('start-role', 'GH-34', 'reviewer:rc')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls()[5][-1], 'exec claude --model opus')

    def test_start_role_names_the_agent_and_its_tab_from_the_ticket_key(self):
        cases = {('GH-34', 'builder'): ('gh-34w', 'builder'),
                 ('PROJ 123', 'builder'): ('proj-123w', 'builder'),
                 ('GH-34', 'reviewer:rx'): ('gh-34rx', 'reviewers')}
        self.write_roster('builder = ["claude"]\nreview = "panes"\n[[reviewers]]\nsuffix = "rx"\ncommand = ["codex"]\n')
        for (ticket, role), (name, tab) in cases.items():
            with self.subTest(ticket=ticket, role=role):
                self.log.unlink(missing_ok=True)
                result = self.run_helper('start-role', ticket, role)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['agent'], name)
                launched = self.calls()[1]
                self.assertEqual(launched[launched.index('--name') + 1], name)
                self.assertIn('herdr.tab=drover-gh-34-' + tab, launched)

    def test_start_role_takes_the_lowest_free_name_when_the_ticket_name_is_taken(self):
        self.write_roster('builder = ["claude"]\n')
        self.env['TAKEN'] = json.dumps(['gh-34w', 'gh-34w2'])
        result = self.run_helper('start-role', 'GH-34', 'builder')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['agent'], 'gh-34w3')
        tried = [call[call.index('--name') + 1] for call in self.calls() if call[0] == 'run']
        self.assertEqual(tried, ['gh-34w', 'gh-34w2', 'gh-34w3'])

    def test_start_role_reports_name_taken_once_every_numbered_name_is_taken(self):
        self.write_roster('builder = ["claude"]\n')
        self.env['TAKEN'] = json.dumps(['gh-34w'] + ['gh-34w%d' % n for n in range(2, 10)])
        result = self.run_helper('start-role', 'GH-34', 'builder')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('name_taken', result.stdout)

    def test_a_roster_can_put_the_builder_in_the_lead(self):
        self.write_roster('builder = "in-lead"\n')
        result, roster = self.roster()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(roster['builder'], {'mode': 'in-lead'})
        result = self.run_helper('start-role', 'GH-34', 'builder')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('puts the builder in the lead', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_start_points_a_role_at_start_role(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--role', 'builder')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('start-role', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_start_by_a_role_the_roster_lacks_launches_nothing(self):
        for role in ['reviewer:rx', 'rx', 'reviewer:']:
            with self.subTest(role=role):
                result = self.run_helper('start-role', 'GH-34', role)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('has no role', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_start_puts_the_agent_in_the_leads_space_and_waits_until_it_is_ready(self):
        result = self.run_helper('start', 'gh-34rx', 'reviewers', '--', 'codex', '-c', 'model_reasoning_effort="high"')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)['ready'])
        calls = self.calls()
        self.assertEqual(calls[0], ['get', 't3', '--json'])
        self.assertEqual(calls[1], ['run', '--bg', '--json', '--no-notify', '--name', 'gh-34rx',
                                    '--cwd', str(self.checkout.resolve()),
                                    '--label', 'herdr.space=drover-gh-34',
                                    '--label', 'herdr.tab=drover-gh-34-reviewers',
                                    'env', 'TERM=xterm-256color', 'COLORTERM=truecolor',
                                    '/bin/zsh', '-lic',
                                    "exec codex --no-daemon -c 'model_reasoning_effort=\"high\"'"])
        self.assertEqual([call[0] for call in calls[2:]], ['wait', 'get'])

    def test_start_gives_the_agent_a_color_terminal_even_from_a_dumb_one(self):
        self.env.update(TERM='dumb', COLORTERM='')
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude')
        self.assertEqual(result.returncode, 0, result.stderr)
        launched = self.calls()[1]
        shell = launched.index('/bin/zsh')
        self.assertEqual(launched[shell - 3:shell], ['env', 'TERM=xterm-256color', 'COLORTERM=truecolor'])

    def test_start_names_the_tab_in_the_window_once_the_agent_is_up(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.app_log.read_text().splitlines(),
                         ['do tab.rename --id drover-gh-34-builder --name builder'])

    def test_start_is_ready_even_when_the_window_cannot_name_the_tab(self):
        (self.root / 'herdr-app').write_text('#!/bin/sh\necho "Herdr is not running" >&2\nexit 1\n')
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude')
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertTrue(output['ready'])
        self.assertEqual(output['name_tab']['returncode'], 1)

    def test_start_does_not_name_a_tab_for_an_agent_that_failed_to_launch(self):
        self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'run': {'returncode': 1, 'stderr': '{"error":{"kind":"name_taken"}}'}})
        self.assertFalse(self.app_log.exists())

    def test_start_reports_an_agent_that_never_settled_as_not_ready(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'get': {'stdout': '{"status":{"state":"blocked"},"labels":{"herdr.space":"drover-gh-34"}}'}})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)['ready'])

    def test_start_returns_a_taken_name_without_waiting(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'run': {'returncode': 1, 'stderr': '{"error":{"kind":"name_taken"}}'}})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('name_taken', result.stdout)
        self.assertEqual([call[0] for call in self.calls()], ['get', 'run'])

    def test_start_refuses_a_lead_outside_any_space(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'get': {'stdout': '{"status":null,"labels":{}}'}})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([call[0] for call in self.calls()], ['get'])

    def test_run_has_ticket_name_private_permissions_and_is_unique(self):
        self.assertTrue(self.run_dir.name.startswith('gh-34-'))
        self.assertEqual(self.run_dir.stat().st_mode & 0o777, 0o700)
        other = self.run_helper('init', '../../GH-34 weird/key')
        self.assertEqual(other.returncode, 0, other.stderr)
        second = Path(other.stdout.strip())
        self.assertEqual(second.parent, self.run_dir.parent)
        self.assertNotEqual(second, self.run_dir)

    def test_cleanup_removes_only_owned_run_and_is_repeatable(self):
        (self.run_dir / 'report.md').write_text('evidence')
        unrelated = self.root / 'keep.txt'
        unrelated.write_text('keep')
        result = self.run_helper('cleanup', str(self.run_dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(unrelated.read_text(), 'keep')
        self.assertEqual(self.run_helper('cleanup', str(self.run_dir)).returncode, 0)

    def test_retention_expires_on_next_init_without_deleting_active_runs(self):
        (self.run_dir / 'report.md').write_text('evidence')
        result = self.run_helper('cleanup', str(self.run_dir), '--retain-days', '7')
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.run_dir / '.run.json'
        data = json.loads(manifest.read_text())
        self.assertAlmostEqual(data['expires_at'] - time.time(), 7 * 86400, delta=5)
        active = Path(self.run_helper('init', 'ACTIVE').stdout.strip())
        self.assertTrue(self.run_dir.exists())
        data['expires_at'] = time.time() - 1
        manifest.write_text(json.dumps(data))
        self.assertEqual(self.run_helper('init', 'NEXT').returncode, 0)
        self.assertFalse(self.run_dir.exists())
        self.assertTrue(active.exists())

    def test_cleanup_refuses_unowned_directory_and_symlinked_run(self):
        unrelated = self.run_dir.parent / 'unowned'
        unrelated.mkdir()
        (unrelated / 'keep').write_text('keep')
        link = self.run_dir.parent / 'link'
        link.symlink_to(self.run_dir, target_is_directory=True)
        for path in [self.checkout, unrelated, link, self.run_dir.parent]:
            with self.subTest(path=path):
                self.assertNotEqual(self.run_helper('cleanup', str(path)).returncode, 0)
        self.assertTrue(self.run_dir.exists())
        self.assertTrue((unrelated / 'keep').exists())

    def test_cleanup_does_not_follow_symlinks_inside_run(self):
        victim = self.root / 'victim'
        victim.mkdir()
        (victim / 'keep').write_text('keep')
        (self.run_dir / 'outside').symlink_to(victim, target_is_directory=True)
        self.assertEqual(self.run_helper('cleanup', str(self.run_dir)).returncode, 0)
        self.assertEqual((victim / 'keep').read_text(), 'keep')

    def test_send_refuses_unmanaged_or_symlinked_message(self):
        outside = self.root / 'outside.txt'
        outside.write_text('ticket')
        linked = self.run_dir / 'linked.txt'
        linked.symlink_to(outside)
        for path in [outside, linked]:
            with self.subTest(path=path):
                self.assertNotEqual(self.run_helper('send', 'gh-34w', str(path)).returncode, 0)
        self.assertTrue(outside.exists())
        self.assertEqual(self.calls(), [])

    def test_retention_rejects_invalid_days_and_prune_preserves_active_run(self):
        for days in ['-1', '31']:
            self.assertNotEqual(self.run_helper('cleanup', str(self.run_dir), '--retain-days', days).returncode, 0)
        self.assertEqual(self.run_helper('prune').returncode, 0)
        self.assertTrue(self.run_dir.exists())

    def test_retention_does_not_extend_and_finished_run_cannot_send(self):
        first = self.run_helper('cleanup', str(self.run_dir), '--retain-days', '1')
        second = self.run_helper('cleanup', str(self.run_dir), '--retain-days', '7')
        self.assertEqual(json.loads(first.stdout)['expires_at'], json.loads(second.stdout)['expires_at'])
        prompt = self.run_dir / 'late.txt'
        prompt.write_text('ticket')
        self.assertNotEqual(self.run_helper('send', 'gh-34w', str(prompt)).returncode, 0)
        self.assertTrue(prompt.exists())
        self.assertEqual(self.calls(), [])

    def test_invalid_and_symlinked_markers_are_never_pruned(self):
        marker = self.run_dir / '.run.json'
        marker.write_text('invalid')
        self.assertEqual(self.run_helper('prune').returncode, 0)
        self.assertTrue(self.run_dir.exists())
        marker.unlink()
        outside = self.root / 'marker.json'
        outside.write_text(json.dumps({'owner': 'ticket-lead', 'version': 1, 'expires_at': 0}))
        marker.symlink_to(outside)
        self.assertNotEqual(self.run_helper('cleanup', str(self.run_dir)).returncode, 0)
        self.assertEqual(self.run_helper('prune').returncode, 0)
        self.assertTrue(self.run_dir.exists())
        self.assertTrue(outside.exists())



LEAD = {'window_id': 'window:lead', 'label': 'lead', 'layers': [{'blocks': [{'block_id': 'block:lead', 'label': 'shell'}]}]}


def window(label, *blocks):
    return {'window_id': 'window:' + label, 'label': label,
            'layers': [{'blocks': [{'block_id': block, 'label': name} for block, name in blocks]}]}


def inspected(*windows):
    return {'stdout': json.dumps({'session_id': 'session:s1', 'windows': [LEAD, *windows]})}


def status(state, updated_at='2026-11-08T21:29:38.103757-06:00'):
    return {'stdout': json.dumps({'records': [
        {'state': state, 'app': 'codex', 'updated_at': updated_at},
        {'id': 'child', 'state': 'working', 'updated_at': '2026-11-08T23:59:59Z'}]})}


class RexAgentIOTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.checkout = self.root / 'checkout'
        self.checkout.mkdir()
        fake = self.root / 'rex'
        fake.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as log:
    log.write(json.dumps(args) + '\\n')
words = args[1:]
key = words[0] if words[0] in ('split', 'send', 'send-key', 'capture') else ' '.join(words[:2])
counter = Path(os.environ['CALLS'] + '.' + key.replace(' ', '-'))
seen = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(seen + 1))
replies = json.loads(os.environ.get('REPLIES', '{}')).get(key) or [{}]
reply = replies[min(seen, len(replies) - 1)]
print(reply.get('stdout', '{}'))
print(reply.get('stderr', ''), file=sys.stderr)
sys.exit(reply.get('returncode', 0))
''')
        fake.chmod(0o755)
        self.log = self.root / 'calls'
        self.env = dict(os.environ, REX_SESSION='session:s1', CALLS=str(self.log), TICKET_AGENT_IO_PACE='0.01')
        self.env.pop('HC_TERMINAL_ID', None)
        self.env['PATH'] = str(self.root) + os.pathsep + os.environ['PATH']
        self.env['TMPDIR'] = str(self.root)
        self.env['XDG_CONFIG_HOME'] = str(self.root / 'config')
        self.env.pop('TICKET_LEAD_ROSTER', None)
        created = self.run_helper('init', 'GH-34')
        self.assertEqual(created.returncode, 0, created.stderr)
        self.run_dir = Path(created.stdout.strip())

    def run_helper(self, *args, replies=None):
        self.env['REPLIES'] = json.dumps(replies or {})
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.checkout,
                              env=self.env, text=True, capture_output=True)

    def calls(self):
        return [json.loads(line)[1:] for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_start_opens_the_named_tab_labels_the_agent_and_waits_until_it_is_idle(self):
        result = self.run_helper('start', 'gh-34rx', 'reviewers', '--', 'codex', '-c', 'model_reasoning_effort="high"', replies={
            'session inspect': [inspected()],
            'window new': [{'stdout': '{"window_id":"window:r","block_ids":["block:rx"]}'}],
            'block call': [{'stdout': '{"records":[]}'}, status('idle')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertTrue(output['ready'])
        self.assertEqual(output['terminal'], 'rex')
        cwd = str(self.checkout.resolve())
        self.assertEqual(self.calls(), [
            ['session', 'inspect', 'session:s1', '--json'],
            ['window', 'new', '-s', 'session:s1', 'reviewers', '-c', cwd, '--focus=false', '--keep-open', '--interactive', '--json',
             '--', 'codex', '-c', 'model_reasoning_effort="high"'],
            ['block', 'rename', '-s', 'session:s1', 'block:rx', 'gh-34rx'],
            ['block', 'call', '-s', 'session:s1', '-b', 'block:rx', 'program_status'],
            ['block', 'call', '-s', 'session:s1', '-b', 'block:rx', 'program_status'],
        ])

    def test_start_splits_a_second_agent_beside_the_first_in_its_tab(self):
        result = self.run_helper('start', 'gh-34rc', 'reviewers', '--', 'claude', replies={
            'session inspect': [inspected(window('reviewers', ('block:rx', 'gh-34rx')))],
            'split': [{'stdout': '{"anchor_id":"block:rx","block_ids":["block:rc"]}'}],
            'block call': [status('idle')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        cwd = str(self.checkout.resolve())
        self.assertEqual(self.calls()[1], ['split', '-s', 'session:s1', '-b', 'block:rx', '--split=right', '--label', 'gh-34rc',
                                           '-c', cwd, '--focus=false', '--keep-open', '--interactive', '--json', '--', 'claude'])
        self.assertNotIn('rename', [call[1] for call in self.calls()])

    def test_start_returns_a_taken_name_without_launching(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'session inspect': [inspected(window('builder', ('block:w', 'gh-34w')))]})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('name_taken', result.stdout)
        self.assertEqual([call[0] for call in self.calls()], ['session'])

    def test_start_role_skips_a_name_an_earlier_agent_in_the_session_holds(self):
        roster = self.root / 'config' / 'ticket-lead' / 'roster.toml'
        roster.parent.mkdir(parents=True)
        roster.write_text('builder = ["claude"]\n')
        result = self.run_helper('start-role', 'GH-34', 'builder', replies={
            'session inspect': [inspected(window('builder', ('block:w', 'gh-34w')))],
            'split': [{'stdout': '{"block_ids":["block:w2"]}'}],
            'block call': [status('idle')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['agent'], 'gh-34w2')
        splits = [call for call in self.calls() if call[0] == 'split']
        self.assertEqual(splits[0][splits[0].index('--label') + 1], 'gh-34w2')

    def test_start_reports_a_blocked_agent_as_not_ready_without_waiting_out_the_minute(self):
        result = self.run_helper('start', 'gh-34w', 'builder', '--', 'claude', replies={
            'session inspect': [inspected()],
            'window new': [{'stdout': '{"block_ids":["block:w"]}'}],
            'block call': [status('blocked')]})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)['ready'])
        self.assertEqual(len([c for c in self.calls() if c[:2] == ['block', 'call']]), 1)

    def builder(self):
        return inspected(window('builder', ('block:w', 'gh-34w')))

    def test_send_types_the_prompt_presses_enter_and_confirms_from_a_newer_record(self):
        message = 'line one\n`touch unwanted` $(echo nope)\n'
        prompt = self.run_dir / 'prompt.txt'
        prompt.write_text(message)
        result = self.run_helper('send', 'gh-34w', str(prompt), replies={
            'session inspect': [self.builder()],
            'block call': [status('done'), status('done', '2026-11-09T03:29:39Z')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)['delivered'])
        self.assertEqual(self.calls()[2:4], [
            ['send', '-s', 'session:s1', '-b', 'block:w', '--', message],
            ['send-key', '-s', 'session:s1', '-b', 'block:w', 'enter']])
        self.assertFalse(prompt.exists())

    def test_send_refuses_a_blocked_or_working_agent_without_typing(self):
        for state in ['blocked', 'working', 'error']:
            with self.subTest(state=state):
                self.log.unlink(missing_ok=True)
                for counter in self.root.glob('calls.*'):
                    counter.unlink()
                prompt = self.run_dir / 'prompt.txt'
                prompt.write_text('ticket')
                result = self.run_helper('send', 'gh-34w', str(prompt), replies={
                    'session inspect': [self.builder()], 'block call': [status(state)]})
                self.assertNotEqual(result.returncode, 0)
                output = json.loads(result.stdout)
                self.assertFalse(output['delivered'])
                self.assertIn(state, output['refused'])
                self.assertNotIn('send', [call[0] for call in self.calls()])
                self.assertTrue(prompt.exists())

    def test_context_send_routes_a_short_pointer_through_rex_and_keeps_the_source(self):
        message = 'START OF FULL TICKET\n' + 'Requirement: 日本語.\n' * 3000 + 'END OF FULL TICKET\n'
        context = self.run_dir / 'review-context.txt'
        context.write_text(message)
        result = self.run_helper('send', 'gh-34rc', str(context), '--context', replies={
            'session inspect': [inspected(window('reviewers', ('block:rc', 'gh-34rc')))],
            'block call': [status('done'), status('working', '2026-11-09T03:29:39Z')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertTrue(output['delivered'])
        self.assertFalse(output['content_verified'])
        sends = [call for call in self.calls() if call[0] == 'send']
        self.assertEqual(len(sends), 1)
        pointer = sends[0][-1]
        self.assertLess(len(pointer.encode('utf-8')), 1500)
        self.assertIn(str(context.resolve()), pointer)
        self.assertNotIn('START OF FULL TICKET', pointer)
        self.assertEqual(context.read_text(), message)
        self.assertEqual({p.name for p in self.run_dir.iterdir()}, {'.run.json', context.name})

    def test_context_send_preserves_blocked_agent_protection(self):
        context = self.run_dir / 'review-context.txt'
        context.write_text('Full review task')
        result = self.run_helper('send', 'gh-34rc', str(context), '--context', replies={
            'session inspect': [inspected(window('reviewers', ('block:rc', 'gh-34rc')))],
            'block call': [status('blocked')]})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)['delivered'])
        self.assertFalse(json.loads(result.stdout)['content_verified'])
        self.assertNotIn('send', [call[0] for call in self.calls()])
        self.assertTrue(context.exists())

    def test_send_rejects_a_record_no_newer_than_the_one_before_the_prompt(self):
        prompt = self.run_dir / 'prompt.txt'
        prompt.write_text('ticket')
        result = self.run_helper('send', 'gh-34w', str(prompt), replies={
            'session inspect': [self.builder()],
            'block call': [status('idle', '2026-11-08T21:29:38.103757-06:00'),
                           status('working', '2026-11-09T03:29:38.1Z'),
                           status('done', '2026-11-09T03:29:38.103757Z')]})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)['delivered'])
        self.assertTrue(prompt.exists())
        self.assertEqual(len([c for c in self.calls() if c[0] == 'send-key']), 2)

    def test_send_to_a_missing_agent_types_nothing(self):
        prompt = self.run_dir / 'prompt.txt'
        prompt.write_text('ticket')
        result = self.run_helper('send', 'gh-34w', str(prompt), replies={'session inspect': [inspected()]})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('agent_not_found', result.stdout)
        self.assertEqual(len(self.calls()), 1)

    def test_collect_waits_for_the_agent_to_stop_working_then_returns_its_last_300_lines(self):
        screen = '\n'.join('line %d' % n for n in range(1, 401))
        result = self.run_helper('collect', 'gh-34w', replies={
            'session inspect': [self.builder()],
            'block call': [status('working'), status('working'), status('done', '2026-11-08T21:40:00Z')],
            'capture': [{'stdout': screen}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['state'], 'done')
        lines = output['observations']['capture']['stdout'].splitlines()
        self.assertEqual((len(lines), lines[0], lines[-1]), (300, 'line 101', 'line 400'))
        self.assertEqual(self.calls()[-1], ['capture', '-s', 'session:s1', '-b', 'block:w', '--trim'])

    def test_collecting_a_still_working_agent_skips_the_transcript(self):
        result = self.run_helper('collect', 'gh-34w', replies={
            'session inspect': [self.builder()], 'block call': [status('working')]})
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['state'], 'working')
        self.assertNotIn('capture', output['observations'])

    def test_outside_both_terminals_is_refused_before_any_command(self):
        self.env.pop('REX_SESSION')
        result = self.run_helper('collect', 'gh-34w')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])


if __name__ == '__main__':
    unittest.main()

import argparse
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time


def invoke(arguments, timeout, program='hc'):
    try:
        result = subprocess.run([program, *arguments], capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=timeout)
        return {'returncode': result.returncode, 'stdout': result.stdout,
                'stderr': result.stderr, 'timed_out': False}
    except subprocess.TimeoutExpired as error:
        return {'returncode': 124, 'stdout': decode(error.stdout),
                'stderr': decode(error.stderr), 'timed_out': True}
    except OSError as error:
        return {'returncode': 127, 'stdout': '', 'stderr': str(error), 'timed_out': False}


def parsed(result):
    try:
        value = json.loads(result['stdout'])
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def lead_space():
    lead = invoke(['get', os.environ['HC_TERMINAL_ID'], '--json'], 10)
    space = parsed(lead).get('labels', {}).get('herdr.space')
    if lead['returncode'] != 0 or not space:
        raise ValueError('the lead terminal carries no herdr.space label: ' + (lead['stderr'].strip() or lead['stdout'].strip()))
    return space


def name_tab(tab_id, name):
    if not shutil.which('herdr-app'):
        return {'skipped': 'herdr-app is not installed, so the tab keeps its number'}
    return invoke(['do', 'tab.rename', '--id', tab_id, '--name', name], 10, 'herdr-app')


def launch_command(argv):
    if argv[0] == 'codex' and '--no-daemon' not in argv:
        argv = [argv[0], '--no-daemon', *argv[1:]]
    return 'exec ' + ' '.join(shlex.quote(word) for word in argv)


def decode(value):
    return value.decode('utf-8', errors='replace') if isinstance(value, bytes) else value or ''


def context_pointer(path, payload):
    text = payload.decode('utf-8')
    context = {'path': str(path.resolve()), 'bytes': len(payload),
               'lines': len(text.splitlines()), 'sha256': hashlib.sha256(payload).hexdigest()}
    message = (
        f'Read the ENTIRE task file {json.dumps(context["path"], ensure_ascii=False)} before starting. '
        f'It contains {context["bytes"]} bytes across {context["lines"]} lines; '
        f'SHA-256: {context["sha256"]}. '
        'Use bounded reads through the final line if a tool truncates output. '
        'Follow the full task in that file. Do not list its directory or read sibling files. '
        'Before your findings, identify the context file, its SHA-256, and the reviewed base/head SHAs. '
        'Report an incomplete task if you cannot read it all. '
        'A hash check alone does not replace reading the contents.'
    )
    return message, context


def run_root():
    root = Path(tempfile.gettempdir()).resolve() / f'ticket-lead-runs-{os.getuid()}'
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError('run root must be a private owned directory, not a symlink')
    return root


def owned_run(raw, missing_ok=False):
    path = Path(os.path.abspath(raw))
    if path.is_symlink() or path.parent.resolve() != run_root():
        raise ValueError('refusing path outside the managed run root or a symlinked run')
    if missing_ok and not path.exists():
        return path, None
    marker = path / '.run.json'
    if not path.is_dir() or path.stat().st_uid != os.getuid() or marker.is_symlink() or not marker.is_file():
        raise ValueError('run has no valid ownership marker')
    data = json.loads(marker.read_text())
    if not isinstance(data, dict) or data.get('owner') != 'ticket-lead' or data.get('version') != 1 or 'expires_at' not in data:
        raise ValueError('invalid run ownership marker')
    expiry = data['expires_at']
    if expiry is not None and (type(expiry) not in (int, float) or not math.isfinite(expiry)):
        raise ValueError('invalid run expiry')
    return path, data


def write_marker(path, data):
    with tempfile.NamedTemporaryFile(mode='w', dir=path, delete=False) as output:
        json.dump(data, output)
    os.replace(output.name, path / '.run.json')


def cleanup_run(raw, days=0):
    if not 0 <= days <= 30:
        raise ValueError('retention must be between 0 and 30 days')
    path, data = owned_run(raw, missing_ok=True)
    if data is None:
        return {'run': str(path), 'action': 'absent'}
    if days:
        if data['expires_at'] is None:
            data['expires_at'] = time.time() + days * 86400
            write_marker(path, data)
        return {'run': str(path), 'action': 'retained', 'expires_at': data['expires_at']}
    if not shutil.rmtree.avoids_symlink_attacks:
        raise ValueError('this Python runtime lacks symlink-resistant directory removal')
    shutil.rmtree(path)
    return {'run': str(path), 'action': 'deleted'}


def prune_runs():
    removed = []
    for child in run_root().iterdir():
        try:
            path, data = owned_run(child)
        except (ValueError, OSError):
            continue
        if data['expires_at'] is not None and data['expires_at'] <= time.time():
            cleanup_run(path)
            removed.append(str(path))
    return removed


DEFAULT_ROSTER = {
    'builder': 'in-lead',
    'review': 'in-lead',
    'reviewers': [],
}
REVIEW_MODES = ('in-lead', 'panes')
IN_LEAD = 'in-lead'


def roster_path():
    explicit = os.environ.get('TICKET_LEAD_ROSTER')
    if explicit:
        return Path(explicit), True
    base = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(base) / 'ticket-lead' / 'roster.toml', False


def command_list(value, where):
    if not isinstance(value, list) or not value or not all(isinstance(word, str) and word for word in value):
        raise ValueError(where + ' must be a nonempty list of nonempty strings')
    return value


def kind_of(argv):
    program = os.path.basename(argv[0])
    return program if program in ('claude', 'codex') else 'other'


def load_roster():
    path, explicit = roster_path()
    if not path.exists():
        if explicit:
            raise ValueError(f'TICKET_LEAD_ROSTER names {path}, which does not exist')
        data, source = DEFAULT_ROSTER, 'default'
    else:
        try:
            import tomllib
        except ModuleNotFoundError:
            raise ValueError(f'roster {path}: reading a roster file needs Python 3.11 or newer')
        try:
            data = tomllib.loads(path.read_text())
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            raise ValueError(f'roster {path}: {error}')
        source = str(path)
    where = 'roster ' + source
    unknown = sorted(set(data) - set(DEFAULT_ROSTER))
    if unknown:
        raise ValueError(f'{where}: unknown keys {", ".join(unknown)}')
    builder = data.get('builder', DEFAULT_ROSTER['builder'])
    if isinstance(builder, str) and builder != IN_LEAD:
        raise ValueError(f'{where}: builder must be a command list or "{IN_LEAD}"')
    if builder != IN_LEAD:
        builder = command_list(builder, where + ': builder')
    review = data.get('review', DEFAULT_ROSTER['review'])
    if review not in REVIEW_MODES:
        raise ValueError(f'{where}: review must be one of {", ".join(REVIEW_MODES)}')
    entries = data.get('reviewers', [])
    if not isinstance(entries, list):
        raise ValueError(where + ': reviewers must be an array of tables')
    reviewers = []
    for index, entry in enumerate(entries):
        label = f'{where}: reviewers[{index}]'
        if not isinstance(entry, dict) or set(entry) != {'suffix', 'command'}:
            raise ValueError(label + ' must have exactly suffix and command')
        if not isinstance(entry['suffix'], str) or not re.fullmatch(r'r[a-z0-9]{1,3}', entry['suffix']):
            raise ValueError(label + '.suffix must be r and 1-3 of [a-z0-9], such as rx or rc')
        command = command_list(entry['command'], label + '.command')
        reviewers.append({'suffix': entry['suffix'], 'kind': kind_of(command), 'command': command})
    if len({reviewer['suffix'] for reviewer in reviewers}) != len(reviewers):
        raise ValueError(where + ': reviewer suffixes must be unique')
    if review == 'panes' and not reviewers:
        raise ValueError(where + ': review = "panes" needs at least one reviewer')
    if review == 'in-lead' and reviewers:
        raise ValueError(where + ': reviewers apply only to review = "panes"')
    builder = {'mode': IN_LEAD} if builder == IN_LEAD else {'mode': 'pane', 'kind': kind_of(builder), 'command': builder}
    return {'source': source, 'builder': builder, 'review': review, 'reviewers': reviewers}


def role_command(role):
    roster = load_roster()
    if role == 'builder':
        if roster['builder']['mode'] == IN_LEAD:
            raise ValueError(f'roster {roster["source"]} puts the builder in the lead, so there is no builder agent to start')
        return roster['builder']['command']
    suffix = role.removeprefix('reviewer:')
    for reviewer in roster['reviewers']:
        if role.startswith('reviewer:') and reviewer['suffix'] == suffix:
            return reviewer['command']
    raise ValueError(f'roster {roster["source"]} has no role {role}; roles are builder and reviewer:<suffix>')


SETTLED = ('idle', 'done')
DELIVERED = ('working', 'done', 'blocked', 'error')


def pace(seconds):
    return seconds * float(os.environ.get('TICKET_AGENT_IO_PACE', '1'))


def rex(arguments, timeout=15):
    return invoke(['--autostart=false', *arguments], timeout, 'rex')


def rex_blocks(session):
    result = rex(['session', 'inspect', session, '--json'])
    blocks = []
    for window in parsed(result).get('windows') or []:
        for layer in window.get('layers') or []:
            for block in layer.get('blocks') or []:
                blocks.append({'tab': window.get('label'), 'block': block.get('block_id'), 'label': block.get('label')})
    return result, blocks


def rex_agent(session, name):
    result, blocks = rex_blocks(session)
    return result, next((b['block'] for b in blocks if b['label'] == name), None)


def rex_root(session, block):
    result = rex(['block', 'call', '-s', session, '-b', block, 'program_status'])
    records = parsed(result).get('records') or []
    root = next((r for r in records if isinstance(r, dict) and not r.get('id')), None)
    return result, root


def instant(record):
    raw = (record or {}).get('updated_at') or ''
    match = re.fullmatch(r'(.*T\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)', raw)
    if not match:
        return None
    zone = '+00:00' if match[3] == 'Z' else match[3]
    return datetime.fromisoformat(match[1] + '.' + (match[2] or '0')[:6].ljust(6, '0') + zone)


def state_of(record):
    return (record or {}).get('state')


def rex_start(session, name, tab, argv):
    inspected, blocks = rex_blocks(session)
    observations = {'inspect': inspected}
    if inspected['returncode'] != 0:
        return observations, False
    if any(b['label'] == name for b in blocks):
        observations['run'] = {'returncode': 1, 'stdout': '', 'stderr': '{"error":{"kind":"name_taken"}}', 'timed_out': False}
        return observations, False
    shared = ['-c', os.getcwd(), '--focus=false', '--keep-open', '--interactive', '--json', '--', *argv]
    siblings = [b['block'] for b in blocks if b['tab'] == tab]
    if siblings:
        observations['run'] = rex(['split', '-s', session, '-b', siblings[0], '--split=right', '--label', name, *shared], 30)
    else:
        observations['run'] = rex(['window', 'new', '-s', session, tab, *shared], 30)
    block = (parsed(observations['run']).get('block_ids') or [None])[0]
    if observations['run']['returncode'] != 0 or not block:
        return observations, False
    if not siblings:
        observations['label'] = rex(['block', 'rename', '-s', session, block, name])
    deadline = time.monotonic() + pace(60)
    while True:
        observations['status'], root = rex_root(session, block)
        if state_of(root) in SETTLED + ('blocked', 'error') or time.monotonic() >= deadline:
            return observations, state_of(root) in SETTLED
        time.sleep(pace(0.2))


def rex_send(session, name, message):
    found, block = rex_agent(session, name)
    observations = {'inspect': found}
    if not block:
        return observations, False, 'agent_not_found'
    observations['before'], before = rex_root(session, block)
    if state_of(before) not in SETTLED or instant(before) is None:
        return observations, False, 'agent is %s; only an idle or done agent is sent a prompt' % (state_of(before) or 'not reporting status')
    observations['send'] = rex(['send', '-s', session, '-b', block, '--', message], 30)
    if observations['send']['returncode'] != 0:
        return observations, False, None
    time.sleep(pace(0.5))
    observations['enter'] = rex(['send-key', '-s', session, '-b', block, 'enter'])
    began = time.monotonic()
    pressed_again = False
    while time.monotonic() - began < pace(30):
        observations['after'], after = rex_root(session, block)
        if instant(after) and instant(after) > instant(before) and state_of(after) in DELIVERED:
            return observations, True, None
        if not pressed_again and time.monotonic() - began > pace(3) and instant(after) == instant(before) and state_of(after) in SETTLED:
            observations['enter_again'] = rex(['send-key', '-s', session, '-b', block, 'enter'])
            pressed_again = True
        time.sleep(pace(0.2))
    return observations, False, 'the agent never reported a newer status, so delivery is unconfirmed'


def rex_collect(session, name):
    found, block = rex_agent(session, name)
    observations = {'inspect': found}
    if not block:
        return observations, None
    deadline = time.monotonic() + pace(40)
    while True:
        observations['status'], root = rex_root(session, block)
        if state_of(root) != 'working' or time.monotonic() >= deadline:
            break
        time.sleep(pace(1))
    if state_of(root) != 'working':
        observations['capture'] = rex(['capture', '-s', session, '-b', block, '--trim'])
        lines = observations['capture']['stdout'].splitlines()
        observations['capture']['stdout'] = '\n'.join(lines[-300:])
    return observations, state_of(root)


ROLE_TABS = {'builder': ('builder', 'w')}


def ticket_names(ticket, role):
    if role in ROLE_TABS:
        tab, tag = ROLE_TABS[role]
    elif role.startswith('reviewer:'):
        tab, tag = 'reviewers', role.removeprefix('reviewer:')
    else:
        raise ValueError(f'no role {role}; roles are builder and reviewer:<suffix>')
    slug = re.sub(r'[^a-z0-9_-]+', '-', ticket.lower()).strip('-_')[:30 - len(tag)]
    if not re.fullmatch(r'[a-z][a-z0-9_-]*', slug):
        raise ValueError(f'ticket key {ticket!r} must start with a letter to name an agent')
    base = slug + tag
    return tab, [base] + [base + str(n) for n in range(2, 10)]


def start_agent(session, space, name, tab, argv):
    if session:
        observations, settled = rex_start(session, name, tab, argv)
        return observations, settled, None
    shell = os.environ.get('SHELL') or '/bin/sh'
    observations = {'run': invoke(['run', '--bg', '--json', '--no-notify', '--name', name,
                                   '--cwd', os.getcwd(),
                                   '--label', 'herdr.space=' + space,
                                   '--label', 'herdr.tab=' + space + '-' + tab,
                                   'env', 'TERM=xterm-256color', 'COLORTERM=truecolor',
                                   shell, '-lic', launch_command(argv)], 30)}
    if observations['run']['returncode'] != 0:
        return observations, None, None
    observations['wait'] = invoke(['wait', name, '--timeout', '60', '--json'], 70)
    observations['get'] = invoke(['get', name, '--json'], 10)
    status = (parsed(observations['get']).get('status') or {}).get('state')
    settled = observations['get']['returncode'] == 0 and status in SETTLED
    return observations, settled, name_tab(space + '-' + tab, tab)


def name_taken(observations):
    return 'name_taken' in (observations.get('run') or {}).get('stderr', '')


def init_run(ticket):
    prune_runs()
    slug = re.sub(r'[^a-z0-9_-]+', '-', ticket.lower()).strip('-_')[:40] or 'ticket'
    path = Path(tempfile.mkdtemp(prefix=slug + '-', dir=run_root()))
    write_marker(path, {'owner': 'ticket-lead', 'version': 1, 'expires_at': None})
    return path


def main():
    parser = argparse.ArgumentParser(description='Manage temporary runs, read the ticket roster, and start and exchange messages with hc or Rex agents.')
    commands = parser.add_subparsers(dest='operation', required=True)
    start = commands.add_parser('start')
    start.add_argument('agent')
    start.add_argument('tab')
    start.add_argument('argv', nargs=argparse.REMAINDER)
    start_role = commands.add_parser('start-role')
    start_role.add_argument('ticket')
    start_role.add_argument('role')
    send = commands.add_parser('send')
    send.add_argument('agent')
    send.add_argument('message_file', type=Path)
    send.add_argument('--context', action='store_true',
                      help='send a short pointer to the task file and retain it until run cleanup')
    collect = commands.add_parser('collect')
    collect.add_argument('agent')
    initialize = commands.add_parser('init')
    initialize.add_argument('ticket')
    cleanup = commands.add_parser('cleanup')
    cleanup.add_argument('run', type=Path)
    cleanup.add_argument('--retain-days', type=int, default=0)
    commands.add_parser('prune')
    commands.add_parser('roster')
    args = parser.parse_args()
    try:
        if args.operation == 'init':
            print(init_run(args.ticket))
            return 0
        if args.operation == 'cleanup':
            print(json.dumps(cleanup_run(args.run, args.retain_days)))
            return 0
        if args.operation == 'prune':
            print(json.dumps({'removed': prune_runs()}))
            return 0
        if args.operation == 'roster':
            print(json.dumps(load_roster()))
            return 0
    except (ValueError, OSError) as error:
        parser.error(str(error))
    session = None if os.environ.get('HC_TERMINAL_ID') else os.environ.get('REX_SESSION')
    if not os.environ.get('HC_TERMINAL_ID') and not session:
        parser.error('requires HC_TERMINAL_ID or REX_SESSION; run inside the ticket lead\'s hc terminal or Rex session')
    names = None
    role = None
    if args.operation == 'start-role':
        try:
            argv = role_command(args.role)
            args.tab, names = ticket_names(args.ticket, args.role)
        except ValueError as error:
            parser.error(str(error))
        args.agent, role = names[0], args.role
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', args.agent):
        parser.error('expected a named agent matching [a-z][a-z0-9_-]{0,31}')

    settled = None
    named = None
    state = None
    refused = None
    context = None
    if args.operation == 'start':
        argv = args.argv[1:] if args.argv[:1] == ['--'] else args.argv
        if not argv or argv[0] == '--role':
            parser.error('start takes the agent program after --; start-role <ticket> <role> launches a roster role')
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', args.tab):
            parser.error('expected a tab name matching [a-z][a-z0-9_-]{0,31}')
    if args.operation == 'send':
        try:
            _, data = owned_run(args.message_file.parent)
            if data['expires_at'] is not None:
                raise ValueError('cannot send a prompt from a finished retained run')
            if args.message_file.name == '.run.json' or args.message_file.is_symlink() or not args.message_file.is_file():
                raise ValueError('prompt must be a regular file inside the active run')
            payload = args.message_file.read_bytes()
            message = payload.decode('utf-8')
        except (OSError, ValueError) as error:
            parser.error(str(error))
        if not message.strip() or '\0' in message:
            parser.error('message must be nonempty UTF-8 text without NUL bytes')
        if args.context:
            message, context = context_pointer(args.message_file, payload)
    starting = args.operation in ('start', 'start-role')
    if starting:
        try:
            space = None if session else lead_space()
        except ValueError as error:
            parser.error(str(error))
        for name in names or [args.agent]:
            args.agent = name
            observations, settled, named = start_agent(session, space, name, args.tab, argv)
            if not name_taken(observations):
                break
    elif session and args.operation == 'send':
        observations, settled, refused = rex_send(session, args.agent, message)
    elif session:
        observations, state = rex_collect(session, args.agent)
    elif args.operation == 'send':
        observations = {'send': invoke(['send', args.agent, message, '--json'], 30)}
        settled = observations['send']['returncode'] == 0 and parsed(observations['send']).get('started') is True
    else:
        observations = {
            'wait': invoke(['wait', args.agent, '--timeout', '40', '--json'], 45),
            'get': invoke(['get', args.agent, '--json'], 10),
        }
        state = (parsed(observations['get']).get('status') or {}).get('state') if observations['get']['returncode'] == 0 else None
        if state != 'working':
            observations['read'] = invoke(['read', args.agent, '--lines', '300'], 10)
    cleanup_error = None
    if args.operation == 'send' and settled and not args.context:
        try:
            args.message_file.unlink()
        except OSError as error:
            cleanup_error = str(error)
    output = {'operation': args.operation, 'agent': args.agent,
              'terminal': 'rex' if session else 'hc',
              'cleanup_error': cleanup_error,
              'assessment': 'caller_required', 'observations': observations}
    if starting:
        output['ready'] = settled
        output['role'] = role
        if not session:
            output['name_tab'] = named
    if args.operation == 'send':
        output['delivered'] = settled
        output['content_verified'] = False
        if context is not None:
            output['context'] = context
        if refused:
            output['refused'] = refused
    if args.operation == 'collect':
        output['state'] = state
    print(json.dumps(output))
    failed = cleanup_error is not None or settled is False
    return int(failed or any(result['returncode'] != 0 for result in observations.values()))


if __name__ == '__main__':
    sys.exit(main())

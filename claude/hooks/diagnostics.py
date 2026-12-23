import io
import os
import re
import ast
import sys
import json
import stat
import time
import errno
import fcntl
import shlex
import shutil
import difflib
import hashlib
import tomllib
import fnmatch
import tempfile
import tokenize
import functools
import itertools
import threading
import subprocess
from pathlib import Path
from collections import Counter
from typing import Any, TypeVar, ParamSpec
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

DIAGNOSTICS = Path(os.environ.get('CLAUDE_DIAGNOSTICS', '~/.claude/diagnostics')).expanduser()
CACHE = Path(os.environ.get('XDG_CACHE_HOME') or '~/.cache').expanduser() / 'claude-diagnostics'
ROOM = 2 * 1024**3
FOLDERS = [Path(e) for e in (os.environ.get('XDG_RUNTIME_DIR', ''), tempfile.gettempdir()) if e != '' and os.access(e, os.W_OK)]
SCRATCH = next((e for e in FOLDERS if shutil.disk_usage(e).free > ROOM), FOLDERS[-1])
AREAS = re.compile(rf'(?:{re.escape(str(CACHE))}/trees/[^/]+|{re.escape(str(SCRATCH))}/claude-diagnostics\.snapshot\.[^/]+(?:/own|/theirs)?)/area')
TYCONFIG = Path(os.environ.get('XDG_CONFIG_HOME') or '~/.config').expanduser() / 'ty' / 'ty.toml'
READY = 'claude-diagnostics is ready'
NAMESPACES = ('unshare', '-Urmpf', '--mount-proc', '--kill-child')
CARGOHOME = Path(os.environ.get('CARGO_HOME') or '~/.cargo').expanduser()
SYSTEM = Path(sys.base_prefix)
COMMENTS = Path(__file__).resolve().with_name('comments.lua')
RESOLVER = Path(__file__).resolve().with_name('resolve.lua')
STARTER = Path(__file__).resolve().with_name('start.lua')
NOWHERE = 'http://127.0.0.1:9'
CONFINER = Path(__file__).resolve().with_name('confine.py')
RULEBOOK = Path(__file__).resolve().with_name('rules.json')
ANSWERS = DIAGNOSTICS / 'formatting.json'
GENERATED = DIAGNOSTICS / 'generated.json'
TYPESCRIPT = Path(__file__).resolve().with_name('typescript.js')
HELPER = hashlib.sha256(TYPESCRIPT.read_bytes()).hexdigest()[:16] if TYPESCRIPT.is_file() else ''
REVISION = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
LIMIT = 9000
LONGEST = 500
WIDTH = 250
NARROW = 88
PATIENCE = 3
BUDGETS = {'PreToolUse': 480, 'PostToolUse': 100, 'PostToolUseFailure': 100, 'Stop': 100}
TOOLS = ('ruff', 'ty', 'pyright', 'tsc', 'clippy', 'rustc')
DRIFT = ' (environment differs from uv.lock)'
HIDDEN = ' (hidden by the parent commit\'s syntax error)'
GUESSED = ' (a guess, since Neovim could not be asked)'
QUIET = (DRIFT, HIDDEN, GUESSED)
OFFLINE = 'crates it needs aren\'t downloaded yet'
BROKEN = 'the TypeScript interface failed'
INTERFACE = ('5', '6', '7')
SHARES = 4
WORKERS = 8
BATCH = 1000
SAMPLES = 10
PACE = 1
PROJECTS = ('uv.lock', 'pyproject.toml')
ROOTS = ('ty.toml', 'pyrightconfig.json', 'setup.py', 'setup.cfg', 'requirements.txt', 'Pipfile')
MANAGERS = {'poetry.lock': ('poetry', 'env', 'info', '--path'), 'Pipfile': ('pipenv', '--venv'), 'pdm.lock': ('pdm', 'info', '--python')}
VENVS = ('bin/activate', 'Scripts/activate', 'pyvenv.cfg', 'conda-meta')
CONFIGS = ('tsconfig.json', 'jsconfig.json')
TYPED = ('.ts', '.tsx', '.mts', '.cts')
SCRIPTS = (*TYPED, '.js', '.jsx', '.mjs', '.cjs')
TSCONFIG = re.compile(r'(?:^|/)(?:ts|js)config[^/]*\.json$')
CONFIGURED = {'pyrightconfig.json': 'pyright', 'ty.toml': 'ty', 'Cargo.toml': 'cargo', 'clippy.toml': 'cargo', '.clippy.toml': 'cargo'}
POINTER = b'version https://git-lfs.github.com/spec/'
UNPACK = ('checkout-index', '--all', '--ignore-skip-worktree-bits', '--force')
PYTHON = ('.py', '.pyi', 'py.typed')
RUST = ('.rs',)
WEB = (*SCRIPTS, '.vue', '.json')
WHOLE = ('',)
ASKS = r'^\s*(from|import)\s|\bfrom\s*["\']|\b(import|require)\s*\(?\s*["\']|<reference\s|^\s*(pub(\([^)]*\))?\s+)?mod\s+\w+\s*;|\binclude\w*!|\b(path|folder)\s*='
ASKERS = tuple(f'*{e}' for e in (*SCRIPTS, '.vue', '.py', '.pyi', '.rs'))
LISTINGS = ('*tsconfig*.json', '*jsconfig*.json', '*package.json', '*tauri*.conf.json')
COPIES = 2000
VISITS = 10000
HEAVY = 1 << 20
LOCKFILES = ('package-lock.json', 'yarn.lock', 'pnpm-lock.yaml', 'bun.lockb', 'bun.lock')
SHELLS = ('sh', 'bash', 'zsh', 'csh', 'tcsh', 'fish', 'nu', 'elvish', 'ps1')
STAGES = ('add', 'rm')
READS = ('status', 'diff', 'log', 'show', 'branch', 'rev-parse', 'ls-files', 'remote', 'describe', 'blame', 'shortlog', 'reflog', 'cat-file', 'fetch', 'config', 'worktree', 'tag', 'grep', 'help', 'version')
HARMLESS = ('echo', 'printf', 'pwd', 'true', 'false', 'ls', 'cat', 'grep', 'rg', 'head', 'tail', 'wc', 'test', '[', 'date', 'cut', 'tr', 'stat', 'file', 'diff', 'cmp', 'which', 'type', 'set', 'sleep', 'export', 'mkdir', '[[', ':')
CHECKERS = ('bash', 'sh', 'zsh')
MADE = ('commit', 'commit (amend)', 'commit (initial)')
SEQUENCES = {'MERGE_HEAD': 'a merge', 'CHERRY_PICK_HEAD': 'a cherry-pick', 'REVERT_HEAD': 'a revert', 'SQUASH_MSG': 'a squash merge', 'rebase-merge': 'a rebase', 'rebase-apply': 'a rebase'}
REFLOG = re.compile(r'^([0-9a-f]+) ([0-9a-f]+) .*> (\d+) [+-]\d{4}\t([^:]*)(?:: (.*))?$')
DYNAMIC = re.compile(r'[*?\[{$]|^~')
OUTPUTS = re.compile(r'^\d*(>>?|&>>?|>\|)')
IDENTITY = re.compile(r'GIT_(?:(?:AUTHOR|COMMITTER)_(?:NAME|EMAIL|DATE)|EDITOR|PAGER|TERMINAL_PROMPT)=')
UNREAD = {'foreign': 'The hook checks only UTF-8 text', 'notebook': 'The hook reads no notebooks'}
WIDE = (b'\xff\xfe', b'\xfe\xff')
CONTROLS = re.compile(rb'[\x00-\x08\x0e-\x1a\x1c-\x1f]')
REDIRECTS = re.compile(r'\d*(?:>>?|&>>?|>\||<<?<?-?|>&|<&)(.*)')
NAMES = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*=')
TOKENS = re.compile(r'\$(CONFIG|HOME):(\S+)')
UNLISTED = re.compile(r'\.|__editable__\.|(?:node_modules|__pycache__)$')
PLACES = re.compile(r'\$(?:FILENAME|DIRNAME|RELATIVE_FILEPATH|EXTENSION)\b')
MODELINE = re.compile(r'(?:(?:^|\s)(?:vi|vim(?:[<=>]?\d+)?|Vim):|\sex:).*\b(?:no)?(?:sw|shiftwidth|sts|softtabstop|ts|tabstop|vsts|varsofttabstop|vts|vartabstop|et|expandtab|tw|textwidth|ff|fileformat|eol|endofline|fixeol|fixendofline)\b')
DOWNLOADS = re.compile(r'--offline was specified|you are in the offline mode|^location searched: [^/].* index$', re.MULTILINE)
MANIFESTS = re.compile(r'^location searched: (/.+)$|failed to read `(/.+)/Cargo\.toml`', re.MULTILINE)
STOPS = re.compile(r'^(?:([^(\n]*\.json)\((\d+),\d+\): )?error (TS\d+): (.*)$', re.MULTILINE)
LOGS = re.compile(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ +(?:TRACE|DEBUG|INFO) .*\n?', re.MULTILINE)
FIELDS = {'#': 2, '1': 8, 'u': 10, '?': 1}
SIGNS = re.compile(r'@generated\b|\b(auto(matically)?[- ]?generated|generated (by|from|with)|code generated|do not (edit|modify))\b', re.IGNORECASE)
COLORS = re.compile(r'\x1b\[[\d;]*m')
LINTER = {'command': list, 'pattern': str, 'root': list, 'exit_codes': list, 'env': dict, 'when': str, 'optional': bool}
GITLINKS = re.compile(r'^160000 (?:commit )?([0-9a-f]{40,64})(?: \d+)?\t(.+)$', re.DOTALL)
OPERATORS = ';&|()\n'
SPECIAL = '*?[{$~`<>&|;()#'
QUOTED = str.maketrans(SPECIAL, ''.join(chr(0xFDD0 + i) for i in range(len(SPECIAL))))
PLAIN = {v: k for k, v in QUOTED.items()}
SUBSHELLS = ('sh', 'bash', 'zsh', 'dash', 'ksh')
GLOBALS = ('-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env')
VALUED = ('--message', '--file', '--reuse-message', '--reedit-message', '--fixup', '--squash', '--author', '--date', '--cleanup', '--template', '--trailer')
MARKERS = r'<!--|#+|//+|/\*+|--+|;+|%+|"'
SCRIPT = re.compile(r'^# /// [a-zA-Z0-9-]+$\s(?:^#(?:| .*)$\s)+^# ///$', re.MULTILINE)
PROSE = ('#', '# note to self', '// explain why this line exists')
LINTS = r'(allow|expect|warn|deny|forbid)\s*\('
ATTRIBUTES = re.compile(rf'^#!?\[\s*({LINTS}|(rustfmt|clippy)::|cfg_attr\s*\(.*\b{LINTS})')
COMPOUND = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.TryStar, ast.With, ast.AsyncWith, ast.Match, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
JUMP = (ast.Return, ast.Raise, ast.Continue, ast.Break)
ERRORS = (OSError, ValueError, KeyError, IndexError, RuntimeError, subprocess.SubprocessError)
OUTCOMES = {
    'different': 'Neovim formats `{}` differently from the user\'s config because of {}',
    'unknown': '`{}` has format settings of its own ({}), which may make Neovim format it differently from the user\'s config',
    'same': '`{}` has format settings of its own ({}), though Neovim formats this file like the user\'s config',
}
RULES = {
    'comment': 'remove it and make the code explain itself',
    'docstring': 'remove it and make the code explain itself',
    'signature': 'keep the signature on one line',
    'blank-after-block': 'leave a blank line after the block above',
    'blank-before-block': 'leave a blank line before the block',
    'blank-before-jump': 'leave a blank line before it',
    'import-order': 'order the imports of this group by line length',
}

Finding = tuple[int, str, str]
Formatter = dict[str, Any]
Inspection = tuple[str, list[list[Any]] | None, list[str], str, str]
Source = tuple[Inspection, str, str | None]
Result = tuple[str, str, bool]
Survey = Callable[[Path, list[str]], tuple[dict[str, list[Finding]], str, bool]]
Checkout = tuple[Path, Path, Path]
P = ParamSpec('P')
T = TypeVar('T')


DEADLINE = time.monotonic() + 100
AGENT = ''
GIVEN: dict[str, str] = {}
OWN = threading.local()
QUESTIONS = threading.RLock()


def compute_once(function: Callable[P, T]) -> Callable[P, T]:
    lock = threading.RLock()
    known: dict[Any, T] = {}

    @functools.wraps(function)
    def _compute(*args: P.args, **kwargs: P.kwargs) -> T:
        key = (args, frozenset(kwargs.items()))

        with lock:
            if key not in known:
                known[key] = function(*args, **kwargs)

            return known[key]

    return _compute


def run(command: list[str], cwd: Path | None = None, stdin: str | None = None, timeout: int = 60, environment: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    remaining = max(1.0, min(timeout, DEADLINE - time.monotonic()))

    return subprocess.run(command, cwd=cwd, input=stdin, stdin=subprocess.DEVNULL if stdin is None else None, env=environment, capture_output=True, encoding='utf-8', errors='replace', timeout=remaining, check=False)


def run_apart(command: list[str], cwd: Path | None = None, stdin: str | None = None, timeout: int = 60, environment: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory(prefix='claude-diagnostics.run.', dir=SCRATCH, ignore_cleanup_errors=True) as folder:
        return run(command, cwd=cwd, stdin=stdin, timeout=timeout, environment={**(environment or os.environ), 'TMPDIR': folder, 'NODE_DISABLE_COMPILE_CACHE': '1'})


@compute_once
def find_locals() -> tuple[str, ...]:
    return tuple(e for e in run(['git', 'rev-parse', '--local-env-vars']).stdout.split() if e not in ('GIT_CONFIG_PARAMETERS', 'GIT_CONFIG_COUNT'))


def scrub_environment(environment: dict[str, str] | None = None) -> dict[str, str]:
    environment = {**os.environ} if environment is None else environment

    return {k: v for k, v in environment.items() if k not in find_locals()} if any(e.startswith('GIT_') for e in environment) else environment


def run_tool(command: list[str], cwd: Path, stdin: str | None = None, timeout: int = 60, environment: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return run_apart(command, cwd=cwd, stdin=stdin, timeout=timeout, environment=scrub_environment(environment))

    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, '', f'timed out after {timeout} s')

    except FileNotFoundError as missing:
        return subprocess.CompletedProcess(command, 127, '', f'`{missing.filename}` is missing')

    except OSError as failure:
        return subprocess.CompletedProcess(command, 126, '', f'`{command[0]}` can\'t start: {failure.strerror}')


def stamp(path: Path) -> str:
    return str(path.stat().st_mtime_ns) if path.exists() else ''


def git(root: Path, *args: str, stdin: str | None = None, environment: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return run(['git', '-C', str(root), *args], stdin=stdin, timeout=300 if args[0] == UNPACK[0] else 60, environment=environment)


def find_upward(directory: Path, names: tuple[str, ...], stop: Path | None = None) -> Path | None:
    for parent in [directory, *directory.parents]:
        if any((parent / name).exists() for name in names):
            return parent

        if parent == stop:
            break

    return None


def find_main(root: Path, common: Path) -> Path:
    settings: dict[str, str] = dict(re.findall(r'^core\.(\w+) (.*)$', git(common, 'config', '--get-regexp', r'^core\.(bare|worktree)$').stdout, re.MULTILINE))

    if settings.get('bare') == 'true':
        return root

    if 'worktree' in settings:
        return (common / settings['worktree']).resolve()

    return common.parent if common.name == '.git' else root


def find_checkout(directory: Path) -> Checkout | None:
    out = git(directory, 'rev-parse', '--show-toplevel', '--path-format=absolute', '--absolute-git-dir', '--git-common-dir')

    if out.returncode != 0:
        return None

    root, folder, common = map(Path, out.stdout.splitlines()[:3])
    main = find_main(root, common) if folder != common else root
    projects = load_projects()
    project = next((e for e in (main, root, common.parent) if e.resolve() in projects), None)

    return (root, main, project) if project is not None else None


def has_commit(root: Path, name: str) -> bool:
    return git(root, 'rev-parse', '--verify', '--quiet', name).returncode == 0


def find_parent(root: Path, amend: bool) -> str:
    merged = amend and has_commit(root, 'HEAD^2')
    out = git(root, 'rev-parse', '--verify', '--quiet', 'HEAD^' if amend and not merged else 'HEAD')

    if out.returncode != 0:
        return git(root, 'hash-object', '-t', 'tree', '/dev/null').stdout.strip()

    return out.stdout.strip()


def find_base(root: Path, commit: str) -> tuple[str, str]:
    head = git(root, 'symbolic-ref', '--quiet', '--short', 'refs/remotes/origin/HEAD').stdout.strip().removeprefix('origin/')
    names = [head] if head != '' else ['main', 'master']
    refs = [e for name in names for e in (f'refs/heads/{name}', f'refs/remotes/origin/{name}') if has_commit(root, e)]
    candidates = [(git(root, 'merge-base', commit, e).stdout.strip(), e) for e in refs]
    candidates = [e for e in candidates if e[0] != '']

    if len(candidates) == 0:
        return git(root, 'rev-parse', commit).stdout.strip(), commit

    best: tuple[str, str] = functools.reduce(lambda x, y: y if x[0] != y[0] and git(root, 'merge-base', '--is-ancestor', x[0], y[0]).returncode == 0 else x, candidates)
    base, ref = best

    return base, ref.removeprefix('refs/heads/').removeprefix('refs/remotes/')


def read_blob(root: Path, commit: str, relpath: str) -> str | None:
    out = git(root, 'show', f'{commit}:{relpath}')

    if out.returncode != 0:
        return None

    return out.stdout


def read_file(path: Path) -> str | None:
    try:
        return path.read_text(encoding='utf-8', errors='replace')

    except OSError:
        return None


def list_changes(root: Path, commit: str, cached: bool, environment: dict[str, str] | None = None) -> list[tuple[str, str, str]]:
    fields = git(root, 'diff', *(['--cached'] if cached else []), '--name-status', '-z', '-M', '--no-ext-diff', commit, environment=environment).stdout.split('\0')
    changes = []
    index = 0

    while index < len(fields) - 1 and fields[index] != '':
        if fields[index][0] in ('R', 'C'):
            changes.append((fields[index][0], fields[index + 1], fields[index + 2]))
            index += 3

            continue

        changes.append((fields[index][0], fields[index + 1], fields[index + 1]))
        index += 2

    return changes


def split_lines(text: str) -> list[str]:
    lines = text.split('\n')

    return lines[:-1] if lines[-1] == '' else lines


def find_changes(before: str | None, after: str, deletions: bool = True) -> set[int] | None:
    if before is None:
        return None

    if before == after:
        return set()

    changes = set()
    matcher = difflib.SequenceMatcher(None, split_lines(before), split_lines(after), autojunk=False)

    for tag, _, _, start, end in matcher.get_opcodes():
        if tag in ('replace', 'insert'):
            changes.update(range(start + 1, end + 1))

        elif tag == 'delete' and deletions:
            changes.add(start + 1)

    return changes


def load_projects() -> list[Path]:
    path = DIAGNOSTICS / 'projects'
    projects: list[Path] = []

    for line in path.read_text(encoding='utf-8').splitlines() if path.exists() else []:
        try:
            projects += [Path(line.strip()).expanduser().resolve()] if line.strip() != '' else []

        except RuntimeError:
            continue

    return projects


def describe_shape(key: str, value: object) -> str:
    if key not in LINTER:
        return f'`{key}` is unknown'

    if not isinstance(value, LINTER[key]):
        return f'`{key}` must be a {LINTER[key].__name__}'

    if key == 'when' and value not in ('edit', 'commit'):
        return '`when` must be `edit` or `commit`'

    return f'`{key}` is empty' if value in ([], '') else ''


@compute_once
def load_linters() -> tuple[dict[str, dict[str, Any]], list[str]]:
    try:
        entries = dict(json.loads(RULEBOOK.read_text(encoding='utf-8'))).get('linters', {})

        if not isinstance(entries, dict):
            raise TypeError('`linters` must hold an entry for each name')

    except (OSError, ValueError, TypeError) as error:
        return {}, [f'The hook can\'t read the linters in `{RULEBOOK}` ({error}), so it runs none of them']

    linters = {}
    problems = []

    for name, rule in entries.items():
        try:
            wrong = [e for e in itertools.starmap(describe_shape, rule.items()) if e != '']

            if len(wrong) > 0:
                raise TypeError(', '.join(wrong))

            pattern = re.compile(rule['pattern']) if len(rule) > 0 else None

            if pattern is not None and not {'line', 'text', *(() if any('$FILENAME' in e for e in rule['command']) else ('file',))} <= set(pattern.groupindex):
                raise TypeError('its `pattern` needs the groups `line`, `text` and, unless `$FILENAME` is in its `command`, `file`')

            linters[name] = {**rule, 'name': name, 'pattern': pattern, 'when': rule.get('when', 'commit') if len(rule) > 0 else ''}

        except (AttributeError, KeyError, TypeError, re.error) as error:
            linters[name] = {'when': ''}
            problems.append(f'`{RULEBOOK}` has a broken linter `{name}` ({error}), so the hook doesn\'t run it')

    return linters, problems


def list_linters(table: dict[str, Any], filetype: str, stages: tuple[str | None, ...]) -> list[str]:
    enabled = table.get('linters') or {}
    names = dict.fromkeys([*enabled.get(filetype, []), *enabled.get('*', [])])

    return [e for e in names if load_linters()[0].get(e, {'when': None})['when'] in stages]


def load_table(session: str, project: Path) -> tuple[dict[str, Any] | None, list[str]]:
    path = DIAGNOSTICS / 'table.json'

    if not path.exists():
        return None, notify_once(session, f'No diagnostics table at `{path}`, run `/sync-languages` to build it')

    table = json.loads(path.read_text(encoding='utf-8'))
    notices = []

    if compute_fingerprint(table) != table['fingerprint']['digest']:
        notices += notify_once(session, 'Neovim or Mason changed since the diagnostics table was built, run `/sync-languages` to rebuild it')

    if 'projects' in table and project.resolve() not in [Path(e) for e in table['projects']]:
        notices += notify_once(session, 'This project hasn\'t been through a sync yet, run `/sync-languages` to compare its formatters with Neovim')

    return table, notices


def save_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{path.name}.{os.getpid()}.{threading.get_ident()}')
    temporary.write_text(text, encoding='utf-8')
    os.replace(temporary, path)


def prune_cache(directory: Path, keep: int) -> None:
    entries = []

    for entry in directory.iterdir():
        try:
            entries.append((entry.stat().st_mtime, entry))

        except FileNotFoundError:
            continue

    for _, entry in sorted(entries, reverse=True)[keep:]:
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)

        else:
            entry.unlink(missing_ok=True)


def clear_leftovers() -> None:
    for folder in [e for place in FOLDERS for e in place.glob('claude-diagnostics.*')]:
        try:
            status = folder.lstat()

        except FileNotFoundError:
            continue

        if not folder.is_symlink() and status.st_uid == os.getuid() and time.time() - status.st_mtime > 3600:
            run(['chmod', '-R', 'u+rwx', str(folder)])
            shutil.rmtree(folder, ignore_errors=True)


def find_notices(session: str, agent: str) -> Path:
    return CACHE / 'sessions' / (f'{session}.json' if agent == '' else f'{session}.{agent.replace("/", "-")}.json')


def load_notices(session: str, agent: str) -> list[str]:
    path = find_notices(session, agent)

    return list(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else []


@compute_once
def recall_notices(session: str, agent: str) -> frozenset[str]:
    return frozenset(load_notices(session, agent))


def list_given() -> dict[str, str]:
    given: dict[str, str] = getattr(OWN, 'given', GIVEN)

    return given


def was_given(session: str, key: str) -> bool:
    agents = [AGENT, ''] if AGENT == 'pre-commit' or key.startswith('ask|') else [AGENT]

    return key in list_given() or any(key in recall_notices(session, e) for e in agents)


def notify_once(session: str, notice: str, key: str | None = None) -> list[str]:
    if was_given(session, key or notice):
        return []

    list_given()[key or notice] = notice

    return [notice]


def notify_files(session: str, topic: str, relpaths: list[str], describe: Callable[[list[str]], str]) -> list[str]:
    fresh = [e for e in relpaths if not was_given(session, f'{topic}|{e}')]
    notices = [describe(fresh)] if len(fresh) > 0 else []
    list_given().update({f'{topic}|{relpath}': notice for relpath in fresh for notice in notices})

    return notices


def keep_notices(session: str, lines: list[str]) -> list[str]:
    said = set(lines)
    shown = {k: v for k, v in GIVEN.items() if v in said}

    if len(shown) == 0:
        return lines

    path = find_notices(session, AGENT)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path.with_name(f'{session}.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        known = dict.fromkeys(load_notices(session, AGENT))
        save_file(path, json.dumps(list(known | dict.fromkeys(shown))))

    prune_cache(path.parent, 200)
    repeated = {v for k, v in shown.items() if k in known}

    return [e for e in lines if e not in repeated]


def compute_fingerprint(table: dict[str, Any]) -> str:
    digest = hashlib.sha256()
    fingerprint = table['fingerprint']
    lock = Path(fingerprint['lock']).expanduser()
    locks = json.loads(lock.read_text(encoding='utf-8')) if lock.exists() else {}

    for name in fingerprint['files']:
        path = Path(name).expanduser()
        digest.update(name.encode() + (path.read_bytes() if path.exists() else b''))

    for name in fingerprint['plugins']:
        digest.update(f'{name}@{locks.get(name, {}).get("commit", "")}'.encode())

    for receipt in sorted(Path(fingerprint['mason']).expanduser().glob('*/mason-receipt.json')):
        package = json.loads(receipt.read_text(encoding='utf-8'))
        digest.update(f'{package["name"]}@{package["source"]["id"]}'.encode())

    return digest.hexdigest()


def locate_results(key: str) -> Path:
    return CACHE / 'findings' / f'{hashlib.sha256(f"{REVISION}|{key}".encode()).hexdigest()}.json'


def save_results(key: str, results: object) -> None:
    save_file(locate_results(key), json.dumps(results))
    prune_cache(locate_results(key).parent, 2000)


def cache_results(key: str, compute: Callable[[], tuple[Any, str, bool]], stale: bool) -> tuple[Any, str]:
    path = locate_results(key)

    if not stale and path.exists():
        return json.loads(path.read_text(encoding='utf-8')), ''

    results, error, reached = compute()

    if error == '' and not stale and not reached:
        save_results(key, results)

    return results, error


def list_ignored(checkout: Path) -> list[str]:
    def _holds_code(relpath: str) -> bool:
        path = checkout / relpath

        if relpath.endswith('/'):
            return path.name not in ('node_modules', '__pycache__') and not any(os.path.exists(path / e) for e in (*VENVS, 'CACHEDIR.TAG', '.git'))

        return path.name.endswith((*PYTHON, *RUST, *WEB)) or path.name in CONFIGURED

    out = git(checkout, 'ls-files', '--others', '--ignored', '--exclude-standard', '--directory', '-z')

    return [e for e in out.stdout.split('\0') if e != '' and _holds_code(e)]


def settle_import(relpath: str, line: str) -> str:
    match = re.match(r'(\s*from\s+)(\.+)([\w.]*)(.*)', line) if relpath.endswith(PYTHON) else None

    if match is None:
        return line

    holders = list(Path(relpath).parents)
    package = '.'.join(e for e in (*holders[min(len(match.group(2)), len(holders)) - 1].parts, match.group(3)) if e != '')

    return f'{match.group(1)}{package} {match.group(4)}'


def read_asks(checkout: Path) -> str:
    plain = ('grep', '-I', '--no-color', '--no-line-number', '--no-column')
    records = [e.partition('\0') for e in git(checkout, *plain, '-z', '-E', ASKS, '--', *ASKERS).stdout.splitlines()]

    return '\n'.join([*[settle_import(relpath, line) for relpath, _, line in records], git(checkout, *plain, '-h', '"', '--', *LISTINGS).stdout])


@compute_once
def find_bracketed(text: str) -> set[str]:
    return set(re.findall(r'^\s*from\s+([\w.]*)\s+import\s*\($', text, re.MULTILINE))


def find_asked(relpath: str, text: str) -> list[tuple[str, tuple[str, ...]]]:
    *above, last = relpath.split('/')
    packages = ['.'.join(above[i:]) for i in range(max(1, len(above)))]

    if not find_bracketed(text).isdisjoint(packages):
        return [('', PYTHON)]

    if last not in text:
        return []

    name = re.escape(last)
    dotted = '|'.join(re.escape(f'{e}.{last}'.removeprefix('.')) for e in [*packages, ''])
    holders = '|'.join(map(re.escape, packages))
    steps = '|'.join([r'\.\.?', '[@~#$][^/"\']*', *map(re.escape, above)])
    quoted = rf'["\'](?:(?:{steps})/)*{name}(?:/([^"\'*?{{]*)|["\'])'
    patterns = [
        (rf'^\s*(?:from|import)\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*(?:{dotted})(?![\w-])()', PYTHON),
        (rf'^\s*from\s+(?:{holders})\s+import\s.*\b{name}\b()', PYTHON),
        (rf'\bmod\s+{name}\s*;()', RUST),
        (rf'(?:include\w*!|\bfolder\b|\bpath\b|"frontendDist").*?{quoted}', WHOLE),
        (quoted, WEB),
    ]

    return list(dict.fromkeys((inner, suffixes) for pattern, suffixes in patterns for inner in re.findall(pattern, text, re.MULTILINE)))


def is_asked(relpath: str, text: str) -> bool:
    path = Path(relpath)
    stem = path.name.removesuffix(path.suffix).removesuffix('.d')
    names = [relpath, str(path.with_name(stem)), *([str(path.parent)] if stem in ('__init__', 'index', 'mod') and len(path.parts) > 1 else [])]

    return path.suffix in TYPED or path.name in CONFIGURED or any(path.name.endswith(suffixes) for name in names for _, suffixes in find_asked(name, text))


def list_inside(folder: Path, suffixes: tuple[str, ...]) -> tuple[list[Path], bool]:
    files: list[Path] = []
    folders = [folder]
    visits = 0

    while len(folders) > 0:
        try:
            entries = sorted(os.scandir(folders.pop(0)), key=lambda x: x.name)

        except OSError:
            continue

        visits += len(entries)
        files += [Path(e.path) for e in entries if e.name.endswith(suffixes) and not e.name.endswith('.map') and os.path.isfile(e.path)]
        folders += [Path(e.path) for e in entries if e.is_dir(follow_symlinks=False) and e.name not in ('node_modules', '__pycache__', '.git')]

        if len(files) > COPIES or visits > VISITS:
            return files[:COPIES], True

    return files, False


def locate_ignored(root: Path) -> Path:
    return CACHE / 'ignored' / f'{hashlib.sha256(str(root).encode()).hexdigest()[:16]}.json'


def survey_ignored(root: Path, main: Path) -> list[str]:
    found: dict[str, str] = {}
    crowded = []
    entries = {checkout: [e for e in list_ignored(checkout) if checkout == root or not (root / e).exists()] for checkout in dict.fromkeys((root, main))}
    text = read_asks(root) if any(len(e) > 0 for e in entries.values()) else ''

    for checkout, relpath in [(k, e) for k, v in entries.items() for e in v]:
        if not relpath.endswith('/'):
            found |= {relpath: str(checkout / relpath)} if is_asked(relpath, text) else {}

            continue

        for inner, suffixes in find_asked(relpath.rstrip('/'), text):
            place = checkout / relpath / inner
            files, cut = list_inside(place if os.path.isdir(place) else checkout / relpath, suffixes)
            found |= {e.relative_to(checkout).as_posix(): str(e) for e in files}
            crowded += [relpath.rstrip('/')] if cut else []

    save_file(locate_ignored(root), json.dumps(dict(itertools.islice(found.items(), COPIES))))
    prune_cache(CACHE / 'ignored', 100)
    named = ', '.join(f'`{e}`' for e in dict.fromkeys(crowded))

    return [f'Git ignores {named}, which this project\'s code uses, and it holds more files than the check copies, so findings about what is in there may be wrong; tell the user'] if len(crowded) > 0 else []


@compute_once
def load_ignored(root: Path, main: Path) -> tuple[dict[str, Path], str]:
    if not locate_ignored(root).is_file():
        survey_ignored(root, main)

    files: dict[str, Path] = {k: Path(v) for k, v in json.loads(locate_ignored(root).read_text(encoding='utf-8')).items() if os.path.isfile(v) and os.access(v, os.R_OK)}
    marks = [[k, stamp(v) if v.stat().st_size > HEAVY else hashlib.sha256(v.read_bytes()).hexdigest()] for k, v in sorted(files.items())]

    return files, hashlib.sha256(json.dumps(marks).encode()).hexdigest() if len(marks) > 0 else ''


def place_ignored(tree: Path, root: Path, main: Path) -> None:
    files, digest = load_ignored(root, main)

    for relpath, source in files.items():
        target = tree / relpath

        if os.path.lexists(target) or any((tree / e).is_symlink() or (tree / e).is_file() for e in Path(relpath).parents):
            continue

        target.parent.mkdir(parents=True, exist_ok=True)

        if source.stat().st_size > HEAVY:
            target.symlink_to(source)

        else:
            shutil.copy2(source, target)

    save_file(tree / '.git' / 'info' / 'ignored', digest)


def link_modules(tree: Path, root: Path, main: Path) -> None:
    for package in sorted(tree.rglob('package.json')):
        relpath = package.parent.relative_to(tree) / 'node_modules'
        checkout = next((e for e in (root, main) if (e / relpath).is_dir()), None)

        if checkout is not None and not (tree / relpath).exists():
            place_modules(checkout / relpath, tree / relpath, find_workspaces(checkout / relpath, tree, checkout))


def find_workspaces(modules: Path, tree: Path, main: Path) -> dict[str, Path]:
    workspaces: dict[str, Path] = {}

    for entry in os.scandir(modules):
        if entry.name.startswith('@') and not entry.is_symlink() and entry.is_dir():
            workspaces |= {f'{entry.name}/{k}': v for k, v in find_workspaces(Path(entry.path), tree, main).items()}

        elif entry.is_symlink():
            target = Path(entry.path).resolve()
            relpath = target.relative_to(main) if target.is_relative_to(main) else None

            if relpath is not None and 'node_modules' not in relpath.parts and (tree / relpath).is_dir():
                workspaces[entry.name] = tree / relpath

    return workspaces


def place_modules(modules: Path, folder: Path, workspaces: dict[str, Path]) -> None:
    if len(workspaces) == 0:
        folder.symlink_to(modules)

        return

    folder.mkdir()

    for entry in os.scandir(modules):
        inner = {k.split('/', 1)[1]: v for k, v in workspaces.items() if k.startswith(f'{entry.name}/')}

        if entry.name in workspaces:
            (folder / entry.name).symlink_to(os.path.relpath(workspaces[entry.name], folder))

        elif len(inner) > 0:
            place_modules(Path(entry.path), folder / entry.name, inner)

        else:
            (folder / entry.name).symlink_to(entry.path)


def find_modules(folder: Path) -> list[Path]:
    modules = folder / 'node_modules'

    if modules.is_symlink():
        return [modules.resolve()]

    targets = [Path(os.readlink(e)) for e in [*modules.glob('*'), *modules.glob('@*/*')] if e.is_symlink()] if modules.is_dir() else []

    return sorted({Path(*e.parts[: len(e.parts) - e.parts[::-1].index('node_modules')]) for e in targets if e.is_absolute() and 'node_modules' in e.parts})


def locate_environment(repository: Path) -> dict[str, str]:
    environment = scrub_environment()

    return {**environment, 'GIT_DIR': str(repository), 'GIT_WORK_TREE': str(repository)} if (repository / 'HEAD').is_file() and not (repository / '.git').exists() else environment


def find_module(parents: tuple[Path, ...], path: str, commit: str, submodule: bool) -> Path | None:
    for parent in parents:
        out = git(parent, 'rev-parse', '--path-format=absolute', '--git-path', f'modules/{path}', environment=locate_environment(parent) if submodule else None) if parent.is_dir() else None
        folder = Path(out.stdout.strip()) if out is not None and out.returncode == 0 and out.stdout.strip().startswith('/') else None

        if folder is not None and (folder / 'HEAD').is_file() and git(folder, 'cat-file', '-e', f'{commit}^{{commit}}', environment=locate_environment(folder)).returncode == 0:
            return folder

    return None


@compute_once
def find_submodules(root: Path, main: Path, commit: str, submodule: bool = False) -> list[tuple[str, str, Path | None]]:
    return read_submodules(root, main, git(root, 'ls-tree', '-r', '-z', commit, environment=locate_environment(root) if submodule else None).stdout, submodule)


def read_submodules(root: Path, main: Path, listing: str, submodule: bool = False) -> list[tuple[str, str, Path | None]]:
    submodules: list[tuple[str, str, Path | None]] = []

    for commit, path in [e.groups() for e in map(GITLINKS.match, listing.split('\0')) if e is not None]:
        working = next((e / path for e in (root, main) if (e / path / '.git').exists() and git(e / path, 'cat-file', '-e', f'{commit}^{{commit}}', environment=scrub_environment()).returncode == 0), None)
        repository = working or find_module((root, main), path, commit, submodule)
        nested = find_submodules(repository, main / path, commit, True) if repository is not None else []
        submodules += [(path, commit, repository), *[(f'{path}/{e}', c, r) for e, c, r in nested]]

    return submodules


def extract_submodules(submodules: list[tuple[str, str, Path | None]], folder: Path) -> str:
    for path, commit, repository in submodules:
        if repository is None:
            continue

        environment = {**locate_environment(repository), 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_INDEX_FILE': str(folder / path / '.index')}

        for args in (['read-tree', commit], [*UNPACK, f'--prefix={folder / path}/']):
            out = git(repository, *args, environment=environment)

            if out.returncode != 0:
                return f'`git {args[0]}` failed for submodule `{path}` at `{commit[:7]}`: {(out.stderr.strip() or out.stdout.strip()).splitlines()[0]}'

        error = make_repository(repository, folder / path, commit, folder / path / '.index', [find_objects(repository, locate_environment(repository))], locate_environment(repository))
        (folder / path / '.index').unlink(missing_ok=True)

        if error != '':
            return error

    return ''


def find_checks(table: dict[str, Any], folder: Path, tree: Path, loose: bool) -> list[str]:
    markers = {'tsc': ('tsconfig.json',), 'cargo': ('Cargo.toml',), 'pyright': (*PROJECTS, *ROOTS), 'ty': (*PROJECTS, *ROOTS)}

    return [name for name, names in markers.items() if name in table['checks'] and (find_upward(folder.parent, names, tree) is not None or (loose and name in ('pyright', 'ty')))]


def list_checks(table: dict[str, Any], filetype: str) -> list[str]:
    entry = table['filetypes'].get(filetype, {})

    return [*entry.get('commit', []), *(['ty'] if 'ty' in entry.get('edit', []) else []), *list_linters(table, filetype, ('edit', 'commit'))]


def find_holder(relpath: str, submodules: list[tuple[str, str, Path | None]]) -> tuple[str, str] | None:
    return max([(path, commit) for path, commit, _ in submodules if relpath.startswith(f'{path}/')], key=lambda e: len(e[0]), default=None)


def find_objects(root: Path, environment: dict[str, str] | None = None) -> str:
    return git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'objects', environment=environment).stdout.strip()


def make_repository(root: Path, folder: Path, head: str, index: Path, objects: list[str], environment: dict[str, str] | None = None) -> str:
    if any(e.startswith('GIT_') for e in os.environ) and len(find_locals()) == 0:
        return '`git rev-parse --local-env-vars` listed nothing, so git in the copy could reach your repository'

    copy = scrub_environment()
    folder.mkdir(parents=True, exist_ok=True)
    out = git(folder, 'init', '--quiet', '--template=', environment={**copy, 'GIT_DEFAULT_REF_FORMAT': 'files', 'GIT_DEFAULT_HASH': 'sha256' if len(head) > 40 else 'sha1'})

    if out.returncode != 0:
        return f'`git init` failed in the copy: {(out.stderr.strip() or out.stdout.strip()).splitlines()[0]}'

    shallow = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'shallow', environment=environment).stdout.strip())
    save_file(folder / '.git' / 'objects' / 'info' / 'alternates', ''.join(f'{e}\n' for e in objects))
    save_file(folder / '.git' / 'packed-refs', git(root, 'for-each-ref', '--format=%(objectname) %(refname)', 'refs/tags', environment=environment).stdout)
    save_file(folder / '.git' / 'info' / 'exclude', '.diagnostics.*\n')
    git(folder, 'config', 'core.fsmonitor', 'false', environment=copy)

    for source, name in ((index, 'index'), (shallow, 'shallow')):
        if source.is_file():
            shutil.copyfile(source, folder / '.git' / name)

    if git(folder, 'cat-file', '-e', f'{head}^{{commit}}', environment=copy).returncode == 0:
        git(folder, 'update-ref', '--no-deref', 'HEAD', head, environment=copy)

    return ''


@compute_once
def fingerprint_tree(folder: Path) -> str:
    out = git(folder, 'ls-files', '--stage', '-z', environment=scrub_environment()) if (folder / '.git').exists() else None

    if out is None or out.returncode != 0:
        return ''

    nested = []

    for path in [e.split('\t', 1)[1] for e in out.stdout.split('\0') if e.startswith('160000 ')]:
        inner = fingerprint_tree(folder / path) if (folder / path / '.git').exists() else 'missing'

        if inner == '':
            return ''

        nested.append(f'{path}:{inner}')

    return hashlib.sha256('\0'.join([out.stdout, read_file(folder / '.git' / 'info' / 'ignored') or '', *nested]).encode()).hexdigest()


def stamp_tool(command: str) -> str:
    return f'{command}|{stamp(Path(shutil.which(command) or command))}'


def name_tree(root: Path, main: Path, commit: str) -> str:
    missing = [path for path, _, repository in find_submodules(root, main, commit) if repository is None]

    return f'{commit}.{hashlib.sha256(json.dumps([REVISION, missing, str(root), load_ignored(root, main)[1]]).encode()).hexdigest()[:8]}'


@compute_once
def build_mirror(area: Path, checkout: Path, main: Path) -> Path:
    others = list(main.parents)

    for level, folder in enumerate(checkout.parents):
        mirror = area / folder.relative_to(folder.anchor)
        mirror.mkdir(parents=True, exist_ok=True)
        child = checkout.relative_to(folder).parts[0]
        wanted = {}

        for source in dict.fromkeys([folder, *others[level : level + 1]]):
            try:
                for entry in os.scandir(source):
                    if entry.name not in (child, '.git'):
                        wanted.setdefault(entry.name, source / entry.name)

            except OSError:
                continue

        for entry in os.scandir(mirror):
            if entry.is_symlink() and entry.name not in wanted:
                Path(entry.path).unlink(missing_ok=True)

        for name, target in wanted.items():
            try:
                (mirror / name).symlink_to(target)

            except FileExistsError:
                if os.readlink(mirror / name) != str(target):
                    link = area.parent / f'.link.{os.getpid()}'
                    link.unlink(missing_ok=True)
                    link.symlink_to(target)
                    link.replace(mirror / name)

    return area / checkout.relative_to(checkout.anchor)


def find_area(tree: Path) -> Path:
    match = AREAS.match(str(tree))

    return Path(match.group(0)) if match is not None else tree


def copy_project(command: str, reference: Path, area: Path, tree: Path) -> str:
    folder = reference.parent
    real = folder.resolve()
    current = area

    if tree.is_relative_to(folder):
        return f'a tsconfig references `{os.path.relpath(folder, tree)}`, a folder that holds this repository, so the hook can\'t copy it to build: ask the user how to check it'

    for part in folder.relative_to(area).parts:
        current = current / part

        if current.is_symlink():
            target = current.resolve()
            current.unlink()
            current.mkdir()

            for entry in os.scandir(target) if current != folder else []:
                (current / entry.name).symlink_to(target / entry.name)

    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(real, folder, symlinks=True, ignore=shutil.ignore_patterns('node_modules', '.git'), dirs_exist_ok=True)

    if (real / 'node_modules').is_dir():
        (folder / 'node_modules').symlink_to(real / 'node_modules')

    options = (read_tsconfig(command, reference) or {'options': {}})['options']
    stray = next((e for e in ('outDir', 'declarationDir', 'outFile') if isinstance(options.get(e), str) and not Path(os.path.realpath(folder / options[e])).is_relative_to(os.path.realpath(folder))), None)

    if stray is not None:
        return f'it would build `{os.path.relpath(folder, tree)}`, a project outside this repository, with its `{stray}` outside its own folder, so building could change files there: ask the user how to check it'

    return ''


def identify_tree(tree: Path) -> str:
    return tree.relative_to(CACHE / 'trees').parts[0] if tree.is_relative_to(CACHE / 'trees') else tree.name


def run_together(task: Callable[[str], Any], names: list[str]) -> Iterator[tuple[str, Any, set[str]]]:
    def _run(name: str) -> tuple[Any, dict[str, str]]:
        OWN.given = {}

        return task(name) if time.monotonic() < DEADLINE else None, OWN.given

    with ThreadPoolExecutor(min(WORKERS, len(os.sched_getaffinity(0)))) as pool:
        for name, (result, given) in zip(names, pool.map(_run, names), strict=True):
            repeated = {v for k, v in given.items() if k in GIVEN}
            GIVEN.update(given | GIVEN)

            yield name, result, repeated


@compute_once
def extract_tree(root: Path, main: Path, commit: str) -> Path:
    container = CACHE / 'trees' / name_tree(root, main, commit)

    if container.exists():
        container.touch()

        return build_mirror(container / 'area', root, main)

    container.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f'.{commit}.', dir=container.parent))

    try:
        copy = build_mirror(staging / 'area', root, main)
        environment = {**os.environ, 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_INDEX_FILE': str(staging / '.index')}

        for args in (['read-tree', commit], [*UNPACK, f'--prefix={copy}/']):
            out = git(root, *args, environment=environment)

            if out.returncode != 0:
                raise ValueError(f'`git {args[0]}` failed for `{commit[:7]}`: {(out.stderr.strip() or out.stdout.strip()).splitlines()[0]}')

        error = extract_submodules(find_submodules(root, main, commit), copy) or make_repository(root, copy, commit, staging / '.index', [find_objects(root)])
        (staging / '.index').unlink(missing_ok=True)

        if error != '':
            raise ValueError(error)

        link_modules(copy, root, main)
        place_ignored(copy, root, main)

        if not container.exists():
            staging.rename(container)

    finally:
        shutil.rmtree(staging, ignore_errors=True)

    prune_cache(container.parent, 8)

    return build_mirror(container / 'area', root, main)


@compute_once
def find_environment(project: Path, target: Path, checkouts: tuple[Path, ...]) -> tuple[Path, str, bool]:
    environment, notice, synced = ask_environment(project, target, None, checkouts)

    if environment is None and target != project:
        borrowed = ask_environment(project, project, None, checkouts)[0]
        environment, notice, synced = ask_environment(project, target, borrowed, checkouts) if borrowed is not None else (None, notice, False)

    if environment is None and (target / 'uv.lock').exists():
        return SYSTEM, f'No usable Python environment for `{target}` ({notice}), so ty and pyright use the system Python `{SYSTEM}` there and their findings never refuse a commit; tell the user', False

    if environment is None:
        return SYSTEM, f'No Python environment for `{target}` ({notice}), so ty and pyright use the system Python `{SYSTEM}` there; if they can\'t resolve an import, ask the user', True

    return environment, notice, synced


def find_project(directory: Path, root: Path) -> Path:
    return find_upward(directory, PROJECTS, root) or find_upward(directory, ROOTS, root) or root


def pick_environment(path: Path, root: Path, main: Path) -> tuple[Path, Path, str, bool]:
    project = find_project(path.parent, root)
    home = find_workspace(project, root)

    return project, *find_environment(main / home.relative_to(root), home, (root, main))


@compute_once
def find_python(environment: Path) -> tuple[Path | None, str]:
    python = environment / 'bin' / 'python'
    own = (sys.version_info.major, sys.version_info.minor)
    out = run([str(python), '-I', '-S', '-c', 'import sys; print(sys.version_info.major, sys.version_info.minor)'], timeout=10) if find_prefix(environment) != SYSTEM and python.is_file() else None
    version = re.fullmatch(r'(\d+) (\d+)\s*', out.stdout) if out is not None and out.returncode == 0 else None
    release = (int(version.group(1)), int(version.group(2))) if version is not None else own

    return (python, f'{release[0]}.{release[1]}') if release > own else (None, f'{own[0]}.{own[1]}')


def find_workspace(project: Path, stop: Path) -> Path:
    home = find_upward(project.parent, ('uv.lock',), stop) if project != stop and not (project / 'uv.lock').exists() else None

    if home is None:
        return project

    try:
        workspace = tomllib.loads((home / 'pyproject.toml').read_text(encoding='utf-8'))['tool']['uv']['workspace']
        members = {e for pattern in workspace.get('members', []) for e in home.glob(pattern)} - {e for pattern in workspace.get('exclude', []) for e in home.glob(pattern)}

    except (OSError, ValueError, KeyError, TypeError, AttributeError, NotImplementedError):
        return project

    return home if project in members else project


def find_sources(environment: Path, checkouts: tuple[Path, ...], skip: str | None) -> list[str]:
    sources = []

    for listing in sorted(environment.glob('lib/python*/site-packages/*.pth')):
        for line in listing.read_text(encoding='utf-8', errors='replace').splitlines():
            path = Path(line.strip())
            checkout = next((e for e in checkouts if path.is_absolute() and path.is_relative_to(e)), None)

            if checkout is None or not (checkouts[0] / path.relative_to(checkout)).is_dir():
                continue

            if skip is None or (find_upward(path, ('pyproject.toml',), checkout) or checkout) != checkout / skip:
                sources.append(path.relative_to(checkout).as_posix())

    return sorted(set(sources))


def find_moved(lines: list[tuple[str, str]], sources: list[str], checkouts: tuple[Path, ...]) -> set[str]:
    def _folder(line: str) -> str:
        match = re.search(r'file://([^\s)]+)', line)
        path = Path(match.group(1)) if match is not None else None

        return next((path.relative_to(e).as_posix() for e in checkouts if path is not None and path.is_relative_to(e)), '')

    removed = {normalize_package(e): _folder(e) for sign, e in lines if sign == '-'}
    added = {normalize_package(e): _folder(e) for sign, e in lines if sign == '+'}

    return {name for name, folder in removed.items() if folder != '' and added.get(name) == folder and any(Path(e).is_relative_to(folder) for e in sources)}


def normalize_package(text: str) -> str:
    return re.sub(r'[-_.]+', '-', re.split(r'[\s=@<>!~;\[(]', text.strip(), maxsplit=1)[0]).lower()


def is_own(line: str, folders: tuple[Path, ...]) -> bool:
    def _read_name(folder: Path) -> str:
        try:
            return normalize_package(str(tomllib.loads((folder / 'pyproject.toml').read_text(encoding='utf-8'))['project']['name']))
        except (OSError, ValueError, KeyError, TypeError):
            return ''

    match = re.search(r'file://([^\s)]+)', line)

    return match is not None and (Path(match.group(1)) in folders or normalize_package(line) in {_read_name(e) for e in folders} - {''})


def find_declared(folder: Path) -> Path | None:
    config, manifest = folder / 'pyrightconfig.json', folder / 'pyproject.toml'
    python = read_setting(folder / 'ty.toml', 'environment.python') or read_setting(manifest, 'tool.ty.environment.python')
    name = read_setting(config, 'venv') or read_setting(manifest, 'tool.pyright.venv')
    base = read_setting(config, 'venvPath') or read_setting(manifest, 'tool.pyright.venvPath') or '.'
    place = folder / Path(str(python or f'{base}/{name}')).expanduser() if python or name else None

    return place if place is None or place.is_dir() else place.parent.parent if place.is_file() else None


def find_inner(folder: Path) -> Path | None:
    places = [e.parent for pattern in ('*/pyvenv.cfg', '*/conda-meta', '.pixi/envs/default/conda-meta') for e in folder.glob(pattern)]

    return min(places, key=lambda x: (str(x) != os.environ.get('VIRTUAL_ENV'), x.name != '.venv', x.name != 'venv', x.name), default=None)


def ask_manager(folder: Path) -> Path | None:
    for marker, command in MANAGERS.items():
        out = run([*command], cwd=folder, environment=scrub_environment()) if (folder / marker).is_file() and shutil.which(command[0]) is not None else None
        place = Path(out.stdout.strip().split('\n')[-1]) if out is not None and out.returncode == 0 and out.stdout.strip() != '' else None

        if place is not None and place.is_absolute() and place.exists():
            return place.parent.parent if place.is_file() else place

    return None


def search_environment(folder: Path, stop: Path) -> Path | None:
    for place in [folder, *folder.parents]:
        environment = (find_declared(place) or find_inner(place) or ask_manager(place)) if place.is_dir() else None

        if environment is not None or place == stop:
            return environment

    return None


def ask_python(folder: Path) -> tuple[Path | None, str]:
    direnv = ['direnv', 'exec', str(folder)] if shutil.which('direnv') is not None and find_upward(folder, ('.envrc',)) is not None else []
    out = run([*direnv, 'python3', '-I', '-c', 'import sys; print(sys.prefix)'], cwd=folder, environment=scrub_environment())
    environment = Path(out.stdout.strip().split('\n')[-1])

    if 'is blocked' in out.stderr:
        return None, f'direnv has not allowed `.envrc` in `{folder}`'

    if out.returncode != 0 or environment in (SYSTEM, Path()):
        return None, 'none in the project, its settings or the session'

    return environment, f'`{folder}` has no Python environment of its own, so ty and pyright use the one `python3` runs in there, `{environment}`; if they can\'t resolve an import, ask the user'


def ask_environment(project: Path, target: Path, borrowed: Path | None, checkouts: tuple[Path, ...]) -> tuple[Path | None, str, bool]:
    if (target / 'uv.lock').exists() and shutil.which('uv') is None:
        return None, 'uv is not installed', False

    if (target / 'uv.lock').exists():
        command = ['uv', 'sync', '--dry-run', '--frozen', '--offline', '--project', str(target)]
        direnv = ['direnv', 'exec', str(project)] if shutil.which('direnv') is not None and borrowed is None else []
        out = run([*direnv, *command], cwd=target, environment={**scrub_environment(), 'UV_PROJECT_ENVIRONMENT': str(borrowed)} if borrowed is not None else scrub_environment())
        message = out.stdout + out.stderr
        match = re.search(r'^Would use project environment at: (.+)$', message, re.MULTILINE)

        if 'is blocked' in message:
            return None, f'direnv has not allowed `.envrc` in `{project}`', False

        if match is None:
            return None, 'uv finds none', False

        environment: Path = (target / match.group(1)).resolve()
        lines = re.findall(r'^ ([-+~]) (.+)$', message, re.MULTILINE)
        moved = find_moved(lines, find_sources(environment, checkouts, None), checkouts)
        drifts = [e for _, e in lines if not is_own(e, (target, project)) and normalize_package(e) not in moved]

        if len(drifts) > 0:
            return environment, f'Environment `{environment}` differs from `uv.lock` of `{target}` ({drifts[0]}), so ty and pyright findings there are reported but never refuse a commit until it matches; tell the user', False

        return environment, '', True

    found = search_environment(target, checkouts[0]) or search_environment(project, checkouts[1])

    if found is not None:
        return found, '', True

    found, notice = ask_python(target)

    return found, notice, found is not None


def match_filetype(table: dict[str, Any], filetype: str) -> str:
    return next((e for e in (filetype, *reversed(filetype.split('.'))) if e in table['filetypes']), filetype)


def inspect_file(table: dict[str, Any], path: Path, filetype: str | None = None) -> Inspection:
    treesitter = table['treesitter']
    skipped = ','.join([k for k, v in table['filetypes'].items() if 'comments' not in v.get('edit', [])] + load_rules()[0])
    command = [table['nvim'], '--clean', '--headless', '-n', '-i', 'NONE', '-l', str(COMMENTS), treesitter['parsers'], treesitter['plugin'], str(path), skipped, filetype or '', json.dumps(table.get('detect') or {})]

    try:
        out = run_apart(command, timeout=30, environment={**os.environ, 'NVIM_LOG_FILE': os.devnull})

    except subprocess.TimeoutExpired as late:
        out = subprocess.CompletedProcess(command, 124, late.stdout.decode('utf-8', 'replace') if isinstance(late.stdout, bytes) else '', f'timed out after {late.timeout:.0f} s')

    head, _, rest = out.stdout.partition('\n')
    reason = (out.stderr.strip() or 'no output').splitlines()[0]

    if not head.startswith('{'):
        raise ValueError(f'Neovim could not inspect `{path}`: {reason}')

    detected = json.loads(head)
    matched = match_filetype(table, detected['filetype'])

    if not rest.startswith('{'):
        return matched, None, [f'Neovim could not read the comments in `{path.name}` ({reason})'], detected.get('configured') or '', detected['filetype']

    data = json.loads(rest)

    return matched, data['comments'], data['problems'], detected.get('configured') or '', detected['filetype']


def clean_text(text: str) -> str:
    return text.removeprefix('\ufeff').replace('\r\n', '\n')


def read_source(table: dict[str, Any], path: Path, before: str | None) -> Source:
    return inspect_file(table, path), clean_text(path.read_text(encoding='utf-8')), clean_text(before) if before is not None else None


def find_entry(table: dict[str, Any], filetype: str) -> dict[str, Any]:
    entry: dict[str, Any] = table['filetypes'].get(filetype, table['filetypes'].get('_', {}))

    return entry


def find_servers(table: dict[str, Any], inspection: Inspection) -> list[str]:
    servers: dict[str, list[str]] = table.get('servers') or {}

    return [*servers.get(inspection[4], []), *servers.get('*', [])] if 'lsp_format' in find_entry(table, inspection[0]) else []


def needs_neovim(table: dict[str, Any], inspection: Inspection, describe: Callable[[str], Formatter | None]) -> bool:
    entry = find_entry(table, inspection[0])

    if 'lookup' in entry or len(find_servers(table, inspection)) == 0:
        return 'lookup' in entry

    spared = entry['lsp_format'] == 'fallback' and any('builtin' in e or shutil.which(e['program']) is not None for e in list_formatters(table, inspection[0], describe))

    return not spared


def find_command(candidates: list[str], directory: Path, root: Path, main: Path) -> str:
    for candidate in candidates:
        if '/' not in candidate or candidate.startswith(('/', '~')):
            return str(Path(candidate).expanduser())

        for start in (directory, main / directory.relative_to(root)):
            found = find_upward(start, (candidate,))

            if found is not None:
                return str(found / candidate)

    return ''


def find_edition(directory: Path) -> str | None:
    for folder in (directory, *directory.parents):
        manifest = folder / 'Cargo.toml'

        if not manifest.is_file():
            continue

        for line in manifest.read_text(encoding='utf-8', errors='replace').split('\n'):
            if re.match(r'^edition *= *\{ *workspace *= *true *\}|^edition\.workspace *= *true', line) is not None:
                break

            match = re.match(r'^edition *= *"(\d+)"', line)

            if match is not None:
                return str(match.group(1))

    return None


def has_key(path: Path, key: str | None) -> bool:
    if key is None or not path.is_file():
        return False

    try:
        data = json.loads(path.read_text(encoding='utf-8'))

    except (OSError, ValueError):
        return False

    return isinstance(data, dict) and key in data and data[key] is not False


def pick_setting(data: dict[str, Any], key: str) -> object:
    found: Any = data

    for part in key.split('.'):
        if not isinstance(found, dict) or part not in found:
            return None

        found = found[part]

    return found


def read_setting(path: Path, key: str) -> object:
    try:
        text = path.read_text(encoding='utf-8')

        return pick_setting(json.loads(text) if path.suffix == '.json' else tomllib.loads(text), key)

    except (OSError, ValueError):
        return None


def has_setting(path: Path, key: str) -> bool:
    if key == '':
        return True

    return has_key(path, key) if path.suffix == '.json' else read_setting(path, key) is not None


@compute_once
def load_isolation() -> tuple[dict[str, dict[str, Any]], str]:
    try:
        recipes = json.loads(RULEBOOK.read_text(encoding='utf-8')).get('isolation', {})

        if not isinstance(recipes, dict) or not all(isinstance(e, dict) and all(isinstance(e.get(k, []), list) for k in ('args', 'settings')) for e in recipes.values()):
            raise TypeError('each formatter in `isolation` must hold `args` and `settings` lists')

    except (OSError, ValueError, TypeError) as error:
        return {}, f'The hook can\'t read the isolation recipes in `{RULEBOOK}` ({error}), so project settings may change the format it checks'

    return {k: {**{e: [str(x) for x in v.get(e, [])] for e in ('args', 'settings')}, 'copy': v.get('copy') is True} for k, v in recipes.items()}, ''


def load_answers() -> tuple[dict[Path, str], str]:
    try:
        answers = json.loads(ANSWERS.read_text(encoding='utf-8')) if ANSWERS.exists() else {}

        if not isinstance(answers, dict) or not all(e in ('neovim', 'config') for e in answers.values()):
            raise TypeError('each project must map to "neovim" or "config"')

    except (OSError, ValueError, TypeError) as error:
        return {}, f'The hook can\'t read `{ANSWERS}` ({error}), so it formats with the user\'s config only in every project'

    return {Path(k).expanduser().resolve(): v for k, v in answers.items()}, ''


def find_settings(path: Path, root: Path) -> list[tuple[str, str]]:
    found = []

    for folder in [path.parent, *path.parent.parents]:
        if not folder.is_relative_to(root):
            break

        for formatter, recipe in sorted(load_isolation()[0].items()):
            for name in recipe.get('settings', []):
                file, _, key = name.partition(':')

                if (folder / file).is_file() and has_setting(folder / file, key):
                    found.append((formatter, f'`{(folder / file).relative_to(root).as_posix()}`'))

    lines = (read_file(path) or '').splitlines()

    return found + ([('', f'the modeline in `{path.name}`')] if any(MODELINE.search(e) for e in [*lines[:5], *lines[-5:]]) else [])


def pick_settings(table: dict[str, Any], inspection: Inspection, settings: list[tuple[str, str]]) -> list[str]:
    formatters = [e for e in find_entry(table, inspection[0]).get('format', []) if 'builtin' not in table['formatters'][e]] + find_servers(table, inspection)

    return list(dict.fromkeys(label for name, label in settings if name in formatters or (name == '' and len(formatters) > 0)))


def find_config(token: str) -> str:
    match = TOKENS.search(token)

    if match is None:
        return token

    own = (Path(os.environ.get('XDG_CONFIG_HOME') or '~/.config').expanduser() if match[1] == 'CONFIG' else Path.home()) / match[2]

    if not own.is_file():
        own = CACHE / 'empty' / own.name
        own.parent.mkdir(parents=True, exist_ok=True)
        own.touch()

    return token[: match.start()] + str(own) + token[match.end() :]


def find_folder(formatter: dict[str, Any], directory: Path) -> Path | None:
    first = [*formatter.get('cwd', []), *([f'package.json:{formatter["package"]}'] if formatter.get('package') else [])]

    for stage in [first, *formatter.get('fallback', [])]:
        for parent in [directory, *directory.parents]:
            if any((parent / e.partition(':')[0]).exists() and has_setting(parent / e.partition(':')[0], e.partition(':')[2]) for e in stage):
                return parent

    return None


def pick_arguments(formatter: dict[str, Any], path: Path, main: Path | None) -> list[str]:
    editorconfig = main is not None and 'editorconfig' in formatter and find_upward(path.parent, ('.editorconfig',)) is not None
    edition = find_edition(path.parent) if 'cargo' in formatter else None
    args: list[str] = formatter['editorconfig'] if editorconfig else formatter['args']

    return [e.replace('$EDITION', edition) for e in formatter['cargo']] if edition is not None else args


def describe_formatter(table: dict[str, Any], name: str, path: Path, root: Path, main: Path | None = None) -> Formatter | None:
    formatter = table['formatters'][name]

    if formatter.get('builtin') is not None:
        return {'name': name, 'builtin': formatter['builtin']}

    folder = find_folder(formatter, path.parent)

    if folder is None and formatter.get('require_cwd'):
        return None

    cwd = folder or root
    target = path.parent / formatter['tmpfile'].replace('$RANDOM', f'{os.getpid()}{abs(hash(path))}').replace('$FILENAME', path.name) if 'tmpfile' in formatter else path
    places = {'$FILENAME': str(target), '$DIRNAME': str(path.parent), '$RELATIVE_FILEPATH': os.path.relpath(target, cwd), '$EXTENSION': target.suffix}
    args = [PLACES.sub(lambda x: places[x[0]], e) for e in pick_arguments(formatter, path, main)]
    program = find_command([e for e in formatter['command'] if main is not None or not e.startswith('node_modules/')], path.parent, root, main or root)
    extra = [find_config(e) for e in load_isolation()[0].get(name, {}).get('args', [])] if main is None else []
    command = [*formatter['shell'], ' '.join([program, *map(shlex.quote, extra), *args])] if 'shell' in formatter else [program, *extra, *args]

    return {'name': name, 'program': program, 'command': command, 'cwd': str(cwd), 'stdin': 'tmpfile' not in formatter, 'filename': str(target), 'exit_codes': formatter.get('exit_codes'), 'env': formatter.get('env')}


def runs_on_copy(table: dict[str, Any], name: str) -> bool:
    return 'tmpfile' in table['formatters'][name] or load_isolation()[0].get(name, {}).get('copy') is True


def describe_own(table: dict[str, Any], relpath: str, root: Path, copy: Path, name: str) -> Formatter | None:
    folder = copy if runs_on_copy(table, name) else root

    return describe_formatter(table, name, folder / relpath, folder)


def list_formatters(table: dict[str, Any], filetype: str, describe: Callable[[str], Formatter | None]) -> list[Formatter]:
    entry = find_entry(table, filetype)
    names = [e for e in entry.get('format', []) if not {'inside', 'condition'} & table['formatters'][e].keys()]
    formatters = [e for e in map(describe, names) if e is not None]

    if entry.get('first'):
        return [e for e in formatters if 'builtin' in e or shutil.which(e['program']) is not None][:1] or formatters[:1]

    return formatters


def find_unknown(formatters: list[Formatter], source: str) -> str | None:
    for spec in formatters if any('fetch' in e for e in formatters[1:]) else []:
        if 'missing' in spec or time.monotonic() > DEADLINE:
            return None

        if 'fetch' in spec and source not in spec['known']:
            return source

        try:
            source, error, kept = format_source(spec, source)

        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None

        if error != '' and not kept:
            return None

    return None


def fetch_results(table: dict[str, Any], place: Path, files: dict[str, Source], shielded: list[Path], own: bool, plans: dict[str, list[Formatter]], relpath: str, text: str) -> None:
    unknown = {k: find_unknown(v, files[k][1]) for k, v in plans.items() if k != relpath} | {relpath: text}
    texts = {k: v for k, v in unknown.items() if v is not None}
    found, failure = resolve_formatters(table, place, {k: (files[k][0], v, None) for k, v in texts.items()}, shielded, own)

    for path, missing in texts.items():
        results = {e['name']: e['known'] for e in found.get(path, []) if 'known' in e}

        for spec in [e for e in plans[path] if 'fetch' in e]:
            spec['known'].setdefault(missing, results.get(spec['name'], {}).get(missing, (missing, failure or 'Neovim didn\'t run it', False)))


def prepare_formatters(table: dict[str, Any], place: Path, files: dict[str, Source], shielded: list[Path], own: bool, plans: dict[str, list[Formatter]], scratch: Path) -> None:
    scratch.mkdir(exist_ok=True)

    for relpath, formatters in plans.items():
        for spec in formatters:
            if 'known' in spec:
                spec['fetch'] = functools.partial(fetch_results, table, place, files, shielded, own, plans, relpath)

            if spec.get('stdin') is False:
                steps = ['cd "$0"', f'echo {shlex.quote(READY)} >&2', 'exec "$@"']
                spec['sandbox'] = [*enclose(shield_folders(shielded, scratch), steps, scratch, [str(scratch), *AREAS.findall(str(place))]), spec['cwd']]


@compute_once
def can_mount() -> bool:
    return run(['unshare', '-Urm', 'mount', '-t', 'tmpfs', 'tmpfs', str(SCRATCH)]).returncode == 0


def enclose(mounts: list[str], steps: list[str], scratch: Path, writable: list[str], offline: bool = False) -> list[str]:
    folders = {e: shlex.quote(str(scratch / e)) for e in ('tmp', 'run', 'state', 'cache')}
    steps = [f'mkdir -p {" ".join(folders.values())}', f'export TMPDIR={folders["tmp"]}', *steps]

    if can_mount():
        command = [*NAMESPACES, *(['-n'] if offline else []), 'sh', '-c', ' && '.join([f'mount -t tmpfs tmpfs {shlex.quote(str(scratch))}', *mounts, *steps])]

    else:
        homes = f'export XDG_RUNTIME_DIR={folders["run"]} XDG_STATE_HOME={folders["state"]} XDG_CACHE_HOME={folders["cache"]}'
        command = [sys.executable, str(CONFINER), *(['--offline'] if offline else []), *writable, '--', 'sh', '-c', ' && '.join([homes, *steps])]

    return ['setpriv', '--pdeathsig', 'KILL', *command]


def shield_folders(folders: list[Path], scratch: Path) -> list[str]:
    found = {e.resolve() for e in folders if e.is_dir()}
    mounts: list[str] = []

    for index, folder in enumerate(sorted(e for e in found if not any(e.is_relative_to(x) for x in found - {e}))):
        place, lower, upper, work = (shlex.quote(str(e)) for e in (folder, *[scratch / f'{e}{index}' for e in ('lower', 'upper', 'work')]))
        layer = f'mkdir {lower} {upper} {work} && mount --bind {place} {lower} && mount -t overlay overlay -o lowerdir={lower},upperdir={upper},workdir={work} {place}'
        mounts.append(f'{{ {{ {layer}; }} 2> /dev/null || mount -o rbind,ro=recursive {place} {place}; }}')

    return mounts


def resolve_formatters(table: dict[str, Any], place: Path, files: dict[str, Source], shielded: list[Path], own: bool = False) -> tuple[dict[str, list[Formatter]], str]:
    if len(files) == 0:
        return {}, ''

    config = Path(os.environ.get('XDG_CONFIG_HOME') or '~/.config').expanduser() / 'nvim'
    data = Path(os.environ.get('XDG_DATA_HOME') or '~/.local/share').expanduser() / 'nvim'
    sandbox = Path(tempfile.mkdtemp(prefix='claude-diagnostics.resolve.', dir=SCRATCH))
    requests: list[dict[str, Any]] = []

    for relpath, (inspection, source, before) in files.items():
        requests.append({'path': str(place / relpath), 'filetype': inspection[4], 'servers': find_servers(table, inspection), 'texts': [e for e in (source, before, '') if e is not None]})

    try:
        scratch = sandbox / 'scratch'
        scratch.mkdir()
        layers = shlex.quote(f'lowerdir={data},upperdir={scratch / "upper"},workdir={scratch / "work"}')
        mounts = [f'mkdir {shlex.quote(str(scratch / "upper"))} {shlex.quote(str(scratch / "work"))}', f'mount -t overlay overlay -o {layers} {shlex.quote(str(data))}', *shield_folders([*shielded, *load_projects()], scratch)]
        steps = [f'mkdir -p {shlex.quote(str(scratch / "config" / "nvim"))}', f'cp -RP {shlex.quote(f"{config}/.")} {shlex.quote(str(scratch / "config" / "nvim"))}', f'cd {shlex.quote(str(place))}']
        steps.append(f'exec {shlex.quote(table["nvim"])} --headless -i NONE -n --cmd {shlex.quote("set modeline")} {shlex.quote(f"+luafile {STARTER}")}')
        environment = {k: v for k, v in os.environ.items() if k not in ('TMUX', 'TMUX_PANE')} | {'START_SCRIPT': str(RESOLVER)}
        environment |= {'RESOLVE_REQUEST': str(sandbox / 'request.json'), 'RESOLVE_OUTPUT': str(sandbox / 'resolved.json')}
        environment |= dict.fromkeys(('http_proxy', 'https_proxy', 'all_proxy'), NOWHERE)
        environment |= {'XDG_CONFIG_HOME': str(scratch / 'config'), 'XDG_STATE_HOME': str(scratch / 'state'), 'XDG_CACHE_HOME': str(scratch / 'cache'), 'XDG_RUNTIME_DIR': str(scratch / 'run')}
        save_file(sandbox / 'request.json', json.dumps({'own': own, 'files': requests}))
        out = run_tool(enclose(mounts, steps, scratch, [str(sandbox), *AREAS.findall(str(place))], True), sandbox, timeout=60 + len(files), environment=environment)
        resolved: list[list[Formatter]] | None = json.loads(read_file(sandbox / 'resolved.json') or 'null')

        if resolved is not None:
            for request, formatters in zip(requests, resolved, strict=True):
                for spec in [e for e in formatters if 'results' in e]:
                    spec['known'] = {text: (formatted, pick_reason(AREAS.sub('', error)) if error != '' else '', kept) for text, (formatted, error, kept) in zip(request['texts'], spec.pop('results'), strict=False)}

            return {relpath: list(formatters) for relpath, formatters in zip(files, resolved, strict=True)}, ''

        lines = (out.stderr.strip() or out.stdout.strip() or f'exit code {out.returncode}').split('\n')

        return {}, next(e for e in reversed(lines) if e.strip() not in ('', 'stack traceback:') and not e[0].isspace())

    except OSError as error:
        return {}, f'{type(error).__name__}: {error}'

    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def stage_files(root: Path, main: Path, tree: Path, relpaths: list[str], staging: Path, hidden: list[str]) -> Path:
    copy = build_mirror(staging / 'area', root, main)
    folders = {e for relpath in relpaths for e in Path(relpath).parents}
    settings = {folder / file for folder in folders for file, _, key in (e.partition(':') for e in hidden) if (tree / folder / file).is_file() and has_setting(tree / folder / file, key)}
    opened = {*folders, *[e for file in settings for e in file.parents]}
    left = {*map(Path, relpaths), *settings, *opened}

    for folder in sorted(opened):
        (copy / folder).mkdir(parents=True, exist_ok=True)

        for entry in os.scandir(tree / folder):
            if entry.name != '.git' and folder / entry.name not in left:
                (copy / folder / entry.name).symlink_to(tree / folder / entry.name)

    for relpath in relpaths:
        if Path(relpath) not in settings:
            shutil.copy2(tree / relpath, copy / relpath)

    (copy / '.git').mkdir(exist_ok=True)

    return copy


def pick_reason(text: str) -> str:
    lines = [e.strip() for e in text.split('\n') if e.strip() != '']

    return ' '.join(lines[:2] if lines[0].endswith(':') else lines[:1])


def format_source(spec: Formatter, source: str) -> Result:
    known: dict[str, Result] = spec.setdefault('known', {})

    if source not in known and 'fetch' in spec:
        with QUESTIONS:
            if source not in known:
                spec['fetch'](source)

    if source not in known:
        known[source] = run_formatter(spec, source)

    return known[source]


def run_formatter(spec: Formatter, source: str) -> Result:
    if 'builtin' in spec and spec['name'] == 'trim_whitespace':
        return '\n'.join(re.sub(r'[ \t\v\f\r]+$', '', e) for e in source.split('\n')), '', False

    if 'builtin' in spec and spec['name'] == 'trim_newlines':
        return source.rstrip('\n') + '\n' if source.strip('\n') != '' else '', '', False

    path = Path(spec['filename'])
    environment = {**os.environ, **{k: str(v) for k, v in spec['env'].items()}} if spec.get('env') else None

    if spec['stdin']:
        out = run_apart(spec['command'], cwd=Path(spec['cwd']), stdin=source, environment=environment)
        formatted, started, message = out.stdout, READY, out.stderr

    else:
        program = spec['command'][0]

        if shutil.which(os.path.join(spec['cwd'], program) if '/' in program else program, path=(environment or os.environ).get('PATH')) is None:
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), program)

        try:
            save_file(path, source)
            out = run_apart([*spec['sandbox'], *spec['command']], environment=environment)
            _, started, message = out.stderr.rpartition(f'{READY}\n')
            formatted = read_file(path) or ''

        finally:
            path.unlink(missing_ok=True)

    if started == '' or out.returncode not in (spec.get('exit_codes') or [0]):
        return source, pick_reason(message.strip() or out.stdout.strip() or f'exit code {out.returncode}').replace(str(path), path.name), False

    return formatted, '', False


def describe_place(place: str | Path | None, root: Path, fallback: str) -> str:
    if place is None:
        return fallback

    folder = Path(place)

    return f'`{folder.relative_to(root).as_posix()}`' if folder.is_relative_to(root) else f'`{folder}`'


def describe_probe(table: dict[str, Any], probe: dict[str, Any]) -> str:
    path, project = Path(probe['path']), Path(probe['project'])

    if 'error' in probe:
        return f'Neovim could not build its command ({probe["error"]})'

    formatter = table['formatters'][probe['formatter']]
    command = find_command(formatter['command'], path.parent, project, project)
    args = pick_arguments(formatter, path, project)
    runs = describe_formatter(table, probe['formatter'], path, project, project) is not None and shutil.which(command) is not None

    if 'skipped' in probe:
        return f'Neovim skips it ({probe["skipped"]}), the hook runs it' if runs and 'condition' not in formatter else ''

    if probe['command'] != command:
        return f'Neovim runs `{probe["command"]}`, the hook ' + (f'`{command}`' if command != '' else 'finds none')

    if not runs:
        return 'Neovim runs it, the hook skips it'

    if probe['args'] != args:
        return f'Neovim passes `{shlex.join(probe["args"])}`, the hook `{shlex.join(args)}`'

    folder = find_folder(formatter, path.parent)

    if Path(probe.get('cwd') or project) != (folder or project):
        return f'Neovim runs it from {describe_place(probe.get("cwd"), project, "its own working folder")}, the hook from {describe_place(folder, project, "the repository root")}'

    return ''


def compare_probes(inspected: dict[str, Any]) -> list[str]:
    folders = {}
    differences = {}

    for probe in inspected.get('probes', []):
        folder = Path(probe['path']).parent.relative_to(probe['project']).as_posix()
        folders.setdefault(probe['project'], set()).add(folder)
        difference = describe_probe(inspected['table'], probe)

        if difference != '':
            differences.setdefault((probe['project'], probe['formatter'], difference), []).append(folder)

    lines = [f'Compared the formatters of {len(folders.get(e, []))} folder{"s" if len(folders.get(e, [])) != 1 else ""} in `{e}` with Neovim' for e in inspected['table'].get('projects', [])]

    for (project, name, difference), places in sorted(differences.items()):
        shown = ', '.join(f'`{e}`' for e in sorted(places)[:3]) + (f' and {len(places) - 3} more' if len(places) > 3 else '')
        lines.append(f'Formatter `{name}` differs from Neovim in {shown} of `{project}`: {difference}')

    return lines if len(inspected['table'].get('projects', [])) > 0 else [f'No project is listed in `{DIAGNOSTICS / "projects"}`, so nothing was compared and the hook checks nothing: ask the user which projects to list, then build the table again']


def find_hunks(source: str, formatted: str) -> list[tuple[int, int, list[str]]]:
    lines, expected = split_lines(source), split_lines(formatted)
    matcher = difflib.SequenceMatcher(None, lines, expected, autojunk=False)
    hunks: list[tuple[int, int, list[str]]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'replace' and i2 - i1 == j2 - j1:
            hunks += [(i1 + n + 1, i1 + n + 1, [expected[j1 + n]]) for n in range(i2 - i1)]

        elif tag != 'equal':
            hunks.append((i1 + 1, i2, expected[j1:j2]))

    if len(hunks) == 0 and source != formatted:
        return [(len(lines), len(lines), [*lines[-1:], '(with a single newline at the end of the file)'])]

    return hunks


def describe_hunk(name: str, start: int, end: int, expected: list[str]) -> Finding:
    span = f'line {start}' if start >= end else f'lines {start}-{end}'
    shown = [f'    | {e}' for e in expected[:8]] + ([f'    | ... {len(expected) - 8} more lines'] if len(expected) > 8 else [])

    if len(expected) == 0:
        return start, name, f'remove {span}'

    if end < start and all(e.strip() == '' for e in expected):
        return start, name, f'insert {len(expected)} blank line{"s" if len(expected) > 1 else ""} before line {start}'

    if end < start:
        return start, name, '\n'.join([f'insert before line {start}:', *shown])

    return start, name, '\n'.join([f'{span} should read:', *shown])


def sign_hunks(source: str, hunks: list[tuple[int, int, list[str]]]) -> list[tuple[tuple[str, ...], tuple[str, ...], str]]:
    lines = split_lines(source)

    return [(tuple(lines[start - 1 : end]), tuple(expected), lines[start - 1] if end < start <= len(lines) else '') for start, end, expected in hunks]


def check_format(spec: Formatter, label: str, source: str, before: str | None, scope: set[int] | None) -> tuple[list[Finding], bool, str]:
    if 'missing' in spec:
        return [], False, f'Formatter `{spec["name"]}` is missing ({spec["missing"]}), so formatting is not checked'

    try:
        return compare_format(spec, label, source, before, scope)

    except FileNotFoundError as missing:
        return [], False, f'Formatter `{spec["name"]}` is missing (`{missing.filename}`), so formatting is not checked'

    except subprocess.TimeoutExpired:
        return [], False, f'Formatter `{spec["name"]}` timed out on `{label}`, so its formatting is not checked'


def keep_text(source: str, formatted: str) -> str:
    return formatted if formatted.strip() != '' or source.strip() == '' else source


def compare_format(spec: Formatter, label: str, source: str, before: str | None, scope: set[int] | None) -> tuple[list[Finding], bool, str]:
    def _touched(hunk: tuple[int, int, list[str]]) -> bool:
        return scope is None or any(n in scope for n in range(hunk[0], max(hunk[0], hunk[1]) + 1))

    name = spec['name']
    formatted, error, kept = format_source(spec, source)
    failing = error != '' and (before is None or format_source(spec, before)[1] == '')

    if error != '' and not kept:
        broken = format_source(spec, '')[1]

        if broken != '':
            return [], False, f'Formatter `{name}` fails even on an empty file ({broken}), so formatting is not checked'

        return [(1, name, f'failed: {error}')] if failing else [], False, ''

    hunks = find_hunks(source, keep_text(source, formatted))
    notice = f'Formatter `{name}` leaves a part of `{label}` alone because it fails there ({error}): fix it if the text is wrong, and leave it if it is meant that way' if failing else ''

    if len(hunks) == 0 or before is None:
        return [describe_hunk(name, *e) for e in hunks], False, notice

    previous, failure, partial = format_source(spec, before)

    if failure != '' and not partial:
        return [describe_hunk(name, *e) for e in hunks if _touched(e)], True, notice

    olds = sign_hunks(before, find_hunks(before, keep_text(before, previous)))
    remains = Counter(sign_hunks(source, hunks)) - Counter(olds)
    picked = []

    for hunk, signature in sorted(zip(hunks, sign_hunks(source, hunks)), key=lambda x: (not _touched(x[0]), x[0][0])):
        if remains[signature] > 0 and (len(olds) == 0 or _touched(hunk)):
            remains[signature] -= 1
            picked.append(hunk)

    return [describe_hunk(name, *e) for e in sorted(picked)], len(olds) > 0, notice


def find_failure(out: subprocess.CompletedProcess[str]) -> str:
    if out.returncode == 0 or (out.returncode == 1 and out.stdout.strip() != ''):
        return ''

    return (out.stderr.strip() or out.stdout.strip() or f'exit code {out.returncode}').split('\n')[0]


def normalize_message(text: str) -> str:
    return re.sub(r':\d+:\d+', ':N', re.sub(r'\b(lines?) \d+(-\d+)?', r'\1 N', text))


def pick_new(findings: list[Finding], bases: list[Finding], scope: set[int] | None, before: str | None, after: str) -> list[Finding]:
    def _sign(finding: Finding, lines: list[str]) -> tuple[str, str, str]:
        line, source, text = finding

        return source, normalize_message(text), ''.join(lines[line - 1].split()) if 0 < line <= len(lines) else ''

    olds, news = split_lines(before or ''), split_lines(after)
    remains = Counter(_sign(e, news) for e in findings) - Counter(_sign(e, olds) for e in bases)
    picked = []

    for finding in sorted(findings, key=lambda x: (scope is not None and x[0] not in scope, x[0])):
        if remains[_sign(finding, news)] > 0:
            remains[_sign(finding, news)] -= 1
            picked.append(finding)

    return sorted(picked)


def compare_findings(session: str, name: str, results: tuple[list[Finding], str], bases: tuple[list[Finding], str], scope: set[int] | None, before: str | None, after: str) -> tuple[list[Finding], list[str]]:
    error = results[1] or bases[1]

    if error != '':
        return [], notify_once(session, f'`{name}` failed, so its findings are missing: {error}')

    return pick_new(results[0], bases[0], scope, before, after), []


def run_ruff(check: dict[str, Any], path: Path, source: str, root: Path) -> tuple[list[Finding], str]:
    cwd = find_upward(path.parent, ('pyproject.toml', 'ruff.toml', '.ruff.toml')) or root
    out = run_tool([check['command'], 'check', '--no-cache', '--force-exclude', *check.get('args', []), '--output-format', 'json', '--stdin-filename', str(path), '-'], cwd, stdin=source)

    if find_failure(out) != '':
        return [], find_failure(out)

    return [(e['location']['row'], f'ruff {e["code"] or "syntax"}', e['message']) for e in json.loads(out.stdout or '[]')], ''


def strip_tree(text: str, tree: Path) -> str:
    return AREAS.sub('', text.replace(f'{tree}/', '').replace(str(tree), '.'))


def reach_outside(paths: list[Path], roots: list[Path]) -> bool:
    folders = [*roots, *(e.resolve() for e in roots)]

    return any(not any(path.is_relative_to(e) for e in folders) and not any(path.resolve().is_relative_to(e) for e in folders) for path in paths)


@compute_once
def find_prefix(environment: Path) -> Path:
    try:
        home = re.search(r'^home\s*=\s*(.+)$', (environment / 'pyvenv.cfg').read_text(encoding='utf-8'), re.MULTILINE)

    except OSError:
        home = None

    return Path(home.group(1).strip()).parent if home is not None else environment


@compute_once
def reach_environment(environment: Path, checkouts: tuple[Path, ...]) -> bool:
    paths = [Path(e.strip()) for listing in environment.glob('lib/python*/site-packages/*.pth') for e in listing.read_text(encoding='utf-8', errors='replace').splitlines()]

    return reach_outside([e for e in paths if e.is_absolute()], [*checkouts, environment])


def reach_ty(logs: str, roots: list[Path]) -> bool:
    paths = [Path(e or f or g) for e, f, g in re.findall(r'Adding [\w-]+ search[- ]path `([^`]+)`|Found project at \'([^\']+)\'|Adding editable installation to module resolution path (\S+)', logs)]

    return 'first-party search path' not in logs or reach_outside(paths, roots)


def move_line(line: str, checkouts: tuple[Path, ...], tree: Path) -> str | None:
    path = Path(line.strip())
    checkout = next((e for e in checkouts if path.is_absolute() and path.is_relative_to(e)), None)

    if checkout is None:
        return line

    return str(tree / path.relative_to(checkout)) if (tree / path.relative_to(checkout)).is_dir() else None


def link_environment(source: Path, destination: Path, mirrored: set[Path], changed: dict[Path, list[str]]) -> None:
    destination.mkdir()

    for entry in os.scandir(source):
        path, target = Path(entry.path), destination / entry.name

        if path in changed:
            save_file(target, ''.join(f'{e}\n' for e in changed[path]))

        elif path in mirrored and not entry.is_symlink():
            link_environment(path, target, mirrored, changed)

        elif entry.is_symlink() and not os.path.isabs(os.readlink(path)):
            target.symlink_to(os.readlink(path))

        else:
            target.symlink_to(path)


def shadow_environment(environment: Path, checkouts: tuple[Path, ...], tree: Path) -> Path:
    area = AREAS.match(str(tree))
    listings = {e: e.read_text(encoding='utf-8', errors='replace').splitlines() for e in environment.glob('lib/python*/site-packages/*.pth')}
    moved = {e: [move_line(line, checkouts, tree) for line in lines] for e, lines in listings.items()}
    changed = {e: [line for line in lines if line is not None] for e, lines in moved.items() if lines != listings[e]}

    if area is None or len(changed) == 0 or not (environment / 'pyvenv.cfg').is_file():
        return environment

    shadow = Path(area.group(0)).with_name('environment')

    if not shadow.is_dir():
        staging = Path(tempfile.mkdtemp(prefix='.environment.', dir=shadow.parent))
        link_environment(environment, staging / 'environment', {environment / 'bin', *(e for path in changed for e in path.parents if e.is_relative_to(environment) and e != environment)}, changed)

        try:
            (staging / 'environment').rename(shadow)

        except OSError:
            pass

        shutil.rmtree(staging, ignore_errors=True)

    return shadow


def run_ty(check: dict[str, Any], environment: Path, tree: Path, project: Path, target: Path, sources: list[Path]) -> tuple[list[Finding], str, bool]:
    paths = [e for path in sources for e in ('--extra-search-path', str(path))]
    out = run_tool([check['command'], 'check', '-vv', '--python', str(environment), '--project', str(project), *paths, '--output-format', 'gitlab', '--no-progress', str(target)], project, timeout=120)
    reached = reach_ty(out.stderr, [project, *sources, environment, find_prefix(environment)])
    out.stderr = LOGS.sub('', out.stderr)

    if find_failure(out) != '':
        return [], find_failure(out), reached

    return [(e['location']['positions']['begin']['line'], f'ty {e["check_name"]}', strip_tree(e['description'].removeprefix(f'{e["check_name"]}: '), tree)) for e in json.loads(out.stdout or '[]')], '', reached


def run_ty_project(check: dict[str, Any], environment: Path, tree: Path, project: Path, relpaths: list[str], sources: list[Path]) -> tuple[dict[str, list[Finding]], str, bool]:
    paths = [e for path in sources for e in ('--extra-search-path', str(path))]
    out = run_tool([check['command'], 'check', '-vv', '--python', str(environment), '--project', str(project), *paths, '--output-format', 'gitlab', '--no-progress', *relpaths], project, timeout=120)
    reached = reach_ty(out.stderr, [project, *sources, environment, find_prefix(environment)])
    out.stderr = LOGS.sub('', out.stderr)

    if find_failure(out) != '':
        return {}, find_failure(out), reached

    findings = {}

    for diagnostic in json.loads(out.stdout or '[]'):
        path = Path(diagnostic['location']['path'])

        if not path.is_absolute() or path.is_relative_to(project):
            relpath = path.relative_to(project).as_posix() if path.is_absolute() else path.as_posix()
            findings.setdefault(relpath, []).append((diagnostic['location']['positions']['begin']['line'], f'ty {diagnostic["check_name"]}', strip_tree(diagnostic['description'].removeprefix(f'{diagnostic["check_name"]}: '), tree)))

    return findings, '', reached


def narrows_pyright(project: Path) -> bool:
    folders = (project, *project.parents)
    config = next((e / name for name in ('pyrightconfig.json', 'pyproject.toml') for e in folders if (e / name).is_file()), None)

    if config is None:
        return False

    try:
        text = config.read_text(encoding='utf-8')
        settings = json.loads(text) if config.suffix == '.json' else tomllib.loads(text).get('tool', {}).get('pyright', {})

    except (OSError, ValueError, AttributeError):
        return True

    return config.parent != project or any(e in settings for e in ('include', 'exclude', 'extends'))


@compute_once
def list_files(project: Path) -> list[str] | None:
    files = []

    if narrows_pyright(project):
        return None

    for folder, names, entries in os.walk(project):
        place = Path(folder)

        if any((place / e).exists() for e in VENVS):
            names.clear()

            continue

        names[:] = [e for e in names if UNLISTED.match(e) is None]
        files += [(place / e).relative_to(project).as_posix() for e in entries if e.endswith(('.py', '.pyi')) and UNLISTED.match(e) is None and (place / e).is_file()]

        if any((place / e).is_symlink() for e in names):
            return None

    return sorted(files)


def run_pyright(check: dict[str, Any], environment: Path, tree: Path, project: Path, parts: list[list[str]], sources: list[Path]) -> tuple[dict[str, list[Finding]], str, bool]:
    python = environment / 'bin' / 'python3'

    if len(sources) > 0:
        python = project / '.diagnostics.python'
        save_file(python, f'#!/bin/sh\nPYTHONPATH={shlex.quote(os.pathsep.join(map(str, sources)))}${{PYTHONPATH:+:$PYTHONPATH}} exec {shlex.quote(str(environment / "bin" / "python3"))} "$@"\n')
        python.chmod(0o755)

    def _run_part(relpaths: list[str]) -> subprocess.CompletedProcess[str]:
        return run_tool([check['command'], '--outputjson', '--pythonpath', str(python), *relpaths], project, timeout=240)

    with ThreadPoolExecutor(len(parts)) as pool:
        outs = list(pool.map(_run_part, parts))

    failure = next((find_failure(e) for e in outs if find_failure(e) != ''), '')

    if failure != '':
        return {}, failure, True

    findings = {}

    for diagnostic in [e for out in outs for e in json.loads(out.stdout or '{}').get('generalDiagnostics', [])]:
        if diagnostic['severity'] in ('error', 'warning') and Path(diagnostic['file']).is_relative_to(project):
            relpath = Path(diagnostic['file']).relative_to(project).as_posix()
            findings.setdefault(relpath, []).append((diagnostic['range']['start']['line'] + 1, f'pyright {diagnostic.get("rule", diagnostic["severity"])}', strip_tree(diagnostic['message'], tree)))

    return findings, '', probe_pyright(check, python, project, [project, *sources, environment, find_prefix(environment)])


def probe_pyright(check: dict[str, Any], python: Path, project: Path, roots: list[Path]) -> bool:
    with tempfile.TemporaryDirectory(prefix='claude-diagnostics.probe.', dir=SCRATCH) as folder:
        (Path(folder) / 'probe.py').touch()
        out = run_tool([check['command'], '--verbose', '--pythonpath', str(python), str(Path(folder) / 'probe.py')], project, timeout=60)

    paths = [Path(e or f) for e, f in re.findall(r'^Loading (?:pyproject\.toml|configuration) file at (.+)$|^ {4}(/.*?)(?:/\.\.\.)?$', out.stdout, re.MULTILINE)]
    bundled = [Path(*e.parts[: e.parts.index('typeshed-fallback') + 1]) for e in paths if 'typeshed-fallback' in e.parts]

    return 'Search paths:' not in out.stdout or reach_outside(paths, [*roots, *bundled])


def find_stop(text: str, tree: Path, folder: Path) -> str:
    for location, line, code, message in STOPS.findall(text):
        missing = re.match(r"(?:Cannot read file|File) '(.+?)'", message) if code in ('TS5083', 'TS6053') else None

        if missing is not None:
            return f'it can\'t read `{os.path.relpath(missing.group(1), tree) if os.path.isabs(missing.group(1)) else missing.group(1)}`'

        if location == '' or (code not in ('TS5023', 'TS5024') and not code.startswith('TS1')):
            return (f'`{Path(os.path.normpath(folder / location)).as_posix()}` line {line}: ' if location != '' else '') + f'tsc {code} {strip_tree(message, tree)}'

    return ''


def find_syntax(command: str, tree: Path, config: Path, results: dict[str, list[Finding]]) -> str:
    sources = [e[1] for relpath, found in results.items() if not relpath.endswith('.json') for e in found]

    if len(sources) == 0 or not all(re.fullmatch(r'tsc TS1\d{3}', e) for e in sources):
        return ''

    out = run_tool([command, '--noEmit', '--noCheck', '--pretty', 'false', '-p', str(tree / config)], tree / config.parent, timeout=240)
    match = re.search(r'^(.+?)\(\d+,\d+\): error TS\d+:', out.stdout, re.MULTILINE)

    return Path(os.path.normpath(config.parent / match.group(1))).as_posix() if match is not None and not match.group(1).endswith('.json') else ''


def reach_tsc(listed: list[Path], command: str, tree: Path, config: Path) -> bool:
    install = Path(command).resolve().parents[1]
    roots = [tree, install / 'lib', install.parent / '@typescript', *[e for folder in [config.parent, *config.parent.parents] if folder.is_relative_to(tree) for e in find_modules(folder)]]

    return not any(e.is_relative_to(tree) for e in listed) or reach_outside(listed, roots) or reach_tsconfig(config, roots, set())


def reach_tsconfig(config: Path, roots: list[Path], seen: set[Path]) -> bool:
    seen.add(config)

    return any(e is None or reach_outside([e], roots) or (e not in seen and reach_tsconfig(e, roots, seen)) for e in read_extends(config))


def read_extends(config: Path) -> list[Path | None]:
    values = re.findall(r'"extends"\s*:\s*("[^"]*"|\[[^\]]*\])', read_file(config) or '')

    return [find_extended(config.parent, name) for value in values for name in re.findall(r'"([^"]*)"', value)]


def list_extended(config: Path, seen: set[Path]) -> set[Path]:
    seen.add(config)

    for extended in [e for e in read_extends(config) if e is not None and e not in seen]:
        list_extended(extended, seen)

    return seen


def find_extended(folder: Path, name: str) -> Path | None:
    bases = [folder / name] if name.startswith(('.', '/')) else [e / 'node_modules' / name for e in [folder, *folder.parents]]

    return next((Path(os.path.normpath(e)) for base in bases for e in (base, base.with_name(f'{base.name}.json'), base / 'tsconfig.json') if e.is_file()), None)


@compute_once
def read_version(command: str) -> str:
    version = re.search(r'Version (\d+\.\S+)', run_tool([command, '--version'], Path(command).parent, timeout=60).stdout)

    return str(version.group(1)) if version is not None else ''


def pick_route(command: str) -> str:
    return read_version(command) if read_version(command).split('.')[0] in INTERFACE else ''


def run_typescript(command: str, tree: Path, config: Path, version: str) -> tuple[dict[str, list[Finding]], str, bool]:
    project = tree / config.parent

    if shutil.which('node') is None or not TYPESCRIPT.is_file():
        return {}, f'{BROKEN} (Node or `{TYPESCRIPT.name}` is missing)', True

    out = run_tool(['node', str(TYPESCRIPT), command, str(tree / config), str(project / f'.diagnostics.{config.stem}.tsbuildinfo'), version], project, timeout=240)

    if out.stderr.startswith('timed out after'):
        return {}, out.stderr, True

    try:
        data = json.loads(out.stdout)

    except ValueError:
        return {}, f'{BROKEN} (' + strip_tree((out.stderr.strip() or out.stdout.strip() or f'exit code {out.returncode}').split('\n')[0], tree) + ')', True

    if 'error' in data:
        return {}, f'{BROKEN} ({strip_tree(data["error"], tree)})', True

    reached = reach_tsc([Path(e) for e in data['files']], command, tree, tree / config)
    findings = {}

    for diagnostic in data['diagnostics']:
        missing = re.match(r"(?:Cannot read file|File) '(.+?)'", diagnostic['text']) if diagnostic['parsing'] and diagnostic['code'] in ('TS5083', 'TS6053') else None

        if missing is not None:
            return {}, f'it can\'t read `{os.path.relpath(missing.group(1), tree) if os.path.isabs(missing.group(1)) else missing.group(1)}`', reached

        location = Path(diagnostic['file'] or tree / config)
        relpath = location.relative_to(tree).as_posix() if location.is_relative_to(tree) else AREAS.sub('', location.as_posix())
        findings.setdefault(relpath, []).append((diagnostic['line'] or 1, f'tsc {diagnostic["code"]}', strip_tree(diagnostic['text'], tree)))

    return findings, '', reached


def run_tsc(command: str, tree: Path, config: Path, route: str) -> tuple[dict[str, list[Finding]], str, bool]:
    area = find_area(tree)
    references = order_references(command, tree / config, area, {tree / config})
    strays = [e for owner in [tree / config, *references] for e in (read_tsconfig(command, owner) or {'references': []})['references'] if not e.is_relative_to(area)]

    if len(strays) > 0:
        return {}, f'a tsconfig references `{strays[0].parent}` by a path the hook can\'t copy, so building it could change files there: ask the user how to check it', True

    if any(not e.is_relative_to(tree) for e in references) and area.parent.parent == CACHE / 'trees':
        private = Path(tempfile.mkdtemp(prefix='claude-diagnostics.snapshot.', dir=SCRATCH))

        try:
            shutil.copytree(area, private / 'area', symlinks=True)

            return run_tsc(command, private / 'area' / tree.relative_to(area), config, route)

        finally:
            shutil.rmtree(private, ignore_errors=True)

    reached = any(not e.is_relative_to(tree) for owner in [tree / config, *references] for e in (read_tsconfig(command, owner) or {'references': []})['references'])
    check = functools.partial(run_typescript, command, tree, config, route) if route != '' else functools.partial(check_tsc, command, tree, config)

    if len(references) == 0:
        results, error, more = check()

        return results, error, reached or more

    with open(tree / '.diagnostics.lock', 'w', encoding='utf-8') as handle:
        if not lock_folder(handle):
            return {}, f'another check held `{tree}` until the time ran out', True

        for reference in references:
            copied = copy_project(command, reference, area, tree) if not reference.is_relative_to(tree) else ''

            if copied != '':
                return {}, copied, True

            buildinfo = reference.parent / f'.diagnostics.{reference.stem}.build.tsbuildinfo'
            out = run_tool([command, '-p', str(reference), '--tsBuildInfoFile', str(buildinfo), '--noEmitOnError', 'false', '--pretty', 'false', '--listFiles'], reference.parent, timeout=240)
            stopped = find_stop(out.stdout, tree, Path(os.path.relpath(reference.parent, tree)))
            reached = reached or reach_tsc([Path(e) for e in out.stdout.splitlines() if e.startswith('/')], command, tree, reference)
            failure = strip_tree((out.stderr.strip() or '\n'.join(e for e in out.stdout.splitlines() if not e.startswith('/')).strip() or f'exit code {out.returncode}').split('\n')[0], tree) if out.returncode not in (0, 2) else stopped

            if failure != '':
                return {}, f'it could not build the referenced project `{os.path.relpath(reference, tree)}` ({failure})', True

        results, error, more = check()

        return results, error, reached or more


def check_tsc(command: str, tree: Path, config: Path) -> tuple[dict[str, list[Finding]], str, bool]:
    project = tree / config.parent
    out = run_tool([command, '--noEmit', '--incremental', '--tsBuildInfoFile', str(project / f'.diagnostics.{config.stem}.tsbuildinfo'), '--pretty', 'false', '--listFiles', '-p', str(tree / config)], project, timeout=240)
    findings = {}

    for line in out.stdout.splitlines():
        match = re.match(r'^(.+?)\((\d+),\d+\): (?:error|warning) (TS\d+): (.*)$', line)

        if match is not None:
            location = Path(os.path.normpath(project / match.group(1)))
            relpath = location.relative_to(tree).as_posix() if location.is_relative_to(tree) else AREAS.sub('', location.as_posix())
            findings.setdefault(relpath, []).append((int(match.group(2)), f'tsc {match.group(3)}', strip_tree(match.group(4), tree)))

    stopped = find_stop(out.stdout, tree, config.parent)
    reached = reach_tsc([Path(e) for e in out.stdout.splitlines() if e.startswith('/')], command, tree, tree / config)

    if stopped != '':
        return {}, stopped, reached

    if out.returncode != 0 and len(findings) == 0:
        return {}, strip_tree((out.stderr.strip() or '\n'.join(e for e in out.stdout.splitlines() if not e.startswith('/')).strip() or f'exit code {out.returncode}').split('\n')[0], tree), reached

    return findings, '', reached


@compute_once
def read_tsconfig(command: str, config: Path) -> dict[str, Any] | None:
    out = run_tool([command, '--showConfig', '-p', str(config)], config.parent)

    try:
        data = json.loads(out.stdout) if out.returncode == 0 else None

    except ValueError:
        data = None

    if not isinstance(data, dict):
        return None

    references = [config.parent / e['path'] for e in data.get('references', [])]

    return {
        'files': {Path(os.path.normpath(config.parent / e)) for e in data.get('files', [])},
        'references': [Path(os.path.normpath(e if e.suffix == '.json' else e / 'tsconfig.json')) for e in references],
        'options': data.get('compilerOptions', {}),
    }


def order_references(command: str, config: Path, area: Path, seen: set[Path]) -> list[Path]:
    found: list[Path] = []

    for reference in (read_tsconfig(command, config) or {'references': []})['references']:
        if reference not in seen and reference.is_relative_to(area) and reference.is_file():
            seen.add(reference)
            found += [*order_references(command, reference, area, seen), reference]

    return found


def search_references(command: str, path: Path, config: dict[str, Any], tree: Path, seen: set[Path]) -> Path | None:
    if config['options'].get('disableReferencedProjectLoad'):
        return None

    children: list[Path] = [e for e in config['references'] if e not in seen and e.is_relative_to(tree) and e.is_file()]
    seen.update(children)

    for child in children:
        found = read_tsconfig(command, child)

        if found is None or has_root(found, path):
            return child

    for child in children:
        found = read_tsconfig(command, child)
        owner = search_references(command, path, found, tree, seen) if found is not None else None

        if owner is not None:
            return owner

    return None


def find_tsconfig(command: str, path: Path, tree: Path, boundary: Path) -> Path | None:
    seen: set[Path] = set()
    folder = find_upward(path.parent, CONFIGS, boundary)

    while folder is not None:
        config = next(folder / e for e in CONFIGS if (folder / e).is_file())
        found = read_tsconfig(command, config)
        seen.add(config)

        if found is None or has_member(command, config, found, path):
            return config

        owner = search_references(command, path, found, tree, seen)

        if owner is not None or found['options'].get('disableSolutionSearching') or folder == boundary:
            return owner

        folder = find_upward(folder.parent, CONFIGS, boundary)

    return None


@compute_once
def list_program(command: str, config: Path) -> list[Path]:
    out = run_tool([command, '--listFilesOnly', '-p', str(config)], config.parent, timeout=120)

    return [Path(os.path.normpath(e)) for e in out.stdout.splitlines() if e.startswith('/')]


def has_root(found: dict[str, Any], path: Path) -> bool:
    return any(e.is_relative_to(path) for e in found['files'])


def has_member(command: str, config: Path, found: dict[str, Any], path: Path) -> bool:
    patterns_only = bool(found['options'].get('composite')) or (len(found['files']) == 0 and len(found['references']) > 0)

    return has_root(found, path) or (not patterns_only and any(e.is_relative_to(path) for e in list_program(command, config)))


@compute_once
def infer_options(command: str) -> dict[str, Any]:
    version = re.search(r'Version (\d+)\.(\d+)', run_tool([command, '--version'], Path(command).parent, timeout=60).stdout)
    major, minor = map(int, version.groups() if version is not None else ('0', '0'))
    release = (major, minor)
    resolution = 'bundler' if release >= (5, 4) else 'node10' if release >= (5, 0) else 'node'
    target = 'es2024' if release >= (5, 7) else 'esnext'
    options = {'module': 'esnext', 'moduleResolution': resolution, 'target': target, 'jsx': 'react-jsx', 'strict': True, 'strictNullChecks': True, 'strictFunctionTypes': True, 'sourceMap': True, 'noEmit': True}

    return {**options, 'allowImportingTsExtensions': True} if release >= (5, 0) else options


def write_inferred(command: str, boundary: Path, members: list[str], tree: Path) -> Path:
    files = sorted(os.path.relpath(tree / e, boundary) for e in members)
    config = boundary / f'.diagnostics.inferred.{hashlib.sha256(json.dumps(files).encode()).hexdigest()[:8]}.json'
    save_file(config, json.dumps({'compilerOptions': infer_options(command), 'files': files}, indent=4) + '\n')

    return config


def wrap_jsconfig(config: Path) -> Path:
    if config.name != 'jsconfig.json':
        return config

    save_file(config.with_name('.diagnostics.jsdefaults.json'), json.dumps({'compilerOptions': {'allowJs': True, 'maxNodeModuleJsDepth': 2, 'allowSyntheticDefaultImports': True, 'skipLibCheck': True, 'noEmit': True}}, indent=4) + '\n')
    save_file(config.with_name('.diagnostics.jsconfig.json'), json.dumps({'extends': ['./.diagnostics.jsdefaults.json', './jsconfig.json']}, indent=4) + '\n')

    return config.with_name('.diagnostics.jsconfig.json')


def pick_owners(changed: list[str], tree: Path, base_tree: Path) -> dict[Path, list[str]]:
    configs = [e for e in tree.rglob('*.json') if e.name in CONFIGS and 'node_modules' not in e.relative_to(tree).parts] if len(changed) > 0 else []
    configs += [Path(os.path.normpath(e.parent / name)) for e in configs for name in re.findall(r'"path"\s*:\s*"([^"]+\.json)"', read_file(e) or '')]
    owners = [e for e in dict.fromkeys(configs) if e.is_file() and any(tree / x in list_extended(e, set()) for x in changed)]
    kept = [e.relative_to(tree) for e in owners if (base_tree / e.relative_to(tree)).is_file()]

    return {wrap_jsconfig(place / e).relative_to(place): [] for e in kept for place in (base_tree, tree)}


def pick_tsconfigs(table: dict[str, Any], relpaths: list[str], tree: Path, root: Path, main: Path, base_tree: Path | None = None) -> tuple[dict[Path, list[str]], list[str]]:
    configs: dict[Path, list[str]] = {}
    loose: dict[tuple[Path, str], list[str]] = {}
    gaps: list[str] = []

    for relpath in relpaths:
        where = base_tree if base_tree is not None and not (tree / relpath).exists() and (base_tree / relpath).exists() else tree
        boundary = find_upward((where / relpath).parent, (*LOCKFILES, '.git'), where) or where
        typed = Path(relpath).suffix in TYPED or find_upward((where / relpath).parent, CONFIGS, boundary) is not None
        place = 'the repository root' if boundary == where else f'`{boundary.relative_to(where)}`'

        if find_upward((where / relpath).parent, ('deno.json', 'deno.jsonc', 'deno.lock'), boundary) is not None:
            gaps += [f'{place} is a Deno project, which the hook has no type check for'] if typed else []

            continue

        command = find_command(table['checks']['tsc']['command'], root / boundary.relative_to(where), root, main)
        gaps += [f'TypeScript isn\'t installed among the packages of {place}'] if typed and command == '' else []
        owner = find_tsconfig(command, where / relpath, where, boundary) if command != '' else None

        if owner is not None and (tree / owner.relative_to(where)).is_file():
            configs.setdefault(wrap_jsconfig(tree / owner.relative_to(where)).relative_to(tree), []).append(relpath)

        elif owner is None and command != '' and (tree / relpath).is_file():
            loose.setdefault((boundary, command), []).append(relpath)

    for (boundary, command), members in loose.items():
        configs[write_inferred(command, boundary, members, tree).relative_to(tree)] = members

    return configs, list(dict.fromkeys(gaps))


def lock_folder(handle: io.TextIOWrapper) -> bool:
    while time.monotonic() < DEADLINE:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

            return True

        except BlockingIOError:
            time.sleep(0.2)

    return False


def sync_folder(source: Path, destination: Path, skipped: tuple[str, ...], exempt: Path | None = None) -> None:
    kept = {destination}

    for folder, names, files in os.walk(source):
        here = Path(folder)
        links = [e for e in names if (here / e).is_symlink()]
        names[:] = [e for e in names if e not in links and e not in skipped and not (here == source and e == 'target') and here / e != exempt]
        place = destination / here.relative_to(source)
        place.mkdir(parents=True, exist_ok=True)
        entries = [e for e in [*files, *links] if e not in skipped]
        kept |= {place / e for e in [*names, *entries]}

        for name in entries:
            copy_entry(here / name, place / name)

    for folder, names, files in os.walk(destination):
        here = Path(folder)

        for name in [*files, *names]:
            if here / name not in kept:
                remove_entry(here / name)

        names[:] = [e for e in names if here / e in kept and (exempt is None or here / e != destination / exempt.relative_to(source))]


def copy_entry(source: Path, destination: Path) -> None:
    if source.is_symlink():
        if not destination.is_symlink() or os.readlink(destination) != os.readlink(source):
            remove_entry(destination)
            destination.symlink_to(os.readlink(source))

        return

    if destination.is_file() and not destination.is_symlink() and destination.stat().st_size == source.stat().st_size and destination.read_bytes() == source.read_bytes():
        return

    remove_entry(destination)
    shutil.copyfile(source, destination)
    shutil.copymode(source, destination)


def remove_entry(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)

    else:
        path.unlink(missing_ok=True)


def place_folder(stable: Path, folder: Path) -> Path:
    real = Path(AREAS.sub('', str(Path(os.path.normpath(folder)))))

    return stable / real.relative_to(real.anchor)


def copy_neighbour(stable: Path, folder: Path, repository: Path) -> str:
    real = folder.resolve()
    top = git(real, 'rev-parse', '--show-toplevel', environment=scrub_environment())
    shared = top.returncode != 0 or repository.is_relative_to(top.stdout.strip())
    source = real if shared else Path(top.stdout.strip())
    destination = stable / source.relative_to(source.anchor)
    sync_folder(source, destination, ('.git',), repository if repository.is_relative_to(source) else None)

    if shared:
        return ''

    head = git(source, 'rev-parse', '--verify', '--quiet', 'HEAD', environment=scrub_environment()).stdout.strip()
    index = Path(git(source, 'rev-parse', '--path-format=absolute', '--git-path', 'index', environment=scrub_environment()).stdout.strip())

    return make_repository(source, destination, head, index, [find_objects(source, scrub_environment())])


def explain_cargo(out: subprocess.CompletedProcess[str], workspace: Path) -> str:
    missing = [e for match in MANIFESTS.finditer(out.stderr) for e in match.groups() if e is not None and not (Path(e) / 'Cargo.toml').is_file()]

    if len(missing) > 0:
        return f'cargo needs `{os.path.relpath(missing[0], workspace)}`, which is missing or has no `Cargo.toml`'

    if DOWNLOADS.search(out.stderr) is not None:
        return OFFLINE

    return (out.stderr.strip() or out.stdout.strip() or f'exit code {out.returncode}').split('\n')[0]


def run_cargo(check: dict[str, Any], tree: Path, workspace: Path, target: Path) -> tuple[dict[str, list[Finding]], str, bool]:
    target.mkdir(parents=True, exist_ok=True)
    stable = target / 'area'
    repository = Path(AREAS.sub('', str(tree)))
    home = place_folder(stable, tree)
    cwd = place_folder(stable, workspace)
    environment = {**os.environ, 'CARGO_TARGET_DIR': str(target), 'CARGO_INCREMENTAL': '0', 'CARGO_TERM_COLOR': 'never', 'GIT_CEILING_DIRECTORIES': str(stable)}
    findings = {}
    seen = set()
    artifacts = []

    with open(target / '.diagnostics.lock', 'w', encoding='utf-8') as handle:
        if not lock_folder(handle):
            return {}, f'another check held `{target}` until the time ran out', True

        listed = run_tool([check['command'], 'metadata', '--offline', '--format-version', '1'], workspace, timeout=120, environment=environment)

        if listed.returncode != 0:
            return {}, explain_cargo(listed, workspace), True

        data = json.loads(listed.stdout)
        root = Path(data['workspace_root'])
        outside = sorted({Path(e['manifest_path']).parent for e in data['packages'] if e['source'] is None and not Path(e['manifest_path']).is_relative_to(tree)})
        sync_folder(tree, home, ())

        for folder in outside:
            error = copy_neighbour(stable, folder, repository)

            if error != '':
                return {}, error, True

        for name in [e for e in ('Cargo.toml', 'Cargo.lock') if (root / e).is_file()] if not root.is_relative_to(tree) else []:
            place_folder(stable, root).mkdir(parents=True, exist_ok=True)
            copy_entry(root.resolve() / name, place_folder(stable, root) / name)

        for folder in [e for e in [Path(AREAS.sub('', str(root))), *Path(AREAS.sub('', str(root))).parents] if not e.is_relative_to(repository)]:
            if (folder / '.cargo').is_dir() and folder / '.cargo' != CARGOHOME:
                sync_folder(folder / '.cargo', stable / folder.relative_to(folder.anchor) / '.cargo', ())

        out = run_tool([check['command'], check['subcommand'], *check.get('args', []), '--message-format=json', '--offline', '--keep-going', '--quiet'], cwd, timeout=240, environment=environment)

    for line in out.stdout.splitlines():
        data = json.loads(line) if line.startswith('{') else {}
        artifacts += [Path(data['manifest_path'])] if data.get('reason') == 'compiler-artifact' else []
        message = data.get('message', {}) if data.get('reason') == 'compiler-message' else {}
        span = next((e for e in message.get('spans', []) if e['is_primary']), None) if message.get('level') in ('error', 'warning') else None

        while span is not None and not ((cwd / span['file_name']).resolve().is_relative_to(cwd.resolve()) and (cwd / span['file_name']).is_file()):
            span = (span.get('expansion') or {}).get('span')

        if span is None:
            continue

        code = (message.get('code') or {}).get('code') or message['level']
        relpath = (cwd / span['file_name']).resolve().relative_to(cwd.resolve()).as_posix()
        finding = (span['line_start'], f'clippy {code}' if code.startswith('clippy::') else f'rustc {code}', strip_tree(message['message'].replace(str(stable), ''), Path(AREAS.sub('', str(tree)))))

        if (relpath, *finding) not in seen:
            seen.add((relpath, *finding))
            findings.setdefault(relpath, []).append(finding)

    configs = [e / '.cargo' / name for e in Path(AREAS.sub('', str(root))).parents for name in ('config.toml', 'config') if e / '.cargo' != CARGOHOME and (e / '.cargo' / name).is_file()]
    reached = not any(e.is_relative_to(home) for e in artifacts) or reach_outside([*artifacts, *configs], [home, CARGOHOME])

    if out.returncode != 0 and len(findings) == 0:
        return {}, explain_cargo(out, cwd), reached

    return findings, '', reached


@compute_once
def load_rules() -> tuple[list[str], re.Pattern[str] | None, list[str]]:
    try:
        rules = json.loads(RULEBOOK.read_text())
        skipped, directives = rules['comments']['skip'], rules['directives']

        if not isinstance(skipped, list) or not isinstance(directives, dict) or not all(isinstance(e, list) for e in directives.values()):
            raise TypeError('`comments.skip` and each tool in `directives` must hold a list')

    except (OSError, ValueError, KeyError, TypeError) as error:
        return [], None, [f'The hook can\'t read `{RULEBOOK}` ({error}), so every switch-off comment counts as a comment']

    forms = []
    problems = []

    for tool, patterns in directives.items():
        for pattern in map(str, patterns):
            try:
                switch = re.compile(rf'^({MARKERS})\s*({pattern})')

            except re.error as error:
                problems.append(f'`{RULEBOOK}` has a broken form `{pattern}` for {tool} ({error}), so the hook ignores it')

                continue

            if any(switch.match(e) is not None for e in PROSE):
                problems.append(f'`{RULEBOOK}` has a form `{pattern}` for {tool} that matches ordinary comments, so the hook ignores it')

            else:
                forms.append(pattern)

    try:
        return [str(e) for e in skipped], re.compile(rf'^({MARKERS})\s*({"|".join(forms)})') if len(forms) > 0 else None, problems

    except re.error as error:
        return [str(e) for e in skipped], None, [*problems, f'The forms in `{RULEBOOK}` break each other ({error}), so every switch-off comment counts as a comment']


def is_switch(text: str) -> bool:
    marker = re.match(MARKERS, text)
    switches = load_rules()[1]

    if marker is None or switches is None:
        return False

    return all(switches.match(marker.group(0) + e.strip()) is not None for e in text[marker.end() :].split(marker.group(0)))


def describe_comment(line: int, text: str) -> Finding:
    if is_switch(text):
        return line, 'switch-off', f'`{text[:80]}`'

    return line, 'comment', f'`{text[:80]}`, {RULES["comment"]}'


def find_width(table: dict[str, Any]) -> int:
    formatters = [table['formatters'][e] for e in find_entry(table, 'python').get('format', [])]
    settings = [*[x for e in formatters for x in e.get('args', [])], read_file(Path(find_config('$CONFIG:ruff/ruff.toml'))) or '']
    match = re.search(r'(?:line-length|(?<!\S)-l)\W*(\d+)', '\n'.join(settings))

    return int(match.group(1)) if match is not None else NARROW if len(formatters) > 0 else WIDTH


def check_styles(environment: Path, width: int, sources: list[tuple[str, set[int] | None]]) -> tuple[list[tuple[list[Finding], str]], str, str]:
    python, version = find_python(environment)

    if python is None:
        return [check_python(source, scope, width) for source, scope in sources], version, ''

    out = run([str(python), '-I', '-S', '-B', str(Path(__file__).resolve()), 'style', str(width)], stdin=json.dumps([[source, sorted(scope) if scope is not None else None] for source, scope in sources]))

    if out.returncode == 0:
        return [([(line, kind, message) for line, kind, message in found], error) for found, error in json.loads(out.stdout)], version, ''

    reason = (out.stderr.strip() or out.stdout.strip() or f'exit code {out.returncode}').split('\n')[-1]
    own = f'{sys.version_info.major}.{sys.version_info.minor}'

    return [check_python(source, scope, width) for source, scope in sources], own, f'The project\'s Python `{python}` could not run the style check ({reason}), so it ran with the hook\'s Python {own}; tell the user'


def check_python(source: str, scope: set[int] | None, width: int) -> tuple[list[Finding], str]:
    lines = source.split('\n')
    found = []

    def _pick(*numbers: int) -> int:
        return next((n for n in numbers if scope is not None and n in scope), numbers[0])

    def _start_of(node: ast.stmt) -> int:
        return min([node.lineno] + [e.lineno for e in getattr(node, 'decorator_list', [])])

    def _separated(previous: ast.stmt, current: ast.stmt) -> bool:
        return any(e.strip() == '' for e in lines[(previous.end_lineno or previous.lineno) : _start_of(current) - 1])

    try:
        tree = ast.parse(source)
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))

    except (SyntaxError, tokenize.TokenError) as error:
        return [], str(error)

    blocks = [(source.count('\n', 0, e.start()) + 1, source.count('\n', 0, e.end()) + 1) for e in SCRIPT.finditer(source)]
    found += [(start, 'switch-off', f'`{lines[start - 1]}` to `# ///`') for start, _ in blocks]
    found += [describe_comment(e.start[0], e.string) for e in tokens if e.type == tokenize.COMMENT and not any(start <= e.start[0] <= end for start, end in blocks)]

    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node, clean=False) is not None:
            found.append((_pick(*range(node.body[0].lineno, (node.body[0].end_lineno or node.body[0].lineno) + 1)), 'docstring', RULES['docstring']))

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs, node.args.vararg, node.args.kwarg, *node.args.defaults, *node.args.kw_defaults, node.returns]
            end = max([e.end_lineno or e.lineno for e in arguments if e is not None], default=node.lineno)
            end = next((n for n in range(end, node.body[0].lineno) if lines[n - 1].rstrip().endswith(':')), end)
            joined = re.sub(r',?\s*\)', ')', re.sub(r'\(\s+', '(', ' '.join(e.strip() for e in lines[node.lineno - 1 : end])))
            indent = len(lines[node.lineno - 1]) - len(lines[node.lineno - 1].lstrip())

            if end > node.lineno and indent + len(joined) <= width:
                found.append((_pick(*range(node.lineno, end + 1)), 'signature', f'`{node.name}` spans {end - node.lineno + 1} lines, {RULES["signature"]}'))

        for field in ('body', 'orelse', 'finalbody'):
            value = getattr(node, field, None)
            statements = [e for e in value if isinstance(e, ast.stmt)] if isinstance(value, list) else []

            if len(statements) == 0:
                continue

            for previous, current in itertools.pairwise(statements):
                line = _pick(_start_of(current), previous.end_lineno or previous.lineno)

                if _separated(previous, current):
                    continue

                if isinstance(previous, COMPOUND):
                    found.append((line, 'blank-after-block', RULES['blank-after-block']))

                elif isinstance(current, COMPOUND):
                    found.append((line, 'blank-before-block', RULES['blank-before-block']))

                elif isinstance(current, JUMP):
                    found.append((line, 'blank-before-jump', f'`{type(current).__name__.lower()}`, {RULES["blank-before-jump"]}'))

    group = []

    for node in [*tree.body, None]:
        single = isinstance(node, (ast.Import, ast.ImportFrom)) and node.lineno == node.end_lineno and getattr(node, 'level', 0) == 0

        if single and (len(group) == 0 or node.lineno == group[-1].lineno + 1):
            group.append(node)

            continue

        for previous, current in itertools.pairwise(group):
            if (current.end_col_offset or 0) < (previous.end_col_offset or 0):
                found.append((_pick(current.lineno, previous.lineno), 'import-order', RULES['import-order']))

        group = [node] if single else []

    return sorted(set(found)), ''


def check_comments(filetype: str, comments: list[list[Any]]) -> list[Finding]:
    findings: list[Finding] = []

    for start, _, column, text, kind in comments:
        if kind == 'attribute' and ATTRIBUTES.match(text) is not None:
            findings.append((start, 'switch-off', f'`{text[:80]}`'))

        elif kind == 'comment' and start == 1 and column == 1 and text.startswith('#!'):
            findings += [(start, 'switch-off', f'`{text[:80]}`')] if filetype not in SHELLS else []

        elif kind == 'comment':
            findings.append(describe_comment(start, text))

    return findings


def read_kind(path: Path) -> str:
    if path.name.endswith('.lock') or re.search(r'-lock\.[a-z]+$', path.name) is not None or path.suffix in ('.patch', '.diff', '.tsv'):
        return 'data'

    if path.suffix == '.ipynb':
        return 'notebook'

    data = path.read_bytes()

    try:
        data.decode('utf-8')

    except UnicodeDecodeError:
        return 'foreign' if data.startswith(WIDE) or CONTROLS.search(data[:8000]) is None else 'data'

    return 'data' if b'\0' in data[:8000] or data.startswith(POINTER) else 'text'


def list_names(names: list[str]) -> str:
    return ', '.join(f'`{e}`' for e in names[:SAMPLES]) + (f' and {len(names) - SAMPLES} more' if len(names) > SAMPLES else '')


def pick_texts(session: str, folder: Path, relpaths: list[str]) -> tuple[list[str], list[str]]:
    kinds = {e: read_kind(folder / e) for e in relpaths}
    notices: list[str] = []

    for kind, reason in UNREAD.items():
        found = [k for k, v in kinds.items() if v == kind]
        notices += notify_once(session, f'{reason}, so nothing is checked in {list_names(found)}; tell the user') if len(found) > 0 else []

    return [k for k, v in kinds.items() if v == 'text'], notices


def list_excludes(text: str) -> list[str]:
    try:
        data = tomllib.loads(text)

    except ValueError:
        return []

    keys = [f'{section}{e}' for section in ('', 'format.', 'lint.') for e in ('exclude', 'extend-exclude')]
    found = [(e, pick_setting(data, f'{place}{e}')) for place in ('', 'tool.ruff.') for e in keys]

    return [f'{key} {e}' for key, entries in found if isinstance(entries, list) for e in entries]


def list_exemptions(table: dict[str, Any], relpath: str, before: str | None, source: str) -> list[str]:
    name = Path(relpath).name

    if name in ('pyproject.toml', 'ruff.toml', '.ruff.toml'):
        return [f'- `{relpath}` `{e}`' for e in list_excludes(source) if e not in list_excludes(before or '')]

    changes = find_changes(before, source, False) if name.endswith('ignore') and any(name.startswith(f'.{e}') for e in table['formatters']) else set()
    added = [(line, text.strip()) for line, text in enumerate(split_lines(source), 1) if changes is None or line in changes]

    return [f'- `{relpath}:{line}` `{text}`' for line, text in added if text != '' and not text.startswith('#')]


def checks_comments(table: dict[str, Any], filetype: str) -> bool:
    return 'comments' in find_entry(table, filetype).get('edit', []) and filetype not in load_rules()[0]


def format_with(formatters: list[Formatter], source: str) -> str | None:
    text = source

    for spec in formatters:
        if 'missing' in spec:
            return None

        try:
            text, error, kept = format_source(spec, text)

        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None

        if error != '' and not kept:
            return None

    return keep_text(source, text)


@compute_once
def load_generated(project: Path) -> tuple[dict[str, bool], str]:
    try:
        answers = json.loads(GENERATED.read_text(encoding='utf-8')) if GENERATED.exists() else {}

        if not isinstance(answers, dict) or not all(isinstance(e, dict) and all(isinstance(x, bool) for x in e.values()) for e in answers.values()):
            raise TypeError('each project must map its files to true or false')

    except (OSError, ValueError, TypeError) as error:
        return {}, f'The hook can\'t read `{GENERATED}` ({error}), so it checks generated files like any other'

    return {k: v for folder, files in answers.items() if Path(folder).expanduser().resolve() == project.resolve() for k, v in files.items()}, ''


def is_generated(project: Path, relpath: str) -> bool | None:
    answers = load_generated(project)[0]
    names = [e for e in answers if e == relpath or (e.endswith('/') and relpath.startswith(e)) or fnmatch.fnmatchcase(relpath, e)]

    return answers[max(names, key=lambda x: (x == relpath, len(x)))] if len(names) > 0 else None


def pick_generated(session: str, project: Path, relpaths: list[str]) -> tuple[set[str], list[str]]:
    problem = load_generated(project)[1]
    listed = [e for e in relpaths if is_generated(project, e)]
    notices = notify_once(session, problem) if problem != '' else []

    return set(listed), notices + notify_files(session, f'generated|{project}', listed, lambda x: f'The user listed {list_names(x)} as generated, so the hook reports nothing in there; change what generates a file, not the file itself')


def ask_generated(session: str, project: Path, root: Path, sources: dict[str, str]) -> list[str]:
    topic = f'ask|generated|{project}'
    undecided = [e for e in sources if is_generated(project, e) is None and not was_given(session, f'{topic}|{e}')]
    marks = git(root, 'check-attr', '-z', '--stdin', 'linguist-generated', stdin='\0'.join(undecided)).stdout.split('\0') if len(undecided) > 0 else []
    signs = {k: '`linguist-generated` in `.gitattributes`' for k, v in zip(marks[::3], marks[2::3], strict=False) if v in ('set', 'true')}
    signs |= {k: f'`{shorten(e.strip())}`' for k in undecided for e in reversed(sources[k].split('\n')[:SAMPLES]) if SIGNS.search(e) is not None}

    def _describe(relpaths: list[str]) -> str:
        named = ', '.join(f'`{e}` ({signs[e]})' for e in relpaths[:SAMPLES])
        folders = list(dict.fromkeys(f'{os.path.dirname(e) or "."}/' for e in relpaths[SAMPLES:]))
        more = f' and {len(relpaths) - SAMPLES} more in {list_names(folders)}' if len(folders) > 0 else ''
        example = json.dumps({str(project): {relpaths[0]: True}})

        return f'Files with findings look generated: {named}{more}. Ask the user about each before you change anything in them, the mark included, and record the answer in `{GENERATED}`, such as `{example}`: with `true` the hook reports nothing in that file any more, with `false` it doesn\'t ask again. One entry such as `gen/` or `*.pb.go` can answer for many files'

    return notify_files(session, topic, [e for e in sources if e in signs], _describe)


def ask_formatting(session: str, project: Path, files: dict[str, tuple[list[str], str, list[Formatter] | None, list[Formatter]]]) -> list[str]:
    outcomes: dict[str, str] = {}

    for relpath, (settings, source, theirs, yours) in files.items():
        results = [format_with(e, source) if e is not None else None for e in (theirs, yours)]
        outcome = 'unknown' if None in results else 'same' if results[0] == results[1] else 'different'
        outcomes.setdefault(outcome, OUTCOMES[outcome].format(relpath, ', '.join(settings)))

        if outcome == 'different':
            break

    if len(outcomes) == 0:
        return []

    reason = f'{next(outcomes[e] for e in OUTCOMES if e in outcomes)}, and the user hasn\'t decided whether Claude follows Neovim\'s formatting in `{project}`, so the check uses their config only'

    return notify_once(session, f'{reason}. Before reformatting anything for it, ask the user whether Claude should follow what Neovim does in this project, and record the answer as `/sync-languages` describes', f'ask|{project}')


def describe_gaps(session: str, formatters: list[Formatter]) -> list[str]:
    recipes, failure = load_isolation()
    notices = notify_once(session, failure) if failure != '' else []

    for name in [e['name'] for e in formatters if not {'builtin', 'missing'} & e.keys() and e['name'] not in recipes]:
        notices += notify_once(session, f'Formatter `{name}` has no isolation recipe in `{RULEBOOK}`, so a project\'s own settings may change the format the check expects; run `/sync-languages` to draft one')

    return notices


def describe_lookup(failure: str, mode: str | None) -> str:
    if mode == 'neovim':
        reason = f'Neovim\'s formatter commands could not be read ({failure}), so in this project, where the user follows Neovim\'s formatting, the hook formats with the commands of the last `/sync-languages`'

        return f'{reason} and the project\'s own config files, which miss what Neovim takes from a file itself, such as a modeline or `.editorconfig` properties, and what only Neovim can run, such as language servers; what differs from that is listed but never refuses a commit'

    return f'Neovim\'s formatter commands could not be read ({failure}), so the hook formats with the user\'s config only and can\'t tell whether Neovim formats files with their own settings differently'


def plan_own(table: dict[str, Any], root: Path, main: Path, tree: Path, staging: Path, files: dict[str, Source], shielded: list[Path]) -> tuple[dict[str, list[Formatter]], str]:
    def _describe(relpath: str, copy: Path) -> Callable[[str], Formatter | None]:
        return functools.partial(describe_own, table, relpath, root, copy)

    hidden = sorted({e for recipe in load_isolation()[0].values() for e in recipe['settings']})
    copied = [k for k, v in files.items() if any(runs_on_copy(table, e) for e in find_entry(table, v[0][0]).get('format', [])) or needs_neovim(table, v[0], _describe(k, root))]
    copy = stage_files(root, main, tree, copied, staging / 'own', hidden) if len(copied) > 0 else root
    looked = {k: files[k] for k in copied if needs_neovim(table, files[k][0], _describe(k, copy))}
    plans, failure = resolve_formatters(table, copy, looked, shielded, True)

    for relpath, given in files.items():
        describe = _describe(relpath, copy)
        found = [describe(e['name']) if 'command' in e and e['name'] in table['formatters'] else e for e in plans[relpath]] if relpath in plans else list_formatters(table, given[0][0], describe)
        plans[relpath] = [e for e in found if e is not None]

    prepare_formatters(table, copy, files, shielded, True, plans, staging / 'scratch')

    return plans, failure


def plan_formatting(table: dict[str, Any], session: str, root: Path, main: Path, project: Path, tree: Path, staging: Path, files: dict[str, Source]) -> tuple[dict[str, list[Formatter]], list[str]]:
    answers, problem = load_answers()
    mode = answers.get(project.resolve())
    undecided = mode is None and not was_given(session, f'ask|{project}')
    settings = {k: pick_settings(table, v[0], find_settings(tree / k, tree)) for k, v in files.items()} if undecided else {}
    followed = list(files) if mode == 'neovim' else [k for k, v in settings.items() if len(v) > 0][:SAMPLES]
    shielded = [tree, root, main]
    place = stage_files(root, main, tree, followed, staging / 'theirs', []) if len(followed) > 0 else root
    theirs, failure = resolve_formatters(table, place, {e: files[e] for e in followed}, shielded)
    notices = notify_once(session, problem) if problem != '' else []
    notices += notify_once(session, describe_lookup(failure, mode)) if failure != '' else []

    if mode == 'neovim':
        for relpath in [e for e in followed if e not in theirs]:
            theirs[relpath] = [{**e, 'guess': True} for e in list_formatters(table, files[relpath][0][0], functools.partial(describe_formatter, table, path=place / relpath, root=place, main=main))]

    prepare_formatters(table, place, files, shielded, False, theirs, staging / 'scratch')

    if mode == 'neovim':
        return theirs, notices

    plans, failure = plan_own(table, root, main, tree, staging, files, shielded)
    notices += notify_once(session, f'Neovim could not run its formatters ({failure}), so the hook skips the ones only Neovim can run or choose') if failure != '' else []
    notices += [x for e in plans.values() for x in describe_gaps(session, e)]
    notices += ask_formatting(session, project, {e: (settings[e], files[e][1], theirs.get(e), plans[e]) for e in followed})

    return plans, notices


def check_file(table: dict[str, Any], session: str, path: Path, given: Source, origin: str, root: Path, main: Path, base: str, tree: Path, formatters: list[Formatter]) -> tuple[list[Finding], list[str], bool]:
    relpath = path.relative_to(root)
    (filetype, comments, problems, configured, _), source, before = given
    entry = find_entry(table, filetype)
    scope = find_changes(before, source)
    checked = checks_comments(table, filetype)
    findings = []
    notices = [e for problem in [*load_rules()[2], *load_linters()[1]] for e in notify_once(session, problem)]

    for name in list_linters(table, filetype, (None,)):
        notices += notify_once(session, f'Neovim checks `{filetype}` files with `{name}`, but `{RULEBOOK}` doesn\'t say how the hook can run it, so it isn\'t run; run `/sync-languages` to add it')

    if configured != '':
        reason = f'The user\'s Neovim config makes `{relpath}` a `{configured}` file, but the hook checks every file by the filetype Neovim detects without the config ({f"`{filetype}`" if filetype != "" else "none"})'
        notices += notify_once(session, f'{reason}, so the checks of `{configured}` files don\'t run on it; tell the user once, since their editor treats it differently', f'configured|{configured}|{filetype}')

    if 'ruff' in entry.get('edit', []):
        check = table['checks']['ruff']
        found, failures = compare_findings(session, 'ruff check', run_ruff(check, path, source, root), run_ruff(check, path, before, root) if before is not None else ([], ''), scope, before, source)
        findings += found
        notices += failures

    if 'ty' in entry.get('edit', []):
        project, environment, notice, synced = pick_environment(path, root, main)
        notices += notify_once(session, notice) if notice != '' else []
        check = table['checks']['ty']
        sources = find_sources(environment, (root, main), project.relative_to(root).as_posix())

        def _run_base() -> tuple[list[Finding], str, bool]:
            base_tree = extract_tree(root, main, base)

            return run_ty(check, shadow_environment(environment, (root, main), base_tree), base_tree, base_tree / project.relative_to(root), base_tree / origin, [base_tree / e for e in sources if (base_tree / e).is_dir()])

        packages = stamp(next(environment.glob('lib/python*/site-packages'), environment))
        current = run_ty(check, shadow_environment(environment, (root, main), tree), tree, tree / project.relative_to(root), tree / relpath, [tree / e for e in sources if (tree / e).is_dir()])
        key = f'ty|{table["fingerprint"]["digest"]}|{name_tree(root, main, base)}|{origin}|{environment}|{packages}|{sources}|{stamp(TYCONFIG)}'
        bases = cache_results(key, _run_base, current[2] or reach_environment(environment, (root, main))) if before is not None else ([], '')
        found, failures = compare_findings(session, 'ty check', current[:2], bases, scope, before, source)
        findings += found if synced else [(line, source + DRIFT, text) for line, source, text in found]
        notices += failures

    if 'style' in entry.get('edit', []):
        styles, version, failure = check_styles(pick_environment(path, root, main)[1], find_width(table), [(source, find_changes(before, source, False)), (before or '', None)])
        (found, error), (bases, _) = styles
        left_out = (*(('comment', 'switch-off', 'docstring') if filetype in load_rules()[0] else ()), *(('blank-after-block', 'blank-before-block', 'blank-before-jump') if path.suffix == '.pyi' else ()))
        findings += [e for e in pick_new(found, bases, scope, before, source) if e[1] not in left_out]
        notices += notify_once(session, failure) if failure != '' else []
        notices += notify_once(session, f'The style check skipped `{relpath}` because Python {version} can\'t parse it ({error}); ruff reports real syntax errors') if error != '' else []

    if checked and comments is not None:
        bases = check_comments(filetype, inspect_file(table, extract_tree(root, main, base) / origin, filetype)[1] or []) if before is not None else []
        findings += pick_new(check_comments(filetype, comments), bases, scope, before, source)

    elif checked and len(problems) == 0 and filetype not in ('', 'text'):
        notices += notify_once(session, f'Neovim has no tree-sitter parser for `{filetype}` yet, so comments and attributes in `{filetype}` files are not checked')

    if checked:
        notices += [e for problem in problems for e in notify_once(session, f'{problem}, so comments in `{filetype}` files are not fully checked')]

    reports = [check_format(e, relpath.as_posix(), source, before, scope) for e in formatters]
    reported = any(len(found) > 0 or (dirty and len(findings) > 0) for found, dirty, _ in reports)

    if len(formatters) > 1 and reported and format_with(formatters, source) == source:
        reports = [([], False, notice) for _, _, notice in reports]

    findings += [(line, name + GUESSED if 'guess' in spec else name, text) for spec, (found, _, _) in zip(formatters, reports, strict=True) for line, name, text in found]
    notices += [e for _, _, notice in reports if notice != '' for e in notify_once(session, notice)]

    return sorted(findings), notices, any(dirty for _, dirty, _ in reports)


def advise_comments(session: str, sources: set[str]) -> list[str]:
    advice = f'If a listed comment is one a tool reads, such as `# syntax=docker/dockerfile:1`, ask the user before removing it; once they confirm it, add its form to `{RULEBOOK}` the way `/sync-languages` describes'

    return notify_once(session, advice) if 'comment' in sources else []


def shorten(text: str) -> str:
    return text if len(text) <= LONGEST else f'{text[:LONGEST]}… (cut, {len(text)} characters)'


def describe_findings(label: str, findings: list[Finding], unformatted: bool) -> list[str]:
    if len(findings) == 0:
        return []

    lines: list[str] = [f'{label}:']

    for line, source, text in findings:
        head, *rest = text.split('\n')
        lines += [f'- {line}: {source} {shorten(head)}', *[f'  {shorten(e)}' for e in rest]]

    if unformatted:
        lines.append('- The file was not formatted at the base, so fix only the lines above; never run the formatter over the whole file')

    return lines


def pick_older(findings: list[Finding], recent: list[Finding]) -> list[Finding]:
    fresh = {(line, source) for line, source, _ in recent}

    return [e for e in findings if e not in recent and (e[0], e[1]) not in fresh]


def find_origins(root: Path, commit: str, relpaths: list[str], staging: Path) -> dict[str, tuple[str, str | None]]:
    origins = {e: (e, read_blob(root, commit, e)) for e in relpaths}
    added = [k for k, (_, v) in origins.items() if v is None]

    if len(added) == 0:
        return origins

    environment = stage_environment(root, staging)
    place_index(root, staging)
    git(root, 'add', '--intent-to-add', '--', *added, environment=environment)
    renames = {new: old for status, old, new in list_changes(root, commit, cached=False, environment=environment) if status in ('R', 'C') and new in added}

    return origins | {k: (v, read_blob(root, commit, v)) for k, v in renames.items()}


def check_paths(session: str, checkout: Checkout, paths: list[Path], cause: str = '') -> list[str]:
    root, main, project = checkout
    relpaths, notices = pick_texts(session, root, [e.relative_to(root).as_posix() for e in paths if git(root, 'check-ignore', '--quiet', str(e)).returncode != 0])
    listed, more = pick_generated(session, project, relpaths)
    notices += more
    relpaths = [e for e in relpaths if e not in listed]

    if len(relpaths) == 0:
        return notices

    table, more = load_table(session, project)
    notices += more

    if table is None:
        return notices

    base, branch = find_base(root, 'HEAD')
    head = find_parent(root, False)
    reports: list[str] = []
    faulty = []
    late = []

    CACHE.mkdir(parents=True, exist_ok=True)
    clear_leftovers()
    staging = Path(tempfile.mkdtemp(prefix='claude-diagnostics.snapshot.', dir=SCRATCH))

    def _check(relpath: str, origin: str, given: Source, commit: str) -> tuple[list[Finding], list[str], bool]:
        findings, notices, unformatted = check_file(table, session, root / relpath, given, origin, root, main, commit, root, plans[relpath])

        for name in list_linters(table, given[0][0], ('edit',)):
            found, more = check_linter(table, session, name, [relpath], {relpath: origin}, root, main, commit, root)
            findings = sorted([*findings, *found.get(relpath, [])])
            notices += more

        return [e for e in findings if e[1] != 'switch-off'], notices, unformatted

    def _read(relpath: str) -> Source:
        return read_source(table, root / relpath, origins[relpath][1])

    def _report(relpath: str) -> tuple[list[str], list[str], bool]:
        given = files[relpath]
        findings, more, unformatted = _check(relpath, origins[relpath][0], given, base)
        origin, before = find_origins(root, head, [relpath], staging / 'origins' / relpath)[relpath] if len(findings) > 0 and head != base else origins[relpath]
        committed = clean_text(before) if before is not None else None
        recent, _, dirty = _check(relpath, origin, (*given[:2], committed), head) if committed != given[2] else (findings, [], unformatted)
        against = '' if committed is None else f' against `{branch}` ({base[:7]})' if committed == given[2] else f' against the last commit ({head[:7]})'
        lines = describe_findings(f'New findings in `{relpath}`{cause}{against}, or old ones on lines changed since then' if against != '' else f'New findings in `{relpath}`{cause}', recent, dirty)
        older = describe_findings(f'Findings in `{relpath}` that earlier commits of this branch added to `{branch}`: leave them, unless the user asks you to fix them', pick_older(findings, recent), False)
        lines += notify_once(session, '\n'.join(older)) if len(older) > 0 else []

        return more, [*lines, *advise_comments(session, {e[1] for e in recent})], len(recent) > 0

    try:
        origins = find_origins(root, base, relpaths, staging)
        files = {k: v for k, v, _ in run_together(_read, relpaths) if v is not None}
        plans, more = plan_formatting(table, session, root, main, project, root, staging, files)
        notices += more

        for relpath, found, repeated in run_together(_report, relpaths):
            if found is None:
                late.append(relpath)

                continue

            more, lines, wrong = found
            notices += [e for e in more if e not in repeated]
            reports += [e for e in lines if e not in repeated]
            faulty += [relpath] if wrong else []

        notices += ask_generated(session, project, root, {e: files[e][1] for e in faulty})
        notices += [f'The diagnostics check ran out of time, so it checks {list_names(late)} at the commit'] if len(late) > 0 else []

    finally:
        shutil.rmtree(staging, ignore_errors=True)

    return notices + reports


def ask_projects(session: str, folder: Path) -> list[str]:
    listing = DIAGNOSTICS / 'projects'
    out = git(folder, 'rev-parse', '--show-toplevel')
    root = Path(out.stdout.strip())
    inner = next((e for e in load_projects() if folder.is_relative_to(e) and e != root), None)

    if out.returncode != 0 or (listing.exists() and inner is None):
        return []

    if inner is None:
        return notify_once(session, f'The diagnostics hook checks only the projects listed in `{listing}`, which doesn\'t exist yet, so nothing is checked: ask the user which projects to list')

    return notify_once(session, f'`{listing}` lists `{inner}`, a folder inside the repository `{root}`, but the hook takes whole repositories, so nothing is checked there: ask the user whether to list `{root}` instead')


def read_stamp(path: Path) -> list[int]:
    try:
        status = path.lstat()

    except OSError:
        return []

    return [status.st_mtime_ns, status.st_ctime_ns, status.st_size, status.st_ino] if stat.S_ISREG(status.st_mode) else []


def remember_edit(path: Path) -> None:
    place = CACHE / 'sessions' / 'edits.json'
    place.parent.mkdir(parents=True, exist_ok=True)

    with open(place.with_name('edits.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        edits = {k: v for k, v in json.loads(read_file(place) or '{}').items() if k != str(path)}
        save_file(place, json.dumps(dict([*edits.items(), (str(path), read_stamp(path))][-200:])))


def check_edit(event: dict[str, Any]) -> list[str]:
    path = Path(event['tool_input'].get('file_path') or event['tool_input']['notebook_path']).resolve()

    if not path.is_file():
        return []

    checkout = find_checkout(path.parent)

    if checkout is None:
        return ask_projects(event['session_id'], path.parent)

    remember_edit(path)

    return check_paths(event['session_id'], checkout, [path])


def only_reads(command: str) -> bool:
    for segment in split_segments(command):
        words = list(itertools.dropwhile(lambda x: NAMES.match(x) is not None, clean_words(segment)))
        targets = [e for e in find_targets(segment, Path('/'), {}) if e != Path('/dev/null')]
        harmless = len(words) == 0 or words[0] in ('cd', '(', ')', *HARMLESS) or (is_git(words[0]) and parse_git(words, None)[1] in READS)

        if segment[0] == '\0' or not harmless or len(targets) > 0 or len(find_scripts(words)) > 0:
            return False

    return True


def find_places(command: str, directory: Path) -> list[Path]:
    checkouts = {str(checkout) for project in load_projects() for checkout in list_checkouts(project)}
    base = os.path.realpath(directory)
    places = {base}
    found = set()

    for last, word in itertools.pairwise(['', *re.split(r'[\s\'"`;|&()<>=,:]+', command)]):
        if last in ('cd', 'pushd', '-C') or re.search(r'\w.*/|/.*\w', word) is not None:
            place = os.path.normpath(os.path.join(base, os.path.expanduser(re.split(r'[*?\[{$]', os.path.expandvars(word))[0])))
            places.add(place)
            base = place if last in ('cd', 'pushd') else base

    for place in places:
        around = [e for e in checkouts if f'{place}/'.startswith(f'{e}/')]
        found |= {max(around, key=len)} if len(around) > 0 else {e for e in checkouts if e.startswith(f'{place}/')}

    return [Path(e) for e in sorted(found)]


def survey_checkout(root: Path) -> tuple[str, dict[str, list[int]]] | None:
    for _ in range(2):
        try:
            out = run(['git', '-C', str(root), 'status', '--porcelain=v2', '--branch', '-z', '--no-renames', '--untracked-files=all', '--ignore-submodules=all'], timeout=PACE, environment={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'})

        except subprocess.TimeoutExpired:
            continue

        entries = [e.split(' ', FIELDS[e[0]]) for e in out.stdout.split('\0') if e[:1] in FIELDS]
        head = next((e[2] for e in entries if e[:2] == ['#', 'branch.oid']), '')
        stamps = {e[-1]: read_stamp(root / e[-1]) for e in entries if e[0] != '#'}

        return head, {k: v for k, v in stamps.items() if len(v) > 0}

    return None


def survey_places(session: str, command: str, directory: Path) -> tuple[dict[str, Any], list[str]]:
    roots = [e for e in find_places(command, directory) if not was_given(session, f'slow|{e}')]
    notices = []

    with ThreadPoolExecutor(WORKERS) as pool:
        surveys = dict(zip(roots, pool.map(survey_checkout, roots), strict=True))

    for root in [k for k, v in surveys.items() if v is None]:
        notices += notify_once(session, f'`git status` takes longer than {PACE} s in `{root}`, so the hook checks what shell commands change there only at the commit; tell the user', f'slow|{root}')

    return {str(k): v for k, v in surveys.items() if v is not None}, notices


def locate_survey(event: dict[str, Any]) -> Path:
    return CACHE / 'sessions' / f'{event["session_id"]}.{event.get("tool_use_id", "")}.survey.json'


def watch_command(event: dict[str, Any]) -> list[str]:
    command = event['tool_input'].get('command') or ''

    if only_reads(command):
        return []

    surveys, notices = survey_places(event['session_id'], command, Path(event['cwd']))

    if len(surveys) > 0:
        save_file(locate_survey(event), json.dumps({'directory': event['cwd'], 'surveys': surveys}))

    return notices


def pick_changed(root: Path, before: tuple[str, dict[str, list[int]]], after: tuple[str, dict[str, list[int]]]) -> list[str]:
    changed = [k for k, v in after[1].items() if before[1].get(k) != v]
    listed = [e for e in changed if e not in before[1]]

    if len(listed) == 0 or before[0] == after[0]:
        return changed

    blobs = {tuple(re.split('[ \t]', e, maxsplit=3)[2:]) for e in git(root, 'ls-tree', '-r', '-z', before[0]).stdout.split('\0')}
    hashes = git(root, 'hash-object', '--stdin-paths', stdin='\n'.join(listed)).stdout.splitlines()
    same = {path for path, blob in zip(listed, hashes, strict=False) if (blob, path) in blobs}

    return [e for e in changed if e not in same]


def check_command(event: dict[str, Any]) -> list[str]:
    path = locate_survey(event)
    known = json.loads(read_file(path) or '{}')

    if len(known) == 0:
        return []

    path.unlink(missing_ok=True)
    surveys, lines = survey_places(event['session_id'], event['tool_input'].get('command') or '', Path(known['directory']))
    edits = json.loads(read_file(path.with_name('edits.json')) or '{}')
    cause = ' (changed while this command ran)'
    advice = 'Leave a file alone if this command did not change it: the user or another session may be working on it'

    for name, after in surveys.items():
        root = Path(name)
        changed = [e for e in pick_changed(root, known['surveys'].get(name, ('new', {})), after) if edits.get(str(root / e)) != after[1][e]]
        checkout = find_checkout(root) if len(changed) > 0 and len(find_sequences(root)) == 0 else None

        if checkout is None:
            continue

        found = check_paths(event['session_id'], checkout, [checkout[0] / e for e in changed[:SAMPLES]], cause)
        lines += [*found, advice] if any(cause in e for e in found) else found
        lines += [f'More files of `{root}` changed while this command ran, which the hook checks at the commit: {list_names(changed[SAMPLES:])}'] if len(changed) > SAMPLES else []

    return lines


def is_comment(text: str, index: int) -> bool:
    return text[index] == '#' and (index == 0 or text[index - 1] in ' \t\n;&|()')


def read_word(text: str, index: int) -> tuple[str, bool, int]:
    word = []
    quoted = False

    while index < len(text) and text[index] not in ' \t\n;&|()<>`':
        if text[index] in '\'"':
            end = text.find(text[index], index + 1)
            end = len(text) if end == -1 else end
            word.append(text[index + 1 : end])
            quoted = True
            index = end + 1

        elif text[index] == '\\':
            word.append(text[index + 1 : index + 2])
            quoted = True
            index += 2

        else:
            word.append(text[index])
            index += 1

    return ''.join(word), quoted, index


def find_end(text: str, index: int, delimiter: str, tabs: bool) -> tuple[int, int] | None:
    while index < len(text):
        end = text.find('\n', index)
        end = len(text) if end == -1 else end

        if (text[index:end].lstrip('\t') if tabs else text[index:end]) == delimiter:
            return index, end + 1

        index = end + 1

    return None


def scan_shell(text: str, start: str) -> tuple[str, list[tuple[str, str, bool]], list[str]]:
    stack = [start]
    kept: list[str] = []
    heredocs: list[tuple[str, str, bool]] = []
    substitutions: list[str] = []
    pending = []
    opened = []
    line = 0
    index = 0

    while index < len(text):
        top = stack[-1]
        pair = text[index : index + 2]
        command = top in ('command', 'group', 'subst', 'tick')
        outer = start == 'body' and not any(e in ('subst', 'tick') for e in stack)
        step = 1

        if top in ('single', 'ansi') and text[index] == "'":
            stack.pop()

        elif top == 'single':
            end = text.find("'", index)
            step = (len(text) if end == -1 else end) - index

        elif text[index] == '\\':
            step = 2

        elif top == 'ansi':
            step = 1

        elif command and is_comment(text, index):
            end = text.find('\n', index)
            step = (len(text) if end == -1 else end) - index

        elif command and pair == "$'":
            stack.append('ansi')
            step = 2

        elif command and text[index] == "'":
            stack.append('single')

        elif top == 'dquote' and text[index] == '"':
            stack.pop()

        elif top != 'body' and text[index] == '"':
            stack.append('dquote')

        elif top == 'tick' and text[index] == '`':
            stack.pop()
            substitutions += [text[opened.pop() : index]] if len(opened) > 0 and not any(e in ('subst', 'tick') for e in stack) else []
            pending = [e for e in pending if e[4] <= len(stack)]

        elif text[index] == '`':
            opened += [index + 1] if outer else []
            stack.append('tick')

        elif text[index : index + 3] == '$((':
            stack.append('arith')
            step = 3

        elif pair == '$(':
            opened += [index + 2] if outer else []
            stack.append('subst')
            step = 2

        elif command and pair == '((' and (index == 0 or text[index - 1] in ' \t\n;&|('):
            stack.append('arith')
            step = 2

        elif (command or top == 'arith') and text[index] == '(':
            stack.append('group')

        elif top == 'arith' and pair == '))':
            stack.pop()
            step = 2

        elif top in ('group', 'subst') and text[index] == ')':
            stack.pop()
            substitutions += [text[opened.pop() : index]] if top == 'subst' and len(opened) > 0 and not any(e in ('subst', 'tick') for e in stack) else []
            pending = [e for e in pending if top == 'group' or e[4] <= len(stack)]

        elif command and pair == '<<' and text[index + 2 : index + 3] != '<' and (index == 0 or text[index - 1] != '<'):
            tabs = text[index + 2 : index + 3] == '-'
            delimiter, quoted, end = read_word(text, len(text) - len(text[index + 2 + int(tabs) :].lstrip(' \t')))
            pending += [(text[line:index], delimiter, tabs, not quoted, len(stack))] if delimiter != '' else []
            step = end - index if delimiter != '' else 2

        elif command and text[index] == '\n' and len(pending) > 0:
            kept.append('\n')
            index += 1

            for head, delimiter, tabs, expands, _ in pending:
                found = find_end(text, index, delimiter, tabs)

                if found is None:
                    break

                heredocs.append((head, text[index : found[0]].removesuffix('\n'), expands))
                index = found[1]

            pending = []
            line = index

            continue

        chunk = text[index : index + step]
        line = index + chunk.rindex('\n') + 1 if '\n' in chunk else line
        kept.append(chunk)
        index += step

    return ''.join(kept), heredocs, substitutions


def read_heredocs(command: str) -> tuple[str, list[tuple[str, str, bool]]]:
    kept, heredocs, _ = scan_shell(command, 'command')

    return kept, heredocs


def drop_comments(command: str) -> str | None:
    kept = []
    quote = ''
    ticked = False
    index = 0

    while index < len(command):
        character = command[index]

        if character == '\\' and quote != "'":
            escaped = command[index + 1 : index + 2]
            literal = escaped != '' and escaped in ('$`' if quote == '"' else SPECIAL)
            kept.append('' if escaped == '\n' else escaped.translate(QUOTED) if literal else command[index : index + 2])
            index += 2

            continue

        if quote == '' and is_comment(command, index):
            end = command.find('\n', index)
            index = len(command) if end == -1 else end

            continue

        if character == '`' and quote != "'":
            kept.append(')' if ticked else '$(')
            ticked = not ticked
            index += 1

            continue

        if character in '\'"' and quote in ('', character):
            quote = '' if quote == character else character

        literal = quote == "'" or (quote == '"' and character not in '$()' and command[index - 1 : index + 1] != '${')
        kept.append(character.translate(QUOTED) if literal else character)
        index += 1

    return ''.join(kept) if quote == '' and not ticked else None


def lex_segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=OPERATORS)
    lexer.whitespace = ' \t\r'
    lexer.whitespace_split = True
    lexer.commenters = ''
    segments = [[]]

    for token in lexer:
        if token != '' and set(token) <= set(OPERATORS):
            segments += [[e] for e in token if e in '()'] + [[]]

            continue

        segments[-1].append(token)

    return [e for e in segments if len(e) > 0]


def split_segments(command: str) -> list[list[str]]:
    text = drop_comments(read_heredocs(command)[0])

    if text is None:
        return [['\0', *command.split()]]

    text = re.sub(r'(?<!&)&>', '>', re.sub(r'\d*[<>]&(\d+|-)', ' ', text))

    try:
        return lex_segments(text)

    except ValueError:
        segments: list[list[str]] = []

        for line in text.split('\n'):
            try:
                segments += lex_segments(line)

            except ValueError:
                segments.append(['\0', *line.split()])

        return segments


def takes_value(word: str) -> bool:
    return word in VALUED or word in GLOBALS or re.fullmatch(r'-[A-Za-z]*[mFCct]', word) is not None


def clean_words(words: list[str]) -> list[str]:
    kept = []
    skip = False

    for index, word in enumerate(words):
        redirect = REDIRECTS.fullmatch(word)

        if skip:
            skip = False

        elif word.startswith('#') and (index == 0 or not takes_value(words[index - 1])):
            break

        elif redirect is not None and (index == 0 or not takes_value(words[index - 1])):
            skip = redirect.group(1) == ''

        else:
            kept.append(word)

    return kept


def expand_word(word: str, variables: dict[str, str]) -> str:
    return re.sub(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))', lambda x: variables.get(x.group(1) or x.group(2), os.environ.get(x.group(1) or x.group(2), x.group(0))), word)


def resolve_path(directory: Path | None, text: str) -> Path | None:
    try:
        return (directory / str(Path(text).expanduser()).translate(PLAIN)).resolve() if directory is not None and re.search(r'[$`]', text) is None else None

    except RuntimeError:
        return None


def parse_git(words: list[str], directory: Path | None) -> tuple[Path | None, str, list[str]]:
    index = 1

    while index < len(words) and words[index].startswith('-'):
        if words[index] == '-C' and index + 1 < len(words):
            directory = resolve_path(directory, words[index + 1])

        index += 2 if words[index] in ('-C', *GLOBALS) else 1

    if index >= len(words):
        return directory, '', []

    return directory, words[index], words[index + 1 :]


def parse_commit(args: list[str]) -> dict[str, Any]:
    commit = {'all': False, 'amend': False, 'include': False, 'skip': False, 'unknown': False, 'paths': []}
    index = 0

    while index < len(args):
        arg = args[index]

        if arg == '--':
            commit['paths'] += args[index + 1 :]

            break

        if arg.startswith('--'):
            name = arg.split('=')[0]
            commit['all'] |= name == '--all'
            commit['amend'] |= name == '--amend'
            commit['include'] |= name == '--include'
            commit['skip'] |= name in ('--dry-run', '--porcelain', '--short', '--long', '--patch', '--interactive')
            commit['unknown'] |= name == '--pathspec-from-file'
            index += 2 if name in VALUED and '=' not in arg else 1

            continue

        if arg.startswith('-') and len(arg) > 1:
            for position, letter in enumerate(arg[1:]):
                if letter in 'mFCct':
                    index += 1 if position == len(arg) - 2 else 0

                    break

                if letter in 'uS':
                    break

                commit['all'] |= letter == 'a'
                commit['include'] |= letter == 'i'
                commit['skip'] |= letter == 'p'

            index += 1

            continue

        commit['paths'].append(arg)
        commit['unknown'] |= DYNAMIC.search(arg) is not None
        index += 1

    commit['paths'] = [e.translate(PLAIN) for e in commit['paths']]

    return commit


def find_targets(words: list[str], directory: Path | None, variables: dict[str, str]) -> list[Path | None]:
    targets = []

    for index, word in enumerate(words):
        operator = OUTPUTS.match(word)

        if operator is not None:
            target = word[operator.end() :] or next(iter(words[index + 1 : index + 2]), '')
            targets.append(resolve_path(directory, expand_word(target, variables)))

    return targets


def find_overlap(writes: list[tuple[str, Path | None]], place: Path | None) -> str:
    root = Path(git(place, 'rev-parse', '--show-toplevel').stdout.strip()) if place is not None and len(writes) > 0 else None

    return next((name for name, target in writes if root is None or target is None or target.is_relative_to(root)), '')


def keeps_files(subcommand: str, args: list[str]) -> bool:
    words = [e for e in args if e not in ('-q', '--quiet')]

    return len(words) == 2 and words[0] in {'switch': ('-c', '-C', '--create', '--force-create'), 'checkout': ('-b', '-B')}.get(subcommand, ()) and not words[1].startswith('-')


def is_git(word: str) -> bool:
    return word == 'git' or word.endswith('/git')


def find_scripts(words: list[str]) -> list[tuple[str, str]]:
    scripts = []

    for index, word in enumerate(words):
        option = next((i for i in range(index + 1, len(words) - 1) if re.fullmatch(r'-[A-Za-z]*c[A-Za-z]*', words[i]) is not None), None) if Path(word).name in SUBSHELLS else None

        if word == 'eval':
            scripts.append((' '.join(words[index + 1 :]).translate(PLAIN), '`eval`'))

        elif option is not None:
            scripts.append((words[option + 1].translate(PLAIN), f'`{Path(word).name} {words[option]}`'))

    return scripts + [(e.translate(PLAIN), 'a quoted `$(…)`') for e in words if '$(' in e]


def find_commits(command: str, cwd: Path | None) -> tuple[list[tuple[Path | None, dict[str, Any], list[tuple[Path | None, str, list[str]]]]], str]:
    directory = cwd
    folders = []
    variables = {}
    stages = []
    commits = []
    writes: list[tuple[str, Path | None]] = []
    unknown = ''

    for head, body, expands in read_heredocs(command)[1]:
        scripts = [(body, 'a commit in a heredoc fed to a shell')] if any(Path(e).name in SUBSHELLS for e in head.split()) else []
        scripts += [(e, 'a commit inside a `$(…)` in a heredoc') for e in scan_shell(body, 'body')[2]] if expands else []
        nested = [(e, reason) for script, reason in scripts for e in find_commits(script, cwd)[0]]
        commits += [(place, {**commit, 'unknown': True}, found) for (place, commit, found), _ in nested]
        unknown = unknown or (nested[0][1] if len(nested) > 0 else '')

    for segment in split_segments(command):
        if segment in (['('], [')']):
            folders += [directory] if segment == ['('] else []
            directory = folders.pop() if segment == [')'] and len(folders) > 0 else directory

            continue

        if segment[:1] == ['\0']:
            broken = next((i for i, e in enumerate(segment) if is_git(e) and parse_git(segment[i:], directory)[1] == 'commit'), None)
            commits += [(directory, {**parse_commit([]), 'unknown': True}, [])] if broken is not None else []
            unknown = unknown or ('a line that does not parse' if len(commits) == 0 or broken is not None else '')

            continue

        words = clean_words(segment)
        known = {**variables, **({'PWD': str(directory)} if directory is not None else {})}
        assignments = [e for e in itertools.takewhile(lambda x: NAMES.match(x) is not None, words)]
        words = [expand_word(e, known) for e in words[len(assignments) :]]
        exports = [e for e in [*assignments, *(words[1:] if words[:1] == ['export'] else [])] if NAMES.match(e) is not None]
        steering = [e for e in exports if e.startswith('GIT_') and IDENTITY.match(e) is None]

        if len(words) == 0 or words[0] == 'export':
            variables |= {k: expand_word(v, known).translate(PLAIN) for k, v in (e.split('=', 1) for e in exports)}
            unknown = unknown or (f'`{steering[0]}`' if len(steering) > 0 and len(commits) == 0 else '')

            continue

        if len(steering) > 0 and (len(commits) == 0 or any(is_git(e) and parse_git(words[i:], directory)[1] in ('commit', *STAGES) for i, e in enumerate(words))):
            unknown = unknown or f'`{steering[0]}`'

        if words[0] in ('cd', 'pushd'):
            target = next((e for e in words[1:] if not e.startswith('-') or e == '-'), '~')
            directory = resolve_path(directory, target) if target != '-' else None
            unknown = unknown or (f'{words[0]} {target}' if directory is None and len(commits) == 0 else '')

            continue

        nested = [(e, label) for script, label in find_scripts(words) for e in find_commits(script, directory)[0]]

        if len(nested) > 0:
            commits += [(place, {**commit, 'unknown': True}, found) for (place, commit, found), _ in nested]
            unknown = unknown or f'a commit inside {nested[0][1]}'

            continue

        wrapped = next((i for i, e in enumerate(words) if i > 0 and is_git(e) and parse_git(words[i:], directory)[1] == 'commit'), None)

        if wrapped is not None:
            place, _, args = parse_git(words[wrapped:], directory)
            commits.append((place, parse_commit(args), []))
            unknown = unknown or f'`{words[0]}` around `git commit`'

            continue

        if not is_git(words[0]):
            harmless = words[0] in HARMLESS or (words[0] in CHECKERS and '-n' in words[1:]) or words[:2] == ['command', '-v']
            writes += [(words[0], e) for e in find_targets(segment, directory, known)] if len(commits) == 0 else []
            unknown = unknown or ('' if harmless or len(commits) > 0 else words[0])

            continue

        place, subcommand, args = parse_git(words, directory)
        alias = git(place, 'config', '--get', f'alias.{subcommand}').stdout.strip() if place is not None and subcommand not in ('', 'commit', *STAGES, *READS) else ''

        if re.match(r'(!\s*git\s+)?commit\b', alias) is not None:
            commits.append((place, {**parse_commit(args), 'unknown': True}, list(stages)))
            unknown = unknown or f'`git {subcommand}`, an alias for `{alias}`'

        elif subcommand == 'commit':
            unknown = unknown or (find_overlap(writes, place) if len(commits) == 0 else '')
            commits.append((place, parse_commit(args), list(stages)))

        elif subcommand in STAGES:
            dynamic = [e for e in args if DYNAMIC.search(e) is not None]
            unknown = unknown or (f'`git {subcommand} {dynamic[0]}`' if len(dynamic) > 0 and len(commits) == 0 else '')
            stages.append((place, subcommand, [e.translate(PLAIN) for e in args]))

        elif subcommand not in READS and not keeps_files(subcommand, args) and len(commits) == 0:
            unknown = unknown or f'git {subcommand}'

    return commits, unknown.translate(PLAIN)


def stage_environment(root: Path, staging: Path) -> dict[str, str]:
    (staging / 'objects').mkdir(parents=True, exist_ok=True)

    return {**os.environ, 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_INDEX_FILE': str(staging / 'index'), 'GIT_OBJECT_DIRECTORY': str(staging / 'objects'), 'GIT_ALTERNATE_OBJECT_DIRECTORIES': find_objects(root), 'GIT_OPTIONAL_LOCKS': '0'}


def place_index(root: Path, staging: Path) -> None:
    index = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'index').stdout.strip())

    if index.exists():
        shutil.copy2(index, staging / 'index')


def stage_snapshot(root: Path, place: Path, commit: dict[str, Any], stages: list[tuple[Path, str, list[str]]], staging: Path, copy: Path) -> tuple[dict[str, str], str]:
    def _run(directory: Path, *args: str, stdin: str | None = None) -> str:
        out = git(directory, *args, stdin=stdin, environment=adding if args[0] in ('add', 'update-index') else environment)
        message = (out.stderr.strip() or out.stdout.strip()).split('\n')[0]

        return f'`git {args[0]}` failed: {message}' if out.returncode != 0 else ''

    environment = stage_environment(root, staging)
    adding = {k: v for k, v in environment.items() if k != 'GIT_ALTERNATE_OBJECT_DIRECTORIES'}
    place_index(root, staging)

    for directory, subcommand, args in stages:
        error = _run(directory, *(['add', *args] if subcommand == 'add' else ['rm', '--cached', *args]))

        if error != '':
            return environment, error

    error = _run(place, 'add', '--update') if commit['all'] else ''

    if error == '' and len(commit['paths']) > 0:
        listed = git(place, 'ls-files', '-t', '-z', '--full-name', '--', *commit['paths'], environment=environment).stdout.split('\0')
        known = '\0'.join(e[2:] for e in listed if not e.startswith('S'))
        error = _run(root, 'read-tree', find_parent(root, False)) if not commit['include'] else ''
        error = error or _run(root, 'update-index', '--add', '--remove', '--replace', '-z', '--stdin', stdin=known)

    return environment, error or _run(root, *UNPACK, f'--prefix={copy}/')


def survey_pyright(check: dict[str, Any], environment: Path, checkouts: tuple[Path, ...], home: Path, sources: list[str], outside: bool, shares: int, folder: Path, relpaths: list[str]) -> tuple[dict[str, list[Finding]], str, bool]:
    parts = [relpaths] if len(relpaths) > 0 else [[e for e in list_files(folder / home) or [] if hashlib.sha256(e.encode()).digest()[0] % shares == n] for n in range(shares)]
    results, error, reached = run_pyright(check, shadow_environment(environment, checkouts, folder), folder, folder / home, [e for e in parts if len(e) > 0] or [[]], [folder / e for e in sources if (folder / e).is_dir()])

    return results, error, reached or outside


def survey_ty(check: dict[str, Any], environment: Path, checkouts: tuple[Path, ...], home: Path, sources: list[str], outside: bool, folder: Path, relpaths: list[str]) -> tuple[dict[str, list[Finding]], str, bool]:
    results, error, reached = run_ty_project(check, shadow_environment(environment, checkouts, folder), folder, folder / home, relpaths, [folder / e for e in sources if (folder / e).is_dir()])

    return results, error, reached or outside


def pick_unchanged(results: dict[str, list[Finding]], bases: dict[str, list[Finding]], home: Path, changed: list[str], tree: Path) -> dict[str, list[Finding]]:
    findings = {}

    for relpath, found in results.items():
        content = read_file(tree / home / relpath) or ''
        findings[relpath] = pick_new(found, bases.get(relpath, []), set(), content, content) if (home / relpath).as_posix() not in changed else []

    return {k: v for k, v in findings.items() if len(v) > 0}


def check_unchanged(session: str, label: str, run: Survey, key: str, home: Path, changed: list[str], synced: bool, tree: Path, base_tree: Path) -> tuple[dict[str, list[Finding]], list[str]]:
    results, error, reached = run(tree, [])
    fingerprints = (fingerprint_tree(tree), fingerprint_tree(base_tree))

    if error == '' and not reached and fingerprints[0] != '':
        save_results(f'{key}|{fingerprints[0]}', results)

    bases, base_error = cache_results(f'{key}|{fingerprints[1] or identify_tree(base_tree)}', functools.partial(run, base_tree, []), reached) if error == '' and (base_tree / home).is_dir() else ({}, '')
    where = 'at the repository root' if home == Path('.') else f'`{home}`'

    if error or base_error:
        return {}, notify_once(session, f'`{label}` failed over the whole project {where}, so findings in files this commit doesn\'t change are missing: {error or base_error}')

    findings = pick_unchanged(results, bases, home, changed, tree)

    olds = [e for e in sorted(findings) if (base_tree / home / e).is_file()]

    if len(olds) > 0:
        with ThreadPoolExecutor(2) as pool:
            (results, error, _), (bases, base_error, _) = pool.map(run, (tree, base_tree), (olds, olds))

        if error == '' and base_error == '':
            findings = {k: v for k, v in findings.items() if k not in olds} | pick_unchanged(results, bases, home, changed, tree)

    return {(home / k).as_posix(): v if synced else [(line, source + DRIFT, text) for line, source, text in v] for k, v in findings.items()}, []


def run_linter(rule: dict[str, Any], command: str, tree: Path, folder: Path, relpaths: list[str]) -> tuple[dict[str, list[Finding]], str, bool]:
    paths = [str(tree / e) for e in relpaths]
    args = rule['command'][1:]
    size = 1 if any('$FILENAME' in e for e in args) else BATCH
    findings: dict[str, list[Finding]] = {}

    for start in range(0, max(1, len(paths)), size):
        batch = paths[start : start + size]
        path = batch[0] if size == 1 else ''
        given = [e for arg in args for e in (batch if arg == '$FILES' else [arg.replace('$FILENAME', path)])]
        out = run_tool([command, *given], folder, timeout=240, environment={**os.environ, **rule.get('env', {})})
        outputs = [COLORS.sub('', e).splitlines() for e in (out.stdout, out.stderr)]
        matched = False

        for lines in outputs:
            current = path

            for groups in [e.groupdict() for e in map(rule['pattern'].search, lines) if e is not None]:
                current = groups.get('file') or current
                place = Path(os.path.normpath(folder / current))
                matched = matched or groups['line'] is not None

                if groups['line'] is not None and place.is_relative_to(tree):
                    findings.setdefault(place.relative_to(tree).as_posix(), []).append((int(groups['line']), rule['name'], strip_tree(' '.join(groups['text'].split()), tree)))

        if out.returncode not in rule.get('exit_codes', [0, 1]) or (out.returncode != 0 and not matched):
            message = ' '.join([e.strip() for lines in reversed(outputs) for e in lines if e.strip() != ''][:SAMPLES])

            return {}, f'it ended with exit code {out.returncode} and said {strip_tree(shorten(message), tree) or "nothing"}', False

    return findings, '', False


def check_linter(table: dict[str, Any], session: str, name: str, relpaths: list[str], origins: dict[str, str], root: Path, main: Path, base: str, tree: Path) -> tuple[dict[str, list[Finding]], list[str]]:
    rule = load_linters()[0][name]
    program = rule['command'][0]
    listed = any(e == '$FILES' or '$FILENAME' in e for e in rule['command'])
    base_tree = extract_tree(root, main, base)
    folders: dict[Path, list[str]] = {}
    findings: dict[str, list[Finding]] = {}
    notices: list[str] = []

    def _find_folder(area: Path, relpath: str) -> Path | None:
        folders = [e for e in (area / relpath).parents if e.is_relative_to(area)]

        return next((e.relative_to(area) for e in folders if any(any(e.glob(marker)) for marker in rule['root'])), None) if 'root' in rule else Path('.')

    for relpath in relpaths:
        folder = _find_folder(tree, relpath)

        if folder is not None:
            folders.setdefault(folder, []).append(relpath)

    for folder, members in sorted(folders.items()):
        where = 'at the repository root' if folder == Path('.') else f'in `{folder}`'
        command = find_command([program], root / folder, root, main)
        command = command if command == '' else shutil.which(command, path=f'{Path(table["fingerprint"]["mason"]).parent / "bin"}:{os.environ.get("PATH", "")}') or ''

        if command == '':
            notices += notify_once(session, f'`{program}` isn\'t installed {where}, so `{name}` checks nothing there; tell the user') if not rule.get('optional', False) else []

            continue

        olds = {e: origins.get(e, e) for e in members if (base_tree / origins.get(e, e)).is_file()}
        known = _find_folder(base_tree, next(iter(olds.values()), members[0])) is not None
        files = [e for e in members if (tree / e).is_file()] if listed else []
        modules = ''.join(stamp(e / folder / 'node_modules' / '.package-lock.json') for e in dict.fromkeys((root, main)))
        key = f'linter|{table["fingerprint"]["digest"]}|{identify_tree(base_tree)}|{folder}|{stamp_tool(command)}|{modules}|{rule}|{sorted(olds.values()) if listed else ""}'
        results, error, _ = run_linter(rule, command, tree, tree / folder, files) if len(files) > 0 or not listed else ({}, '', False)
        survey = functools.partial(run_linter, rule, command, base_tree, base_tree / folder, sorted(olds.values()) if listed else [])
        bases, base_error = cache_results(key, survey, False) if known and (base_tree / folder).is_dir() and (len(olds) > 0 or not listed) else ({}, '')

        if error or base_error:
            notices += notify_once(session, f'`{name}` failed {where}, so its findings are missing: {error or base_error}')

            continue

        for relpath, found in results.items():
            before, after = read_file(base_tree / origins.get(relpath, relpath)), read_file(tree / relpath) or ''
            scope = find_changes(before, after)
            picked = pick_new(found, bases.get(origins.get(relpath, relpath), []), scope, before, after)
            findings[relpath] = [e for e in picked if known or scope is None or e[0] in scope] if relpath in files or not listed else []

    return {k: v for k, v in findings.items() if len(v) > 0}, notices


def check_project(table: dict[str, Any], session: str, name: str, relpaths: list[str], origins: dict[str, str], root: Path, main: Path, base: str, tree: Path) -> tuple[dict[str, list[Finding]], list[str], dict[str, str]]:
    findings: dict[str, list[Finding]] = {}
    notices: list[str] = []
    labels: dict[str, str] = {}
    base_tree = extract_tree(root, main, base)
    digest = table['fingerprint']['digest']

    if name in load_linters()[0]:
        return *check_linter(table, session, name, relpaths, origins, root, main, base, tree), labels

    if name == 'pyright':
        projects: dict[Path, list[str]] = {}
        homes: dict[Path, tuple[Path, bool]] = {}

        for relpath in relpaths:
            project = find_project((tree / relpath).parent, tree)
            projects.setdefault(project.relative_to(tree), []).append(relpath)

        for project, members in projects.items():
            home = find_workspace(tree / project, tree).relative_to(tree)
            environment, notice, synced = find_environment(main / home, root / home, (root, main))
            notices += notify_once(session, notice) if notice != '' else []
            check = table['checks']['pyright']
            sources = find_sources(environment, (root, main), project.as_posix())
            files = [e for e in members if (tree / e).is_file() and Path(e).name not in (*CONFIGURED, 'pyproject.toml')]
            shadow = shadow_environment(environment, (root, main), tree)
            results, error, reached = run_pyright(check, shadow, tree, tree / project, [[Path(e).relative_to(project).as_posix() for e in files]], [tree / e for e in sources if (tree / e).is_dir()]) if len(files) > 0 else ({}, '', False)
            olds = sorted(Path(origins.get(e, e)).relative_to(project).as_posix() for e in files if (base_tree / origins.get(e, e)).is_file())
            packages = stamp(next(environment.glob('lib/python*/site-packages'), environment))
            paths = [base_tree / e for e in sources if (base_tree / e).is_dir()]
            key = f'pyright|{digest}|{identify_tree(base_tree)}|{project}|{olds}|{environment}|{packages}|{sources}'
            survey = functools.partial(run_pyright, check, shadow_environment(environment, (root, main), base_tree), base_tree, base_tree / project, [olds], paths)
            bases, base_error = cache_results(key, survey, reached or reach_environment(environment, (root, main))) if len(olds) > 0 else ({}, '')

            if error or base_error:
                notices += notify_once(session, f'`pyright` failed, so its findings are missing: {error or base_error}')

                continue

            homes[home] = (environment, synced)

            for relpath, found in results.items():
                full = (project / relpath).as_posix()
                previous = bases.get(Path(origins.get(full, full)).relative_to(project).as_posix(), [])
                before, after = read_file(base_tree / origins.get(full, full)), read_file(tree / full) or ''
                picked = pick_new(found, previous, find_changes(before, after), before, after)
                findings[full] = findings.get(full, []) + (picked if synced else [(line, source + DRIFT, text) for line, source, text in picked])

        for home, (environment, synced) in sorted(homes.items()):
            sources = find_sources(environment, (root, main), home.as_posix())
            packages = stamp(next(environment.glob('lib/python*/site-packages'), environment))
            check = table['checks']['pyright']
            folders = [e / home for e in (tree, base_tree) if (e / home).is_dir()]
            shares = 0 if any(list_files(e) is None for e in folders) else SHARES if len(os.sched_getaffinity(0)) >= SHARES else 1
            key = f'pyright|{digest}|{stamp_tool(check["command"])}|{home}|{shares}|{environment}|{packages}|{sources}'
            survey = functools.partial(survey_pyright, check, environment, (root, main), home, sources, reach_environment(environment, (root, main)), shares)
            found, more = check_unchanged(session, 'pyright', survey, key, home, relpaths, synced, tree, base_tree)
            notices += more
            findings |= {k: findings.get(k, []) + v for k, v in found.items()}

    if name == 'ty':
        check = table['checks']['ty']

        for home in sorted({find_workspace(find_project((tree / e).parent, tree), tree).relative_to(tree) for e in relpaths}):
            environment, _, synced = find_environment(main / home, root / home, (root, main))
            sources = find_sources(environment, (root, main), home.as_posix())
            packages = stamp(next(environment.glob('lib/python*/site-packages'), environment))
            survey = functools.partial(survey_ty, check, environment, (root, main), home, sources, reach_environment(environment, (root, main)))
            found, more = check_unchanged(session, 'ty check', survey, f'ty|{digest}|{stamp_tool(check["command"])}|{home}|*|{environment}|{packages}|{sources}|{stamp(TYCONFIG)}', home, relpaths, synced, tree, base_tree)
            notices += more
            findings |= {k: findings.get(k, []) + v for k, v in found.items()}

    if name == 'tsc':
        settings = [e for e in relpaths if TSCONFIG.search(e) is not None]
        unread = [e for e in relpaths if (tree / e).is_file() and Path(e).suffix not in SCRIPTS and e not in settings]
        notices += [e for relpath in unread for e in notify_once(session, f'`{relpath}` is TypeScript in your Neovim, but tsc reads only files with a TypeScript or JavaScript extension, so tsc doesn\'t check it')]
        configs, gaps = pick_tsconfigs(table, [e for e in relpaths if e not in [*unread, *settings]], tree, root, main, base_tree)
        configs = pick_owners(settings, tree, base_tree) | configs
        notices += [e for gap in gaps for e in notify_once(session, f'`tsc` checks no types there, since {gap}; tell the user')]

        for config, members in sorted(configs.items()):
            project = config.parent
            command = find_command(table['checks']['tsc']['command'], root / project, root, main)

            if command == '':
                notices += notify_once(session, f'No project TypeScript for `{project}`, tsc is skipped there')

                continue

            kept = (base_tree / config).is_file() and (len(members) == 0 or not config.name.startswith('.diagnostics.'))
            olds = [config] if kept else sorted(pick_tsconfigs(table, [origins.get(e, e) for e in members], base_tree, root, main)[0])
            where = 'at the repository root' if project == Path('.') else f'in `{project}`'
            results, error, bases, base_error, hidden, route = {}, '', {}, '', '', ''
            version = read_version(command)
            major = version.split('.')[0]

            if version != '' and major not in INTERFACE and major not in map(str, table.get('typescript', {}).get('accepted', [])):
                reason = f'This project uses TypeScript {version}, which the diagnostics check has no tested route for yet, so it runs the `tsc` command, where a syntax error or a config error hides every type error'
                notices += notify_once(session, f'{reason}. Ask the user whether to keep that for TypeScript {major} (they record it with `/sync-languages`) or to have a route for it added.')

            for route in dict.fromkeys([pick_route(command), '']):
                results, error, reached = run_tsc(command, tree, config, route)
                bases, base_error, hidden = {}, '', ''

                for old in olds if error == '' else []:
                    modules = ''.join(stamp(e / old.parent / 'node_modules' / name) for e in dict.fromkeys((root, main)) for name in ('', '.package-lock.json'))
                    found, base_error = cache_results(f'tsc|{digest}|{identify_tree(base_tree)}|{old}|{command}|{modules}|{route}|{HELPER}', functools.partial(run_tsc, command, base_tree, old, route), reached)
                    bases = {e: sorted((Counter(map(tuple, bases.get(e, []))) | Counter(map(tuple, found.get(e, [])))).elements()) for e in {*bases, *found}}
                    hidden = hidden or (find_syntax(command, base_tree, old, found) if route == '' and base_error == '' else '')

                    if base_error:
                        break

                broken = next((e for e in (error, base_error) if e.startswith(BROKEN)), '')

                if broken == '':
                    break

                notices += notify_once(session, f'{broken}, so tsc runs as a command {where}, and a syntax error or a config error there hides every type error; tell the user')

            problems = [e for e in results if TSCONFIG.search(e) is not None]
            notices += notify_once(session, f'tsc reports a problem in `{problems[0]}`: {results[problems[0]][0][2]}') if len(problems) > 0 else []
            stopped = find_syntax(command, tree, config, results) if error == '' and route == '' else ''
            notices += notify_once(session, f'tsc stops at the syntax error in `{stopped}`, so it doesn\'t check types {where} until that is fixed') if stopped != '' else []

            if error or base_error:
                notices += notify_once(session, f'`tsc` failed, so its findings are missing: {error or base_error}')

                continue

            for relpath, found in results.items():
                before, after = read_file(base_tree / origins.get(relpath, relpath)), read_file(tree / relpath) or ''
                picked = pick_new(found, bases.get(origins.get(relpath, relpath), []), find_changes(before, after), before, after)
                picked = [(line, source + HIDDEN, text) for line, source, text in picked] if hidden != '' and before == after else picked
                findings[relpath] = sorted((Counter(findings.get(relpath, [])) | Counter(picked)).elements())

            if any(e[1].endswith(HIDDEN) for found in findings.values() for e in found):
                notice = f'The parent commit has a syntax error in `{hidden}`, so tsc checked no types there: type errors in files this commit doesn\'t change were hidden by it, so they are listed but don\'t refuse this commit'
                notices += notify_once(session, notice)

    if name == 'cargo':
        check = table['checks']['cargo']
        workspaces: set[Path] = set()
        strays: list[str] = []

        def _locate(folder: Path) -> subprocess.CompletedProcess[str]:
            return run([check['command'], 'locate-project', '--workspace', '--message-format', 'plain', '--offline'], cwd=folder)

        if shutil.which(check['command']) is None:
            return {}, [*notices, *notify_once(session, f'`{check["command"]}` is missing, so `cargo {check["subcommand"]}` is skipped')], labels

        for relpath in relpaths:
            package = find_upward((tree / relpath).parent, ('Cargo.toml',), tree)

            if package is None:
                strays.append(relpath)

                continue

            located = _locate(package)

            if located.returncode == 0:
                workspaces.add(Path(os.path.relpath(Path(located.stdout.strip()).parent, tree)))

                continue

            manifest = (package / 'Cargo.toml').relative_to(tree)
            reason = explain_cargo(located, package)

            if (base_tree / manifest).is_file() and _locate((base_tree / manifest).parent).returncode == 0:
                findings[manifest.as_posix()] = [(1, 'cargo', reason)]

            else:
                notices += notify_once(session, f'`cargo {check["subcommand"]}` can\'t read `{manifest}` ({reason}), so nothing is checked there; tell the user')

        if len(strays) > 0:
            notices += notify_once(session, f'`cargo {check["subcommand"]}` checks only files of a Cargo package, so it doesn\'t check {list_names(strays)}; tell the user')

        for workspace in sorted(workspaces):
            target = CACHE / 'cargo' / hashlib.sha256(os.path.normpath(main / workspace).encode()).hexdigest()[:16]
            results, error, reached = run_cargo(check, tree, tree / workspace, target)
            toolchain = run([check['command'], '--version'], cwd=tree / workspace).stdout.strip()
            key = f'cargo|{digest}|{identify_tree(base_tree)}|{workspace}|{toolchain}|{stamp(main / workspace / "Cargo.lock")}|{stamp(CARGOHOME / "config.toml")}'
            bases, base_error = cache_results(key, functools.partial(run_cargo, check, base_tree, base_tree / workspace, target), reached) if (base_tree / workspace / 'Cargo.toml').is_file() else ({}, '')

            if OFFLINE in (error, base_error):
                notices += notify_once(session, f'`cargo {check["subcommand"]}` can\'t check `{root / workspace}` offline because {OFFLINE}, so its findings are missing: ask the user to run `cargo fetch` there or to open the project in Neovim')

                continue

            if error or base_error:
                notices += notify_once(session, f'`cargo {check["subcommand"]}` failed, so its findings are missing: {error or base_error}')

                continue

            for relpath, found in results.items():
                location = Path(os.path.normpath(tree / workspace / relpath))
                full = location.relative_to(tree).as_posix() if location.is_relative_to(tree) else AREAS.sub('', location.as_posix())
                labels |= {full: f'{name}; file names in its messages count from `{workspace.as_posix()}/`'} if workspace != Path('.') else {}
                previous = bases.get(os.path.relpath(tree / origins[full], tree / workspace) if full in origins else relpath, [])
                before, after = read_file(base_tree / origins.get(full, full)), read_file(tree / full) or ''
                findings[full] = findings.get(full, []) + pick_new(found, previous, find_changes(before, after), before, after)

    return {k: v for k, v in findings.items() if len(v) > 0}, notices, labels


def count_refusals(session: str, root: Path, refused: bool) -> int:
    path = CACHE / 'sessions' / f'{session}.refusals.json'
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path.with_name(f'{session}.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        counts: dict[str, int] = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        counts[str(root)] = counts.get(str(root), 0) + 1 if refused else 0
        save_file(path, json.dumps(counts))

    return counts[str(root)]


def remember_commit(session: str, staged: str) -> None:
    path = CACHE / 'sessions' / f'{session}.commits.json'
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path.with_name(f'{session}.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        staged_trees: list[str] = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        save_file(path, json.dumps([*staged_trees[-19:], staged]))


def recall_commit(session: str, staged: str) -> bool:
    path = CACHE / 'sessions' / f'{session}.commits.json'

    return staged in (json.loads(path.read_text(encoding='utf-8')) if path.exists() else [])


def remember_conclusion(session: str, root: Path) -> None:
    log = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'logs/HEAD').stdout.strip()).resolve()
    head = git(root, 'rev-parse', '--verify', '--quiet', 'HEAD').stdout.strip()
    path = CACHE / 'sessions' / f'{session}.reflogs.json'
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path.with_name(f'{session}.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        state = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        save_file(path, json.dumps(state | {'handled': [*state.get('handled', [])[-19:], [str(log), head]]}))


def list_checkouts(project: Path) -> list[Path]:
    return [e for e in [project, *[checkout for folder in find_gitdirs(project) for _, checkout in list_worktrees(folder)]] if (e / '.git').exists()]


def find_sequences(root: Path) -> list[str]:
    folder = Path(git(root, 'rev-parse', '--absolute-git-dir').stdout.strip())
    stored = (folder / 'reftable').is_dir()

    return [k for k in SEQUENCES if (folder / k).exists() or (stored and has_commit(root, k))]


def find_gitdirs(project: Path) -> list[Path]:
    folder = project / '.git'

    if folder.is_file():
        folder = (project / (read_file(folder) or '').removeprefix('gitdir: ').strip()).resolve()

    return [folder] if folder.is_dir() else sorted(e.parent for e in project.glob('*/worktrees'))


def list_worktrees(folder: Path) -> list[tuple[Path, Path]]:
    return [(e.parent, Path(os.path.normpath(e.parent / (read_file(e) or '').strip())).parent) for e in sorted(folder.glob('worktrees/*/gitdir'))]


def find_reflogs(project: Path) -> list[tuple[Path, Path]]:
    logs = []

    for folder in find_gitdirs(project):
        logs.append((folder / 'logs' / 'HEAD', project))

        if not (folder / 'commondir').exists():
            logs += [(inner / 'logs' / 'HEAD', checkout) for inner, checkout in list_worktrees(folder)]
            logs += [(e, project) for e in sorted((folder / 'logs' / 'refs' / 'heads').rglob('*'))]

    return [(log, checkout) for log, checkout in logs if log.is_file() or find_tables(log).is_file()]


def find_tables(log: Path) -> Path:
    return log.parents[1] / 'reftable' / 'tables.list'


def read_tables(folder: Path, since: float) -> list[tuple[str, str, str, str]]:
    names = ['HEAD'] if (folder / 'commondir').exists() else ['HEAD', '--branches']
    lines = git(folder, 'log', '--walk-reflogs', '--no-show-signature', '--date=unix', '--format=%gD%x09%H%x09%gs', *names).stdout.splitlines()
    previous: dict[str, str] = {}
    entries: list[tuple[str, str, str, str]] = []

    for line in reversed(lines):
        selector, new, message = line.split('\t', 2)
        name, moment = selector.removesuffix('}').rsplit('@{', 1)
        action, _, subject = message.partition(': ')
        entries += [(previous.get(name, ''), new, action, subject)] if int(moment) >= int(since) else []
        previous[name] = new

    return entries


def read_reflog(path: Path, start: int | None, end: int, since: float) -> list[tuple[str, str, str, str]]:
    if not path.is_file():
        return read_tables(path.parents[1], since) if start != end else []

    offset = 0 if start is None or end < start else start

    try:
        with open(path, 'rb') as handle:
            handle.seek(offset)
            lines = handle.read(end - offset).decode(errors='replace').splitlines()

    except OSError:
        return []

    found = [REFLOG.match(e) for e in lines]

    return [(e.group(1), e.group(2), e.group(4), e.group(5) or '') for e in found if e is not None and (offset == start or int(e.group(3)) >= int(since))]


def track_reflogs(session: str, audit: bool, background: bool) -> list[tuple[Path, str, str, str, str]]:
    projects = load_projects()
    path = CACHE / 'sessions' / f'{session}.reflogs.json'
    entries = []
    concluded = set()

    if len(projects) == 0:
        return []

    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path.with_name(f'{session}.lock'), 'w', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        state = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        known, handled, sizes = state.get('sizes', {}), state.get('handled', []), {}
        audit = audit or state.get('background', False)

        for project in projects:
            for log, checkout in find_reflogs(project):
                sizes[str(log)] = log.stat().st_size if log.is_file() else find_tables(log).stat().st_mtime_ns
                entries += [(checkout, str(log.resolve()), *e) for e in read_reflog(log, known.get(str(log)), sizes[str(log)], state.get('time', 0))] if audit and str(project) in state.get('projects', []) else []

        for _, log, old, new, action, _ in entries:
            marker = [log, old if old.strip('0') != '' else '']

            if action in MADE and marker in handled:
                handled.remove(marker)
                concluded.add(new)

        save_file(path, json.dumps({'sizes': sizes, 'projects': [str(e) for e in projects], 'background': state.get('background', False) or background, 'time': time.time(), 'handled': handled}))

    return [(checkout, old, new, action, subject) for checkout, _, old, new, action, subject in entries if new not in concluded]


def stage_commit(root: Path, commit: str, staging: Path, copy: Path) -> tuple[dict[str, str], str]:
    environment = stage_environment(root, staging)

    for args in (['read-tree', commit], [*UNPACK, f'--prefix={copy}/']):
        out = git(root, *args, environment=environment)

        if out.returncode != 0:
            message = (out.stderr.strip() or out.stdout.strip()).split('\n')[0]

            return environment, f'`git {args[0]}` failed: {message}'

    return environment, ''


def audit_commit(session: str, checkout: Checkout, old: str, new: str, made: str) -> tuple[list[str], bool]:
    root = checkout[0]
    fields = git(root, 'rev-parse', f'{new}^{{tree}}', f'{new}^@').stdout.split()
    before = git(root, 'rev-parse', '--verify', '--quiet', f'{old}^{{tree}}').stdout.strip() if old.strip('0') != '' else ''

    if len(fields) not in (1, 2) or recall_commit(session, fields[0]) or fields[0] == before:
        return [], False

    parent = fields[1] if len(fields) == 2 else git(root, 'hash-object', '-t', 'tree', '/dev/null').stdout.strip()
    lines, refused = inspect_commit(session, checkout, parent, False, functools.partial(stage_commit, root, new), made)

    return (lines, True) if refused else ([f'{made}, so it was checked now and passes:', *lines] if len(lines) > 0 else [], False)


def audit_commits(event: dict[str, Any]) -> tuple[list[str], bool]:
    after = event['hook_event_name'] in ('PostToolUse', 'PostToolUseFailure')
    background = 'backgroundTaskId' in (event.get('tool_response') or {}) if after else event['hook_event_name'] == 'PreToolUse' and (event.get('tool_name') == 'Monitor' or bool(event['tool_input'].get('run_in_background')))
    place = 'during this command' if after else 'while a background command of this session ran'
    lines: list[str] = []
    refused = False
    seen = set()

    for folder, old, new, action, subject in track_reflogs(event['session_id'], after, background):
        if action not in MADE or new in seen:
            continue

        seen.add(new)
        made = f'Commit {new[:7]} ("{subject}") went into `{folder}` {place} without the diagnostics check'

        if time.monotonic() > DEADLINE:
            lines.append(f'{made}, and the check ran out of time before reaching it: tell the user it is not checked')

            continue

        found, blocking = audit_commit(event['session_id'], find_checkout(folder) or (folder, folder, folder), old, new, made)
        lines += found
        refused |= blocking

    return lines, refused


def guard_commits(root: Path) -> bool:
    hook = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks/pre-commit').stdout.strip())

    return re.search(r'diagnostics\.py\W*\s+pre-commit\b', read_file(hook) or '') is not None


def conclude_squash(root: Path, environment: dict[str, str]) -> bool:
    message = read_file(Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'SQUASH_MSG').stdout.strip())) or ''
    tip = re.search(r'^commit ([0-9a-f]{40,64})$', message, re.MULTILINE)
    merged = git(root, 'merge-tree', '--write-tree', '--name-only', 'HEAD', tip.group(1), environment=environment) if tip is not None else None

    if merged is None or merged.returncode not in (0, 1):
        return False

    result, *conflicted = merged.stdout.split('\n\n')[0].splitlines()
    changed = {e for e in git(root, 'diff', '--name-only', '-z', 'HEAD', result, environment=environment).stdout.split('\0') if e != ''} - set(conflicted)
    left = git(root, 'diff', '--cached', '--name-only', '--no-renames', '-z', result, environment=environment)

    return len(changed) > 0 and left.returncode == 0 and changed.isdisjoint(left.stdout.split('\0'))


def read_amend(pid: str) -> bool:
    try:
        args = Path(f'/proc/{pid}/cmdline').read_bytes().decode(errors='replace').split('\0')

    except OSError:
        return False

    return 'commit' in args and '--amend' in args


def copy_index(root: Path, staging: Path, copy: Path) -> tuple[dict[str, str], str]:
    index = Path(os.environ.get('GIT_INDEX_FILE') or git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'index').stdout.strip())
    environment = stage_environment(root, staging)
    shutil.copy2(index if index.is_absolute() else root / index, staging / 'index')
    out = git(root, *UNPACK, f'--prefix={copy}/', environment=environment)

    return environment, f'`git checkout-index` failed: {(out.stderr.strip() or out.stdout.strip()).splitlines()[0]}' if out.returncode != 0 else ''


def check_index(pid: str) -> tuple[list[str], bool]:
    session = os.environ.get('CLAUDE_CODE_SESSION_ID', '')
    checkout = find_checkout(Path.cwd())

    if session == '' or checkout is None:
        return [], False

    root = checkout[0]

    if recall_commit(session, git(root, 'write-tree').stdout.strip()):
        return [], False

    amend = read_amend(pid)

    lines, refused = inspect_commit(session, checkout, find_parent(root, amend), amend, functools.partial(copy_index, root))

    return keep_notices(session, lines), refused


def check_commit(event: dict[str, Any]) -> tuple[list[str], bool]:
    command = event['tool_input'].get('command') or ''

    if 'commit' not in command and 'git' not in command:
        return [], False

    commits, unknown = find_commits(command, Path(event['cwd']))
    listed = []

    for place, commit, stages in commits:
        checkout = find_checkout(place or Path(event['cwd']))

        if checkout is not None:
            listed.append((place, commit, stages, checkout))

    if len(listed) == 0:
        return ask_projects(event['session_id'], next((e for e, _, _ in commits if e is not None), Path(event['cwd']))) if len(commits) > 0 else [], False

    if all(e[1]['skip'] for e in listed):
        return [], False

    place, commit, stages, checkout = listed[0]
    root = checkout[0]
    stages = [(e, s, a) for e, s, a in stages if e is not None and (find_checkout(e) or (None,))[0] == root]

    if place is None or unknown != '' or len(commits) > 1 or commit['unknown']:
        if guard_commits(root):
            return [], False

        refusals = count_refusals(event['session_id'], root, True)
        warning = [f'This commit was refused {refusals} times in a row: stop, tell the user what keeps failing and ask them to find out why.'] if refusals >= PATIENCE else []
        reason = unknown or ('more than one commit' if len(commits) > 1 else 'a path it can\'t resolve')
        advice = 'Run `git commit` plainly as its own command: only `cd`, `git add` and `git rm` with plain paths before it, no wrapper, one commit per command.'

        return [*warning, f'The diagnostics check refused this command: it can\'t tell what the commit will contain, because of {reason}. {advice}'], True

    return inspect_commit(event['session_id'], checkout, find_parent(root, commit['amend']), commit['amend'], functools.partial(stage_snapshot, root, place, commit, stages))


def read_python(text: str, name: str) -> list[object]:
    try:
        data: Any = tomllib.loads(text)

    except ValueError:
        return []

    return [data.get('tool', {}).get(name), data.get('project', {}).get('requires-python')]


def find_configured(table: dict[str, Any], relpath: str, after: str, before: str | None) -> list[str]:
    name = Path(relpath).name
    names = [CONFIGURED[name]] if name in CONFIGURED else ['tsc'] if TSCONFIG.search(relpath) is not None else []
    names += [e for e in ('pyright', 'ty') if read_python(before or '', e) != read_python(after, e)] if name == 'pyproject.toml' else []

    return [e for e in names if before is not None and e in table['checks']]


def inspect_commit(session: str, checkout: Checkout, parent: str, amend: bool, stage: Callable[[Path, Path], tuple[dict[str, str], str]], made: str = '') -> tuple[list[str], bool]:
    root, main, project = checkout
    sequences = find_sequences(root) if made == '' else []
    concluded = [SEQUENCES[e] for e in sequences if e != 'SQUASH_MSG']

    if len(concluded) > 0:
        remember_conclusion(session, root)

        return [f'The diagnostics check skipped this commit because it concludes {concluded[0]}, whose changes are not all from this session'], False

    table, notices = load_table(session, project)

    if table is None:
        return notices, False

    CACHE.mkdir(parents=True, exist_ok=True)
    clear_leftovers()
    staging = Path(tempfile.mkdtemp(prefix='claude-diagnostics.snapshot.', dir=SCRATCH))
    reports: list[str] = []
    drifts: list[str] = []
    switches: list[str] = []
    sources = set()
    outside = set()
    holders = set()
    neighbours = set()
    faulty = set()
    late = []

    def _read(relpath: str) -> Source:
        return read_source(table, tree / relpath, read_blob(root, parent, origins.get(relpath, relpath)))

    def _check(relpath: str) -> tuple[list[Finding], list[str], bool]:
        return ([], [], False) if relpath in listed else check_file(table, session, root / relpath, files[relpath], origins.get(relpath, relpath), root, main, parent, tree, plans[relpath])

    def _detect(relpath: str) -> tuple[list[str], list[str]]:
        try:
            return list_checks(table, inspect_file(table, extract_tree(root, main, parent) / relpath)[0]), []

        except ValueError as failure:
            return [], notify_once(session, f'The diagnostics check can\'t tell the type of the deleted `{relpath}`, so the projects that may use it are not checked: {failure}')

    try:
        tree = build_mirror(staging / 'area', root, main)

        with ThreadPoolExecutor(1) as pool:
            survey = pool.submit(survey_ignored, root, main)
            environment, error = stage(staging, tree)

        notices += [e for notice in survey.result() for e in notify_once(session, notice)]

        if error == '' and 'SQUASH_MSG' in sequences and conclude_squash(root, environment):
            remember_conclusion(session, root)

            return [f'The diagnostics check skipped this commit because it concludes {SEQUENCES["SQUASH_MSG"]}, whose changes are not all from this session'], False

        staged = git(root, 'write-tree', environment=environment).stdout.strip()
        submodules = read_submodules(root, main, git(root, 'ls-files', '--stage', '-z', environment=environment).stdout) if error == '' else []
        error = error or extract_submodules(submodules, tree) or make_repository(root, tree, parent, staging / 'index', [find_objects(root), str(staging / 'objects')])

        if error != '':
            return [*notices, f'The diagnostics check could not stage this commit, so it is not checked: {error}'], False

        for folder, revision in sorted({(e, c) for e, c, repository in [*submodules, *find_submodules(root, main, parent)] if repository is None}):
            notice = f'Submodule `{folder}` at `{revision[:7]}` is not in `{root}`, so the check runs without its files and may report findings that need them: ask the user to run `git submodule update --init --recursive` there'
            notices += notify_once(session, notice)

        if amend and git(root, 'diff', '--cached', '--quiet', 'HEAD', environment=environment).returncode == 0:
            return notices, False

        link_modules(tree, root, main)
        place_ignored(tree, root, main)
        changes = list_changes(root, parent, cached=True, environment=environment)
        origins = {new: old for status, old, new in changes if status in ('R', 'C')}
        relpaths, more = pick_texts(session, tree, [new for status, _, new in changes if status != 'D' and (tree / new).is_file() and not (tree / new).is_symlink()])
        notices += more
        projects = {}
        listed, more = pick_generated(session, project, relpaths)
        notices += more
        files = {k: v for k, v, _ in run_together(_read, relpaths) if v is not None}
        plans, more = plan_formatting(table, session, root, main, project, tree, staging, {k: v for k, v in files.items() if k not in listed})
        notices += more

        for relpath, checked, repeated in run_together(_check, relpaths):
            if checked is None:
                late.append(relpath)

                continue

            (filetype, *_), source, before = files[relpath]
            findings, more, unformatted = checked
            notices += [e for e in more if e not in repeated]
            switches += [f'- `{relpath}:{line}` {text}' for line, name, text in findings if name == 'switch-off'] + (list_exemptions(table, relpath, before, source) if relpath not in listed else [])
            findings = [e for e in findings if e[1] != 'switch-off']
            sources |= {e[1] for e in findings}
            outside |= {e[1] for e in findings if not e[1].endswith(QUIET)}
            reports += describe_findings(f'`{relpath}`', [e for e in findings if not e[1].endswith(QUIET)], unformatted)
            drifts += describe_findings(f'`{relpath}`', [e for e in findings if e[1].endswith(QUIET)], False)
            faulty |= {relpath} if any(not e[1].endswith(QUIET) for e in findings) else set()

            for name in [*list_checks(table, filetype), *find_configured(table, relpath, source, before)]:
                projects.setdefault(name, []).append(relpath)

        notices += [f'The diagnostics check ran out of time, so {len(late)} of the {len(relpaths)} files are not checked: {list_names(late)}; tell the user'] if len(late) > 0 else []
        removed = [new for status, _, new in changes if status == 'D']
        modules = {e for e, _, _ in [*submodules, *find_submodules(root, main, parent)]}
        moved = [new for status, _, new in changes if new in modules]
        loose = len(moved) > 0 and any(find_upward((tree / e).parent, (*PROJECTS, *ROOTS), tree) is None for e in git(root, 'ls-files', '-z', '--', '*.py', '*.pyi', environment=environment).stdout.split('\0') if e != '')

        for folder in moved:
            for name in find_checks(table, tree / folder, tree, loose):
                projects.setdefault(name, []).append(folder)

        late = []

        for relpath, detected, repeated in run_together(_detect, [e for e in removed if e not in modules]):
            if detected is None:
                late.append(relpath)

                continue

            names, more = detected
            notices += [e for e in more if e not in repeated]

            for name in names:
                projects.setdefault(name, []).append(relpath)

        notices += [f'The diagnostics check ran out of time, so it can\'t tell what still uses the deleted {list_names(late)}; tell the user'] if len(late) > 0 else []

        notices += [f'The diagnostics check ran out of time, so {", ".join(projects)} did not run'] if len(projects) > 0 and time.monotonic() >= DEADLINE else []

        for name, members in projects.items() if time.monotonic() < DEADLINE else []:
            findings, more, labels = check_project(table, session, name, members, origins, root, main, parent, tree)
            notices += more

            for relpath, found in [(k, v) for k, v in sorted(findings.items()) if not is_generated(project, k)]:
                refusing = [e for e in found if not e[1].endswith(QUIET)]
                holder = find_holder(relpath, submodules)
                sources |= {e[1] for e in found}
                reports += describe_findings(f'`{relpath}` ({labels.get(relpath, name)})', refusing, False)
                drifts += describe_findings(f'`{relpath}` ({labels.get(relpath, name)})', [e for e in found if e[1].endswith(QUIET)], False)

                if Path(relpath).is_absolute():
                    neighbours |= {relpath} if len(refusing) > 0 else set()

                elif holder is None:
                    outside |= {e[1] for e in refusing}
                    faulty |= {relpath} if len(refusing) > 0 else set()

                elif len(refusing) > 0:
                    holders.add(holder)

        notices += ask_generated(session, project, root, {e: read_file(tree / e) or '' for e in sorted(faulty)})

    finally:
        shutil.rmtree(staging, ignore_errors=True)

    blocking = any(not e.endswith(QUIET) for e in sources)
    refusals = count_refusals(session, root, blocking)

    if not blocking:
        remember_commit(session, staged)
        confirmations = ['This commit adds switch-off comments, other tool directives or ignore entries; keep each one only if the user confirmed it:', *switches] if len(switches) > 0 else []

        return notices + reports + drifts + confirmations, False

    return [*advise_refusal(table, parent, outside, refusals, sorted(holders), sorted(neighbours), made), *advise_comments(session, outside), *notices, *reports, *drifts], True


def advise_refusal(table: dict[str, Any], parent: str, sources: set[str], refusals: int, holders: list[tuple[str, str]], neighbours: list[str], made: str = '') -> list[str]:
    kinds = {e.split(' ')[0] for e in sources if not e.endswith(QUIET)}
    noun = 'submodule' if len(holders) == 1 else 'submodules'
    named = ', '.join(f'`{path}` at `{commit[:7]}`' for path, commit in holders)
    foreign = 'Code inside a submodule belongs to its own repository, so don\'t edit it or switch anything off there'
    elsewhere = ', '.join(f'`{e}`' for e in neighbours)
    stranger = 'Code outside this repository belongs to other projects, so don\'t edit it or switch anything off there'
    lead = f'{made or "The diagnostics check refused this commit"}: it adds findings that its parent commit ({parent[:7]}) does not have'
    action = 'Fix them in a new commit, or tell the user if this command did not make that commit.' if made != '' else 'Fix them and commit again.'
    advices = [f'{lead}, or changes lines without fixing the findings already on them. {action}']

    if len(kinds) == 0 and len(holders) > 0 and len(neighbours) == 0:
        advices = [f'{lead}, all inside the {noun} {named}. {foreign}: tell the user which findings these are and ask them how to go on.']

    elif len(kinds) == 0 and len(neighbours) > 0 and len(holders) == 0:
        advices = [f'{lead}, all in files outside this repository: {elsewhere}. {stranger}: tell the user which findings these are and ask them how to go on.']

    else:
        advices += [f'Findings inside the {noun} {named} are the exception. {foreign}, and ask the user about them.'] if len(holders) > 0 else []
        advices += [f'Findings in files outside this repository, {elsewhere}, are the exception. {stranger}, and ask the user about them.'] if len(neighbours) > 0 else []

    if refusals >= PATIENCE:
        advices.insert(0, f'This commit was refused {refusals} times in a row: stop fixing, tell the user which findings keep failing and ask them to find out why.')

    if len(kinds & {*TOOLS, *load_linters()[0]}) > 0:
        advices.append('If a finding of a linter or type checker looks wrong or too hard to fix, ask the user; switch it off only with their confirmation.')
        advices.append('Switch it off with the tool\'s own comment or attribute, such as `# noqa: CODE`, `# pyright: ignore[rule]` or `#[allow(clippy::rule)]`.')

    if len(kinds & {*table['formatters'], *RULES}) > 0:
        advices.append(f'If a file with findings is generated, don\'t change it: ask the user whether to list it in `{GENERATED}`, the way `/sync-languages` describes, so nothing in it is reported.')

    if len(kinds & set(RULES)) > 0:
        advices.append('Comment and style findings have no switch-off, so fix them.')

    closing = 'Make the next commit with a plain `git commit`, so the check runs before it' if made != '' else 'Don\'t rephrase or split the command to get past this check'
    advices.append(f'{closing}, and don\'t change the diagnostics settings.')

    return advices


def respond(event: str, session: str, lines: list[str], refuse: bool = False) -> None:
    lines = keep_notices(session, lines)

    if len(lines) == 0:
        return

    given = set(GIVEN.values())
    leads = ['Put what the user must hear or decide below, and whatever is not checked, into your report, unless you can reach them yourself'] if AGENT != '' and any('the user' in e or e in given for e in lines) else []
    text = '\n'.join([*leads, *lines])

    if len(text) > LIMIT:
        lines = sorted(lines, key=lambda x: x not in given)
        text = '\n'.join([*leads, *lines])[:LIMIT].rsplit('\n', 1)[0] + '\n- ... more findings cut, fix these first and the rest will be reported on the next run'

    if event == 'Stop':
        print(json.dumps({'decision': 'block', 'reason': text}))

        return

    output = {'hookEventName': event, 'permissionDecision': 'deny', 'permissionDecisionReason': text} if refuse else {'hookEventName': event, 'additionalContext': text}
    print(json.dumps({'hookSpecificOutput': output}))


if sys.argv[1:] == ['fingerprint']:
    table = json.loads(sys.stdin.read())
    table = table.get('table', table)
    table['fingerprint']['digest'] = compute_fingerprint(table)
    print(json.dumps(table, indent=4))

elif sys.argv[1:2] == ['pre-commit']:
    try:
        DEADLINE = time.monotonic() + BUDGETS['PreToolUse']
        AGENT = 'pre-commit'
        lines, refused = check_index(sys.argv[2] if len(sys.argv) > 2 else '')

        if len(lines) > 0:
            print('\n'.join(lines), file=sys.stderr)

        sys.exit(3 if refused else 0)

    except ERRORS as error:
        print(f'Diagnostics hook failed: {type(error).__name__}: {error}', file=sys.stderr)

elif sys.argv[1:2] == ['style']:
    print(json.dumps([check_python(source, set(scope) if scope is not None else None, int(sys.argv[2])) for source, scope in json.loads(sys.stdin.read())]))

elif sys.argv[1:] == ['compare']:
    for line in compare_probes(json.loads(sys.stdin.read())):
        print(line)

else:
    event = {}

    try:
        event = json.loads(sys.stdin.read())
        DEADLINE = time.monotonic() + BUDGETS.get(event['hook_event_name'], 100)
        AGENT = event.get('agent_id') or ''

        if event['hook_event_name'] == 'PreToolUse':
            audits, _ = audit_commits(event)
            lines, refused = check_commit(event)
            lines += watch_command(event) if not refused else []
            respond('PreToolUse', event['session_id'], [*audits, *lines], refused)

        elif event.get('tool_name') in ('Edit', 'Write', 'NotebookEdit'):
            respond('PostToolUse', event['session_id'], check_edit(event))

        else:
            lines, refused = audit_commits(event)
            lines += check_command(event) if event['hook_event_name'] != 'Stop' else []
            respond(event['hook_event_name'], event['session_id'], lines if event['hook_event_name'] != 'Stop' or refused else [])

    except ERRORS as error:
        if event.get('hook_event_name') != 'Stop':
            respond(event.get('hook_event_name', 'PostToolUse'), event.get('session_id', ''), [f'Diagnostics hook failed: {type(error).__name__}: {error}'])

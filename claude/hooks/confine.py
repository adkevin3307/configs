import os
import sys
import ctypes
import signal
import struct
from pathlib import Path

LIBC = ctypes.CDLL(None, use_errno=True)
CREATE, ALLOW, RESTRICT = 444, 445, 446
DEATHSIG, SECCOMP, SUBREAPER, PRIVILEGES = 1, 22, 36, 38
CHANGES = sum(1 << e for e in (1, *range(4, 15)))
KNOWN = {1: 13, 2: 14}
SOCKETS = {'x86_64': (0xC000003E, 41), 'aarch64': (0xC00000B7, 198)}
LOAD, EQUALS, RETURN = 0x20, 0x15, 0x06
PASS, REFUSE = 0x7FFF0000, 0x00050000 | 97


def call(name: str, *args: int | bytes | None) -> int:
    result: int = getattr(LIBC, name)(*[ctypes.c_long(e) if isinstance(e, int) else e for e in args])

    if result < 0:
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))

    return result


def protect_files(folders: list[str]) -> None:
    version = call('syscall', CREATE, None, 0, 1)
    changes = CHANGES & ((1 << KNOWN.get(version, 15)) - 1)
    ruleset = call('syscall', CREATE, struct.pack('Q', changes), 8, 0)

    for folder in folders:
        call('syscall', ALLOW, ruleset, 1, struct.pack('=Qi', changes, os.open(folder, os.O_PATH | os.O_DIRECTORY)), 0)

    call('syscall', RESTRICT, ruleset, 0)


def cut_network() -> None:
    machine, number = SOCKETS[os.uname().machine]
    steps = [(LOAD, 0, 0, 4), (EQUALS, 0, 5, machine), (LOAD, 0, 0, 0), (EQUALS, 0, 4, number), (LOAD, 0, 0, 16), (EQUALS, 1, 0, 2), (EQUALS, 0, 1, 10), (RETURN, 0, 0, REFUSE), (RETURN, 0, 0, PASS)]
    program = ctypes.create_string_buffer(b''.join(struct.pack('HBBI', *e) for e in steps))

    call('prctl', SECCOMP, 2, struct.pack('HP', len(steps), ctypes.addressof(program)), 0, 0)


def start_command(folders: list[str], offline: bool, command: list[str]) -> None:
    for name in (signal.SIGTERM, signal.SIGPIPE, signal.SIGXFSZ):
        signal.signal(name, signal.SIG_DFL)

    try:
        call('prctl', DEATHSIG, signal.SIGKILL, 0, 0, 0)
        call('prctl', PRIVILEGES, 1, 0, 0, 0)
        protect_files(['/dev', *folders])

        if offline:
            cut_network()

    except (OSError, KeyError) as error:
        os.write(2, f'This system can\'t protect the files outside a sandbox: it lets nobody but root open a namespace, and holding a program back with Landlock and seccomp fails too ({error})\n'.encode())
        os._exit(1)

    try:
        os.execvp(command[0], command)

    except OSError as error:
        os.write(2, f'Cannot run `{command[0]}`: {error.strerror}\n'.encode())
        os._exit(127)


def list_children() -> list[int]:
    return [int(e) for e in Path('/proc/thread-self/children').read_text(encoding='utf-8').split()]


def wait_for(child: int) -> int:
    try:
        code = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])

        return code if code >= 0 else 128 - code

    finally:
        while len(children := list_children()) > 0:
            for left in children:
                os.kill(left, signal.SIGKILL)

            for left in children:
                os.waitpid(left, 0)


def main() -> int:
    split = sys.argv.index('--')
    options = sys.argv[1:split]
    parent = os.getpid()

    call('prctl', SUBREAPER, 1, 0, 0, 0)

    guard = os.fork()

    if guard > 0:
        return wait_for(guard)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    call('prctl', DEATHSIG, signal.SIGTERM, 0, 0, 0)
    call('prctl', SUBREAPER, 1, 0, 0, 0)

    if os.getppid() != parent:
        return 1

    child = os.fork()

    if child == 0:
        start_command([e for e in options if e != '--offline'], '--offline' in options, sys.argv[split + 1 :])

    return wait_for(child)


if __name__ == '__main__':
    sys.exit(main())

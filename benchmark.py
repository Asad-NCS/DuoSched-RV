"""Run on Linux or WSL from the repo root after tools/prepare.py."""
import argparse
import os
from pathlib import Path
import select
import signal
import subprocess
import time
from tools.trace import read_runs


def until_prompt(vm, log, seconds=60):
    deadline = time.monotonic() + seconds
    data = bytearray()
    while not data.endswith(b'$ '):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([vm.stdout], [], [], remaining)[0]:
            raise TimeoutError(data[-500:])
        chunk = os.read(vm.stdout.fileno(), 4096)
        if not chunk:
            raise RuntimeError(data[-500:])
        log.write(chunk)
        log.flush()
        data.extend(chunk)
        if b'panic:' in data:
            raise RuntimeError(data[-500:])
    return data.decode(errors='replace')


def check(mode, case, text):
    runs = list(read_runs(text.splitlines()))
    if len(runs) != 1 or runs[0][0] != (mode, case):
        raise ValueError(text[-400:])
    rows = runs[0][1]
    high = sum(q == 0 for _, _, q, _, _ in rows)
    low = len(rows) - high
    if case == 'mix' and (high == 0 or (low == 0) != (mode == 'strict')):
        raise ValueError('Unexpected mixed service')
    if case == 'sleep' and min(high, low) == 0:
        raise ValueError('Missing service during sleep test')
    if case in ('high', 'low'):
        label = int(case == 'low')
        workers = {pid for _, pid, q, _, _ in rows if q == label}
        if len(workers) < 2:
            raise ValueError('Missing a worker')
    print(f'{mode:6} {case:5}   high {high:2}   low {low:2}', flush=True)


def run(tree, mode, output, repeats, regression):
    subprocess.run(['make', 'clean'], cwd=tree, check=True)
    subprocess.run(['make', '-s', '-j2', 'kernel/kernel', 'fs.img'], cwd=tree, check=True)
    with output.open('wb') as log:
        vm = subprocess.Popen(['make', '-s', 'qemu', 'CPUS=1'], cwd=tree,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, start_new_session=True)
        def send(command, timeout=60):
            vm.stdin.write((command + '\n').encode())
            vm.stdin.flush()
            return until_prompt(vm, log, timeout)
        try:
            until_prompt(vm, log)
            if 'usage: duotest' not in send('duotest invalid'):
                raise ValueError('invalid argument was accepted')
            if 'trace checks passed' not in send('duotest check'):
                raise ValueError('invalid trace calls were accepted')
            for _ in range(repeats):
                for case in ('mix', 'sleep', 'high', 'low'):
                    check(mode, case, send('duotest ' + case))
            if regression:
                if 'ALL TESTS PASSED' not in send('usertests -q', 420):
                    raise RuntimeError('xv6 quick regression failed')
                print('xv6 quick regression passed')
        finally:
            if vm.poll() is None:
                os.killpg(vm.pid, signal.SIGTERM)
            vm.wait(timeout=15)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=['stock','strict','budget'])
    cli.add_argument('--tree', type=Path)
    cli.add_argument('--repeats', type=int, default=3)
    cli.add_argument('--regression', action='store_true')
    args = cli.parse_args()
    if args.repeats < 1:
        cli.error('Use one or more repetitions')
    Path('build').mkdir(exist_ok=True)
    run(args.tree or Path('build') / args.mode, args.mode, Path('build') / (args.mode+'.log'),
        args.repeats, args.regression)

"""Build an offline, tick-by-tick report from sets of duotest captures."""
import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from tools.trace import read_runs


def summarize(rows):
    # A hole in the capture breaks a streak. It cannot be assumed to be idle.
    longest = streak = 0
    last = None
    by_pid = Counter()
    low = 0
    for tick, pid, queue, _, _ in rows:
        by_pid[pid] += 1
        low += queue
        if queue == 0:
            streak = streak + 1 if last == tick - 1 else 1
            longest = max(longest, streak)
        else:
            streak = 0
        last = tick
    return dict(rows=rows, low=low, high=len(rows)-low, longest=longest,
                share=100*low/len(rows), pids=sorted(by_pid.items()),
                missing=rows[-1][0]-rows[0][0]+1-len(rows))


def compare(strict, budget, stock=None):
    result = {}
    inputs = {'strict': strict, 'budget': budget}
    if stock is not None:
        inputs['stock'] = stock
    for mode, lines in inputs.items():
        for (policy, case), rows in read_runs(lines):
            if policy != mode:
                raise ValueError('Expected a '+mode+' log, found '+policy)
            entry = result.setdefault(case, {m: [] for m in inputs})
            entry[mode].append(summarize(rows))
    if not result:
        raise ValueError('No complete duotest blocks found')
    for case, entry in result.items():
        for mode in inputs:
            runs = entry[mode]
            if not runs:
                raise ValueError(f'Missing {mode} comparison for {case}')
            shares = [r['share'] for r in runs]
            entry[mode] = dict(runs=runs, median=statistics.median(shares),
                               lo=min(shares), hi=max(shares))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('strict', type=Path)
    cli.add_argument('budget', type=Path)
    cli.add_argument('--stock', type=Path)
    cli.add_argument('-o', '--output', type=Path, default=Path('build/comparison.html'))
    args = cli.parse_args()
    logs = [p for p in (args.strict, args.budget, args.stock) if p]
    if args.output.suffix != '.html' or args.output.resolve() in [p.resolve() for p in logs]:
        cli.error('Use a separate .html file for output')
    try:
        data = compare(*(p.read_text().splitlines() for p in logs))
        page = Path(__file__).with_name('viewer.html').read_text()
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(page.replace('/*CAPTURE*/null',json.dumps(data)),encoding='utf-8')
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    print(args.output)


if __name__ == '__main__':
    main()

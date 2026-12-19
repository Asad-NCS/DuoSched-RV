"""Read an xv6 terminal capture. Ignore text outside duotest blocks."""
import sys
from collections import Counter


def read_runs(lines):
    head = None
    for line in lines:
        fields = line.split()
        if not fields:
            continue
        if fields[0] == 'BEGIN':
            if head or len(fields) != 8:
                raise ValueError('missing END or malformed header')
            _, mode, case, parent, c1, c2, start, size = fields
            if mode not in ['strict','budget','stock'] or case not in ['high','low','mix','sleep']:
                raise ValueError('unknown policy or test')
            head = mode, case
            rows = []
            seen = {}
            expected = {int(parent):0, int(c1):int(case != 'high')}
            if int(c2):
                expected[int(c2)] = int(case != 'high')
        elif head and fields[0] == 'T':
            tick, pid, q, used, seq = map(int, fields[1:])
            if q not in (0,1) or not 1 <= used <= (2,4)[q] or seq < 1 or pid <= 0:
                raise ValueError('invalid sample or quantum exceeded')
            if mode == 'stock' and used != 1:
                raise ValueError('stock slice exceeded one tick')
            if expected.get(pid,q) != q or seen.setdefault(pid,q) != q:
                raise ValueError('inconsistent process class')
            if rows and tick <= rows[-1][0]:
                raise ValueError('non-increasing tick')
            rows.append((tick,pid,q,used,seq))
        elif head and fields[0] == 'END':
            if len(rows) != int(size) or not 1 <= len(rows) <= 128:
                raise ValueError('incomplete or empty capture')
            yield head, rows
            head = None
    if head:
        raise ValueError('truncated trace')


if __name__ == '__main__':
    runs = list(read_runs(sys.stdin))
    if not runs:
        sys.exit('No duotest runs found')
    for (mode,case), rows in runs:
        high = sum(row[2] == 0 for row in rows)
        print(f'{mode} {case}   high={high}   low={len(rows)-high}   samples={len(rows)}')
        print(''.join('HL'[row[2]] for row in rows))
        print('Samples by PID:', dict(Counter(row[1] for row in rows)))

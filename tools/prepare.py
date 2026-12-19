"""Create a separate xv6 work tree. Abort on unfamiliar source layouts."""
from pathlib import Path
import argparse, re, shutil, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]


def patch(tree, mode):
    def edit(file, pattern, new, count=1):
        path = tree / file
        data, n = re.subn(pattern, new, path.read_text(), flags=re.M)
        if n != count:
            raise ValueError(f"{file}: expected {count} matches for {pattern}, got {n}")
        path.write_text(data)

    c = 'kernel/proc.c'
    text = (tree / c).read_text()
    if 'duo_lock' in text:
        raise ValueError('Start with an unmodified xv6 copy.')
    for name in ['kernel/duo.h', 'kernel/duopolicy.h', 'kernel/duokernel.inc']:
        shutil.copyfile(ROOT / name, tree / name)
    edit('kernel/proc.h', r'^(struct proc\s*\{)', r'\1' + '''
  int duo_q;        // immutable after publication
  int duo_used;     // charged ticks during current dispatch
  int duo_dispatch; // dispatch sequence within this PID''')
    edit(c, r'^#include "defs.h"', r'\g<0>' + '''
#include "duo.h"
#define DUO_MODE %d
static struct spinlock duo_lock;''' % {'strict': 0, 'budget': 1, 'stock': 2}[mode])
    edit(c, r'^(procinit\(void\)\s*\{)', r'\1' + '\n  initlock(&duo_lock, "duo");')
    edit(c, r'p->pid\s*=\s*allocpid\(\);', r'\g<0>' + '''
  p->duo_q = DUO_HIGH;
  p->duo_used = p->duo_dispatch = 0;''')
    fork = re.search(r'^int\s+(k?fork)\(void\)\s*\{', text, re.M)
    if not fork:
        raise ValueError("Cannot identify the fork implementation")
    edit(c, r'^int\s+k?fork\(void\)\s*\{', '''static int
duo_fork(int low)
{''')
    # Set queue before releasing the child lock for the first time.
    edit(c, r'np->trapframe->a0\s*=\s*0;', r'\g<0>' + '''
  np->duo_q = low ? DUO_LOW : p->duo_q;''')
    # Keep MIT's scan and one-tick preemption for the reference build.
    if mode == 'stock':
        original = re.search(r'^void\s+scheduler\(void\)\s*\{[\s\S]*?^\}', text, re.M)[0]
        original = original.replace('p->state = RUNNING;',
                                    'p->duo_used = 0;\n        p->duo_dispatch++;\n        p->state = RUNNING;')
        inc = tree / 'kernel/duokernel.inc'
        code = inc.read_text()
        code = code[:code.index('static int\nduo_probe')] + original + '\n' + code[code.index('// Called with interrupts'):]
        code = code.replace('static struct duo_state duo_cpu[NCPU];','')
        code = code.replace('return duo_charge(&duo_cpu[id], DUO_MODE, p->duo_q, used);', 'return 1;')
        inc.write_text(code)
    edit(c, r'^void\s+scheduler\(void\)\s*\{[\s\S]*?^\}', '''int
%s(void)
{
  return duo_fork(0);
}

uint64
sys_forklow(void)
{
  return duo_fork(1);
}

#include "duokernel.inc"''' % fork[1])
    edit('kernel/trap.c', r'(if\s*\(which_dev\s*==\s*2(?:\s*&&\s*myproc\(\)\s*!=\s*0)?)\)(\s*yield\(\);)',
         r'\1 && duo_tick())\2', 2)
    with (tree / 'kernel/defs.h').open('a') as fp:
        fp.write('\nint duo_tick(void);\n')
    numbers = tree / 'kernel/syscall.h'
    ids = re.findall(r'^#define\s+SYS_\w+\s+(\d+)\s*$', numbers.read_text(), re.M)
    last = max(map(int, ids))
    with numbers.open('a') as fp:
        fp.write(f'\n#define SYS_forklow {last+1}\n#define SYS_duotrace {last+2}\n')
    edit('kernel/syscall.c', r'^extern\s+uint64\s+sys_fork\(void\);',
         'extern uint64 sys_forklow(void);\nextern uint64 sys_duotrace(void);\n' + r'\g<0>')
    edit('kernel/syscall.c', r'^([ \t]*)\[SYS_fork\]\s*=?\s*sys_fork,',
         r'\1[SYS_forklow] = sys_forklow,\n\1[SYS_duotrace] = sys_duotrace,\n\g<0>')
    user = tree / 'user/user.h'
    sleep = re.search(r'\bint\s+(pause|sleep)\s*\(', user.read_text())
    if not sleep:
        raise ValueError("Missing user pause/sleep declaration")
    with user.open('a') as fp:
        fp.write('\nstruct duo_sample;\nint forklow(void);\nint duotrace(int, struct duo_sample *);\n')
    with (tree / 'user/usys.pl').open('a') as fp:
        fp.write('\nentry("forklow");\nentry("duotrace");\n')
    (tree / 'user/duotest.c').write_text((ROOT / 'user/duotest.c').read_text().replace('DUO_SLEEP', sleep[1]))
    edit('Makefile', r'^([ \t]*\$U/_cat[ \t]*\\)[ \t]*$',
         lambda m: m[1].replace('_cat', '_duotest') + '\n' + m[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('mode', choices=['strict', 'budget', 'stock'])
    args = ap.parse_args()
    src = args.source.resolve()
    dest = ROOT / 'build' / args.mode
    if dest.exists() or src in dest.parents or not (src / 'kernel/proc.c').is_file():
        ap.error('Supply a separate xv6 source directory and a new output path (build/' + args.mode + ').')
    if any(p.is_symlink() for p in src.rglob('*')):
        ap.error('Use a source tree without symlinks.')
    rev = 'unverified, no Git metadata'
    if (src / '.git').exists():
        def git(*args):
            return subprocess.check_output(['git','-C',str(src),*args],text=True).strip()
        rev = git('rev-parse','HEAD')
        if git('status','--porcelain'):
            rev += ' (modified source)'
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tree = Path(tmp) / 'tree'
        shutil.copytree(src, tree, ignore=shutil.ignore_patterns('.git','*.o','*.d','fs.img'))
        patch(tree, args.mode)
        (tree / 'DUO-BASE.txt').write_text(rev + '\n')
        tree.rename(dest)
    print('Base:',rev)
    print('Prepared',dest)


if __name__ == '__main__':
    main()

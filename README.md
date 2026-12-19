# DuoSched-RV

CS333 • BSCS-14C • Gp-C7 • Module 10

Development repository for the two-level queue scheduler. The tracked files
are an overlay and tests. The MIT source tree and generated builds stay separate.
Use the instructor-approved revision of https://github.com/mit-pdos/xv6-riscv.
No particular revision is asserted to have course approval.

## First run

From Linux or WSL, with a working xv6 build environment, GCC, Python 3 and Make,
start in the root of this repository. For a fresh development checkout only,
clone MIT with 'git clone https://github.com/mit-pdos/xv6-riscv xv6-riscv'.
Use the course revision before taking final measurements. An existing source
directory can replace xv6-riscv in both prepare commands.

    make test
    python3 tools/prepare.py xv6-riscv strict
    python3 tools/prepare.py xv6-riscv budget
    cd build/strict
    make clean
    make qemu CPUS=1 | tee ../strict.log

The generator refuses to overwrite a build. Move the old directory aside
before regenerating. It expects the standard xv6-riscv layout. If a pattern
check fails, inspect the course source before adapting it. Review the diff
against the clean source tree. The base revision is in DUO-BASE.txt.

At the xv6 shell run each case individually, at least three times for
measurements. Run usertests for regression checks. Exit QEMU with Ctrl+A,
then X. Repeat with build/budget and a separate log. From the project root:

    python3 tools/trace.py < build/strict.log
    python3 tools/trace.py < build/budget.log

| Command | Expected observation on one CPU |
|---|---|
| duotest high | Two high CPU workers rotate with a two-tick maximum per dispatch. |
| duotest low | Two low CPU workers rotate with four-tick slices while the parent sleeps. |
| duotest mix | The high parent stays busy. Strict can deny the low child all service. Budget should allow it to run. |
| duotest sleep | Low can run during each high sleep. A waking high task may wait for a low slice to finish. |
| duotest invalid | Usage message, exit status 1, no workers created. |

## Policy and limits

Normal fork inherits the parent's class. The first process starts high.
forklow creates a low child. The class survives exec and wakeup. Two independent
round-robin cursors scan the runnable slots in the process table. The selected
process stays locked through the switch. Both timer paths charge the running
process. Each new dispatch starts a fresh slice. Strict priority is checked
at dispatch, so a high wakeup does not interrupt a running low slice immediately.

Budget mode adds one low turn after eight charged high ticks. The budget stays
due if low is empty. One low dispatch resets it even if that task blocks early.
This is a queue-level service rule, not a guarantee of exact per-process shares.
A sustained CPU workload can illustrate starvation risk. A short trace alone
cannot prove infinite starvation. Budgets and cursors are per CPU.

duotrace(1, 0) starts a global lab capture and returns mode 0 or 1. Another
start replaces it. Only the current owner can stop it with duotrace(0, buffer).
Provide space for 128 samples. Failure is -1, overflow is -2. The timer records
CPU 0 only. The buffer includes other running system processes. It omits idle
ticks and dispatches that finish before a tick. T rows contain tick, PID, class
(0 high, 1 low), ticks in this dispatch, and per-PID dispatch sequence.
The parser checks samples and reports observed ticks. It cannot measure exact
wake latency, CPU utilization or switching overhead. Use one experiment at a time.

## Verification and attribution

The native policy test uses synthetic workloads. The Python tests use fixture
data. Neither is kernel timing evidence. No QEMU results are claimed here.
Before submission, build both variants and record the exact version, tools,
observations, limitations and actual contributions. Package the cleaned
modified xv6 source, tests and instructions required by the handout.
AI assistance: ChatGPT/Codex drafted the overlay, integration tool, tests and
documentation. Review and verify these changes and document individual work.
Reference: MIT xv6-riscv kernel/proc.c, kernel/trap.c, syscall interface and
the CS333 Fall 2026 project handout, Module 10.

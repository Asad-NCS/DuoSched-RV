# DuoSched-RV

**How long can a background process go without a turn on the CPU?**

DuoSched-RV adds a two-level scheduler to [xv6 on RISC-V](https://github.com/mit-pdos/xv6-riscv). It runs the same workloads under two priority policies, records which process was running at each sampled timer tick, and turns the traces into an interactive comparison you can open offline.

[Scheduling policy](kernel/duopolicy.h) · [Kernel integration](kernel/duokernel.inc) · [Workloads](user/duotest.c) · [Trace viewer](compare.py)

## One workload, two scheduling decisions

Keep a high-priority process busy while a low-priority child is ready to run. At every dispatch, strict priority chooses high if possible. Budgeted priority gives low one turn after eight charged high ticks. Processes stay in their original queues throughout.

~~~text
                     First 24 ticks of the native policy test
Strict priority      HHHHHHHH HHHH  HHHHHHHH HHHH
Budgeted priority    HHHHHHHH LLLL  HHHHHHHH LLLL
~~~

| Policy | High ticks | Low ticks | Low share |
|---|---:|---:|---:|
| Strict priority | 48 | 0 | 0% |
| Budgeted priority | 32 | 16 | 33.3% |

These are **synthetic results** from [the 48-tick C test](tests/policy.c) with two always-runnable workers per queue and full slices. Run `make test` to reproduce them. The test also checks 23,328 combinations of process states, cursors, policy and budget. A full xv6 boot and measurements in QEMU remain to be verified.

Strict priority can postpone low work indefinitely if high work is always runnable. The budget trades some high-priority responsiveness for a predictable opportunity to run background work. A high task waking just after a low dispatch can wait for the rest of a four-tick slice. A low task that blocks early can use less than its full turn.

## How the kernel chooses a process

| Rule | High | Low |
|---|---|---|
| Maximum slice | 2 charged ticks | 4 charged ticks |
| Within each queue | Round robin | Round robin |
| Assignment | Initial process starts high | `forklow()` creates a low child |

Ordinary `fork()` inherits the parent's class. Neither `exec` nor waking from sleep changes it. Each CPU maintains a separate cursor for each queue and scans runnable process-table slots under their locks. If one queue is empty, the other can run. Budget mode keeps an overdue low turn until a low process is dispatched. A new dispatch resets the slice counter.

The [build tool](tools/prepare.py) applies the changes to two separate xv6 copies. It updates process creation, the scheduler, both timer preemption paths and the system call interface. The original source tree stays unchanged.

## Run the experiment

Use Linux or WSL with Git, Python 3, Make, a host C compiler, Perl, a RISC-V GCC toolchain and QEMU for RISC-V. From the repository root, use a clean xv6 checkout. Pin both variants to the same revision. The generator records the source commit in each build's `DUO-BASE.txt` and refuses to overwrite an existing build.

~~~sh
make test
git clone https://github.com/mit-pdos/xv6-riscv.git xv6-riscv
git -C xv6-riscv rev-parse HEAD
python3 tools/prepare.py xv6-riscv strict
python3 tools/prepare.py xv6-riscv budget
make -C build/strict clean
make -C build/strict qemu CPUS=1 | tee build/strict.log
~~~

Run the following commands **inside xv6**. Repeat each measured workload at least three times in the same session. Run `usertests` as a regression check. Exit QEMU with Ctrl+A, then X.

| Command | What to look for |
|---|---|
| `duotest high` | Two high workers rotate with slices of at most two ticks. |
| `duotest low` | Two low workers progress while the high parent sleeps. |
| `duotest mix` | A continuously runnable high parent can exclude the low child under strict priority. Compare low service under the budget. |
| `duotest sleep` | A low worker runs between bursts of high work. Check what changes when the parent wakes. |
| `duotest invalid` | Usage message and exit status 1 before any worker is created. |

Back in the host shell, boot the other build and repeat the same sequence.

~~~sh
make -C build/budget clean
make -C build/budget qemu CPUS=1 | tee build/budget.log
~~~

## Read the traces

~~~sh
python3 compare.py build/strict.log build/budget.log
~~~

Open **build/comparison.html** in a browser. Choose a workload and a run on each side. Select any tick to inspect the PID, dispatch number and elapsed slice ticks. The report shows per-PID sample counts, low-queue share, the median and range across runs, and the longest uninterrupted sequence of high samples. For text output, use `python3 tools/trace.py < build/strict.log`.

A capture begins with `duotrace(1, 0)` and ends with `duotrace(0, buffer)`. The fixed buffer holds 128 samples. A new start replaces the previous recording, so run one experiment at a time. Only the recording owner can retrieve it. Invalid requests return -1 and overflow returns -2.

The trace samples CPU 0 and includes other running system processes. Missing ticks break a streak. Idle periods and dispatches shorter than one tick can go unobserved. The sampled shares describe observed service. Exact waiting time, switching overhead and CPU utilization need additional instrumentation. A finite all-high trace illustrates starvation risk without proving infinite delay.

## References and development

- [MIT xv6-riscv](https://github.com/mit-pdos/xv6-riscv) and the [xv6 book](https://github.com/mit-pdos/xv6-riscv-book) for process locking, context switches, traps and system calls.
- The two-level scheduling requirements come from the operating systems project handout. ChatGPT/Codex assisted with the kernel overlay, tooling, tests, visualization and documentation.

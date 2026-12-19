# DuoSched-RV

How much CPU time should a background job get when a high-priority process never stops asking for it?

DuoSched-RV implements two fixed queues inside the xv6 RISC-V kernel. Under continuous contention, strict priority gave the background worker **0 of 48 recorded ticks**. Allowing one low turn after eight high ticks raised that to **16 of 48**, while the high worker kept twice as much service.

**[Download the interactive trace explorer](https://github.com/Asad-NCS/DuoSched-RV/raw/refs/heads/main/DuoSched-RV.html)** · [Kernel code](kernel/duokernel.inc) · [Raw captures](results) · [QEMU test run](https://github.com/Asad-NCS/DuoSched-RV/actions/runs/50478297391)

![Three QEMU scheduling traces aligned at the first budgeted low turn](trace-preview.png)

Open the downloaded HTML locally. It contains the recorded traces, works offline and needs no installation. Select a workload, play through a run, or click a tick to inspect the process and its current slice. Export the selected run as CSV for analysis.

## Results

Each cell shows **high / low** samples, measured with one emulated CPU. Counts were identical across the three repetitions of each workload, for 36 captures in total.

| Workload | Stock xv6 | Strict | Budgeted |
|---|---:|---:|---:|
| Both classes continuously ready | 24 / 24 | 48 / 0 | 32 / 16 |
| High parent alternates work and sleep | 4 / 36 | 8 / 32 | 8 / 32 |
| Two high workers | 48 / 0 | 48 / 0 | 48 / 0 |
| Two low workers | 0 / 48 | 0 / 48 | 0 / 48 |

Under contention, the longest uninterrupted high streak was 1 tick on stock xv6, 48 on strict and 8 on budgeted. The budget mattered only when both queues needed service. When high slept, both two-level builds allowed low to run without waiting for eight high ticks.

The same-class tests expose a difference hidden in the totals. Both workers received 24 samples each. Stock alternated every tick, while the two-level builds rotated high workers in pairs of ticks and low workers in groups of four. Use the different shades in the explorer to see that boundary.

## How it works

- The initial process starts high. Ordinary fork inherits the parent's class. The new forklow system call creates a low child. Sleeping, waking and exec preserve class.
- Each CPU keeps a round-robin cursor per class. The scheduler scans process-table slots under their locks. It keeps the selected process locked through the switch.
- Both timer paths charge the running process. Each dispatch gets a fresh slice, at most two ticks for high and four for low. A wake-up takes effect at the next scheduling decision.
- Strict selects high whenever possible. Budgeted gives low one turn after eight charged high ticks. If low is empty, high keeps running and the low turn remains due. Early blocking can consume less than a full slice.
- The stock control preserves MIT's scan and one-tick preemption. It carries the same trace instrumentation and class labels for comparison, but ignores the labels when scheduling.

A high process that wakes just after a low dispatch can wait for the rest of that slice. The budget gives a queue an opportunity to run. It does not promise exact shares for individual tasks.

## Reproduce the build

Tested on Ubuntu 24.04.5 x86-64 with RISC-V GCC 13.3.0, QEMU 8.2.2, GNU Make 4.3 and Python 3.12.3. Use Linux or WSL in a path without spaces. The source generator leaves MIT's checkout unchanged and refuses to overwrite a build.

~~~sh
sudo apt-get install build-essential git python3 perl bc gcc-riscv64-linux-gnu binutils-riscv64-linux-gnu qemu-system-misc
make test
git clone https://github.com/mit-pdos/xv6-riscv.git xv6-riscv
git -C xv6-riscv checkout fa2ddcb7ca87a77af579380a6eafd5aff163b44f
for policy in stock strict budget; do
  python3 tools/prepare.py xv6-riscv "$policy" || exit 1
  python3 benchmark.py "$policy" --regression || exit 1
done
python3 compare.py build/strict.log build/budget.log --stock build/stock.log
~~~

Open build/comparison.html. To rebuild the viewer from archived data, replace the three input paths with results/strict.log, results/budget.log and results/stock.log.

## Live demo

After preparing a fresh tree, run **make -C build/strict qemu CPUS=1**. Try the commands below inside xv6. Exit with Ctrl+A, then X. Run the same commands with the budget and stock builds. If you ran regression tests first, run make clean inside the generated tree before rebooting for a fresh filesystem.

| Command | Expected behavior |
|---|---|
| duotest mix | Look for the first low turn, or its absence, while high stays busy. |
| duotest sleep | Low runs between high bursts. The work loop uses elapsed uptime, so stock can spend one of two burst ticks on low. |
| duotest high | Both high workers rotate, with at most two ticks per turn in the two-level builds. |
| duotest low | Both low workers rotate, with at most four ticks per turn in the two-level builds. |
| duotest invalid | Usage message before workers are created. |
| duotest check | Reject invalid tracing requests, including a null output pointer and a second stop. |
| usertests -q | Run xv6's quick regression suite. All three tested builds passed. |

## Measurement boundaries

The trace system call uses a fixed 128-sample buffer. A new recording replaces the previous one. Only its owner can stop it. Invalid requests return -1 and overflow returns -2. Each T row records the kernel tick, PID, class (0 high or 1 low), ticks in this slice and a per-process dispatch number.

Only CPU 0 is sampled. The share denominator is recorded samples. Short dispatches and idle time can go unobserved. A finite high streak demonstrates starvation risk under a known workload. It cannot establish infinite delay, exact wake latency or switching cost. The native C test independently checks 23,328 selection states and boundary cases.

## References

[MIT xv6-riscv](https://github.com/mit-pdos/xv6-riscv/tree/fa2ddcb7ca87a77af579380a6eafd5aff163b44f) and the [xv6 book](https://github.com/mit-pdos/xv6-riscv-book) explain the scheduler, locks and trap paths. The two-level requirements come from the operating systems project handout. The explorer uses timeline and selection ideas from [Perfetto](https://perfetto.dev/docs/data-sources/cpu-scheduling) and [Chrome DevTools](https://developer.chrome.com/docs/devtools/performance).

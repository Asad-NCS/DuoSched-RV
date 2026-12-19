#include "kernel/types.h"
#include "kernel/duo.h"
#include "user/user.h"

static struct duo_sample trace[DUO_MAX];
static volatile uint work;

static void
burn(uint start, uint length)
{
  while ((uint)uptime() - start < length) {
    for (int j = 0; j < 20000; j++)
      work = work * 33 + 1;
  }
}

int
main(int argc, char **argv)
{
  if (argc == 2 && !strcmp(argv[1], "check")) {
    if (duotrace(3, trace) != -1 || duotrace(0, trace) != -1 ||
        duotrace(1, 0) < 0 || duotrace(0, 0) != -1 ||
        duotrace(0, trace) < 0 || duotrace(0, trace) != -1) {
      fprintf(2, "trace checks failed\n");
      exit(1);
    }
    printf("trace checks passed\n");
    exit(0);
  }
  int mixed = argc == 2 && !strcmp(argv[1], "mix");
  int sleepy = argc == 2 && !strcmp(argv[1], "sleep");
  int low = argc == 2 && !strcmp(argv[1], "low");
  int high = argc == 2 && !strcmp(argv[1], "high");
  if (!(mixed || sleepy || low || high)) {
    fprintf(2, "usage: duotest mix|sleep|low|high|check\n");
    exit(1);
  }
  int child[2], count = 0, need = (low || high) ? 2 : 1;
  int failed = 0, n = -1, mode = -1;
  uint start = 0;
  for (; count < need; count++) {
    int pid = high ? fork() : forklow();
    if (pid < 0) {
      failed = 1;
      break;
    }
    if (pid == 0) {
      // Finite even if the parent dies. Mixed tests keep low runnable
      // from fork until the end of the measurement window.
      burn(uptime(), 120);
      exit(0);
    }
    child[count] = pid;
  }
  if (!failed && (mode = duotrace(1, 0)) >= 0) {
    start = uptime();
    if (low || high)
      DUO_SLEEP(48);
    else if (sleepy) {
      for (int i = 0; i < 4; i++) {
        burn(uptime(), 2);
        DUO_SLEEP(8);
      }
    } else
      burn(start, 48);
    n = duotrace(0, trace);
  }
  for (int i = 0; i < count; i++)
    kill(child[i]);
  for (int i = 0; i < count; i++)
    if (wait(0) < 0)
      failed = 1;
  if (failed || n <= 0) {
    fprintf(2, "duotest failed (trace %d, -2 means overflow)\n", n);
    exit(1);
  }
  printf("BEGIN %s %s %d %d %d %d %d\n", mode == 2 ? "stock" : mode ? "budget" : "strict",
         argv[1], getpid(), child[0], count == 2 ? child[1] : 0, (int)start, n);
  for (int i = 0; i < n; i++) {
    struct duo_sample *s = &trace[i];
    printf("T %d %d %d %d %d\n", (int)s->tick, s->pid, s->queue,
           s->used, s->dispatch);
  }
  int low_ticks = 0;
  for (int i = 0; i < n; i++)
    if (trace[i].queue == DUO_LOW)
      low_ticks++;
  printf("END\n");
  printf("Samples: %d high, %d low (%d total)\n", n - low_ticks, low_ticks, n);
  exit(0);
}

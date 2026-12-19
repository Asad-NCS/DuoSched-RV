// Included in proc.c in place of scheduler(). Uses the existing proc table.
#include "duopolicy.h"

static struct duo_state duo_cpu[NCPU];
static struct duo_sample duo_log[DUO_MAX];
static int duo_count, duo_owner, duo_dropped;

static int
duo_probe(int i, int q)
{
  struct proc *p = &proc[i];
  acquire(&p->lock);
  if (p->state == RUNNABLE && p->duo_q == q)
    return 1;
  release(&p->lock);
  return 0;
}

void
scheduler(void)
{
  struct cpu *c = mycpu();
  struct duo_state *s = &duo_cpu[cpuid()];
  c->proc = 0;
  for (;;) {
    intr_on();
    intr_off();
    int i = duo_pick(s, DUO_MODE, NPROC, duo_probe);
    if (i < 0) {
      asm volatile("wfi");
      continue;
    }
    struct proc *p = &proc[i]; // duo_probe retained its lock
    p->duo_used = 0;
    p->duo_dispatch = p->duo_dispatch == 0x7fffffff ? 1 : p->duo_dispatch + 1;
    p->state = RUNNING;
    c->proc = p;
    swtch(&c->context, &p->context);
    c->intena = 0;
    c->proc = 0;
    release(&p->lock);
  }
}

// Called with interrupts disabled only on timer interrupts for running tasks.
// 'ticks' is sampled only on CPU 0. Use CPUS=1 for all experiments.
int
duo_tick(void)
{
  struct proc *p = myproc();
  int id = cpuid();
  int used = ++p->duo_used;
  if (id == 0) {
    acquire(&duo_lock);
    if (duo_owner) {
      if (duo_count < DUO_MAX) {
        duo_log[duo_count++] = (struct duo_sample){
          ticks, p->pid, p->duo_q, used, p->duo_dispatch
        };
      } else {
        duo_dropped = 1;
      }
    }
    release(&duo_lock);
  }
  return duo_charge(&duo_cpu[id], DUO_MODE, p->duo_q, used);
}

// Lab-only global trace. A start replaces the previous recording.
// Copy a snapshot outside the lock, never print inside the scheduler.
uint64
sys_duotrace(void)
{
  int start;
  uint64 addr;
  argint(0, &start);
  argaddr(1, &addr);
  if (start == 1) {
    acquire(&duo_lock);
    duo_owner = myproc()->pid;
    duo_count = duo_dropped = 0;
    release(&duo_lock);
    return DUO_MODE;
  }
  if (start != 0 || !addr || sizeof(duo_log) > PGSIZE)
    return -1;
  char *page = kalloc();
  if (page == 0)
    return -1;
  acquire(&duo_lock);
  if (myproc()->pid != duo_owner) {
    release(&duo_lock);
    kfree(page);
    return -1;
  }
  duo_owner = 0;
  int n = duo_count, overflow = duo_dropped;
  int bytes = n * sizeof(duo_log[0]);
  memmove(page, duo_log, bytes);
  release(&duo_lock);
  int rc = either_copyout(1, addr, page, bytes);
  kfree(page);
  if (rc < 0)
    return -1;
  if (overflow)
    return -2;
  return n;
}

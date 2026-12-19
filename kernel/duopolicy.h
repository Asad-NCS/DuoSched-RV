#ifndef DUO_POLICY_H
#define DUO_POLICY_H
#include "duo.h"

// One instance per CPU. Each cursor names the first slot to try next.
struct duo_state {
  int next[2];
  int spent;
};

static inline int
duo_first(const struct duo_state *s, int budgeted)
{
  return budgeted && s->spent >= DUO_BUDGET ? DUO_LOW : DUO_HIGH;
}

// probe returns true with the chosen process locked, otherwise releases it.
static inline int
duo_pick(struct duo_state *s, int budgeted, int n, int (*probe)(int, int))
{
  int first = duo_first(s, budgeted);
  for (int pass = 0; pass < 2; pass++) {
    int q = first ^ pass;
    for (int j = 0; j < n; j++) {
      int i = (s->next[q] + j) % n;
      if (probe(i, q)) {
        s->next[q] = (i + 1) % n;
        // One low dispatch pays the debt, even if it blocks early.
        // If low was empty, retain the debt until a low process runs.
        if (q == DUO_LOW)
          s->spent = 0;
        return i;
      }
    }
  }
  return -1;
}

// Return 1 to yield at a quantum boundary or on reaching the budget.
// Never count dispatches as ticks. An early block costs only observed ticks.
static inline int
duo_charge(struct duo_state *s, int budgeted, int q, int used)
{
  if (q == DUO_LOW)
    return used >= DUO_LONG;
  if (budgeted && s->spent < DUO_BUDGET && ++s->spent == DUO_BUDGET)
    return 1;
  return used >= DUO_SHORT;
}
#endif

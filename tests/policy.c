// Native checks exercise the same functions called by the kernel.
#include <assert.h>
#include <stdio.h>
#include "../kernel/duopolicy.h"

static int slots[4] = {0, 1, 0, 1}; // -1 means unavailable
static int probe(int i, int q) { return slots[i] == q; }
static int pick(struct duo_state *s, int mode) {
  return duo_pick(s, mode, 4, probe);
}

static void run(int mode) {
  struct duo_state s = {0};
  int charged[4] = {0}, t = 0, last[2] = {-1, -1};
  while (t < 48) {
    int i = pick(&s, mode);
    assert(i >= 0);
    int q = slots[i];
    assert(i != last[q]);
    last[q] = i;
    int used = 0;
    do {
      assert(q == (mode && t % 12 >= 8));
      ++charged[i];
      ++t;
      ++used;
      assert(used <= 4);
    } while (!duo_charge(&s, mode, q, used));
    assert(used == (q ? 4 : 2));
  }
  assert(charged[0] == charged[2] && charged[1] == charged[3]);
  printf("48 synthetic ticks, %s: H=%d L=%d\n",
         mode ? "budget" : "strict", charged[0]*2, charged[1]*2);
}

int main(void) {
  run(0);
  run(1);
  struct duo_state s = {0};
  slots[0] = slots[2] = -1; // high processes sleep
  assert(pick(&s,0) == 1 && pick(&s,0) == 3 && pick(&s,0) == 1);
  slots[1] = slots[3] = -1;
  assert(pick(&s,0) == -1 && pick(&s,1) == -1);
  slots[2] = 0;
  s.spent = 7;
  assert(pick(&s,1) == 2 && duo_charge(&s,1,0,1));
  assert(pick(&s,1) == 2 && s.spent == 8);
  slots[1] = 1;
  assert(pick(&s,1) == 1 && s.spent == 0);
  assert(pick(&s,1) == 2);
  // Exhaust all four-slot tables, cursors and budget threshold states.
  int trials = 0;
  for (int table = 0; table < 81; ++table) {
    int mask[2] = {0};
    for (int i=0, k=table; i<4; ++i,k/=3) {
      slots[i] = k%3-1;
      if (slots[i] >= 0) mask[slots[i]] |= 1<<i;
    }
    for (int a=0; a<4; ++a) for (int b=0; b<4; ++b)
    for (int mode=0; mode<2; ++mode) for (int spent=0; spent<=8; ++spent) {
      struct duo_state x = {{a,b},spent};
      int q = mode && spent==8;
      if (!mask[q]) q = 1-q;
      int start = x.next[q], id = pick(&x,mode);
      if (!mask[q]) assert(id == -1);
      else {
        assert(id >= 0 && slots[id] == q);
        for (int j=0; j<4; ++j)
          if (slots[j] == q) assert((id-start+4)%4 <= (j-start+4)%4);
        assert(x.next[q] == (id+1)%4);
        assert(x.next[1-q] == (q ? a : b));
        assert(x.spent == (q ? 0 : spent));
      }
      trials++;
    }
  }
  printf("PASS: %d selection cases plus rotation, idle, wake and slice checks\n", trials);
}

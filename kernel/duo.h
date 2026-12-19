#ifndef DUO_H
#define DUO_H
#define DUO_HIGH 0
#define DUO_LOW 1
#define DUO_SHORT 2
#define DUO_LONG 4
#define DUO_BUDGET 8
#define DUO_MAX 128
struct duo_sample {
  unsigned tick;
  int pid, queue, used, dispatch;
};
#endif

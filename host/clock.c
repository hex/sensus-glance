/* SPDX-License-Identifier: MIT */
#include "clock.h"
#include "core.h"

Clock clock_now(void)
{
  Clock c = { 0 };
  void (*get)(Clock *) = (void (*)(Clock *))core(L"GetSystemTime");
  if (get) get(&c);
  return c;
}

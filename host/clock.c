/* SPDX-License-Identifier: MIT */
#include "clock.h"

Clock clock_now(void)
{
  Clock c = { 0 };
  HANDLE core = LoadLibraryW(L"coredll.dll");            /* OpenIHU's import list lacks it */
  void (*get)(Clock *) = core ? (void (*)(Clock *))GetProcAddressW(core, L"GetSystemTime") : 0;
  if (get) get(&c);
  return c;
}

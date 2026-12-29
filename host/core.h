/* SPDX-License-Identifier: MIT
 * Functions of the unit's coredll.dll that OpenIHU's import list lacks. */
#pragma once
#include <ihu/ihu.h>
static inline void *core(const wchar_t *name)
{
  static HANDLE dll;                                     /* once: the unit counts every LoadLibraryW, and some callers come five times a second */
  if (!dll) dll = LoadLibraryW(L"coredll.dll");
  return dll ? GetProcAddressW(dll, name) : 0;
}

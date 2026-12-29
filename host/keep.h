/* SPDX-License-Identifier: MIT
 * The small files that the app keeps from run to run, in data\ of its folder. From any thread, but one name from one thread at a time. */
#pragma once
#include <ihu/ihu.h>
int keep_read(const wchar_t *name, void *to, DWORD most);        /* how many bytes the file has, of which `to` gets no more than `most`; -1: there is none that can be read */
int keep_write(const wchar_t *name, const void *from, DWORD bytes);      /* 0: it could not be kept, and GetLastError says why */

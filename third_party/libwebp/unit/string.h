/* SPDX-License-Identifier: MIT
 * libwebp asks for this file, and the unit's compiler has none. The functions are in the program's start-up code. */
#pragma once
#include <stddef.h>
void *memcpy(void *to, const void *from, size_t bytes);
void *memmove(void *to, const void *from, size_t bytes);
void *memset(void *to, int byte, size_t bytes);
int memcmp(const void *a, const void *b, size_t bytes);

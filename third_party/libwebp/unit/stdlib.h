/* SPDX-License-Identifier: MIT
 * libwebp asks for this file, and the unit's compiler has none. host/webp.c has the memory functions. */
#pragma once
#include <stddef.h>
#include <stdint.h>
void *malloc(size_t bytes);
void *calloc(size_t many, size_t bytes);
void free(void *p);
static inline int abs(int n) { return n < 0 ? -n : n; }
static inline void qsort(void *of, size_t many, size_t bytes, int (*order)(const void *, const void *)) { __builtin_trap(); }      /* only the encoder sorts */

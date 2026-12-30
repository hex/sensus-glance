/* SPDX-License-Identifier: MIT */
#pragma once
#include <ihu/ihu.h>

typedef enum { FIREWALL_UNAVAILABLE, FIREWALL_REFUSED, FIREWALL_OPEN } FirewallState;
typedef struct {
  FirewallState state;
  const wchar_t *step;
  unsigned raw;
} FirewallAnswer;

/* Qt thread only. Call open only after a connection was refused with 10013. */
FirewallAnswer firewall_open(void);
void firewall_close(void);

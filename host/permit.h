/* SPDX-License-Identifier: MIT */
#pragma once

typedef enum { PERMIT_WEATHER, PERMIT_PICTURES } PermitAddress;

typedef enum {
  PERMIT_UNAVAILABLE, PERMIT_BUSY, PERMIT_REFUSED,
  PERMIT_WAITING, PERMIT_GIVEN, PERMIT_SILENT
} PermitState;

typedef struct {
  PermitState state;
  int raw; /* last request result or first event status */
} PermitAnswer;

/* Qt thread only. The caller checks the source guard first. */
void permit_ask(PermitAddress which);
PermitAnswer permit_state(void);
void permit_end(void);

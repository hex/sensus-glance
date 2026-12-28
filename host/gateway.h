/* SPDX-License-Identifier: MIT */
#pragma once

typedef enum {
  GW_NO_NETWORK, GW_BLOCKED, GW_NOT_REACHED, GW_CLOSED,
  GW_NOT_ADMITTED, GW_NO_REPLY, GW_REFUSED, GW_ANSWERED
} GatewayState;

typedef struct {
  GatewayState state;
  unsigned error;                /* system error, 0 if none */
  int code;                      /* -1 if no protocol code */
  int kpa;                       /* absolute manifold pressure, -1 if absent */
  int firewall_opened;           /* always 0: a denial ends the check */
  unsigned ms;
} GatewayAnswer;

/* Qt thread only. The caller checks parked state and the source guard first. */
int gateway_ask(void);           /* 0 while busy or an answer is unread */
int gateway_answer(GatewayAnswer *to);  /* 1 once per completed check */
int gateway_end(void);           /* cancel and discard. 0: its thread has not ended yet, and gateway_answer tells when it has */

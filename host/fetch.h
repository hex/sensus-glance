/* SPDX-License-Identifier: MIT
 * One pack of pictures from GitHub: what is asked for, what counts as an answer, and how long it may take. The request has nothing about the app or the car. */
#pragma once
#include "https.h"

typedef enum {
  FETCH_THERE,       /* the pack is on the disk */
  FETCH_REFUSED,     /* by the server: another status, another length, or other bytes than those of the list */
  FETCH_FAILED,      /* there was no connection, or it broke off */
  FETCH_NOT_WRITTEN  /* the disk does not take it */
} FetchEnd;

typedef struct {
  FetchEnd end;
  HttpsState state;
  unsigned error; /* system or BearSSL */
  int status;     /* HTTP, 0 if absent */
} FetchAnswer;

/* Qt thread only. */
int fetch_ask(int pack); /* after pack_open. 0: the lookup of the one before has not ended */
int fetch_begun(void);   /* the first byte of its answer has come */
int fetch_answer(FetchAnswer *to); /* once per completed request */
int fetch_end(void);     /* cancel and discard, 0 if still ending */

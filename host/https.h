/* SPDX-License-Identifier: MIT
 * One GET over TLS 1.2, on a thread of its own, from a server that one of the two roots in weather_roots.h vouches for.
 * What an HTTP answer means is the caller's matter: take gets its bytes, the head too. */
#pragma once
#include <ihu/ihu.h>
#include <bearssl.h>

typedef enum {
  HTTPS_NO_NETWORK, HTTPS_NAME_NOT_FOUND, HTTPS_BLOCKED, HTTPS_NOT_REACHED, HTTPS_TLS_REFUSED,
  HTTPS_BROKEN_OFF, /* The request went out, and the answer ended or went quiet before take had enough. Error 0: the server closed in good order. */
  HTTPS_REFUSED,    /* by take, or an answer that came before the request was out */
  HTTPS_DONE        /* take had enough */
} HttpsState;

typedef struct {
  HttpsState state;
  unsigned error; /* system or BearSSL */
  unsigned ms;
} HttpsAnswer;

typedef enum { HTTPS_GO_ON, HTTPS_ENOUGH, HTTPS_REFUSE } HttpsWord;

typedef struct {
  const char *host;
  unsigned connect_ms;
  unsigned whole_ms; /* from the start, so more than connect_ms. 0: no limit */
  unsigned quiet_ms; /* without a byte, once connected. 0: no limit */
  HttpsWord (*take)(const BYTE *bytes, unsigned length); /* on the request's thread */
} HttpsTerms;

typedef struct { char text[320]; } HttpsRequest;

typedef struct Host Host;
typedef struct OneSocket OneSocket;
typedef struct Interval Interval;
typedef struct {
  Host *(*lookup)(const char *);
  int (*startup)(WORD, void *);
  int (*cleanup)(void);
  int (*error)(void);
  unsigned (*socket)(int, int, int);
  int (*close)(unsigned);
  int (*ioctl)(unsigned, DWORD, DWORD *);
  int (*connect)(unsigned, const void *, int);
  int (*select)(int, OneSocket *, OneSocket *, OneSocket *, const Interval *);
  int (*option)(unsigned, int, int, void *, int *);
  int (*send)(unsigned, const BYTE *, int, int);
  int (*recv)(unsigned, BYTE *, int, int);
} Winsock;

/* Static, and all zero at first: a lookup can outlive its request. Only https.c looks into it. */
typedef struct {
  const HttpsTerms *terms;
  HttpsRequest request;
  HttpsAnswer answer;
  HANDLE worker, library;
  int stop, pending, owners, resolving, fate;
  Winsock net;
  unsigned fd, lookup_error, limit_ms;
  DWORD began;
  BYTE address[16] __attribute__((aligned(4)));
  br_ssl_client_context client;
  br_x509_minimal_context verifier;
  BYTE records[BR_SSL_BUFSIZE_BIDI];
} Https;

/* Qt thread only. */
int https_idle(Https *h); /* 1: https_ask would take a request: none is under way, and the lookup of the one before has returned */
int https_ask(Https *h, const HttpsTerms *terms, const HttpsRequest *request); /* terms stay where they are. 0: the one before is not over */
int https_answer(Https *h, HttpsAnswer *to); /* once per completed request */
int https_withdraw(Https *h); /* 1: the request that is under way has not gone to TLS, never will, and ends soon. 0: its text is with TLS, or it has ended by itself, and its answer counts */
int https_end(Https *h); /* cancel and discard, 0 if still ending */

void https_wipe(void *data, unsigned n); /* from any thread */

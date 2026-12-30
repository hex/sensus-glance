/* SPDX-License-Identifier: MIT
 * The packs of pictures.h on the disk, data\pictures\<name>.pack: which are there, and which comes next. No network and no page in it.
 * The folder belongs to one thread at a time: to the one that packs_local has begun, or else to Qt's. */
#pragma once
#include <ihu/ihu.h>
#include "pictures.h"
void packs_begin(void);                                  /* once, on Qt's thread: what the list does not have goes, for an update of the app copies all of data\ */
int packs_have(void);                                    /* kilobytes of the packs that are there, and of all: for the page */
int packs_all(void);
void packs_doubt(int pack);                              /* from any thread: a picture of it cannot be had. Its SHA-256 is counted again, once in a run, and it goes when that is another */
int packs_local(void);                                   /* on Qt's thread, now and then: what the disk can do for itself, on a thread of its own. 1: that has the folder now */

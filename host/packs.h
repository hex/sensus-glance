/* SPDX-License-Identifier: MIT
 * The packs of pictures.h on the disk, data\pictures\<name>.pack: which are there, which comes next, and how one gets there: whole and with the
 * SHA-256 of the list, or not at all. No network and no page in it. The folder belongs to one thread at a time: to the one that packs_local has begun, or else
 * to Qt's. */
#pragma once
#include <ihu/ihu.h>
#include "pictures.h"
void packs_begin(void);                                  /* once, on Qt's thread: what the list does not have goes, for an update of the app copies all of data\ */
int packs_have(void);                                    /* kilobytes of the packs that are there, and of all: for the page */
int packs_all(void);
void packs_doubt(int pack);                              /* from any thread: a picture of it cannot be had. Its SHA-256 is counted again, once in a run, and it goes when that is another */

/* On Qt's thread, now and then: a pack in doubt, and one from a USB stick, its folder Glance-pictures, are the business of a thread of its own, which this
 * begins when one of them is due. The two roads, "" for none, say what comes first. 1: that thread has the folder now */
int packs_local(const RoadName *wanted, const RoadName *ahead);

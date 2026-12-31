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
int packs_stills_have(void);                             /* the same of the still pictures alone */
int packs_stills_all(void);
int packs_complete(void);                                /* all are there */
int packs_stills_there(void);                            /* all of the still pictures are */
int packs_road_there(const RoadName *road);              /* that with its sheets is. As the others here: at the last look of packs_local */
void packs_doubt(int pack);                              /* from any thread: a picture of it cannot be had. Its SHA-256 is counted again, once in a run, and it goes when that is another */

/* On Qt's thread, now and then: a pack in doubt, and one from a USB stick, its folder Glance-pictures, are the business of a thread of its own, which this
 * begins when one of them is due. The two roads, "" for none, say what comes first. 1: that thread has the folder now */
int packs_local(const RoadName *wanted, const RoadName *ahead);

/* For the thread that has the folder. The still pictures, the road that is wanted, that of the next drive, the rest; each in the order of the list.
 * -1: all are there, but for those that `without` has by their numbers */
int packs_next(const RoadName *wanted, const RoadName *ahead, const BYTE without[PACK_MOST]);
int packs_room(int pack);                                /* it fits on the disk, with 100 MB beside it: keep.h. A disk that does not say how much of it is free has room. The folder of the packs is made first if it is not there: without it there is no room */

/* One pack on its way to the disk. pack_open and pack_drop on Qt's thread or that of packs_local, pack_add on that of the request too */
typedef enum { FROM_STICK, FROM_NETWORK, PACK_WAYS } PackWay;
typedef enum { PACK_GOES_ON, PACK_THERE, PACK_WRONG, PACK_NOT_WRITTEN } PackWord;
int pack_open(int pack, PackWay way);                    /* 0: the disk does not take it, and GetLastError says why */
PackWord pack_add(const BYTE *bytes, DWORD n);           /* its next bytes. After every word but PACK_GOES_ON it is on its way no more, and only after PACK_THERE anything of it is on the disk. PACK_WRONG: too many bytes, or not those of the list */
void pack_drop(void);                                    /* nothing of it stays, if one is on its way. GetLastError stays as it was */

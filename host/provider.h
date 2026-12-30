/* SPDX-License-Identifier: MIT
 * Qt's way to the pictures of pictures.h: "image://glance/img/p-day" on the page is the picture img/p-day. */
#pragma once
void provider_begin(void);                               /* once, on Qt's thread, before the page asks for a picture. Under a mark: one run that ended there leaves it out */
int provider_there(void);                                /* Qt has it */
int provider_faults(void);                               /* how many pictures could not be had in this run. The page has a clear point of 1 by 1 in the place of each */

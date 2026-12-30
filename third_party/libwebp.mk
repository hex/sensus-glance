# SPDX-License-Identifier: MIT
# Only the decoder, in portable C: without _M_ARM libwebp does not take its NEON code, which this build's processor flags leave out.
WEBP := third_party/libwebp
WEBP_SRC := $(wildcard $(WEBP)/src/*/*.c)
OWN_OBJ += $(patsubst $(WEBP)/src/%.c,build/libwebp/%.o,$(WEBP_SRC))
OWN_CFLAGS += -I$(WEBP)/src
build/libwebp/%.o: $(WEBP)/src/%.c $(wildcard $(WEBP)/src/*/*.h $(WEBP)/unit/*.h) third_party/libwebp.mk
	mkdir -p $(@D)
	$(CC) $(IHU_CFLAGS) -I$(WEBP) -I$(WEBP)/unit -U_M_ARM -c $< -o $@

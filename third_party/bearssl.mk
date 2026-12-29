# SPDX-License-Identifier: MIT
# Only the TLS 1.2 client, its two AES-GCM suites and the certificate verifier.
BEAR := third_party/bearssl
BEAR_SRC := $(wildcard $(BEAR)/src/*/*.c)
OWN_OBJ += $(patsubst $(BEAR)/src/%.c,build/bearssl/%.o,$(BEAR_SRC))
OWN_CFLAGS += -I$(BEAR)/inc
build/bearssl/%.o: $(BEAR)/src/%.c $(wildcard $(BEAR)/inc/*.h $(BEAR)/src/*.h) third_party/bearssl.mk
	mkdir -p $(@D)
	$(CC) $(IHU_CFLAGS) -I$(BEAR)/inc -I$(BEAR)/src -DBR_64=0 -DBR_USE_WIN32_RAND=0 -DBR_USE_WIN32_TIME=0 -c $< -o $@

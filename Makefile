# The build is the kit's: kit/app.mk has the targets (make, make test, make run, make dist).
# make KIT=../sensus-kit   with a kit that is being changed, instead of the pinned one
KIT ?= kit
OWN_CFLAGS := -Ihost/stb
TEST_WITH := --with pillow
include third_party/bearssl.mk
include third_party/libwebp.mk
OWN_CFLAGS += -Ibuild
include $(KIT)/app.mk
build/picture_table.inc: pictures/list.json tools/picture_table.py | build
	python3 tools/picture_table.py $< $@
build/own/pictures.c.o: build/picture_table.inc

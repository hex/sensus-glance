# The build is the kit's: kit/app.mk has the targets (make, make test, make run, make dist).
# make KIT=../sensus-kit   with a kit that is being changed, instead of the pinned one
KIT ?= kit
OWN_CFLAGS := -Ihost/stb
include third_party/bearssl.mk
include third_party/libwebp.mk
include $(KIT)/app.mk

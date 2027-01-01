SHELL := /bin/bash
BLOOD_AUDIO_QEMU ?= $(if $(filter 1,$(BLOOD_AUDIO)),1,0)
export BLOOD_AUDIO_QEMU
TOOLS ?= $(if $(BLOOD_TOOLS),$(BLOOD_TOOLS),$(if $(BLOOD_TOOL_CACHE),$(BLOOD_TOOL_CACHE),/tmp/blood-tools)/root)
export TOOLS
export LD_LIBRARY_PATH := $(TOOLS)/usr/lib/x86_64-linux-gnu$(if $(LD_LIBRARY_PATH),:$(LD_LIBRARY_PATH))
CLANG ?= $(TOOLS)/usr/bin/clang-19
LLD ?= $(TOOLS)/usr/bin/lld-link-19
.PHONY: all clean run test audit test-user
all: build/esp/EFI/BOOT/BOOTX64.EFI build/esp/kernel.elf
build/uefi.obj: boot/uefi.c
	mkdir -p build
	$(CLANG) --target=x86_64-pc-win32-coff -ffreestanding -fno-stack-protector -mno-red-zone -O2 -Wall -Wextra -c $< -o $@
build/esp/EFI/BOOT/BOOTX64.EFI: build/uefi.obj
	mkdir -p $(@D)
	$(LLD) /subsystem:efi_application /entry:efi_main /nodefaultlib /out:$@ $<
build/esp/kernel.elf: build/kernel.elf
	mkdir -p $(@D)
	cp $< $@
run: all
	./scripts/run-qemu.sh
test: all
	./scripts/test-boot.sh
clean:
	rm -rf build build-ir

build/kernel.o: kernel/audio.blood kernel/web.blood kernel/ethernet.blood kernel/http.blood kernel/graphics.blood kernel/desktop.blood kernel/desktop-apps.blood kernel/main.blood kernel/xhci.blood kernel/nvme.blood kernel/bloodfs.blood package.blood toolchain/freestanding.py toolchain/build-kernel.sh toolchain/bootstrap.sh
	./toolchain/build-kernel.sh
build/hardware.o: runtime/hardware.S
	mkdir -p build
	$(CLANG) --target=x86_64-none-elf -ffreestanding -fno-pic -mno-red-zone -c $< -o $@
build/kernel.elf: build/kernel.o build/hardware.o build/user-image.o kernel/linker.ld
	$(TOOLS)/usr/bin/ld.lld-19 -nostdlib --gc-sections -T kernel/linker.ld -o $@ build/hardware.o build/kernel.o build/user-image.o

build/user.bin: $(wildcard userspace/apps/*/*) userspace/app-start.S userspace/app.ld toolchain/archive-apps.py userspace/main.blood userspace/start.S userspace/package.blood userspace/linker.ld toolchain/build-user.sh toolchain/freestanding.py toolchain/bootstrap.sh
	./toolchain/build-user.sh
build/user-image.o: userspace/image.S build/user.bin
	$(CLANG) --target=x86_64-none-elf -c $< -o $@

audit: all
	python3 scripts/audit.py

test-user: all
	python3 scripts/test-user.py

.PHONY: usb-image
usb-image: all
	python3 scripts/make-usb-image.py

.PHONY: test-usb
test-usb: all
	./scripts/test-usb.sh

.PHONY: test-screen test-apic
test-screen: all
	python3 scripts/test-screen.py
test-apic: all
	./scripts/test-apic.sh
.PHONY: test-memory test-pci
test-memory: all
	python3 scripts/test-memory.py
test-pci: all
	python3 scripts/test-pci.py

.PHONY: test-process
test-process: all
	python3 scripts/test-process.py

.PHONY: test-userjobs
test-userjobs: all
	python3 scripts/test-userjobs.py

.PHONY: test-xhci
test-xhci: all
	python3 scripts/test-xhci.py

.PHONY: FORCE
FORCE:
build/xhci-flag: FORCE
	@mkdir -p build; test -f $@ && test "$$(cat $@ 2>/dev/null)" = "$(BLOOD_XHCI_INTEL)" || printf "%s" "$(BLOOD_XHCI_INTEL)" > $@
build/kernel.o: build/xhci-flag

.PHONY: test-elf
test-elf: all
	python3 scripts/test-elf.py

.PHONY: test-cursor test-xhci-caps
test-cursor: all
	python3 scripts/test-cursor.py
test-xhci-caps: all
	python3 scripts/test-xhci-caps.py

.PHONY: test-storage
test-storage: all
	python3 scripts/test-storage.py

.PHONY: run-desktop
run-desktop: all
	./scripts/run-desktop.sh

.PHONY: test-desktop
test-desktop: all
	python3 scripts/test-desktop.py

.PHONY: test-http
test-http: all
	python3 scripts/test-http.py

.PHONY: test-download test-web test-dns
test-download: all
	python3 scripts/test-download.py
test-web: all
	python3 scripts/test-web.py
test-dns: all
	python3 scripts/test-dns.py

.PHONY: test-audio
test-audio:
	$(MAKE) BLOOD_AUDIO_QEMU=1 all
	python3 scripts/test-audio.py

.PHONY: test-audio-gui
test-audio-gui:
	$(MAKE) BLOOD_AUDIO_QEMU=1 all
	python3 scripts/test-audio-gui.py

# Audio opt-in is part of the kernel configuration and must invalidate its object.
build/audio-flag: FORCE
	@mkdir -p build; test -f $@ && test "$$(cat $@ 2>/dev/null)" = "$(BLOOD_AUDIO_QEMU)" || printf "%s" "$(BLOOD_AUDIO_QEMU)" > $@
build/kernel.o: build/audio-flag

.PHONY: test-wav
test-wav:
	$(MAKE) BLOOD_AUDIO_QEMU=1 all
	python3 scripts/test-wav.py

.PHONY: test-wav-gui
test-wav-gui:
	$(MAKE) BLOOD_AUDIO_QEMU=1 all
	python3 scripts/test-wav-gui.py

ENTRY(_user_start)
SECTIONS {
 . = 0x40000000;
 .text : { *(.text.start) *(.text .text.*) }
 .rodata : { *(.rodata .rodata.*) }
 .data : { *(.data .data.*) }
 .bss : { *(COMMON) *(.bss .bss.*) }
 ASSERT(. <= 0x40010000, "user image exceeds 64 KiB")
 /DISCARD/ : { *(.eh_frame*) *(.comment*) }
}

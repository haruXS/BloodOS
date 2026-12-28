.section .text.start,"ax"
.global _start
_start: call app_main
 xor %edi,%edi
 mov $9,%eax
 int $0x80
 jmp .
.text
.global hw_app_text
hw_app_text: mov $1,%eax; int $0x80; ret
.global hw_app_exit
hw_app_exit: mov $9,%eax; int $0x80; jmp .
.section .note.GNU-stack,"",@progbits

.text
.global hw_app_bss
hw_app_bss:
 cmpq $0,app_scratch(%rip)
 jne 1f
 movq $99,app_scratch(%rip)
 xor %eax,%eax
 ret
1: mov $1,%eax; ret
.global hw_app_fault
hw_app_fault: mov 0x100000,%rax; ret
.bss
.balign 8
app_scratch: .skip 4096

.section .text.start,"ax"
.global _user_start
_user_start:
 xor %ebp,%ebp
 call user_main
1: jmp 1b
.org 64
.global _user_worker
_user_worker:
 incq 0x40010100
 jmp _user_worker
.org 128
_user_job:
 mov %rdi,%rax
 mov $10000,%ecx
8: add %rcx,%rax
 loop 8b
 int $0x81
 jmp .
.org 192
_user_child_ok:
 movq $123,0x40010100
 mov $42,%edi
 mov $9,%eax
 int $0x80
 jmp .
.org 224
_user_child_fault:
 mov 0x100000,%rax
 jmp .
.org 256
_user_child_exit:
 xor %edi,%edi
 mov $9,%eax
 int $0x80
 jmp .
.section .text
.global hw_user_put
hw_user_put:
 mov %dil,-8(%rsp)
 lea -8(%rsp),%rdi
 mov $1,%esi
 mov $1,%eax
 int $0x80
 ret
.global hw_user_get
hw_user_get:
 mov $2,%eax
 int $0x80
 test %rax,%rax
 jz hw_user_get
 ret
.global hw_user_command
hw_user_command:
 mov $3,%eax
 int $0x80
 ret
.global hw_user_text
hw_user_text:
 mov $1,%eax
 int $0x80
 ret
.global hw_user_store
hw_user_store: mov %sil,(%rdi); ret
.global hw_user_load
hw_user_load: movzbl (%rdi),%eax; ret
.global hw_user_probe
hw_user_probe:
 test %rdi,%rdi
 jz 2f
 cmp $1,%rdi
 je 3f
 mov $0x3f8,%dx
 out %al,%dx
 ret
2: mov 0x100000,%rax; ret
3: movb $0,0x40000000; ret
.section .note.GNU-stack,"",@progbits

.section .text
.global hw_user_test
hw_user_test:
 mov $1,%eax
 mov $0x100000,%edi
 mov $1,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $1,%eax
 mov $-16,%rdi
 mov $32,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $1,%eax
 mov $0x4002ffff,%edi
 mov $2,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $99,%eax
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $5,%eax
 mov $0x40000000,%edi
 mov $1,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $6,%eax
 mov $-16,%rdi
 mov $32,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 mov $6,%eax
 mov $0x4002ffff,%edi
 mov $2,%esi
 int $0x80
 cmp $-1,%rax
 jne 4f
 xor %eax,%eax
 ret
4: mov $1,%eax; ret

.section .text
.global hw_user_files
hw_user_files: mov $4,%eax; int $0x80; ret
.global hw_user_readfile
hw_user_readfile: mov $5,%eax; int $0x80; ret
.global hw_user_writefile
hw_user_writefile: mov $6,%eax; int $0x80; ret

.global hw_user_spawn
hw_user_spawn: mov $7,%eax; int $0x80; ret
.global hw_user_wait
hw_user_wait: mov $8,%eax; int $0x80; ret
.global hw_user_bench
hw_user_bench: mov $10,%eax; int $0x80; ret

.global hw_user_apps
hw_user_apps: mov $11,%eax; int $0x80; ret
.global hw_user_run
hw_user_run: mov $12,%eax; int $0x80; ret

.global hw_user_vfs
hw_user_vfs: mov $13,%eax; int $0x80; ret

.section .text
.global hw_user_desktop
hw_user_desktop:
 mov $14,%rax
 int $0x80
 ret
.global hw_user_audio
hw_user_audio: mov $15,%eax; int $0x80; ret

.global hw_user_audio_play
hw_user_audio_play:
 mov %rsi,%rdx
 mov %rdi,%rsi
 mov $5,%edi
 mov $15,%eax
 int $0x80
 ret

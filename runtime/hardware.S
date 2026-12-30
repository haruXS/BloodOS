/* BloodOS hardware boundary. All policy lives in Blood. */
.section .text
.global _start
.type _start,@function
_start:
 cli
 lea boot_stack_top(%rip),%rsp
 and $-16,%rsp
 xor %rbp,%rbp
 call kernel_main
1: hlt
 jmp 1b
.global hw_out8
hw_out8: mov %di,%dx; mov %sil,%al; out %al,%dx; ret
.global hw_in8
hw_in8: mov %di,%dx; xor %eax,%eax; in %dx,%al; ret
.global hw_read8
hw_read8: movzbl (%rdi),%eax; ret
.global hw_read32
hw_read32: mov (%rdi),%eax; ret
.global hw_read64
hw_read64: mov (%rdi),%rax; ret
.global hw_write8
hw_write8: mov %sil,(%rdi); ret
.global hw_write32
hw_write32: mov %esi,(%rdi); ret
.global hw_write64
hw_write64: mov %rsi,(%rdi); ret
.global hw_pause
hw_pause: pause; ret
.global hw_halt
hw_halt: hlt; ret
.global hw_cr3
hw_cr3: mov %cr3,%rax; ret
.global hw_rdtsc
hw_rdtsc: lfence; rdtsc; shl $32,%rdx; or %rdx,%rax; ret
.global hw_cpuid
hw_cpuid: push %rbx; mov %edi,%eax; mov %esi,%ecx; cpuid; mov %eax,%eax; pop %rbx; ret
.global hw_apicid
hw_apicid:
 push %rbx
 mov $0,%eax
 cpuid
 cmp $11,%eax
 jb 71f
 mov $11,%eax
 xor %ecx,%ecx
 cpuid
 test %ebx,%ebx
 jz 71f
 mov %edx,%eax
 pop %rbx
 ret
71: mov $1,%eax; cpuid; mov %ebx,%eax; shr $24,%eax; pop %rbx; ret
.global hw_msr_read
hw_msr_read: mov %edi,%ecx; rdmsr; shl $32,%rdx; or %rdx,%rax; ret
.global hw_msr_write
hw_msr_write: mov %edi,%ecx; mov %rsi,%rax; mov %rsi,%rdx; shr $32,%rdx; wrmsr; ret
.global hw_fetch_add
hw_fetch_add: mov %rsi,%rax; lock xadd %rax,(%rdi); ret
.global hw_fence
hw_fence: mfence; ret
.global hw_trampoline_install
hw_trampoline_install:
 lea trampoline_start(%rip),%rsi
 mov $0x8000,%rdi
 mov $(trampoline_end-trampoline_start),%ecx
 rep movsb
 lea ap_wake(%rip),%rax
 mov %rax,%rdx
 and $0xffff,%eax
 or $0x180000,%eax
 movabs $0x8e0000000000,%rcx
 or %rcx,%rax
 mov %rdx,%rcx
 and $0xffff0000,%ecx
 shl $32,%rcx
 or %rcx,%rax
 lea ap_idt(%rip),%rdi
 mov %rax,4064(%rdi)
 mov %rax,4080(%rdi)
 shr $32,%rdx
 mov %rdx,4072(%rdi)
 mov %rdx,4088(%rdi)
 ret
.global hw_ap_idle
hw_ap_idle: sti; hlt; cli; ret
ap_wake:
 push %rax
 push %rdx
 push %rcx
 mov $0x1b,%ecx
 rdmsr
 test $1024,%eax
 jz 72f
 mov $0x80b,%ecx
 xor %eax,%eax
 xor %edx,%edx
 wrmsr
 jmp 73f
72: and $0xfffff000,%eax
 movl $0,0xb0(%rax)
73:
 pop %rcx
 pop %rdx
 pop %rax
 iretq
.global hw_ap_entry_address
hw_ap_entry_address: lea ap_entry(%rip),%rax; ret
ap_entry:
 lidt ap_idtr(%rip)
 mov $0x8f18,%rax
 mov $1,%rcx
 lock xadd %rcx,(%rax)
 inc %rcx
 shl $15,%rcx
 lea ap_stacks(%rip),%rsp
 add %rcx,%rsp
 and $-16,%rsp
 xor %rbp,%rbp
 call ap_main
2: pause; jmp 2b

/* Relocated at reserved physical 0x8000; loader maps physical memory. */
.balign 16
trampoline_start:
.code16
 cli
 xor %ax,%ax
 mov %ax,%ds
 mov %ax,%es
 mov %ax,%ss
 lgdt 0x8000+(tramp_gdtr-trampoline_start)
 mov %cr0,%eax
 or $1,%eax
 mov %eax,%cr0
 ljmpl $8,$0x8000+(tramp32-trampoline_start)
.code32
tramp32:
 mov $16,%ax
 mov %ax,%ds
 mov %ax,%es
 mov %ax,%ss
 mov 0x8f00,%eax
 mov %eax,%cr3
 mov %cr4,%eax
 or $0x620,%eax
 mov %eax,%cr4
 mov $0xc0000080,%ecx
 rdmsr
 or $0x100,%eax
 wrmsr
 mov %cr0,%eax
 or $0x80000000,%eax
 mov %eax,%cr0
 ljmpl $24,$0x8000+(tramp64-trampoline_start)
.code64
tramp64:
 mov $16,%ax
 mov %ax,%ds
 mov %ax,%es
 mov %ax,%ss
 mov 0x8f08,%rax
 jmp *%rax
.balign 8
tramp_gdt:
 .quad 0,0x00cf9a000000ffff,0x00cf92000000ffff,0x00af9a000000ffff
tramp_gdtr: .word 31; .long 0x8000+(tramp_gdt-trampoline_start)
trampoline_end:
.section .bss
.balign 16
ap_idt: .skip 4096
.section .data
ap_idtr: .word 4095; .quad ap_idt
.section .bss
boot_stack: .skip 65536
boot_stack_top:
ap_stacks: .skip 2097152
.section .note.GNU-stack,"",@progbits
.section .text
.global hw_text
hw_text:
 mov %rdi,%r8
 mov %rsi,%r9
3: test %r9,%r9
 jz 5f
 mov (%r8),%cl
 push %r8
 push %r9
 push %rcx
 movzbq %cl,%rdi
 call kernel_console_byte
 pop %rcx
 pop %r9
 pop %r8
4: mov $0x3fd,%dx
 in %dx,%al
 test $0x20,%al
 jz 4b
 mov $0x3f8,%dx
 mov %cl,%al
 out %al,%dx
 inc %r8
 dec %r9
 jmp 3b
5: ret

.global hw_exchange
hw_exchange: mov %rsi,%rax; xchg %rax,(%rdi); ret
/* Privilege boundary: descriptor tables and ring transitions only. */
.global hw_tables_base
hw_tables_base: lea system_tables(%rip),%rax; ret
.global hw_ring_stack_top
hw_ring_stack_top: lea ring_stack_top(%rip),%rax; ret
.global hw_syscall_address
hw_syscall_address: lea user_syscall_entry(%rip),%rax; ret
.global hw_fault_address
hw_fault_address: lea user_fault_entry(%rip),%rax; ret
.global hw_gp_address
hw_gp_address: lea user_gp_entry(%rip),%rax; ret
.global hw_pf_address
hw_pf_address: lea user_pf_entry(%rip),%rax; ret
.global hw_tables_install
hw_tables_install:
 sub $16,%rsp
 movw $55,(%rsp)
 mov %rdi,2(%rsp)
 lgdt (%rsp)
 pushq $8
 lea 6f(%rip),%rax
 push %rax
 lretq
6:
 mov $16,%ax
 mov %ax,%ds
 mov %ax,%es
 mov %ax,%ss
 mov $40,%ax
 ltr %ax
 add $4096,%rdi
 movw $4095,(%rsp)
 mov %rdi,2(%rsp)
 lidt (%rsp)
 add $16,%rsp
 ret
.global hw_flush_pages
hw_flush_pages: mov %cr3,%rax; mov %rax,%cr3; ret
.global hw_enter_user
hw_enter_user:
 call user_fx_init
 cli
 mov $27,%ax
 mov %ax,%ds
 mov %ax,%es
 pushq $27
 pushq $0x4002fff0
 pushq $514
 pushq $35
 pushq $0x40000000
 iretq
user_syscall_entry:
 push %rax
 push %rbx
 push %rcx
 push %rdx
 push %rsi
 push %rdi
 push %rbp
 push %r8
 push %r9
 push %r10
 push %r11
 push %r12
 push %r13
 push %r14
 push %r15
 cld
 mov %rdx,%rcx
 mov %rsi,%rdx
 mov %rdi,%rsi
 mov %rax,%rdi
 call user_fx_save
 call kernel_syscall
 mov %rax,112(%rsp)
 mov %rsp,%rdi
 call kernel_reschedule
 call user_fx_restore
 pop %r15
 pop %r14
 pop %r13
 pop %r12
 pop %r11
 pop %r10
 pop %r9
 pop %r8
 pop %rbp
 pop %rdi
 pop %rsi
 pop %rdx
 pop %rcx
 pop %rbx
 pop %rax
 iretq
user_gp_entry: pushq $13; jmp fault_common
user_pf_entry: pushq $14; jmp fault_common
user_fault_entry: pushq $0; pushq $255
fault_common:
 cli
 cld
 /* Normalize exception frame into the scheduler register/IRET layout. */
 push %rax
 push %rbx
 push %rcx
 push %rdx
 push %rsi
 push %rdi
 push %rbp
 push %r8
 push %r9
 push %r10
 push %r11
 push %r12
 push %r13
 push %r14
 push %r15
 testb $3,144(%rsp)
 jz 7f
 mov 120(%rsp),%rdi
 mov 128(%rsp),%rsi
 mov 136(%rsp),%rdx
 call user_fx_save
 call kernel_user_fault
 /* Discard vector/error, shifting saved registers upward by two words. */
 mov %rsp,%rsi
 lea 16(%rsp),%rdi
 mov $15,%ecx
 std
 lea 112(%rsi),%rsi
 lea 112(%rdi),%rdi
 rep movsq
 cld
 add $16,%rsp
 mov %rsp,%rdi
 call kernel_fault_resume
 call user_fx_restore
 pop %r15
 pop %r14
 pop %r13
 pop %r12
 pop %r11
 pop %r10
 pop %r9
 pop %r8
 pop %rbp
 pop %rdi
 pop %rsi
 pop %rdx
 pop %rcx
 pop %rbx
 pop %rax
 iretq
7: hlt; jmp 7b
.weak kernel_syscall
kernel_syscall: mov $-1,%rax; ret
.weak kernel_user_fault
kernel_user_fault: cli; hlt; jmp kernel_user_fault
.section .bss
.balign 4096
system_tables: .skip 8192
.balign 16
ring_stack: .skip 65536
ring_stack_top:
.section .text

.global hw_load_pages
hw_load_pages: mov %rdi,%cr3; ret
.global hw_timer_address
hw_timer_address: lea timer_entry(%rip),%rax; ret
.global hw_scheduler_frames
hw_scheduler_frames: lea scheduler_frames(%rip),%rax; ret
timer_entry:
 push %rax
 push %rbx
 push %rcx
 push %rdx
 push %rsi
 push %rdi
 push %rbp
 push %r8
 push %r9
 push %r10
 push %r11
 push %r12
 push %r13
 push %r14
 push %r15
 cld
 call user_fx_save
 mov %rsp,%rdi
 call kernel_tick
 call user_fx_restore
 pop %r15
 pop %r14
 pop %r13
 pop %r12
 pop %r11
 pop %r10
 pop %r9
 pop %r8
 pop %rbp
 pop %rdi
 pop %rsi
 pop %rdx
 pop %rcx
 pop %rbx
 pop %rax
 iretq
.weak kernel_tick
kernel_tick: ret
.section .bss
.balign 16
scheduler_frames: .skip 1280
.balign 16
scheduler_fx: .skip 4096
.section .text
.global hw_spurious_address
hw_spurious_address: lea spurious_entry(%rip),%rax; ret
spurious_entry: iretq
.section .text
.global hw_cpuid_reg
hw_cpuid_reg:
 push %rbx
 push %r12
 mov %edx,%r12d
 mov %edi,%eax
 mov %esi,%ecx
 cpuid
 cmp $1,%r12d
 je 81f
 cmp $2,%r12d
 je 82f
 cmp $3,%r12d
 je 83f
 jmp 84f
81: mov %ebx,%eax; jmp 84f
82: mov %ecx,%eax; jmp 84f
83: mov %edx,%eax
84: mov %eax,%eax
 pop %r12
 pop %rbx
 ret

.section .text
.global hw_boot_pages
hw_boot_pages: lea bootstrap_pages(%rip),%rax; ret
.global hw_memory_ranges
hw_memory_ranges: lea memory_ranges(%rip),%rax; ret
.section .bss
.balign 4096
bootstrap_pages: .skip 2105344
memory_ranges: .skip 16384

.section .text
.global hw_pci_read
hw_pci_read:
 mov %edi,%eax
 mov $0xcf8,%dx
 out %eax,%dx
 mov $0xcfc,%dx
 in %dx,%eax
 ret

.global hw_pci_bitmap
hw_pci_bitmap: lea pci_bus_bitmap(%rip),%rax; ret
.section .bss
pci_bus_bitmap: .skip 256
/* Synchronous Ring3 worker boundary. Caller installs a private TSS/IDT whose
 * interrupt 0x81 points at hw_job_done; rsp0 must be hw_job_stack(index)-16.
 * Every job gets its own saved supervisor context and CR3, indexed densely. */
.section .text
.global hw_job_tables
hw_job_tables:
 shl $13,%rdi
 lea job_tables(%rip),%rax
 add %rdi,%rax
 ret
.global hw_job_stack
hw_job_stack:
 inc %rdi
 shl $14,%rdi
 lea job_stacks(%rip),%rax
 add %rdi,%rax
 ret
.global hw_job_done_address
hw_job_done_address: lea hw_job_done(%rip),%rax; ret
/* cr3, entry RIP, user RSP, argument, supervisor stack top */
.global hw_run_user_job
hw_run_user_job:
 push %rbp
 push %rbx
 push %r12
 push %r13
 push %r14
 push %r15
 mov %rsp,%r9
 mov %cr3,%r10
 mov %r8,%rsp
 push %r9
 push %r10
 mov %rdi,%cr3
 mov %rcx,%rdi
 mov $27,%ax
 mov %ax,%ds
 mov %ax,%es
 pushq $27
 push %rdx
 pushq $514
 pushq $35
 push %rsi
 iretq
hw_job_done:
 cli
 /* TSS rsp0 is stack top; saved kernel CR3/RSP are at top-16/top-8.
  * INT from CPL3 pushes SS,RSP,RFLAGS,CS,RIP below rsp0. */
 mov 24(%rsp),%r11
 /* User RSP in the frame is not trusted; use the known interrupt stack. */
 add $40,%rsp
 pop %r10
 pop %r9
 mov %r10,%cr3
 mov %r9,%rsp
 mov $16,%dx
 mov %dx,%ds
 mov %dx,%es
 pop %r15
 pop %r14
 pop %r13
 pop %r12
 pop %rbx
 pop %rbp
 ret
.section .bss
.balign 4096
job_tables: .skip 524288
.balign 4096
job_stacks: .skip 1048576
.section .text
.global hw_job_state
hw_job_state: lea job_state(%rip),%rax; ret
.section .bss
.balign 64
job_state: .skip 1024
.section .text
.global hw_job_wake_address
hw_job_wake_address: lea ap_wake(%rip),%rax; ret

.section .text
.global hw_process_base
hw_process_base: lea process_records(%rip),%rax; ret
.section .bss
.balign 4096
process_records: .skip 8192
.section .text
.global hw_job_timeout_address,hw_job_error_address,hw_job_fault_address
hw_job_timeout_address: lea job_timeout(%rip),%rax; ret
hw_job_error_address: lea job_error(%rip),%rax; ret
hw_job_fault_address: lea job_fault(%rip),%rax; ret
job_error:
 add $8,%rsp
job_fault:
 mov $-1,%rax
 jmp hw_job_done
job_timeout:
 mov $0x1b,%ecx
 rdmsr
 test $1024,%eax
 jz 91f
 mov $0x80b,%ecx
 xor %eax,%eax
 xor %edx,%edx
 wrmsr
 jmp 92f
91: and $0xfffff000,%eax
 movl $0,0xb0(%rax)
92: mov $-2,%rax
 jmp hw_job_done

.section .text
.global hw_pci_write
hw_pci_write:
 mov %edi,%eax
 mov $0xcf8,%dx
 out %eax,%dx
 mov %esi,%eax
 mov $0xcfc,%dx
 out %eax,%dx
 ret
.global hw_xhci_arena
hw_xhci_arena: lea xhci_arena(%rip),%rax; ret
.section .bss
.balign 4096
xhci_arena: .skip 262144

.section .text
user_fx_save:
 push %rax
 push %r11
 mov 0x9070,%rax
 shl $9,%rax
 lea scheduler_fx(%rip),%r11
 fxsave64 (%r11,%rax)
 pop %r11
 pop %rax
 ret
user_fx_restore:
 push %rax
 push %r11
 mov 0x9070,%rax
 shl $9,%rax
 lea scheduler_fx(%rip),%r11
 fxrstor64 (%r11,%rax)
 pop %r11
 pop %rax
 ret
user_fx_init:
 fninit
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fninit
 ldmxcsr user_mxcsr(%rip)
 pxor %xmm0,%xmm0
 pxor %xmm1,%xmm1
 pxor %xmm2,%xmm2
 pxor %xmm3,%xmm3
 pxor %xmm4,%xmm4
 pxor %xmm5,%xmm5
 pxor %xmm6,%xmm6
 pxor %xmm7,%xmm7
 pxor %xmm8,%xmm8
 pxor %xmm9,%xmm9
 pxor %xmm10,%xmm10
 pxor %xmm11,%xmm11
 pxor %xmm12,%xmm12
 pxor %xmm13,%xmm13
 pxor %xmm14,%xmm14
 pxor %xmm15,%xmm15
 lea scheduler_fx(%rip),%rax
 mov $8,%ecx
93: fxsave64 (%rax)
 add $512,%rax
 loop 93b
 ret
.section .rodata
.balign 4
user_mxcsr: .long 0x1f80

.section .text
.global hw_user_fx_reset
hw_user_fx_reset:
 sub $520,%rsp
 fxsave64 (%rsp)
 fninit
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fldz
 fninit
 ldmxcsr user_mxcsr(%rip)
 pxor %xmm0,%xmm0
 pxor %xmm1,%xmm1
 pxor %xmm2,%xmm2
 pxor %xmm3,%xmm3
 pxor %xmm4,%xmm4
 pxor %xmm5,%xmm5
 pxor %xmm6,%xmm6
 pxor %xmm7,%xmm7
 pxor %xmm8,%xmm8
 pxor %xmm9,%xmm9
 pxor %xmm10,%xmm10
 pxor %xmm11,%xmm11
 pxor %xmm12,%xmm12
 pxor %xmm13,%xmm13
 pxor %xmm14,%xmm14
 pxor %xmm15,%xmm15
 shl $9,%rdi
 lea scheduler_fx(%rip),%rax
 fxsave64 (%rax,%rdi)
 fxrstor64 (%rsp)
 add $520,%rsp
 ret

/* Dedicated DMA and filesystem storage; never aliases boot scratch or xHCI. */
.section .text
.global hw_nvme_arena
hw_nvme_arena: lea nvme_arena(%rip),%rax; ret
.global hw_bloodfs_sector_ptr
hw_bloodfs_sector_ptr: lea bloodfs_sector(%rip),%rax; ret
.global hw_bloodfs_meta_ptr
hw_bloodfs_meta_ptr: lea bloodfs_meta(%rip),%rax; ret
.global hw_bloodfs_data_ptr
hw_bloodfs_data_ptr: lea bloodfs_data(%rip),%rax; ret
.section .bss
.balign 4096
nvme_arena: .skip 32768
.balign 4096
bloodfs_sector: .skip 4096
bloodfs_meta: .skip 8192
bloodfs_data: .skip 32768
.section .text
.global hw_bloodfs_state_ptr
hw_bloodfs_state_ptr: lea bloodfs_state(%rip),%rax; ret
.section .bss
.balign 512
bloodfs_state: .skip 512

.section .text
.global hw_gfx_backbuffer
hw_gfx_backbuffer: mov 0x9138,%rax; ret

.section .text
.global hw_desktop_arena
hw_desktop_arena: lea desktop_arena(%rip),%rax; ret
.global hw_deskapps_arena
hw_deskapps_arena: lea deskapps_arena(%rip),%rax; ret
.section .bss
.balign 4096
desktop_arena: .skip 65536
deskapps_arena: .skip 49152

.section .text
.global hw_copy32
hw_copy32:
 mov %rdi,%rax
 mov %rsi,%rdi
 mov %rax,%rsi
 mov %rdx,%rcx
 cld
 rep movsl
 ret
.global hw_fill32
hw_fill32:
 mov %rsi,%rcx
 mov %edx,%eax
 cld
 rep stosl
 ret

.section .text
.global hw_net_arena
hw_net_arena: lea net_arena(%rip),%rax; ret
.section .bss
.balign 4096
net_arena: .skip 262144

.section .text
.global hw_out16
hw_out16: mov %di,%dx; mov %si,%ax; out %ax,%dx; ret
.global hw_in16
hw_in16: mov %di,%dx; xor %eax,%eax; in %dx,%ax; ret
.global hw_out32
hw_out32: mov %di,%dx; mov %esi,%eax; out %eax,%dx; ret
.global hw_in32
hw_in32: mov %di,%dx; in %dx,%eax; ret
.global hw_audio_arena
hw_audio_arena: lea audio_arena(%rip),%rax; ret
.section .bss
.balign 4096
audio_arena: .skip 65536

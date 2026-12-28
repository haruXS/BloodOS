.section .rodata.user_image,"a"
.balign 4096
.global user_image_start,user_image_end
user_image_start:
.incbin "build/user.bin"
user_image_end:
.section .text
.global hw_user_image_start,hw_user_image_size
hw_user_image_start: lea user_image_start(%rip),%rax; ret
hw_user_image_size: mov $(user_image_end-user_image_start),%eax; ret
.section .note.GNU-stack,"",@progbits

.section .rodata.apps,"a"
.global app_archive,app_archive_end
app_archive: .incbin "build/apps.bin"
app_archive_end:
.text
.global hw_app_archive,hw_app_archive_size
hw_app_archive: lea app_archive(%rip),%rax; ret
hw_app_archive_size: mov $(app_archive_end-app_archive),%eax; ret

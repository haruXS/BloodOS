/* BloodOS firmware boundary: self-contained UEFI ABI, no runtime dependencies. */
typedef unsigned long long U64; typedef unsigned int U32; typedef unsigned short U16; typedef unsigned char U8;
#define EFI __attribute__((ms_abi))
typedef U64 EFI_STATUS; typedef void* HANDLE;
typedef struct {U32 a;U16 b,c;U8 d[8];} GUID;
typedef struct {U64 sig;U32 rev,size,crc,res;} Header;
typedef struct {Header h; void *vendor;U32 rev;HANDLE ci;void* in;HANDLE co;void* out;HANDLE ce;void* err;void* rt;void** bs;U64 count;void* config;} System;
typedef struct File File;
struct File {U64 rev; EFI_STATUS(EFI *open)(File*,File**,U16*,U64,U64);void* close;void* del;EFI_STATUS(EFI *read)(File*,U64*,void*);void* write;EFI_STATUS(EFI *pos)(File*,U64);};
typedef struct {U32 version;HANDLE parent;System* sys;HANDLE device;void* path;void* reserved;U32 opts_size;void* opts;void* base;U64 size;U32 code,data;void* unload;} Loaded;
typedef struct {U64 rev;EFI_STATUS(EFI *open)(void*,File**);} FS;
typedef struct {U32 version,width,height,format;U32 masks[4];U32 stride;} GOPInfo;
typedef struct {U32 max,mode;GOPInfo* info;U64 size,base,fbsize;} GOPMode;
typedef struct {void* query;void* set;void* blt;GOPMode* mode;} GOP;
typedef struct {U64 magic,fb;U32 width,height,stride,pad;U64 rsdp,map,map_size,desc_size,trampoline,fbsize;U32 masks[4];} BootInfo;
typedef struct {U8 ident[16];U16 type,machine;U32 version;U64 entry,phoff,shoff;U32 flags;U16 ehsize,phsize,phnum,shsize,shnum,shstr;} ELF;
typedef struct {U32 type,flags;U64 offset,vaddr,paddr,filesz,memsz,align;} PH;
static GUID loaded={0x5b1b31a1,0x9562,0x11d2,{0x8e,0x3f,0,0xa0,0xc9,0x69,0x72,0x3b}};
static GUID fsid={0x964e5b22,0x6459,0x11d2,{0x8e,0x39,0,0xa0,0xc9,0x69,0x72,0x3b}};
static GUID gopid={0x9042a9de,0x23dc,0x4a38,{0x96,0xfb,0x7a,0xde,0xd0,0x80,0x51,0x6a}};
static GUID acpi={0x8868e871,0xe4f1,0x11d3,{0xbc,0x22,0,0x80,0xc7,0x3c,0x88,0x81}};
static void serial(char* s){while(*s){U32 tries=10000;U8 status=0;while(tries--){__asm__ volatile("inb %1,%0":"=a"(status):"Nd"((U16)0x3fd));if(status==255)return;if(status&32)break;}if(!(status&32))return;__asm__ volatile("outb %0,%1"::"a"(*s++),"Nd"((U16)0x3f8));}}
static void fail(char* s){serial(s);for(;;)__asm__ volatile("hlt");}
static GUID* volatile relocation_anchor=&loaded;
EFI_STATUS EFI efi_main(HANDLE image,System* st){
 if(relocation_anchor!=&loaded)fail("BOOT relocation failed\n");
 void** b=st->bs;
 EFI_STATUS(EFI *pages)(U32,U32,U64,U64*)=b[5];
 EFI_STATUS(EFI *getmap)(U64*,void*,U64*,U64*,U32*)=b[7];
 EFI_STATUS(EFI *pool)(U32,U64,void**)=b[8];
 EFI_STATUS(EFI *handle)(HANDLE,GUID*,void**)=b[19];
 EFI_STATUS(EFI *exitbs)(HANDLE,U64)=b[29];
 EFI_STATUS(EFI *locate)(GUID*,void*,void**)=b[40];
 Loaded* li=0;FS* fs=0;File *root=0,*file=0;handle(image,&loaded,(void**)&li);
 if(!li||handle(li->device,&fsid,(void**)&fs)||fs->open(fs,&root))fail("BOOT filesystem failed\n");
 U16 name[]={'k','e','r','n','e','l','.','e','l','f',0};
 if(root->open(root,&file,name,1,0))fail("BOOT kernel missing\n");
 void* buf=0;U64 size=16*1024*1024;if(pool(2,size,&buf)||file->read(file,&size,buf))fail("BOOT read failed\n");
 ELF* e=buf;if(size<sizeof(ELF)||e->ident[0]!=127||e->ident[1]!='E'||e->ident[2]!='L'||e->ident[3]!='F'||e->ident[4]!=2||e->ident[5]!=1||e->machine!=62||e->type!=2||e->phsize!=sizeof(PH)||!e->phnum||e->phoff>size||e->phnum>(size-e->phoff)/sizeof(PH))fail("BOOT invalid ELF\n");
 U64 bottom=~0ULL,top=0;
 for(U32 i=0;i<e->phnum;i++){PH* p=(void*)((U8*)buf+e->phoff+i*e->phsize);if(p->type!=1)continue;
 if(p->paddr!=p->vaddr||p->paddr<0x100000||p->filesz>p->memsz||p->offset>size||p->filesz>size-p->offset||p->paddr+p->memsz<p->paddr)fail("BOOT invalid segment\n");
 if(p->paddr<bottom)bottom=p->paddr;if(p->paddr+p->memsz>top)top=p->paddr+p->memsz;
 }
 bottom&=~4095ULL;U64 addr=bottom;
 if(top<=bottom||e->entry<bottom||e->entry>=top||top-bottom>64*1024*1024||pages(2,2,(top-bottom+4095)/4096,&addr))fail("BOOT allocation failed\n");
 for(U32 i=0;i<e->phnum;i++){PH* p=(void*)((U8*)buf+e->phoff+i*e->phsize);if(p->type!=1)continue;
 for(U64 j=0;j<p->memsz;j++)((U8*)p->paddr)[j]=j<p->filesz?((U8*)buf)[p->offset+j]:0;
 }
 BootInfo* bi=0;if(pool(2,sizeof(*bi),(void**)&bi))fail("BOOT info allocation failed\n");for(U32 i=0;i<sizeof(*bi);i++)((U8*)bi)[i]=0;
 bi->magic=0x424c4f4f444f5331ULL;GOP* g=0;
 if(locate(&gopid,0,(void**)&g)||!g||!g->mode)fail("BOOT GOP missing\n");
 EFI_STATUS(EFI *query)(GOP*,U32,U64*,GOPInfo**)=(void*)g->query;
 EFI_STATUS(EFI *setmode)(GOP*,U32)=(void*)g->set;
 EFI_STATUS(EFI *freepool)(void*)=b[9];
 if(!g->mode->info||g->mode->info->format>1){
 U32 chosen=~0U;for(U32 m=0;m<g->mode->max;m++){GOPInfo* info=0;U64 n=0;if(!query(g,m,&n,&info)&&info){if(info->format<=1&&info->width>=640&&info->height>=480)chosen=m;freepool(info);if(chosen!=~0U)break;}}
 if(chosen==~0U||setmode(g,chosen))fail("BOOT direct GOP unavailable\n");}
 GOPInfo* gi=g->mode->info;
 if(!gi||gi->format>1||!gi->width||!gi->height||gi->stride<gi->width||!g->mode->base||(U64)gi->stride*gi->height*4>g->mode->fbsize)fail("BOOT invalid GOP\n");
 bi->fb=g->mode->base;bi->width=gi->width;bi->height=gi->height;bi->stride=gi->stride;bi->pad=gi->format;bi->fbsize=g->mode->fbsize;
 bi->masks[0]=gi->format?0xff0000:0xff;bi->masks[1]=0xff00;bi->masks[2]=gi->format?0xff:0xff0000;bi->masks[3]=0xff000000;
 for(U64 i=0;i<st->count;i++){U8* c=(U8*)st->config+i*24;U32 same=1;for(U32 j=0;j<16;j++)if(c[j]!=((U8*)&acpi)[j])same=0;if(same)bi->rsdp=*(U64*)(c+16);}
 U64 low=0x8000;if(pages(2,2,4,&low))fail("BOOT low memory reservation failed\n");bi->trampoline=low;
 U64 mapsize=65536,key=0,ds=0;U32 dv=0;void* map=0;pool(2,mapsize,&map);
 for(U32 tries=0;tries<4;tries++){mapsize=65536;if(getmap(&mapsize,map,&key,&ds,&dv))fail("BOOT memory map failed\n");bi->map=(U64)map;bi->map_size=mapsize;bi->desc_size=ds;if(!exitbs(image,key)){serial("BOOT ExitBootServices OK\n");void(__attribute__((sysv_abi))*entry)(BootInfo*)=(void*)e->entry;entry(bi);fail("BOOT kernel returned\n");}}
 fail("BOOT ExitBootServices failed\n");return 1;
}

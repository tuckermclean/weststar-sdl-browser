/* Show two live Linux virtual consoles below the 800x480 X client.
 * Freestanding Linux/i386. No image assets, stored values or X libraries.
 * For this single-purpose CD only. Assumes the BIOS 800x600 RGB565 mode.
 */
typedef unsigned char byte;
typedef unsigned short u16;
static int sys(int nr, int a, int b, int c) {
    int r;
    __asm__ volatile("int $0x80" : "=a"(r) : "a"(nr),"b"(a),"c"(b),"d"(c) : "memory","cc");
    return r;
}
#define call(n,a,b,c) sys(n,(int)(a),(int)(b),(int)(c))
#define open(file,mode) call(5,file,mode,0)
static void fail(void) {
    static const char msg[]="M44_VT_ERROR\n";
    call(4,2,msg,sizeof(msg)-1);
    call(1,1,0,0);
    __builtin_unreachable();
}
static byte font[512][32], cells[2][4+7*200];
static u16 line[800];
static const u16 colors[]={
    0x0000,0x0016,0x0560,0x0576,0xb000,0xb016,0xb2a0,0xbdf7,
    0x632c,0x649f,0x57ea,0x57ff,0xfaaa,0xfabf,0xffea,0xffff
};
void _start(void) {
    int tty=open("/dev/tty2",2), fb=open("/dev/fb0",1);
    int vc[]={open("/dev/vcsa2",0),open("/dev/vcsa3",0)};
    unsigned op[]={1,0,8,32,512,(unsigned)font};
    int pause[]={1,0};
    if (tty<0 || fb<0 || call(54,tty,0x4b72,op)<0 || op[2]!=8 || op[3]!=16)
        fail();
    for (;;) {
        for (int i=0;i<2;i++) {
            if (call(19,vc[i],0,0)<0 ||
                call(3,vc[i],cells[i],sizeof cells[i])!=sizeof cells[i] ||
                cells[i][1]!=100) fail();
        }
        if (call(19,fb,480*1600,0)<0) fail();
        for (int y=0;y<120;y++) {
            for (int x=0;x<100;x++) {
                int side=x>=65, row=y-4;
                byte *p=cells[side]+4+2*((row/16)*100+x-side*65);
                int bits=(row<0 || row>=112) ? 0 : font[p[0]][row%16];
                for (int j=0;j<8;j++)
                    line[x*8+j]=colors[(bits & (128>>j)) ? (p[1]&15) : (p[1]>>4)];
            }
            if (call(4,fb,line,sizeof line)!=sizeof line) fail();
        }
        call(162,pause,0,0);
    }
}

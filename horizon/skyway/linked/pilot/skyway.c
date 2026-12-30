/* Horizon skyway reader. One view = patterns, map, attributes and a local
 * projection. The active tile page remains untouched until the next flip. */
#pragma bank 50
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "glyphs.h"
#include "route.h"
#include "pair_link.h"
extern volatile uint8_t pair_joined;
void sky_connect(void) NONBANKED;
#define LO (*(volatile uint8_t*)0x2000)
#define HI (*(volatile uint8_t*)0x3000)
#define VIEW 0x83
#define DIGIT 27
#define TEXT 64
#define PLUS 39
#define DOT 38
#define STAR 35
#define RIM 36
#define SMALL 37

// Main thread never overlaps campaign mode. All data lives outside
// GBDK's shadow OAM and runtime allocation. The probes are read-only to QA.
volatile uint16_t __at(0xc300) shot;
volatile uint8_t __at(0xc302) scene;
volatile uint8_t __at(0xc303) lit;
volatile int8_t __at(0xc304) px;
volatile int8_t __at(0xc305) py;
volatile uint8_t __at(0xc306) gx;
volatile uint8_t __at(0xc307) gy;
volatile uint8_t __at(0xc308) jitter;
volatile uint8_t __at(0xc309) highest;
volatile uint8_t __at(0xc30a) late_dma;
volatile uint8_t __at(0xc30b) sky_mark;
volatile uint8_t __at(0xc30c) sky_call;
/* Crossings visited, independent of the number successfully lit. */
volatile uint8_t __at(0xc30d) sky_gate;
uint8_t __at(0xc310) card[16];
static uint8_t slot,held,edge,pad,tflash,passed,best,chain,roll,paused,stage;
static int8_t sx,sy;
static uint8_t previous_time;
static const int8_t wave[32]={0,3,6,9,11,13,15,16,16,16,15,13,11,9,6,3,0,-3,-6,-9,-11,-13,-15,-16,-16,-16,-15,-13,-11,-9,-6,-3};

// Keep this bank-local function before transfer. SDCC emits the static
// art in the first function’s section. It must live in bank 50.
static void input(void){
    uint8_t flying=scene==1 && !paused;
    uint8_t near=card[0]!=255 && card[1]<=24;
    if(!near)sky_mark=0;
    sky_call=flying && near && !sky_mark;
    pad=pair_input(joypad(),flying);
    edge=pad&~held;held=pad;
    if(sky_call && (edge&J_A)){sky_mark=1;sky_call=0;}
}
// This routine runs in bank 0. Hold the MBC5 high bit only inside the
// transfer and restore bank 50 before any SDCC banked return.
static void transfer(void) NONBANKED {
    uint8_t page=(uint8_t)shot&1;
    uint8_t src=0x40+(((uint8_t)shot&3)<<4);
    uint8_t dst=page?0x1c:0x18;
    uint16_t bank=128u+(shot>>2);
    if(LCDC_REG&128u){
        vsync();
        LCDC_REG=page?VIEW:VIEW+8;
        if((uint8_t)(sys_time-previous_time)>2 && scene==1)jitter++;
        previous_time=(uint8_t)sys_time;
    }
    HI=(uint8_t)(bank>>8);LO=(uint8_t)bank;
    VBK_REG=page;
    HDMA1_REG=src;HDMA2_REG=0;HDMA3_REG=8;HDMA4_REG=0;
    HDMA5_REG=79;
    if((LCDC_REG&128u) && LY_REG<144)late_dma++;
    HDMA1_REG=src+5;HDMA2_REG=0;HDMA3_REG=13;HDMA4_REG=0;
    if(LCDC_REG&128u){
        while(LY_REG>=144 || !(STAT_REG&3)){}
        HDMA5_REG=0xdf; // 96 lines
        while(!(HDMA5_REG&128u)){}
        vsync();
    }else HDMA5_REG=95;
    VBK_REG=0;
    HDMA1_REG=src+11;HDMA2_REG=0;HDMA3_REG=dst;HDMA4_REG=0;HDMA5_REG=35;
    VBK_REG=1;
    HDMA1_REG=src+13;HDMA2_REG=0x40;HDMA3_REG=dst;HDMA4_REG=0;HDMA5_REG=35;
    if((LCDC_REG&128u)&&LY_REG<144)late_dma++;
    VBK_REG=0;
    memcpy(card,(void *)(((uint16_t)(src+15)<<8)|128),16);
    HI=0;LO=50;
}
static uint8_t letter(char c){
    if(c>='A')return c-'A'+1;
    if(c==' ')return 0;
    if(c=='0')return 36;
    return c-'1'+27;
}
static void lamp(uint8_t value){
    NR10_REG=0;NR11_REG=0x83;NR12_REG=value?0x93:0x53;
    NR13_REG=value?0xa6:0x58;NR14_REG=value?0x87:0x84;
}
static void draw(uint8_t x,uint8_t y,uint8_t tile,uint8_t pal){
    OAM_item_t *q=&shadow_OAM[slot++];
    q->x=x+8;q->y=y+16;q->tile=tile;q->prop=pal;
}
static void word(uint8_t x,uint8_t y,const char *text,uint8_t pal){
    while(*text){draw(x,y,TEXT+letter(*text++),pal);x+=8;}
}
static void digit(uint8_t x,uint8_t y,uint8_t n){
    draw(x,y,TEXT+(n?n+26:36),3);
}
static void number(uint8_t x,uint8_t y,uint8_t n){
    digit(x,y,n/10);digit(x+8,y,n%10);
}
static void clear_end(void){
    if(slot>highest)highest=slot;
    for(uint8_t i=slot;i<40;i++)shadow_OAM[i].y=0;
}
static void row(uint8_t y,const char *s,uint8_t col){
    uint8_t n=strlen(s),left=(20-n)/2;
    uint8_t *dest=(uint8_t*)0x9800+32u*y;
    for(uint8_t i=0;i<20;i++)
        dest[i]=48+((i>=left&&i<left+n)?letter(s[i-left]):0);
    VBK_REG=1;memset(dest,col,20);VBK_REG=0;
}
static void font(void){
    for(uint8_t i=0;i<37;i++)for(uint8_t j=0;j<8;j++){
        uint8_t c=j==7?0:alphabet[i][j]<<2;
        uint16_t k=16u*i+2*j;
        *(uint8_t*)(0x9300+k)=*(uint8_t*)(0x9301+k)=c;
        *(uint8_t*)(0x8400+k)=255;
        *(uint8_t*)(0x8401+k)=c;
    }
}
static void airplane(uint8_t x,uint8_t y){
    uint8_t id=roll*6;
    for(uint8_t j=0;j<2;j++)for(uint8_t i=0;i<3;i++)
        draw(x-12+8*i,y-8+8*j,id++,0);
    if(!paused && scene==1){
        uint8_t n=shot&3;
        draw(x-8-n,y+8+n,DOT,5);
        draw(x+n,y+8+n,DOT,5);
    }
}
// Display cards use the inactive pattern bank. Two palette bands and
// a drop shadow give the title its own readable silhouette over the coast.
static void title(void){
    uint8_t n=strlen(SKY_NAME);
    if(n>10){row(2,SKY_NAME,7);return;}
    uint8_t offset=10-n;
    VBK_REG=1;
    for(uint8_t i=0;i<n;i++)for(uint8_t half=0;half<2;half++){
        uint8_t id=letter(SKY_NAME[i]);
        for(uint8_t y=0;y<16;y++){
            uint8_t v=0,shadow=0;
            for(uint8_t x=0;x<8;x++){
                int8_t xx=8*half+x-3;
                if(xx>=0&&xx<10&&y<14&&(alphabet[id][y>>1]&(16>>(xx>>1))))v|=128>>x;
                if(xx>0&&xx<=10&&y>1&&(alphabet[id][(y-2)>>1]&(16>>((xx-1)>>1))))shadow|=128>>x;
            }
            uint8_t *ink=(uint8_t*)0x9300+32*(2*i+half)+2*y;
            ink[0]=(shadow&~v)|(y<8?v:0);ink[1]=v;
        }
    }
    for(uint8_t j=0;j<2;j++){
        uint8_t *m=(uint8_t*)0x9840+32*j;
        memset(m,7,20);memset(m+offset,15,n*2);
        VBK_REG=0;memset(m,48,20);
        for(uint8_t x=0;x<n*2;x++)m[offset+x]=48+2*x+j;
        VBK_REG=1;
    }
    VBK_REG=0;
}
static void card_screen(uint8_t result){
    DISPLAY_OFF;LCDC_REG=0;
    NR42_REG=0;
    shot=result?END_VIEW:TITLE_VIEW;
    transfer();
    slot=0;roll=2;
    airplane(80,74);
    if(!result){
        row(0,"",7);row(1,"WIND ATLAS",7);title();row(4,"",7);
        row(12,OBJECTIVE,7);row(13,"AIM AT SMALL SQUARE",4);row(14,"CREW TAPS A AT RING",4);
        row(15,"A   FLY THE COURSE",4);
        row(16,"B   ATLAS CAMPAIGN",4);row(17,"",4);
    }else{
        row(0,"",7);row(1,lit>=SKY_GOAL?"LIGHTS RESTORED":"TRY THE RUN AGAIN",7);
        row(2,SKY_NAME,7);
        row(12,"  LIT      BEST     ",4);row(13,"",4);
        number(46,96,lit);number(125,96,best);
        row(14,"A   FLY AGAIN     ",4);
        row(15,"B   ATLAS CAMPAIGN",4);row(16,"",4);row(17,"",4);
    }
    clear_end();SCX_REG=SCY_REG=0;LCDC_REG=VIEW;
    vsync();input();
    do{vsync();input();}while(!(edge&(J_A|J_B|J_START)));
}
static int8_t axis(int8_t p,int8_t v,int8_t low,int8_t high){
    p+=v;
    if(p<low)return low;
    if(p>high)return high;
    return p;
}
static int8_t steer(uint8_t left,uint8_t right,int8_t speed){
    if(pad&left)return speed>-3?speed-1:-3;
    if(pad&right)return speed<3?speed+1:3;
    return 0;
}
static void beacon(void){
    if(card[0]==255){gx=gy=255;return;}
    uint8_t remaining=card[1];
    int8_t drift=(wave[(shot>>1)&31]*(int8_t)card[2])>>4;
    int8_t dx=(int8_t)card[6]-32,dy=(int8_t)card[7]-32;
    int8_t ux=(int8_t)card[8]-32,uy=(int8_t)card[9]-32;
    int16_t x=(int16_t)card[4]-32+((drift*dx)>>3);
    int16_t y=(int16_t)card[5]-32+((drift*dy)>>3);
    gx=x;gy=y;
    int16_t ex=x-80-px,ey=y-89-py;
    uint8_t close=(ex>=-15&&ex<=15&&ey>=-13&&ey<=13);
    if(!remaining){
        sky_gate=card[0]+1;
        if(pair_joined && !sky_mark)close=0;
        passed=close;
        if(close){lit++;chain++;}else chain=0;
        tflash=19;lamp(close);
    }
    // The hollow marker is where this ring crosses the aircraft plane.
    // A pilot can line up in a steep dive before the ring fills the view.
    if(remaining>5 && remaining<=42 && !close)
        draw(card[10]-4,card[11]-4,40,4);
    if(x<0||x>159||y<14||y>138)return;
    uint8_t ink=close?2:1;
    for(uint8_t i=0;i<8;i+=(card[3]<4?2:1)){
        int8_t a=wave[i*4],b=wave[(i*4+8)&31];
        int16_t X=x+((a*dx+b*ux)>>3),Yp=y+((a*dy+b*uy)>>3);
        if(X>1&&X<159&&Yp>=17&&Yp<142)
            draw(X-4,Yp-4,card[3]<5?SMALL:RIM,ink);
    }
    if(!close&&remaining>12&&card[3]>3&&y>=16)draw(x-4,y-4,STAR,ink);
}
static void flight_hud(void){
    draw(4,4,STAR,1);number(13,4,lit);
    if(pair_joined && sky_call)word(56,17,"TAP A",1);
    if(tflash){
        if(passed)word(67,17,"LIT",4);
        else word(64,17,"MISS",3);
        --tflash;
    }
    uint8_t i=stage;
    if(i+1<SECTIONS&&shot>=sections[i+1])i=++stage;
    if(shot-sections[i]<48)word(156-lengths[i]*8,4,headings[i],3);
    else if(chain>1){word(96,4,"CHAIN",3);number(138,4,chain);}
}
static void actors(void){
    slot=0;
    sx=steer(J_LEFT,J_RIGHT,sx);sy=steer(J_UP,J_DOWN,sy);
    px=axis(px,sx,-59,59);py=axis(py,sy,-43,36);
    roll=sx< -1?0:sx<0?1:sx>1?4:sx>0?3:2;
    airplane(80+px,89+py);beacon();flight_hud();clear_end();
}
static uint8_t hold(void){
    paused=1;
    slot=0;word(56,56,"PAUSED",3);
    word(40,72,"START  FLY",4);word(40,82,"B   LEAVE",3);clear_end();
    do{vsync();input();}while(!(edge&(J_START|J_B)));
    paused=0;previous_time=(uint8_t)sys_time;
    return pad&J_B;
}
static uint8_t run(void){
    DISPLAY_OFF;LCDC_REG=0;
    sky_gate=lit=chain=sx=sy=px=py=tflash=stage=paused=0;
    shot=0;transfer();pad=0;actors();
    NR51_REG=0x99;NR41_REG=0;NR42_REG=0x10;NR43_REG=0x54;NR44_REG=0x80;
    LCDC_REG=VIEW;scene=1;previous_time=(uint8_t)sys_time;
    for(shot=1;shot<VIEWS;shot++){
        transfer();
        NR43_REG=card[12];
        input();
        if(edge&J_START && hold())return 0;
        DISABLE_OAM_DMA;
        actors();
        ENABLE_OAM_DMA;
    }
    vsync();LCDC_REG=(shot&1)?VIEW:VIEW+8;
    for(uint8_t j=0;j<28;j++)vsync();
    if(lit>best)best=lit;
    return 1;
}
void skyway(void) BANKED{
    NR52_REG=0x80;NR50_REG=0x77;NR51_REG=0x11;
    VBK_REG=0;SCX_REG=SCY_REG=0;
    memcpy((void*)0x8000,objects,sizeof(objects));
    font();
    BCPS_REG=0x80;OCPS_REG=0x80;
    for(uint8_t j=0;j<64;j++)BCPD_REG=background[j];
    for(uint8_t j=0;j<sizeof(inks);j++)OCPD_REG=inks[j];
    sky_gate=scene=lit=best=jitter=highest=late_dma=sky_mark=sky_call=0;
    sky_connect();
    while(1){
        if(!scene)sky_gate=0;
        card_screen(scene==2);
        if(pad&J_B)break;
        scene=run()?2:0;
    }
    do{vsync();}while(joypad());
    DISPLAY_OFF;LCDC_REG=0;NR52_REG=0;
    IE_REG&=(uint8_t)~SIO_IFLAG;SC_REG=0;IF_REG&=(uint8_t)~SIO_IFLAG;
    scene=3;
    memset(shadow_OAM,0,160);VBK_REG=0;
}

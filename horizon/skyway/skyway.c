/* Horizon skyway reader. One view = patterns, map, attributes and a local
 * projection. The active tile page remains untouched until the next flip. */
#pragma bank 50
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "glyphs.h"
#include "route.h"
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
uint8_t __at(0xc310) card[19];
volatile uint8_t __at(0xc32a) queued;
volatile uint16_t __at(0xc32b) offset;
volatile uint8_t __at(0xc32d) stunts;
static uint8_t slot,held,edge,pad,tflash,passed,best,chain,roll,paused,stage,maneuver,aligned,easy,precision;
static int8_t sx,sy;
static uint8_t previous_time;
#if SCHOOL
volatile uint8_t __at(0xc32e) lesson;
volatile uint8_t __at(0xc32f) cleared;
volatile uint8_t __at(0xc330) waiting;
volatile uint8_t __at(0xc331) free_run;
volatile uint8_t __at(0xc332) records[4];
static uint8_t won, fresh;
volatile uint8_t __at(0xc336) airframe;
static const char * const fleet[]={"FINCH","SWIFT","MANTA","SUNBIRD","AURORA"};
static uint16_t finish;
#endif
static const int8_t wave[32]={0,3,6,9,11,13,15,16,16,16,15,13,11,9,6,3,0,-3,-6,-9,-11,-13,-15,-16,-16,-16,-15,-13,-11,-9,-6,-3};

// Keep this bank-local function before transfer. SDCC emits the static
// art in the first function’s section. It must live in bank 50.
static void input(void){
    pad=joypad();edge=pad&~held;held=pad;
}
// This routine runs in bank 0. Hold the MBC5 high bit only inside the
// transfer and restore bank 50 before any SDCC banked return.
static void transfer(void) NONBANKED {
    uint16_t view=shot+offset;
    uint8_t page=(uint8_t)shot&1;
    uint8_t src=0x40+(((uint8_t)view&3)<<4);
    uint8_t dst=page?0x1c:0x18;
    uint16_t bank=128u+(view>>2);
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
    memcpy(card,(void *)(((uint16_t)(src+15)<<8)|128),19);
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
    if(slot>=40){highest=255;return;}
    OAM_item_t *q=&shadow_OAM[slot++];
    q->x=x+8;q->y=y+16;q->tile=tile;q->prop=pal;
}
static void word(uint8_t x,uint8_t y,const char *text,uint8_t pal){
    while(*text){if(*text!=' ')draw(x,y,TEXT+letter(*text),pal);++text;x+=8;}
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
        // Stop counting the transparent top edge on the wing row.
        // Tile DOT moves its ink up one pixel, preserving both trails.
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
#if SCHOOL
// Wind Atlas reserves A000-A267 for its original campaign and route
// records. Use two independent, checked slots at the top of bank zero.
// A partial write leaves the other slot usable. Never save a replay run.
#define LOGBOOK ((volatile uint8_t *)0xbfc0)
static uint8_t valid_slot(volatile uint8_t *r){
    if(r[0]!=0x53 || r[1]!=0x31 || r[2]>4)return 0;
    uint8_t check=0xad;
    for(uint8_t i=1;i<7;i++)check=(check<<1)^(check>>7)^r[i];
    if(check!=r[7])return 0;
    for(uint8_t j=0;j<4;j++){
        if(r[3+j]>lessons[j].maximum)return 0;
        if(j<r[2] && r[3+j]<lessons[j].goal)return 0;
    }
    return 1;
}
static void load_progress(void){
    cleared=0;
    for(uint8_t i=0;i<4;i++)records[i]=0;
    ENABLE_RAM;SWITCH_RAM(0);
    for(uint8_t j=0;j<2;j++){
        volatile uint8_t *r=LOGBOOK+j*8;
        if(!valid_slot(r))continue;
        if(r[2]>cleared)cleared=r[2];
        for(uint8_t i=0;i<4;i++)if(r[3+i]>records[i])records[i]=r[3+i];
    }
    DISABLE_RAM;
    lesson=cleared<4?cleared:3;
}
static void save_progress(void){
    ENABLE_RAM;SWITCH_RAM(0);
    for(uint8_t j=0;j<2;j++){
        volatile uint8_t *r=LOGBOOK+j*8;
        r[0]=0;r[1]=0x31;r[2]=cleared;
        for(uint8_t i=0;i<4;i++)r[i+3]=records[i];
        uint8_t check=0xad;
        for(uint8_t i=1;i<7;i++)check=(check<<1)^(check>>7)^r[i];
        r[7]=check;r[0]=0x53;
    }
    DISABLE_RAM;
}
static void report(void){
    won=lit>=(free_run?SKY_GOAL:lessons[lesson].goal);
    fresh=0;
    if(free_run){if(lit>best)best=lit;return;}
    if(won && lesson==cleared){++cleared;fresh=1;}
    if(won && (fresh || lit>records[lesson])){
        records[lesson]=lit;save_progress();
    }
}
static void plane_color(void){
    // Use the same thirty object tiles for every bank angle of the selected plane.
    uint8_t i=free_run?0:airframe;
    const uint8_t *art=i==0?objects:(i&1)?swift:manta;
    if(LCDC_REG&128){
        set_sprite_data(0,30,art);
        vsync();
    }else memcpy((void*)0x8000,art,480);
    static const uint16_t paint[]={0x18de,0x7ee0,0x02ff,0x7c9c,0x43e2};
    uint16_t v=paint[i];
    OCPS_REG=0x84;OCPD_REG=(uint8_t)v;OCPD_REG=v>>8;
}
// Keep the background on screen while changing levels or planes.
// Only the digits, level name and unlocked model are variable.
static void selection(void){
    slot=0;
    airplane(80,72);
    digit(10,88,lesson+1);
    word(64,88,lessons[lesson].name,3);
    number(48,96,lessons[lesson].goal);number(120,96,records[lesson]);
    if(cleared)word(82,128,fleet[airframe],6);
    clear_end();
}
static void school_card(uint8_t result){
    DISPLAY_OFF;LCDC_REG=0;NR42_REG=0;
    offset=queued=waiting=0;
    if(!result)free_run=0;
    shot=result?(free_run?END_VIEW:lessons[lesson].end-2):TITLE_VIEW;
    transfer();slot=0;roll=2;
    plane_color();airplane(80,72);
    if(!result){
        row(0,"",7);row(1,"WIND ATLAS",7);title();row(4,"",7);
        row(5,cleared==4?"TOUR COMPLETE":"FLIGHT SCHOOL",4);
        row(11,"   OF 4             ",7);
        row(12," GOAL     BEST      ",4);
        row(13,cleared?"LEFT RIGHT  LEVEL":"B WHEN ASKED",7);
        row(14,"A   FLY LESSON",4);
        row(15,"START   QUICK FLIGHT",4);
        if(cleared){
            row(16," UP DOWN            ",4);
        }else row(16,"STEER TO GOLD",4);
        row(17,"B   ATLAS CAMPAIGN",4);
        selection();
    }else{
        uint8_t perfect=lit==(free_run?SKY_MAX:lessons[lesson].maximum);
        row(0,"",7);
        row(1,!won?"TRY AGAIN":perfect?"PERFECT FLIGHT":
            free_run?"LIGHTS RESTORED":lesson==3?"TOUR COMPLETE":"LEVEL CLEAR",7);
        row(2,free_run?"QUICK FLIGHT":lessons[lesson].name,4);
        row(3,"",4);
        row(11," LIT      GOAL      ",4);number(45,88,lit);
        number(121,88,free_run?SKY_GOAL:lessons[lesson].goal);
        row(12," STUNTS   BEST      ",4);digit(64,96,stunts);
        number(121,96,free_run?best:records[lesson]);
        if(fresh){
            row(13," UNLOCKED           ",7);word(84,104,fleet[cleared],4);
        }else row(13,!won?"STEER TO GOLD":perfect?"ALL LIGHTS HOME":"FLIGHT COMPLETE",7);
        row(14,won&&!free_run?(lesson<3?lessons[lesson+1].name:"ALL FOUR CLEARED"):"",4);
        row(15,won&&!free_run&&lesson<3?"A   NEXT LEVEL":"A   RETRY",4);
        row(16,"START   RETRY",4);row(17,"B   LEVEL SELECT",4);
    }
    clear_end();SCX_REG=SCY_REG=0;LCDC_REG=VIEW;
    vsync();input();
}
static uint8_t school_menu(uint8_t result){
    school_card(result);
    while(1){
        do{vsync();input();}while(!(edge&(result?(J_A|J_B|J_START):
            (J_A|J_B|J_START|J_LEFT|J_RIGHT|J_UP|J_DOWN))));
        if(result){
            if(edge&J_B){if(fresh)airframe=cleared;scene=0;result=0;school_card(0);continue;}
            if(!free_run && won && lesson<3 && (edge&J_A)){
                ++lesson;
                if(fresh)airframe=cleared;
            }
        }else{
            if(edge&J_B)return 0;
            if(edge&(J_LEFT|J_RIGHT)){
                uint8_t last=cleared<4?cleared:3;
                if(edge&J_LEFT)lesson=lesson?lesson-1:last;
                else lesson=lesson<last?lesson+1:0;
                selection();continue;
            }
            if(edge&(J_UP|J_DOWN)){
                if(edge&J_UP)airframe=airframe<cleared?airframe+1:0;
                else airframe=airframe?airframe-1:cleared;
                plane_color();selection();continue;
            }
            free_run=(edge&J_START)!=0;
        }
        easy=!free_run;
        return 1;
    }
}
#else
static void card_screen(uint8_t result){
    DISPLAY_OFF;LCDC_REG=0;
    NR42_REG=0;
    offset=0;queued=0;
    shot=result?END_VIEW:TITLE_VIEW;
    transfer();
    slot=0;roll=2;
    airplane(80,74);
    if(!result){
        row(0,"",7);row(1,"WIND ATLAS",7);title();row(4,"",7);
        row(12,OBJECTIVE,7);
#if FORKS
        row(13,"B  TOGGLE STUNT",4);
#else
        row(13,"AUTO FLIES THE TURNS",4);
#endif
#if CHOICES
        row(14,"STEER TO 1 OR 2",4);row(15,"HOLD A FOR AIM",4);
#else
        row(14,"STEER TO THE SQUARE",4);row(15,"GREEN   LET GO",4);
#endif
        row(16,"A  EASY   START FAST",4);
        row(17,"B   ATLAS CAMPAIGN",4);
    }else{
        row(0,"",7);row(1,lit>=SKY_GOAL?"LIGHTS RESTORED":"TRY THE RUN AGAIN",7);
#if FORKS
        if(lit==SKY_MAX)row(2,"PERFECT FLIGHT",7);
        else if(lit>=SKY_ACE)row(2,"ACE PILOT",7);
        else row(2,SKY_NAME,7);
#else
        row(2,SKY_NAME,7);
#endif
        row(12,"  LIT      BEST     ",4);row(13,"",4);
        number(46,96,lit);number(125,96,best);
#if FORKS
        row(13,"  STUNTS            ",4);number(104,104,stunts);
#endif
        row(14,"A  EASY   START FAST",4);
        row(15,"B   ATLAS CAMPAIGN",4);row(16,"",4);row(17,"",4);
    }
    clear_end();SCX_REG=SCY_REG=0;LCDC_REG=VIEW;
    vsync();input();
    do{vsync();input();}while(!(edge&(J_A|J_B|J_START)));
}
#endif
static int8_t axis(int8_t p,int8_t v,int8_t low,int8_t high){
    p+=v;
    if(p<low)return low;
    if(p>high)return high;
    return p;
}
static int8_t steer(uint8_t left,uint8_t right,int8_t speed){
    // Easy buys time to let go. No recentering or automatic stick input.
    int8_t limit=easy?2:3;
#if SCHOOL
    // Swift and Sunbird accelerate further. The wide wings of Manta and
    // Aurora stop drift instantly on a reversal, handy for tight blue gates.
    if(easy && airframe){
        if(airframe&1)limit=3;
        else if((speed>0 && (pad&left)) || (speed<0 && (pad&right)))speed=0;
    }
#endif
    if(pad&left)return speed> -limit?speed-1:-limit;
    if(pad&right)return speed<limit?speed+1:limit;
    return 0;
}
// Steer to the final intersection, independent of the moving camera.
// The arrow is in D-pad coordinates, including when the horizon is inverted.
static void guide(void){
    aligned=precision=0;
    if(!card[13])return;
    int16_t x=(int16_t)card[14]-80-px,y=(int16_t)card[15]-89-py;
    uint8_t direction=(x< -15?0:x>15?2:1)+(y< -13?0:y>13?6:3);
    aligned=direction==4;
    if(!aligned)draw(card[14]-4,card[15]-4,card[16]?54:40,6);
#if CHOICES
    if(card[16]){
        int16_t dx=(int16_t)card[16]-80-px,dy=(int16_t)card[17]-89-py;
        precision=dx>=-8&&dx<=8&&dy>=-7&&dy<=7;
        uint8_t col=precision?2:5;
        uint8_t tx=card[16]-4,ty=card[17]-4;
        uint8_t gap=10+(card[13]>>2);
        if(!precision)draw(tx,ty,52,col);
        draw(tx,ty-gap,53,col);draw(tx,ty+gap,53,col|0x40);
    }
    if(precision){word(4,12,"LET GO",4);return;}
    if(!aligned && !(pad&J_A) && (!easy || shot>LESSON_END)
#if SCHOOL
        && (free_run || lesson==3)
#endif
    ){
        // The result takes this row on the crossing view. Never combine
        // the eight choice sprites with a four-sprite MISS (limit ten).
        if(card[16] && card[13]>1 && !tflash){
            word(4,12,"PICK",3);draw(38,12,54,6);
            word(48,12,"OR",3);draw(66,12,52,5);
        }
        return;
    }
#endif
    if(aligned)word(4,12,"LET GO",4);
    else{word(4,12,"AIM",6);draw(28,12,41+direction,6);}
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
        // Resolve exactly once, at the crossing, even if the other lane
        // was green earlier in the approach.
        passed=precision?2:close;
        if(passed){
            if(card[18])++passed;
            lit+=passed;chain++;
        }else{
            chain=0;
            if(card[18] && lit){--lit;passed=255;}
        }
        tflash=19;lamp(close||precision);
    }
    if(x<0||x>159||y<14||y>138)return;
    uint8_t ink=(card[13]?aligned:close)?2:1;
    for(uint8_t i=0;i<8;i+=(card[3]<4?2:1)){
        int8_t a=wave[i*4],b=wave[(i*4+8)&31];
        int16_t X=x+((a*dx+b*ux)>>3),Yp=y+((a*dy+b*uy)>>3);
        if(X>1&&X<159&&Yp>=24&&Yp<142)
            draw(X-4,Yp-4,card[3]<5?SMALL:RIM,ink);
    }
}
// Three one-second counts at 29.86 views per second. A live maneuver
// stays on screen through the end of the maneuver. Short gaps use only
// the counts that fit. Two AUTO tiles, four letters and one digit fit
// beside the three score sprites on the same ten-object scanline.
#if MOVES
static uint8_t announce(void){
    if(maneuver<MOVES && shot>moves[maneuver].end)++maneuver;
    if(maneuver>=MOVES)return 0;
    // Give the next decision priority over a bank already in progress.
    // Track the HUD independently so it cannot truncate a live path.
    uint8_t hint=maneuver;
    if(hint+1<MOVES && moves[hint+1].offset && shot+90u>=moves[hint+1].start)++hint;
    uint16_t at=moves[hint].start;
    if(shot+90u<at)return 0;
    uint8_t pending=shot<at;
    uint8_t col=pending?6:4;
#if FORKS
    if(moves[hint].offset){
        if(pending){
#if SCHOOL
            word(94,3,"B",7);word(113,3,moves[hint].name,6);
            return 1;
#else
            if(edge&J_B){queued^=1;lamp(queued);}
            if(queued){word(92,3,"GO",4);col=4;}
            else word(101,3,"B",7);
            word(114,3,moves[hint].name,col);
#endif
        }else if(offset){
            word(98,3,moves[hint].name,4);
            if(card[18])draw(136,3,STAR,1);
        }else word(112,3,"GLIDE",5);
    }else
#endif
    {
        draw(96,3,50,col);draw(104,3,51,col);
        word(114,3,moves[hint].name,col);
    }
    if(pending){
        uint8_t second=at-shot>60?3:at-shot>30?2:1;
        draw(148,3,TEXT+26+second,7);
    }
    return 1;
}
#endif
static void flight_hud(void){
    draw(4,3,STAR,1);number(13,3,lit);
    if(tflash){
        if(passed==255)word(64,12,"LOST",7);
        else if(passed==3)word(64,12,"X3",4);
        else if(passed==2)word(64,12,"X2",4);
        else if(passed)word(67,12,"LIT",4);
        else word(64,12,"MISS",3);
        --tflash;
    }
    uint8_t i=stage;
    if(i+1<SECTIONS&&shot>=sections[i+1])i=++stage;
#if MOVES
#if SCHOOL
    if(queued){
        uint8_t next=maneuver;
        while(next<MOVES && (!moves[next].offset || moves[next].start<=shot))++next;
        if(next<MOVES){word(92,3,"GO",4);word(113,3,moves[next].name,4);return;}
    }
#endif
    if(announce())return;
#endif
    if(shot-sections[i]<48)word(156-lengths[i]*8,4,headings[i],3);
    else if(chain>1){word(96,4,"CHAIN",3);number(138,4,chain);}
}
static void actors(void){
    slot=0;
    sx=steer(J_LEFT,J_RIGHT,sx);sy=steer(J_UP,J_DOWN,sy);
    px=axis(px,sx,-59,59);py=axis(py,sy,-43,36);
    roll=sx< -1?0:sx<0?1:sx>1?4:sx>0?3:2;
    airplane(80+px,89+py);guide();beacon();flight_hud();clear_end();
}
static uint8_t hold(void){
    paused=1;
    slot=0;word(56,56,"PAUSED",3);
#if SCHOOL
    word(52,25,"GOAL",6);number(92,25,free_run?SKY_GOAL:lessons[lesson].goal);
    word(40,36,"B TO STUNT",4);
#elif FORKS
    word(60,27,"STUNT",6);
    word(60,37,"WIN 1",4);
    word(56,47,"LOSE 1",7);
#endif
    word(40,72,"START  FLY",4);word(40,82,"B   LEAVE",3);clear_end();
    do{vsync();input();}while(!(edge&(J_START|J_B)));
    paused=0;previous_time=(uint8_t)sys_time;
    return pad&J_B;
}
#if SCHOOL
// Stop on the last shared view. Input here is sampled every VBlank,
// so a short tap never has to coincide with a two-frame scenery update.
static uint8_t decide(void){
    if(queued)return 1;
    waiting=1;lamp(1);
    for(;;){
        slot=0;
        airplane(80+px,89+py);
        word(52,5,"PRESS B",7);
        word(52,16,"TO",3);word(76,16,moves[maneuver].name,4);
        if(free_run || lesson==3)word(52,27,"A GLIDE",3);
        clear_end();
        do{vsync();input();}while(!(edge&J_START) && !(pad&J_B)
            && !((free_run || lesson==3) && (edge&J_A)));
        if(!(edge&J_START))break;
        if(hold()){waiting=0;return 0;}
    }
    queued=!!(pad&J_B);waiting=0;previous_time=(uint8_t)sys_time;
    return 1;
}
#endif
static uint8_t run(void){
    DISPLAY_OFF;LCDC_REG=0;
    lit=chain=sx=sy=px=py=tflash=stage=maneuver=paused=0;
    offset=0;edge=queued=stunts=0;shot=0;
#if SCHOOL
    plane_color();
    shot=free_run?0:lessons[lesson].begin;
    finish=free_run?VIEWS:lessons[lesson].end;
    while(maneuver<MOVES && shot>moves[maneuver].end)++maneuver;
    while(stage+1<SECTIONS && shot>=sections[stage+1])++stage;
#endif
    transfer();pad=0;actors();
    NR51_REG=0x99;NR41_REG=0;NR42_REG=0x10;NR43_REG=0x54;NR44_REG=0x80;
    LCDC_REG=VIEW;scene=1;previous_time=(uint8_t)sys_time;
#if SCHOOL
    for(++shot;shot<finish;shot++){
#else
    for(shot=1;shot<VIEWS;shot++){
#endif
#if FORKS
        // Commit only at the join. A last-second change does not splice
        // together views from different paths halfway through a maneuver.
        if(maneuver<MOVES){
#if SCHOOL
            if(shot==moves[maneuver].start && moves[maneuver].offset){
                if(!decide())return 0;
                lamp(queued);
            }
#endif
            if(shot==moves[maneuver].start && moves[maneuver].offset && queued){
                offset=moves[maneuver].offset;
                if(offset)++stunts;
                queued=0;
            }
            if(shot==moves[maneuver].end)offset=0;
        }
#endif
        transfer();
        NR43_REG=card[12];
        input();
        if(edge&J_START && hold())return 0;
#if SCHOOL
        if((edge&J_B) && !offset && !queued){
            uint8_t next=maneuver;
            while(next<MOVES && (!moves[next].offset || moves[next].start<=shot))++next;
            if(next<MOVES && moves[next].start<finish){queued=1;lamp(1);}
        }
#endif
        DISABLE_OAM_DMA;
        actors();
        ENABLE_OAM_DMA;
    }
    vsync();LCDC_REG=(shot&1)?VIEW:VIEW+8;
    for(uint8_t j=0;j<28;j++)vsync();
#if SCHOOL
    report();
#else
    if(lit>best)best=lit;
#endif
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
    scene=lit=best=jitter=highest=late_dma=0;
#if SCHOOL
    load_progress();airframe=cleared;
    while(school_menu(scene==2))scene=run()?2:0;
#else
    while(1){
        card_screen(scene==2);
        if(pad&J_B)break;
        easy=!(pad&J_START);
        scene=run()?2:0;
    }
#endif
    do{vsync();}while(joypad());
    DISPLAY_OFF;LCDC_REG=0;NR52_REG=0;scene=3;
    memset(shadow_OAM,0,160);VBK_REG=0;
}

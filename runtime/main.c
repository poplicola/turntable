/* Turntable. The input and display loop runs from fixed ROM. Each orbit frame
 * occupies its own switchable bank; only the inactive page is updated. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "definition.h"
#ifndef TT_CAMERA
#include "pixels.h"
#endif
#include "glyphs.h"


#ifndef VIEW_BANK
#define VIEW_BANK 1
#endif
#ifndef AUTO_WALK
#define AUTO_WALK 1
#endif
#ifndef RULE
#define RULE 0
#endif
#define SEQUENCE 1
#define FERRY 2
#define QUARTER (VIEWS / 4)
#define LOOK ((const uint8_t *)0x5600)   /* 0x4000 + 3840 + 896 + 896 */
#define INKS ((const palette_color_t *)0x57c2)
#define ALL ((1 << ITEM_COUNT) - 1)
#define NORMAL (LCDCF_ON | LCDCF_WINON | LCDCF_OBJ16 | LCDCF_OBJON | LCDCF_BGON)
#define STAND 0
#define STRIDE 4
#define TOKEN 8
#define PORTAL 10
#define MARK 126
#define ACTORS ((const uint8_t *)0x5802) /* base tiles for 225 cells */
#define SPAWN 0
#define PLAY 1
#define WON 2
#define HELP 3
#define TIMEOUT 5
#define STEP_TIME 10

/* Scalar choices are read once. Use the same game logic for compiled
 * and editor-generated cartridges. */
static uint8_t active_rule, auto_walk;
/* A public, read-only probe for tests. The input path is joypad only. */
volatile uint8_t __at(0xc500) scene;
volatile uint8_t __at(0xc501) cell;
volatile uint8_t __at(0xc502) bearing;
volatile uint8_t __at(0xc503) collected;
volatile uint8_t __at(0xc504) busy;
volatile uint8_t __at(0xc505) guide_key;
static const uint8_t buttons[4] = {J_RIGHT,J_DOWN,J_LEFT,J_UP};
static const int8_t delta[4] = {1,15,-1,-15};
static const char * const words[4] = {"RIGHT","DOWN","LEFT","UP"};
volatile uint8_t __at(0xc506) report_x;
volatile uint8_t __at(0xc507) report_y;
volatile uint8_t __at(0xc508) report_px;
volatile uint8_t __at(0xc509) report_py;
volatile uint8_t __at(0xc50a) step;
volatile int8_t __at(0xc50b) turn;
volatile uint8_t __at(0xc50c) carrying;
volatile uint8_t __at(0xc50d) radio; /* 1..5 = pickup, 6..8 = ending */
volatile uint8_t __at(0xc50e) dial;  /* next compass letter, one based */
volatile uint8_t __at(0xc515) seconds_left;
static uint8_t frames_left,last_frame,clock_dirty;
static const char compass[]="NESW";

static uint8_t px,py,cam_x,cam_y;
static uint8_t from_x, from_y, flipped;
static uint8_t tick, prev, pending, hint, total, next_goal, hold_a, blocked;

static uint8_t dirty, nobj, bridge_hint, gates;
/* Entries 4..7 encode zero-height bridges and their open quarter. */
static uint8_t locked(uint8_t at) {
    uint8_t h=heights[at];
    return h>=4 && h<8 && h!=4+bearing/QUARTER;
}
static uint8_t line[4][20], attr[4][20];
static void tone(uint16_t period, uint8_t envelope) {
    NR11_REG=0x80;
    NR12_REG=envelope;
    NR13_REG=(uint8_t)period;
    NR14_REG=0x80 | (uint8_t)(period>>8);
}

/* Pulse 1 stays free for movement and interaction sounds. */
static void chime(uint8_t note, uint8_t envelope) {
    static const uint16_t pitch[] = {0,1253,1517,1650,1714,1750,1783,1825,1849,1881};
    uint16_t period=pitch[note];
    NR21_REG=0x80;
    NR22_REG=envelope;
    NR23_REG=(uint8_t)period;
    NR24_REG=0x80 | (uint8_t)(period>>8);
}
/* Two eight-bar tunes over Em, C, G and D. Clock the sequencer in
 * VBlanks so a two-frame terrain upload doesn't slow down the song. */
static uint8_t song_step, song_time;
static void start_music(void) {
    static const uint8_t triangle[16]={
        0x01,0x23,0x45,0x67,0x89,0xab,0xcd,0xef,
        0xfe,0xdc,0xba,0x98,0x76,0x54,0x32,0x10};
    uint8_t i;
    NR30_REG=0;
    for (i=0;i<16;i++) ((volatile uint8_t *)0xff30)[i]=triangle[i];
    NR30_REG=0x80;
    NR32_REG=0x40;
    song_time=(uint8_t)sys_time-12;
}
static void music(void) {
    static const uint8_t coast[64]={
        3,0,5,6,0,5,3,0,  4,0,3,0,2,0,3,4,
        5,0,6,0,8,0,6,5,  7,0,0,5,4,0,2,0,
        3,0,5,6,0,8,9,0,  8,0,6,0,5,4,3,0,
        2,0,3,5,0,6,5,0,  4,0,2,0,3,0,0,0};
    static const uint8_t orbit[64]={
        1,3,6,0,7,6,4,0,  2,5,6,0,9,8,6,0,
        2,0,5,6,8,0,5,0,  4,0,7,0,5,4,2,0,
        1,3,6,0,7,6,9,0,  8,0,6,5,3,0,5,0,
        2,5,8,0,6,0,5,0,  7,0,4,0,2,3,0,0};
    /* Wave periods for root, fifth, octave, fifth. */
    static const uint16_t bass[16]={
        1253,1517,1650,1517, 1046,1379,1547,1379,
        1379,1602,1714,1602, 1155,1452,1602,1452};
    uint8_t step,n;
    uint16_t period;
    if ((uint8_t)(sys_time-song_time)<12) return;
    song_time+=12;
    step=song_step++ & 63;
    n=SPACE_THEME ? orbit[step] : coast[step];
    if (n) chime(n,(step&1)?0x43:0x65);
    if (!(step&1)) {
        period=bass[(step>>1)&15];
        NR33_REG=(uint8_t)period;
        NR34_REG=0x80 | (uint8_t)(period>>8);
    } else {
        NR42_REG=0x21;
        NR43_REG=(step&2)?0x34:0x12;
        NR44_REG=0x80;
    }
}
#ifdef TT_CAMERA
#include "director.h"
#else
#include "tiles.h"
#endif

#include "cover.h"
static void write_at(uint8_t row,uint8_t col,const char *s) {
    while (*s && col<20) {
        char c=*s++;
        uint8_t id=c=='0'?15:glyph(c);
        line[row][col]=112+(id&15);
        attr[row][col++]=(id>=16 ? 15 : 7) | 128;
    }
}
static void center(uint8_t row,const char *s) {
    write_at(row,(20-strlen(s))>>1,s);
}
static const char *const names[]={"GEM","STAR","KEY"};
static void goal(uint8_t row) {
    char text[18]="GET 0 ";
    if (custom_art[8]) {center(row,(const char *)custom_art+8);return;}
    strcpy(text+6,names[ITEM]);
    text[4]='0'+ITEM_COUNT;
    if (ITEM_COUNT>1) text[strlen(text)]='S';
    center(row,text);
}
/* A story page consists of two NUL-terminated, bounded 20-cell lines. */
static void speech(uint8_t page,uint8_t row) {
    const char *p=PAGE(page);
    center(row,p); center(row+1,p+21);
}
static uint8_t more(void) {
    return radio<8 && *PAGE(radio+1);
}
static void receiver(void) {
    uint8_t i;
    char key[]="CODE       ";
    char tuning[]="NEED N   NOW N";
    strcpy(key+5,CODE);
    for(i=1;i<dial;++i)key[4+i]=' ';
    if (turn) center(0,"TUNING");
    else if (blocked) center(0,"STATIC   TRY AGAIN");
    else center(0,"TUNE RECEIVER");
    center(1,key);
    tuning[5]=CODE[dial-1]; tuning[13]=compass[bearing/QUARTER];
    center(2,tuning);
    center(3,"B TURN   A LOCK");
}
/* Sprite clipping and window position must agree when a message opens. */
#ifdef TT_CAMERA
#define SHORT_HUD ((scene==PLAY && !radio && !dial) || scene==OPENING)
#else
#define SHORT_HUD (scene==PLAY && !radio && !dial)
#endif
#define HUD_TOP (SHORT_HUD ? 128:112)
static uint8_t clip_bottom;
static void clock_digits(void) {
    uint8_t i,value=seconds_left;
    uint8_t visible=(scene==PLAY || scene==SPAWN || scene==WON) && !radio && !dial;
    for(i=0;i<3;++i) {
        if (value && visible) {
            set_sprite_tile(10+i,12+2*(value%10));
            set_sprite_prop(10+i,scene==PLAY && seconds_left<=5 ? 14 : 9);
            move_sprite(10+i,24-8*i,scene==SPAWN?152:144);
            value/=10;
        } else move_sprite(10+i,0,0);
    }
}
static void hud(void) {
    uint8_t i,rows=SHORT_HUD ? 2:4;
    char sofar[]="0 OF 0";
    clip_bottom=scene==SPAWN ? (*PAGE(0) ? 112:120) : (rows==2 ? 128:112);
    for (i=0;i<rows;i++) write_at(i,0,"                    ");
#ifdef TT_CAMERA
    if (scene==OPENING) {
        center(0,"ISLAND APPROACH");center(1,"A OR START TO SKIP");
    } else if (scene==HELP && !dial) {
        center(0,airborne?"PAD FLY   B LR TURN":"PAD WALK  B LR TURN");
        center(1,can_zoom || airborne?"B UP DOWN ZOOM":"B LEFT RIGHT TURN");
        if (launch_at==255) center(2,gates?"TURN FOR BRIDGES":"SELECT FOR GUIDE");
        else if (airborne) center(2,"A TO LAND ON PATH");
        else if (total>=launch_at) center(2,"B AND A TO FLY");
        else {
            char tip[]="FLY AFTER 1 PICKUPS";
            tip[10]='0'+launch_at;
            if (launch_at==1)tip[18]=0;
            center(2,tip);
        }
        center(3,"START TO RETURN");
    } else
#endif
    if (scene==TIMEOUT) {
        center(0,"TIME UP");
        center(1,SPACE_THEME?"BOARD THE SHIP":"REACH THE GATE");
        center(3,"START TO RETRY");
    } else if (scene==SPAWN && *PAGE(0)) {
        speech(0,0);goal(2);
        if (!TIME_LIMIT) center(3,"PRESS START");
    } else if (scene==SPAWN) {
        goal(0);
        if (active_rule==SEQUENCE) center(1,SPACE_THEME?"IN ORDER THEN SHIP":"IN ORDER THEN GATE");
        else if (active_rule==FERRY) center(1,SPACE_THEME?"TAKE EACH TO SHIP":"TAKE EACH TO GATE");
        else center(1,SPACE_THEME?"THEN BOARD THE SHIP":"THEN ENTER THE GATE");
        if (!TIME_LIMIT) center(2,"PRESS START");
    } else if (scene==HELP && dial) {
        center(0,"MATCH EACH BAND");
        center(1,"B LEFT OR B RIGHT");
        center(2,"A TO LOCK EACH ONE");
        center(3,"START TO RETURN");
    } else if (scene==HELP) {
        center(0,"PAD TO WALK");
        center(1,"B WITH LEFT OR RIGHT");
        center(2,gates?"TO REVEAL BRIDGES":"TO TURN THE ISLAND");
        center(3,"START TO RETURN");
    } else if (radio) {
        if (scene==PLAY && radio<=strlen(CODE)) {
            char signal[]="SIGNAL 1   BAND N";
            signal[7]='0'+radio;signal[16]=CODE[radio-1];center(0,signal);
        } else if (scene==PLAY) center(0,"INCOMING SIGNAL");
        else center(0,radio==8?"SIGNAL SENT":"TRANSMISSION");
        speech(radio,1);
        if (scene==PLAY && SPACE_THEME && total==ITEM_COUNT) center(3,"A   RETURN TO SHIP");
        else if (scene==PLAY) center(3,"A TO CONTINUE");
        else if (more()) center(3,radio==7?"A TO TRANSMIT":"A TO LISTEN");
        else center(3,"START TO PLAY AGAIN");
    } else if (dial) {
        receiver();
#ifdef TT_CAMERA
    } else if (airborne) {
        if (seconds_left) write_at(0,6,grade>4?"HIGH FLIGHT":"LOW FLIGHT");
        else center(0,grade>4?"HIGH FLIGHT":"LOW FLIGHT");
        if (blocked) center(1,"FIND A CLEAR PATH");
        else if (turn) center(1,"RELEASE TO STOP");
        else center(1,landing[cell]==2?"A LAND  B UP DOWN":"FLY TO A CLEAR PATH");
#endif
    } else if (scene==WON) {
        center(0,"YOU MADE IT");
        center(1,active_rule==FERRY ? "CARGO DELIVERED" : (SPACE_THEME?"SHIP ONLINE":"GATE CLEARED"));
        center(3,"START TO PLAY AGAIN");
    } else if (turn) {
        if (seconds_left) write_at(0,6,turn>0 ? "TURNING RIGHT" : "TURNING LEFT");
        else center(0,turn>0 ? "TURNING RIGHT" : "TURNING LEFT");
        center(1,"RELEASE TO STOP");
    } else {
        uint8_t start=seconds_left?5:0;
        if (carrying) write_at(0,start,seconds_left?"CARGO":SPACE_THEME?"TO SHIP":"TO GATE");
        else if (total<ITEM_COUNT) {
            sofar[0]='0'+total;sofar[5]='0'+ITEM_COUNT;
            write_at(0,start,sofar);
        } else write_at(0,start,SPACE_THEME?"SHIP":"GATE");
        if (hint && bridge_hint) write_at(0,seconds_left?13:9,seconds_left?"BRIDGE":"BRIDGE GAP");
        else if (hint && guide_key) {
            for (i=0;i<4;++i) if (guide_key==buttons[i]) break;
            write_at(0,seconds_left?12:10,"GO");write_at(0,seconds_left?15:13,words[i]);
        } else if (seconds_left) write_at(0,14,"SELECT");
        else write_at(0,8,"SELECT GUIDE");
        if (bridge_hint && (hint || blocked || !CODE[0])) {
            if (bridge_hint==2) center(1,"B RIGHT TWICE");
            else center(1,bridge_hint==3?"B LEFT FOR BRIDGE":"B RIGHT FOR BRIDGE");
        }
        else if (bridge_hint) center(1,"B AND LEFT OR RIGHT");
        else if (heights[cell]>=4) center(1,"CROSS BEFORE TURN");
#ifdef TT_CAMERA
        else if (blocked && flight_hint) center(1,"COLLECT MORE TO FLY");
#endif
        else if (blocked) center(1,"TRY ANOTHER WAY");
        else if (auto_walk && hold_a) center(1,"RELEASE A");
        else if (auto_walk && hint) center(1,"HOLD A TO FOLLOW");
#ifdef TT_CAMERA

        else if (SPACE_THEME && (total==ITEM_COUNT || carrying) && total<launch_at) center(1,"RETURN TO SHIP");
        else if (total>=launch_at) center(1,"B A FLY  START HELP");
        else if (can_zoom) center(1,"B UP DOWN ZOOM");
#else
        else if (SPACE_THEME && (total==ITEM_COUNT || carrying)) center(1,"RETURN TO SHIP");
#endif
        else center(1,"B TURN   START HELP");
    }
    if (TIME_LIMIT) {
        clock_digits();
        if (scene==SPAWN) write_at(*PAGE(0)?3:2,3,"S  PRESS START");
        else if (scene==WON && !radio) write_at(2,3,"S LEFT");
        else if (scene==PLAY && !radio && !dial) write_at(0,3,"S");
    }
    for (i=0;i<rows;++i) {
        VBK_REG=1; set_tiles(0,i,20,1,(uint8_t *)0x9800,attr[i]);
        VBK_REG=0; set_tiles(0,i,20,1,(uint8_t *)0x9800,line[i]);
    }
    dirty=0;
}
/* Start HDMA during the active picture, never during mode 0. The GBC
 * copies one 16-byte block per hblank while the CPU does other work. */
static void dma(uint16_t src,uint16_t dst,uint8_t blocks,uint8_t hblank) {
    HDMA1_REG=src>>8; HDMA2_REG=(uint8_t)src;
    HDMA3_REG=(dst>>8)&31; HDMA4_REG=(uint8_t)dst;
    if (hblank) {
        while (LY_REG>=144 || !(STAT_REG&3)) {}
        HDMA5_REG=0x80|(blocks-1);
    } else HDMA5_REG=blocks-1;
}
static void drain(void) {
    while (!(HDMA5_REG & 0x80)) {}
}
static void upload(uint8_t angle) {
#ifdef TT_CAMERA
    uint8_t page=angle&1;
    uint8_t bank=VIEW_BANK+angle;
    if (grade) {
        if (!(grade&3)) bank+=grade==4?VIEWS:2*VIEWS;
        else {
            uint8_t slot=grade-(grade<4?1:2);
            bank=VIEW_BANK+3*VIEWS+4*slot+angle/QUARTER;
            page=grade&1;
        }
    }
    display_page=page;
    uint16_t map=page ? 0x9c80 : 0x9880;
#else
    uint16_t map=(angle&1) ? 0x9c80 : 0x9880;
#endif
    uint8_t active=LCDC_REG & 0x80;
#ifdef TT_CAMERA
    SWITCH_ROM_MBC5(bank);
    VBK_REG=page;
#else
    SWITCH_ROM_MBC5(VIEW_BANK+angle);
    VBK_REG=angle&1;
#endif
    /* At CGB double speed all 352 blocks fit in two display frames.
     * Each VBlank has 4560 dots. 48/64 blocks use 1536/2048 dots
     * plus startup. Leave time for OAM, reading input and flipping pages.
     * In active display use only HBlank DMA. */
    if (active && (LY_REG<144 || LY_REG>148)) vsync();
    dma(0x4000,0x8800,48,0);
    dma(0x4300,0x8b00,128,active);
    if (active) {
        drain();
        vsync();
    }
    dma(0x4b00,0x9300,64,0);
    VBK_REG=1;dma(0x5280,map,56,active);
    if (active) drain();
    VBK_REG=0;dma(0x4f00,map,56,active);
    if (active) drain();
}
static void obj(int16_t x,int16_t y,uint8_t id,uint8_t flags) {
    if (nobj>=10 || x<=-8 || x>=160 || y<=-16 || y>=128) return;
    /* Bounds above make the biased bottom fit in a single byte. */
    if (scene==SPAWN && y<32) return;
#ifdef TT_CAMERA
    /* Only the top four rows of the glider shadow contain ink. */
    if (flags==13 && id==10) {
        if (y+4>clip_bottom) return;
    } else
#endif
    if ((uint8_t)(y+16)>clip_bottom+((flags==1 || id==MARK)?8:0)) return;
    move_sprite(nobj,x+8,y+16);
    set_sprite_tile(nobj,id);
    set_sprite_prop(nobj,flags);
    ++nobj;
}
static void pair(int16_t x,int16_t y,uint8_t id,uint8_t flags) {
    uint8_t mirror=(flags&S_FLIPX)?2:0;
    obj(x-8,y-16,id+mirror,flags);
    obj(x,y-16,id+2-mirror,flags);
}
static const uint8_t *point(uint8_t where) {
    return LOOK+(uint16_t)where*2;
}
static uint8_t scroll(uint8_t n,uint8_t half) {
    if (n<=half) return 0;
    if (n>=half+96) return 96;
    return n-half;
}
/* The same capsule passes the title and then answers the final
 * transmission. All actor patterns live in the second sprite bank. */
static void capsule(void) {
    int16_t x, y;
    uint8_t t=tick;
    if (scene==SPAWN) {
        x=(int16_t)t-24;
        y=49+((uint16_t)t*t>>10);
        pair(x,y,0,12);
        if (t&4) obj(x-16,y-12,4,9);
    } else {
        uint8_t t0=t>90?90:t;
        int16_t bottom=scroll(py,72);
        if (radio==6) {
            cam_y=bottom-(bottom*t0/90);
            x=153-(t0>>1);y=10+(((uint16_t)t0*t0*5)>>10);
        } else {
            cam_y=0;x=108;y=50;
            if (radio==7) y+=(t>>4)&1;
            else {
                x-=t0>>1;
                y-=((uint16_t)t0*t0)>>7;
                if (t<48) obj(106-t,40+t,4,11);
            }
        }
        pair(x,y,0,12);
        if (radio==8 && t>=58) {
            uint8_t count=t>132?4:((t-58)>>4);
            uint8_t i;
            for (i=0;i<count;i++) obj(18+38*i,76-((i&1)*13)-((t>>4)&1),4,9);
        }
        if (radio==8 && t<58) {
            obj(x-4,y,4,9);
            obj(x-4,y+6+(t&3),4,9);
        }
    }
}
static void actors(void) {
    uint8_t i,pose=step>=3 && step<=7;
    const uint8_t *p;
    if (clock_dirty) {clock_dirty=0;clock_digits();}
    nobj=0;
    cam_x=scroll(px,80);
    cam_y=scroll(py,72);
#ifdef TT_CAMERA
    if (scene==OPENING) {
        cam_x=shot_x;cam_y=shot_y;
    } else if (grade==8) {
        cam_x=48;cam_y=32;
    } else if (grade>4) {
        uint8_t mix=grade-4;
        cam_x=((uint16_t)cam_x*(4-mix)+48*mix+2)>>2;
        cam_y=((uint16_t)cam_y*(4-mix)+32*mix+2)>>2;
    }
#endif
    if (SPACE_THEME && (scene==SPAWN || (scene==WON && radio))) {
        capsule();
        while (nobj<10) {move_sprite(nobj,0,0);++nobj;}
        return;
    }
    if (scene==SPAWN) {
        cam_x=48;cam_y=32;
        if (!(tick&32)) {
            obj(19,134,MARK,1);
            obj(133,134,MARK,1);
        }
    }
#ifdef TT_CAMERA
    if (airborne) {
        int16_t x=(int16_t)px-cam_x;
        int16_t y=(int16_t)py-cam_y;
        pair(x,y-8-((tick>>3)&1),6,13|flipped);
        obj(x-4,y-3,10,13);
    } else if (scene!=OPENING || reel+48>=film_length)
#endif
    if (scene!=SPAWN) {
        pair((int16_t)px-cam_x,(int16_t)py-cam_y-pose,ACTORS[cell]+(pose?STRIDE:STAND),flipped);
        if (carrying)
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-((tick>>3)&1),TOKEN,1);
        else if (turn || tick<50 || ACTORS[cell]>=42)
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-((tick>>3)&1),MARK,1);
    }
    for (i=0;i<ITEM_COUNT;++i) {
        if ((collected&(1<<i)) || carrying) continue;
        if (active_rule==SEQUENCE && i!=next_goal) continue;
        p=point(items[i]);
        obj((int16_t)p[0]-cam_x-4,(int16_t)p[1]-cam_y-12-((tick>>3)&1),TOKEN+ACTORS[items[i]],1);
    }
    p=point(EXIT_CELL);
    pair((int16_t)p[0]-cam_x,(int16_t)p[1]-cam_y,PORTAL+ACTORS[EXIT_CELL],(collected==ALL || carrying)?3:2);
    while (nobj<10) {move_sprite(nobj,0,0);++nobj;}
}
static void anchor(void) {
    const uint8_t *p=point(cell);
    px=p[0];py=p[1];
}
static void present(void) {
    report_x=cam_x;report_y=cam_y;
    report_px=px;report_py=py;
    if (scene==SPAWN) {
        SCX_REG=SCY_REG=0;
        WY_REG=*PAGE(0)?112:120;
        LCDC_REG=NORMAL | LCDCF_BG9C00;
        return;
    }
    SCX_REG=cam_x; SCY_REG=cam_y+32;
    WY_REG=HUD_TOP;
#ifdef TT_CAMERA
    LCDC_REG=NORMAL | (display_page ? LCDCF_BG9C00:0);
#else
    LCDC_REG=NORMAL | ((bearing&1) ? LCDCF_BG9C00:0);
#endif
}
static void route(void) {
    next_goal=0;
    while (next_goal<ITEM_COUNT && (collected&(1<<next_goal))) ++next_goal;
    if (carrying) next_goal=ITEM_COUNT;
    if (cell==EXIT_CELL && collected==ALL) guide_key=0;
    else guide_key=buttons[(ROUTE_AT(next_goal,cell)+bearing/QUARTER)&3];
    bridge_hint=0;
    if (gates && guide_key) {
        uint8_t at=cell+delta[ROUTE_AT(next_goal,cell)];
        if (locked(at)) bridge_hint=(heights[at]-bearing/QUARTER)&3;
    }
    dirty=1;
}
static void restart(void) {
    DISPLAY_OFF;
    uint8_t k;
    gates=radio=dial=0;
    seconds_left=TIME_LIMIT;frames_left=60;
    for (k=0;k<225;k++) if (heights[k]>=4 && heights[k]<8) gates=1;
    active_rule=RULE; auto_walk=AUTO_WALK;
    scene=SPAWN;
    collected=total=step=busy=bearing=turn=hold_a=blocked=flipped=pending=tick=carrying=0;
    hint=(AUTO_WALK && RULE==SEQUENCE);
    cell=START_CELL;
#ifdef TT_CAMERA
    film_angle=flight_hint=grade=airborne=target_grade=0;
    reel=0;
#endif
#ifdef TT_CAMERA
    prepare_film(HERO,ITEM,SPACE_THEME);
    /* Share the first projection with the cover. This avoids a white
     * LCD frame and leaves both tile pages intact on Start. */
    if (film_length) {read_shot(0);grade=shot_lens;}
#endif
    upload(0);
#ifndef TT_CAMERA
    tiles();
#endif
    cover();
    set_bkg_palette(0,8,INKS);
    route();hud();anchor();actors();
    WX_REG=7;
    present();
}

static void victory(void) {
    scene=WON;
    dial=tick=0;
    if (*PAGE(6)) radio=6;
    dirty=1;
    tone(1798,0xc4);
}
static void lock_heading(void) {
    if (compass[bearing/QUARTER]!=CODE[dial-1]) {
        blocked=30;
        tone(1012,0x74);
    } else {
        blocked=0;
        if (SPACE_THEME) chime(4+(bearing/QUARTER),0x95);
        else tone(1780+dial*40,0xb2);
        if (!CODE[dial]) victory();
        else ++dial;
    }
    dirty=1;
}
static void arrive(void) {
    uint8_t i;
    for (i=0;i<ITEM_COUNT;++i) if (cell==items[i] && !(collected&(1<<i)) && !carrying) {
        if (active_rule==SEQUENCE && i!=next_goal) continue;
        if (active_rule==FERRY) carrying=1;
        collected|=1<<i;
        ++total;
        if (*PAGE(total)) radio=total;
        hold_a=prev&J_A;
        tone(1750+total*42,0xb2);
        if (SPACE_THEME && total<=strlen(CODE)) {
            uint8_t q=0;
            while(q<3 && CODE[total-1]!=compass[q]) ++q;
            chime(4+q,0x85);
        }
    }
    if (carrying && cell==EXIT_CELL) {
        carrying=0;hold_a=prev&J_A;tone(1906,0xb2);
    }
    if (collected==ALL && cell==EXIT_CELL) {
        if (CODE[0]) dial=1;
        else victory();
    }
    route();
}
#ifdef TT_CAMERA
#include "fly.h"
#endif
static void walk(uint8_t key) {
    uint8_t i,to,face;
    for (i=0;i<4;i++) if (buttons[i]&key) break;
    if (i>=4) return;
#ifdef TT_CAMERA
    flight_hint=0;
#endif
    if (i==0 || i==2) flipped=i==2?S_FLIPX:0;
    face=(i-bearing/QUARTER)&3;
    to=cell+delta[face];
#ifdef TT_CAMERA
    if (airborne) {
        if (to>=225 || (face==0 && cell%15==14) || (face==2 && cell%15==0)) return;
        blocked=0;
        from_x=px; from_y=py;
        cell=to;step=STEP_TIME;
        return;
    }
#endif
    if (to>=225 || (face==0 && cell%15==14) || (face==2 && cell%15==0) ||
        heights[to]==255 || (heights[to]>=4?0:heights[to])>(heights[cell]>=4?0:heights[cell])+1 ||
        (heights[cell]>=4?0:heights[cell])>(heights[to]>=4?0:heights[to])+1 || locked(to)) {
        if (!blocked) {tone(960,0x62);dirty=1;}
        if (to<225 && locked(to)) bridge_hint=(heights[to]-bearing/QUARTER)&3;
        blocked=20;
        return;
    }
    blocked=0;
    from_x=px;from_y=py;
    cell=to;step=STEP_TIME;
}
static uint8_t between(uint8_t a,uint8_t b) {
    return a+((int16_t)b-a)*(STEP_TIME-step)/STEP_TIME;
}
static void orbit(void) {
    uint8_t next=(bearing+turn)&(VIEWS-1);
    busy=1;
    upload(next);
    /* The movement buttons can change while a page is in flight. */
    uint8_t keys=joypad();
    pending|=keys&~prev&J_START;
    prev=keys;
    if (!(next&(QUARTER-1)) &&
        ((keys&(J_B|J_LEFT|J_RIGHT))!=(J_B|(turn>0?J_RIGHT:J_LEFT)) || pending)) {
        turn=0;
    }
    anchor(); actors();
    vsync();
    bearing=next;
    present();
#ifdef TT_CAMERA
    if (!turn && airborne) dirty=1;
    else
#endif
    if (!turn) route();
    busy=0;
}
/* sys_time advances once per VBlank, even inside multi-frame camera transfers.
 * Subtract modulo 256 so crossing an 8-bit boundary costs nothing extra. */
static void countdown(void) {
    uint8_t now=(uint8_t)sys_time;
    uint8_t elapsed=now-last_frame;
    last_frame=now;
    if (scene!=PLAY || radio || dial) return;
    if (elapsed>=frames_left) {
        frames_left+=60;
        if (!--seconds_left) {
            dirty=1;
            scene=TIMEOUT;
            turn=step=busy=0;
#ifdef TT_CAMERA
            target_grade=grade;
#endif
            tone(980,0xc6);
        } else {
            /* Defer the division and OAM writes until after terrain DMA.
             * Doing that work before upload misses the VBlank deadline. */
            clock_dirty=1;
            if (seconds_left<=5) tone(1600,0x62);
        }
    }
    frames_left-=elapsed;
}

void main(void) {
    uint8_t keys,press;
    cpu_fast();
    NR52_REG=0x80;
    NR50_REG=0x66;
    NR51_REG=0xff;
    restart();
    start_music();
    prev=joypad();
    while(1) {
        keys=joypad();
        press=keys&~prev;
        prev=keys;
        ++tick;
        if (TIME_LIMIT) countdown();
        music();
        if (hold_a && !(keys&J_A)) {
            hold_a=0;
            dirty=1;
        }
        if (scene==SPAWN) {
            if (press&(J_START|J_A)) {
#ifdef TT_CAMERA
                if (film_length) {
                    scene=OPENING; tick=0;
                    if (TIME_LIMIT) clock_digits();
                    next_shot();
                    hud();
                    continue;
                }
#endif
                scene=PLAY; tick=0; hold_a=prev&J_A;
                tone(1798,0x92);route();
                /* The cover still uses the old window until VBlank.
                 * Present the new camera first, then write the two HUD
                 * rows before the LCD reaches the bottom of the frame. */
                if (TIME_LIMIT) clock_digits();
                actors();vsync();present();hud();continue;
            }
#ifdef TT_CAMERA
        } else if (scene==OPENING) {
            if (reel>=film_length || (press&(J_A|J_B|J_START))) {
                /* Skip from an even page via an odd projection. Never
                 * replace the terrain the LCD is still reading. */
                film_angle=0;
                if (grade && !display_page) {
                    --grade;upload(0);anchor();actors();vsync();present();
                }
                if (grade) {grade=0;upload(0);anchor();}
                scene=PLAY;tick=0;hold_a=prev&J_A;route();
                if (TIME_LIMIT) clock_digits();
                actors();vsync();present();hud();
            } else next_shot();
            continue;
        } else if (target_grade!=grade) {
            if (press&J_START) pending=J_START;
            lens_step();
            continue;
#endif
        } else if (scene==TIMEOUT) {
            if (press&J_START) {restart();continue;}
        } else if (scene==WON) {
            if (tick==255) tick=254;
            if (tick==12) tone(1849,0xb3);
            if (tick==24) tone(1881,0xb3);
            if (tick==36) tone(1923,0xb5);
            if (SPACE_THEME && radio==8 && tick>=74 && tick<=122 && ((tick-74)&15)==0)
                tone(1823+(tick-74)*3,0x92);
            if (radio && more()) {
                if (tick>12 && (press&(J_A|J_START))) {
                    ++radio;tick=0;dirty=1;tone(1770,0xa3);
                }
            } else if (tick>24 && (press&(radio?J_START:(J_START|J_A)))) {restart();continue;}
        } else if (radio) {
            if (press&(J_A|J_START)) {
                radio=pending=0;hold_a=keys&J_A;dirty=1;
            }
        } else if (scene==HELP) {
            if (press&(J_START|J_B)) {scene=PLAY;dirty=1;}
        } else {
            if (blocked && !--blocked) {
#ifdef TT_CAMERA
                if (airborne) dirty=1;
                else
#endif
                route();
            }
            pending|=press&J_START;
            if (press&J_SELECT) {hint^=1;dirty=1;}
            if (!step && !turn) {
                if (pending) {
                    pending=0; scene=HELP;dirty=1;
#ifdef TT_CAMERA
                } else if (!dial && camera_buttons(keys,press)) {
                    /* Keep tap combinations from falling through into auto walk. */
#endif
                } else if ((keys&J_B) && (keys&(J_LEFT|J_RIGHT))) {
#ifdef TT_CAMERA
                    if (airborne || heights[cell]<4) turn=
#else
                    if (heights[cell]<4) turn=
#endif
                        (keys&J_RIGHT)?1:-1;
                    blocked=0;dirty=1;
                }
                else if (dial) {
                    if (press&J_A) lock_heading();
                }
#ifdef TT_CAMERA
                else if (airborne) {if (!(keys&J_B))walk(keys&15);}
#endif
                else if (auto_walk && (keys&J_A) && !hold_a) walk(guide_key);
                else if (!(keys&J_B)) walk(keys&15);
            }
            if (step) {
                const uint8_t *p=point(cell);
                --step;
                px=between(from_x,p[0]);py=between(from_y,p[1]);
                if (!step) {
#ifdef TT_CAMERA
                    if (airborne) dirty=1;
                    else
#endif
                    arrive();
                }
            }
        }
        if (dirty) hud();
        if (turn) {orbit();continue;}
        busy=step;
        actors();
        vsync();
        present();
    }
}

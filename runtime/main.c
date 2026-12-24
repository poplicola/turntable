/* Turntable. The input and display loop runs from fixed ROM. Each orbit frame
 * occupies its own switchable bank; only the inactive page is updated. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "definition.h"
#ifndef TT_CAMERA
#include "pixels.h"
#include "glyphs.h"
#endif


#ifdef TT_JOURNEY
static const uint8_t itinerary[10]={'T','T','R','O','U','T','E','1',VIEWS,0};
volatile uint8_t __at(0xc51b) chapter;
volatile uint8_t __at(0xc51e) racing;
/* Last byte of the chapter config area. Zero on older itineraries. */
#define RACE_LIMIT config[1023]
#define PRIZE_PAGE config[1022]
static uint8_t full_run;
static uint8_t first_bank;
/* Two 6,371-byte projections fit in one 16 KiB bank. Addresses are
 * relative to the selected half. Fixed in normal one-island ROMs. */
static uint16_t view_offset;
#define VIEW_BANK 0
#define END_PROMPT (chapter+1<itinerary[9]?"START NEXT ISLAND":"START TO PLAY AGAIN")
#else
#define END_PROMPT "START TO PLAY AGAIN"
#endif

#ifndef VIEW_BANK
#define VIEW_BANK 1
#endif
#ifndef TT_JOURNEY
#define view_offset 0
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
#define LOOK ((const uint8_t *)(0x5600+view_offset))   /* 0x4000 + 3840 + 896 + 896 */
#define INKS ((const palette_color_t *)(0x57c2+view_offset))
#define ALL ((1 << ITEM_COUNT) - 1)
#define NORMAL (LCDCF_ON | LCDCF_WINON | LCDCF_OBJ16 | LCDCF_OBJON | LCDCF_BGON)
#define STAND 0
#define STRIDE 4
#define TOKEN 8
#define PORTAL 10
#define MARK 126
#define ACTORS ((const uint8_t *)(0x5802+view_offset)) /* base tiles for 225 cells */
#define SPAWN 0
#define PLAY 1
#define WON 2
#define HELP 3
#define TIMEOUT 5
#define STEP_TIME 10
/* The player and guide precede collectibles. In the busiest five-item
 * scenes, hardware may cull the last gate sprites on a shared scanline. */
#ifdef TT_CAMERA
#define OBJECTS 12
#else
#define OBJECTS 10
#endif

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
/* 0 on solid terrain or the low route, 1..3 for the elevated route.
 * The three spare slots in each direction table hold its own way home.
 * The first six sea-border actor slots hold deck y and animation bases. */
volatile uint8_t __at(0xc51d) deck;
#define FOOT_Y(p) (deck ? ACTORS[deck-1] : (p)[1])
#define HERO_TILE (deck ? ACTORS[deck+2] : ACTORS[cell])
#define CAN_TURN (heights[cell]<4 || heights[cell]>=8)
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
    static const uint16_t pitch[] = {0,1253,1517,1650,1714,1750,1783,1825,1849,1881,
        1547,1602,1673,1694,1798,1860,1871,1899,1915};
    uint16_t period=pitch[note];
    NR21_REG=0x80;
    NR22_REG=envelope;
    NR23_REG=(uint8_t)period;
    NR24_REG=0x80 | (uint8_t)(period>>8);
}
/* Score in fixed ROM: 8 marker bytes, step in VBlanks (0 = effects only),
 * 64 pulse notes, 16 wave periods. A transfer can occupy two VBlanks. */
#define SONG_RATE score[8]
static uint8_t song_step, song_time;
static void start_music(void) {
    static const uint8_t triangle[16]={
        0x01,0x23,0x45,0x67,0x89,0xab,0xcd,0xef,
        0xfe,0xdc,0xba,0x98,0x76,0x54,0x32,0x10};
    uint8_t i;
    if (!SONG_RATE) return;
    NR30_REG=0;
    for (i=0;i<16;i++) ((volatile uint8_t *)0xff30)[i]=triangle[i];
    NR30_REG=0x80;
    NR32_REG=0x40;
    song_time=(uint8_t)sys_time-SONG_RATE;
}
static void song_note(uint8_t step) {
    uint8_t n=score[9+step];
    if (!(step&1)) {
        /* On even steps the step number is also the byte offset in
         * the four-bar bass line. Keep both reads byte-aligned. */
        const uint8_t *bass=score+73+(step&30);
        NR33_REG=bass[0];
        NR34_REG=0x80 | bass[1];
    } else {
        NR42_REG=0x21;
        NR43_REG=(step&2)?0x34:0x12;
        NR44_REG=0x80;
    }
    if (n) chime(n,(step&1)?0x43:0x65);
}
static void music(void) {
    if (!SONG_RATE || (uint8_t)(sys_time-song_time)<SONG_RATE) return;
    song_time+=SONG_RATE;
    song_note(song_step++ & 63);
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
static void start_prompt(uint8_t row) {
#ifdef TT_JOURNEY
    char prompt[]="1 OF 2   PRESS START";
    prompt[0]+=(char)chapter;
    prompt[5]+=(char)(itinerary[9]-2);
    write_at(row,0,prompt);
#else
    center(row,"PRESS START");
#endif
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
static uint8_t pulses(void) {
    return CODE[0]=='A' || CODE[0]=='B';
}
static void receiver(void) {
    uint8_t i;
    char key[]="CODE       ";
    char tuning[]="NEED N   NOW N";
    strcpy(key+5,CODE);
    for(i=1;i<dial;++i)key[4+i]=' ';
    if (pulses()) {
        center(0,blocked?"STATIC   TRY AGAIN":"SEND THE SIGNAL");
        center(1,key);
        center(2,CODE[dial-1]=='A'?"NEXT   A":"NEXT   B");
        center(3,"A SHORT   B LONG");
        return;
    }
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
            set_sprite_tile(OBJECTS+i,12+2*(value%10));
            set_sprite_prop(OBJECTS+i,scene==PLAY && seconds_left<=5 ? 14 : 9);
            move_sprite(OBJECTS+i,24-8*i,scene==SPAWN?152:144);
            value/=10;
        } else move_sprite(OBJECTS+i,0,0);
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
        if (ghost && !airborne && launch_at==255) center(2,"DODGE THE RED GHOST");
        else if (launch_at==255) center(2,gates?"TURN FOR BRIDGES":"SELECT FOR GUIDE");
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
        if (!TIME_LIMIT) start_prompt(3);
    } else if (scene==SPAWN) {
        goal(0);
        if (active_rule==SEQUENCE) center(1,SPACE_THEME?"IN ORDER THEN SHIP":"IN ORDER THEN GATE");
        else if (active_rule==FERRY) center(1,SPACE_THEME?"TAKE EACH TO SHIP":"TAKE EACH TO GATE");
        else center(1,SPACE_THEME?"THEN BOARD THE SHIP":"THEN ENTER THE GATE");
        if (!TIME_LIMIT) start_prompt(2);
    } else if (scene==HELP && dial && pulses()) {
        center(0,"TAP EACH BUTTON");
        center(1,"A SHORT   B LONG");
        center(3,"START TO RETURN");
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
        if (scene==PLAY && !pulses() && radio<=strlen(CODE)) {
            char signal[]="SIGNAL 1   BAND N";
            signal[7]='0'+radio;signal[16]=CODE[radio-1];center(0,signal);
        } else if (scene==PLAY) center(0,"INCOMING SIGNAL");
#ifdef TT_JOURNEY
        else if (RACE_LIMIT && chapter+1==itinerary[9] && !more())
            center(0,racing?"RACE WON":"SELECT FOR A RACE");
        else if (postcard) {
            char caption[]="CHAPTER 1";
            caption[8]+=chapter;
            center(0,caption);
        }
#elif defined(TT_CAMERA)
        else if (postcard) center(0,"ISLAND CLEAR");
#endif
        else center(0,radio==8?"SIGNAL SENT":"TRANSMISSION");
        speech(radio,1);
        if (scene==PLAY && SPACE_THEME && total==ITEM_COUNT) center(3,"A   RETURN TO SHIP");
        else if (scene==PLAY
#ifdef TT_CAMERA
                 || (postcard && more())
#endif
                ) center(3,"A TO CONTINUE");
        else if (more()) center(3,radio==7?"A TO TRANSMIT":"A TO LISTEN");
        else center(3,END_PROMPT);
    } else if (dial) {
        receiver();
#ifdef TT_CAMERA
    } else if (caught && scene==PLAY) {
        if (seconds_left) write_at(0,6,"GHOST GOT YOU");
        else center(0,"GHOST GOT YOU");
        center(1,"TRY THE LONG WAY");
    } else if (airborne) {
        if (seconds_left) write_at(0,6,grade>4?"HIGH FLIGHT":"LOW FLIGHT");
        else center(0,grade>4?"HIGH FLIGHT":"LOW FLIGHT");
        if (cell==(next_goal==ITEM_COUNT?EXIT_CELL:items[next_goal])) center(1,"LAND BESIDE TARGET");
        else if (blocked) center(1,"FIND A CLEAR PATH");
        else if (turn) center(1,"RELEASE TO STOP");
        else center(1,landing[cell]==2?"A LAND  B UP DOWN":"FLY TO A CLEAR PATH");
#endif
    } else if (scene==WON) {
        center(0,"YOU MADE IT");
        center(1,active_rule==FERRY ? "CARGO DELIVERED" : (SPACE_THEME?"SHIP ONLINE":"GATE CLEARED"));
        center(3,END_PROMPT);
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
        if (bridge_hint) {
            if (bridge_hint==2) center(1,"B RIGHT TWICE");
            else center(1,bridge_hint==3?"B LEFT TO CROSS":"B RIGHT TO CROSS");
        }

        else if (heights[cell]>=8) center(1,deck?"ON THE BRIDGE":"UNDER THE BRIDGE");
        else if (heights[cell]>=4) center(1,"CROSS BEFORE TURN");
#ifdef TT_CAMERA
        else if (danger) center(1,"WAIT OR GO AROUND");
        else if (blocked && flight_hint) center(1,"COLLECT MORE TO FLY");
#endif
        else if (blocked) center(1,"TRY ANOTHER WAY");
        else if (auto_walk && hold_a) center(1,"RELEASE A");
        else if (auto_walk && hint) center(1,"HOLD A TO FOLLOW");
#ifdef TT_CAMERA

        else if (SPACE_THEME && (total==ITEM_COUNT || carrying) && total<launch_at) center(1,"RETURN TO SHIP");
        else if (total>=launch_at) center(1,"B A FLY  START HELP");
        else if (ghost && !total) center(1,"DODGE THE RED GHOST");
        else if (!hint && !total && cell==START_CELL && guide_key) {
            for (i=0;i<4;++i) if (buttons[i]==guide_key) break;
            write_at(1,1,"D PAD   WALK");
            write_at(1,14,words[i]);
        }
        else if (can_zoom) center(1,"B UP DOWN ZOOM");
#else
        else if (SPACE_THEME && (total==ITEM_COUNT || carrying)) center(1,"RETURN TO SHIP");
#endif
        else center(1,"B TURN   START HELP");
    }
#ifdef TT_JOURNEY
    if (scene==SPAWN && racing) {
        write_at(0,0,"                    ");
        center(0,"RACE   SELECT TO END");
    }
#endif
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
    /* A turn or a settled lens always stops on page zero. End shots
     * alternate 1,0,1 to keep the preceding picture intact until VBlank. */
    if (postcard>=6) {
        page=(postcard&1)^1;
#ifndef TT_JOURNEY
        bank=(VIEWS==64?250:122)+(postcard-6);
#endif
    } else if (grade) {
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
#ifdef TT_JOURNEY
    if (postcard>=6) {
        /* Four pairs of banks follow the largest 240-bank tour. */
        view_offset=postcard==7?0x2000:0;
        bank=241+2*chapter+(postcard==8);
        /* The fourth half-page is a reward for a complete race. */
        if (racing && full_run && postcard==PRIZE_PAGE) {
            bank=242+2*chapter;view_offset=0x2000;
        }
    } else {
        view_offset=(bank&1)?0x2000:0;
        bank=first_bank+(bank>>1);
    }
#endif
    SWITCH_ROM_MBC5(bank);
    VBK_REG=page;
#else
    SWITCH_ROM_MBC5(VIEW_BANK+angle);
    VBK_REG=angle&1;
#endif
    /* At CGB double speed all 352 blocks fit in two display frames.
     * Each VBlank has 4560 dots. 32/80 blocks use 1024/2560 dots
     * plus startup. Leave time for OAM, reading input and flipping pages.
     * In active display use only HBlank DMA. */
    if (active && (LY_REG<144 || LY_REG>150)) vsync();
    dma(0x4000+view_offset,0x8800,32,0);
    dma(0x4200+view_offset,0x8a00,128,active);
    if (active) {
        drain();
        vsync();
    }
    dma(0x4a00+view_offset,0x9200,80,0);
    VBK_REG=1;dma(0x5280+view_offset,map,56,active);
    if (active) drain();
    /* The tile numbers use the final 56 HBlanks. Compute sprites in
     * parallel with this transfer. The code up to the next vsync only
     * reads the selected ROM bank and writes shadow OAM in WRAM.
     * Leave that ROM bank and VBK=0 selected until VBlank. */
    VBK_REG=0;dma(0x4f00+view_offset,map,56,active);
}
static void obj(int16_t x,int16_t y,uint8_t id,uint8_t flags) {
    if (nobj>=OBJECTS || x<=-8 || x>=160 || y<=-16 || y>=128) return;
    /* Bounds above make the biased bottom fit in a single byte. */
    if (scene==SPAWN && y<32) return;
#ifdef TT_CAMERA
    /* Only the top four rows of the glider shadow contain ink. */
    if (flags==13 && (id==10 || id==38)) {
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
#ifdef TT_CAMERA
static uint8_t drift(uint8_t a,uint8_t b) {
    return a+((((int16_t)b-a)*(phase&15)+8)>>4);
}
static void specter(void) {
    const uint8_t *a=point(source_cell), *b=point(target_cell);
    uint8_t x=a[0],y=a[1];
    if (phase>=16) {x=drift(x,b[0]);y=drift(y,b[1]);}
    obj((int16_t)x-cam_x-4,(int16_t)y-cam_y-14-((phase>>3)&1),32+((phase>>2)&2),15);
}
#endif
static void actors(void) {
    uint8_t i,pose=step>=3 && step<=7;
    const uint8_t *p;
    if (clock_dirty) {clock_dirty=0;clock_digits();}
    nobj=0;
    cam_x=scroll(px,80);
    cam_y=scroll(py,72);
#ifdef TT_CAMERA
    if (postcard>=6) {
        cam_x=cam_y=0;
        for (i=0;i<OBJECTS;++i) move_sprite(i,0,0);
        drain();
        return;
    }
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
        while (nobj<OBJECTS) {move_sprite(nobj,0,0);++nobj;}
        return;
    }
    if (scene==SPAWN) {
        cam_x=48;cam_y=32;
#ifdef TT_CAMERA
        /* The sky cover takes row 6 rather than 8 after its title. */
        if (grade==8) cam_y=16;
#endif
        if (!(tick&32)) {
#ifdef TT_JOURNEY
            obj(5,61,40,9);
            obj(147,61,40,9|S_FLIPX);
#else
            obj(19,134,MARK,1);
            obj(133,134,MARK,1);
#endif
        }
    }
#ifdef TT_CAMERA
    if (airborne) {
        int16_t x=(int16_t)px-cam_x;
        int16_t y=(int16_t)py-cam_y;
        pair(x,y-8-((tick>>3)&1),6,13|flipped);
        /* Carried goods take the place of hidden pickup sprites. Keep
         * them beside the wing, clear of the landing ring and HUD. */
        if (carrying) obj(x<16?x+8:x-16,y-14,TOKEN,1);
        obj(x-4,y-3,landing[cell]==2?38:10,13);
        /* Screen-space beacon. Track the actual projected pickup or gate
         * through each turn, even if the target is outside the crop. */
        if (scene==PLAY) {
            p=point(next_goal==ITEM_COUNT?EXIT_CELL:items[next_goal]);
            x=(int16_t)p[0]-cam_x-4;
            y=(int16_t)p[1]-cam_y-(next_goal==ITEM_COUNT?25:22);
            if (x<0) x=0;
            if (x>152) x=152;
            if (y<0) y=0;
            if (y>120) y=120;
            obj(x,y,MARK,1);
        }
    } else if ((scene!=OPENING || reel+48>film_length) && !(caught>42 && (caught&4)))
#endif
    if (scene!=SPAWN) {
#ifdef TT_CAMERA
        uint8_t look=flipped;
        int16_t foot=(int16_t)py-cam_y-pose;
        /* Keep the approach full height for the first three steps.
         * The mouth is four pixels nearer than the center of its cell. */
        if (!deck && heights[cell]>=8 && step<7) {
            look|=S_BANK | 4;
            foot+=4;
        }
        pair((int16_t)px-cam_x,foot,HERO_TILE+(pose?STRIDE:STAND),look);
#else
        pair((int16_t)px-cam_x,(int16_t)py-cam_y-pose,HERO_TILE+(pose?STRIDE:STAND),flipped);
#endif
        if (carrying)
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-((tick>>3)&1),TOKEN,1);
        else if (
#ifdef TT_CAMERA
            (!ghost || ITEM_COUNT<5 || total) &&
#endif
            (turn || tick<50 || HERO_TILE>=42))
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-((tick>>3)&1),MARK,1);
    }
#ifdef TT_CAMERA
    if (ghost && (scene==PLAY || scene==HELP)) specter();
#endif
    for (i=0;i<ITEM_COUNT;++i) {
        if ((collected&(1<<i)) || carrying) continue;
        if (active_rule==SEQUENCE && i!=next_goal) continue;
        p=point(items[i]);
        obj((int16_t)p[0]-cam_x-4,(int16_t)p[1]-cam_y-12-((tick>>3)&1),TOKEN+ACTORS[items[i]],1);
    }
    p=point(EXIT_CELL);
    pair((int16_t)p[0]-cam_x,(int16_t)p[1]-cam_y,PORTAL+ACTORS[EXIT_CELL],(collected==ALL || carrying)?3:2);
    if (scene==PLAY && !turn && !radio && !dial && (collected==ALL || carrying)
#ifdef TT_CAMERA
            && !airborne
#endif
            ) obj((int16_t)p[0]-cam_x-4,(int16_t)p[1]-cam_y-27-((tick>>3)&1),MARK,1);
    while (nobj<OBJECTS) {move_sprite(nobj,0,0);++nobj;}
    /* Finish any background map transfer before entering HALT. */
    if (LCDC_REG & 0x80) drain();
}
static void anchor(void) {
    const uint8_t *p=point(cell);
    px=p[0];py=FOOT_Y(p);
}
#ifdef TT_CAMERA
/* Each view has enough spare space for sixteen 7-palette colour keys.
 * Keep the window text, OBJ palettes and transfer workload unchanged. */
#define SKY_KEYS ((const uint8_t *)(0x58e3+view_offset))
volatile uint8_t __at(0xc51c) daylight;
static void expose(uint8_t light) {
    if (light==daylight) return;
    daylight=light;
    const uint8_t *p=light>=16 ? (const uint8_t *)INKS : SKY_KEYS+1+(uint16_t)light*56;
    /* 56 sequential 5-cycle transfers during VBlank or with LCD off. */
    BCPS_REG=0x80;
#define TT_INK BCPD_REG=*p++; BCPD_REG=*p++;
#define TT_QUAD TT_INK TT_INK TT_INK TT_INK
    TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD
#undef TT_QUAD
#undef TT_INK
}
#endif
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
    uint8_t slot=deck?224+deck:cell;
    next_goal=0;
    while (next_goal<ITEM_COUNT && (collected&(1<<next_goal))) ++next_goal;
    if (carrying) next_goal=ITEM_COUNT;
    if (cell==EXIT_CELL && collected==ALL) guide_key=0;
    else guide_key=buttons[(ROUTE_AT(next_goal,slot)+bearing/QUARTER)&3];
    bridge_hint=0;
    if (gates && guide_key) {
        uint8_t at=cell+delta[ROUTE_AT(next_goal,slot)];
        if (locked(at)) bridge_hint=(heights[at]-bearing/QUARTER)&3;
    }
    dirty=1;
}
/* Keep the panel live while the director paints the next cover. The
 * lower half of map 1 is untouched by the cover or the page 0 load. */
static void cross_water(void) {
    uint8_t i;
#ifdef TT_JOURNEY
    char text[]="ISLAND 1 OF 2";
#endif
    palette_color_t night[28];
    for (i=0;i<28;i++) night[i]=RGB(2,3,6);
    for (i=0;i<4;i++) write_at(i,0,"                    ");
#ifdef TT_JOURNEY
    text[7]+=chapter;
    text[12]+=itinerary[9]-2;
    center(0,text);
    /* The compact HUD font includes digits 1..5 only. The full
     * masthead that follows has space for the other digits. */
    for (i=0;title[i];++i) {
        if (title[i]=='0' || (title[i]>='6' && title[i]<='9')) break;
    }
    center(2,title[i]?"GET READY":title);
#else
    center(1,"GET READY");
#endif
    for (i=0;i<4;i++) {
        VBK_REG=1;set_tiles(0,19+i,20,1,(uint8_t *)0x9c00,attr[i]);
        VBK_REG=0;set_tiles(0,19+i,20,1,(uint8_t *)0x9c00,line[i]);
    }
    vsync();
    SCY_REG=96;SCX_REG=0;
    LCDC_REG=LCDCF_ON|LCDCF_BG9C00|LCDCF_BGON;
    set_bkg_palette(0,7,night);
}
static void restart(void) {
    uint8_t k;
#ifdef TT_JOURNEY
    first_bank=1+chapter*((3*VIEWS+24)/2);
    SWITCH_ROM_MBC5(250+chapter);
    memcpy((void *)0xc700,(const void *)0x4000,0x1400);
    if (racing) ((uint8_t *)config)[605]=RACE_LIMIT;
    NR22_REG=NR30_REG=NR42_REG=0;
    song_step=0;
    start_music();
#endif
    if (LCDC_REG&0x80) cross_water();
    deck=gates=radio=dial=0;
    seconds_left=TIME_LIMIT;frames_left=60;
    for (k=0;k<225;k++) if (heights[k]>=4 && heights[k]<8) gates=1;
    active_rule=RULE; auto_walk=AUTO_WALK;
    scene=SPAWN;
    collected=total=step=busy=bearing=turn=hold_a=blocked=flipped=pending=tick=carrying=0;
    hint=(AUTO_WALK && RULE==SEQUENCE);
    cell=START_CELL;
#ifdef TT_CAMERA
    film_angle=flight_hint=grade=airborne=target_grade=0;
    reel=caught=0;refuge=cell;
#endif
#ifdef TT_CAMERA
    /* Every set of crossings starts with map tag 8 or 9. */
    tunnels=0;
    for (k=0;k<225;k++) if ((heights[k]>>1)==4) {tunnels=1;break;}
    prepare_film(HERO,ITEM,SPACE_THEME);
    /* Share the first projection with the cover. This avoids a white
     * LCD frame and leaves both tile pages intact on Start. */
    if (film_length) {read_shot(0);grade=shot_lens;}
#endif
    upload(0);
    /* The title uses VBK=1. Finish the VBK=0 map before rebuilding it. */
    if (LCDC_REG&0x80) drain();
#ifndef TT_CAMERA
    else tiles();
#endif
    cover();
    route();hud();anchor();actors();
    if (LCDC_REG&0x80) vsync();
    set_bkg_palette(0,8,INKS);
#ifdef TT_CAMERA
    daylight=16;
    if (film_length && *SKY_KEYS==0x71) expose(0);
#endif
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
static void lock_signal(char sent) {
    if (sent!=CODE[dial-1]) {
        blocked=30;
        tone(1012,0x74);
    } else {
        blocked=0;
        if (!CODE[dial]) victory();
        else {
            if (SPACE_THEME) chime(4+(bearing/QUARTER),0x95);
            else tone(1780+dial*40,0xb2);
            ++dial;
        }
        /* Let the final tap ring even when it opens the ending. */
        if (sent=='A' || sent=='B') tone(1810,sent=='A'?0x91:0xb3);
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
#ifdef TT_CAMERA
        refuge=cell;
#endif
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
    uint8_t i,to,face,here,there;
    for (i=0;i<4;i++) if (buttons[i]&key) break;
    if (i>=4) return;
#ifdef TT_CAMERA
    flight_hint=0;departure=cell;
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
    here=heights[cell];there=heights[to];
    /* Border cells are always blocked. Crossings admit both approaches
     * but cannot connect orthogonal streets or change stories in place. */
    if (there==255 || locked(to) ||
        (here>=8 && (((here^face)&1)==0) != (deck!=0)) ||
        (here<8 && there<8 && ((there>=4?0:there)>(here>=4?0:here)+1 || (here>=4?0:here)>(there>=4?0:there)+1))) {
        if (!blocked) {tone(960,0x62);dirty=1;}
        if (to<225 && locked(to)) bridge_hint=(heights[to]-bearing/QUARTER)&3;
        blocked=20;
        return;
    }
    blocked=0;
    deck=there>=8 && !((there^face)&1) ? (there-6)>>1 : 0;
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
#ifdef TT_JOURNEY
    chapter=racing=0;
#endif
    DISPLAY_OFF;
    restart();
#ifndef TT_JOURNEY
    start_music();
#endif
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
#ifdef TT_JOURNEY
            if ((press&J_SELECT) && RACE_LIMIT) {
                racing^=1;full_run=!chapter;restart();continue;
            }
            /* Title navigation stays independent of save RAM. A held
             * direction must not repeat across the new cover. */
            if (press&(J_LEFT|J_RIGHT)) {
                if (press&J_LEFT) chapter=(chapter?chapter:itinerary[9])-1;
                else if (++chapter>=itinerary[9]) chapter=0;
                full_run=!chapter;
                restart();continue;
            }
#endif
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
                if (grade || film_angle) {
                    if (!display_page) {
                        grade=1;upload(0);anchor();actors();vsync();present();
                    }
                    film_angle=grade=0;upload(0);anchor();
                }
                scene=PLAY;tick=0;hold_a=prev&J_A;route();
                if (TIME_LIMIT) clock_digits();
                actors();vsync();present();expose(16);hud();
            } else next_shot();
            continue;
        } else if (target_grade!=grade) {
            if (press&J_START) pending=J_START;
            lens_step();
            continue;
#endif
#ifdef TT_CAMERA
        } else if (caught && scene==PLAY) {
            if (--caught==42) {
                deck=0;cell=refuge;
                anchor();route();
            } else if (!caught) dirty=1;
#endif
        } else if (scene==TIMEOUT) {
            if (press&J_START) {restart();continue;}
        } else if (scene==WON) {
            if (tick==255) tick=254;
            if (tick==12 && !pulses()) tone(1849,0xb3);
            if (tick==24) tone(1881,0xb3);
            if (tick==36) tone(1923,0xb5);
            if (SPACE_THEME && radio==8 && tick>=74 && tick<=122 && ((tick-74)&15)==0)
                tone(1823+(tick-74)*3,0x92);
#ifdef TT_JOURNEY
            if (RACE_LIMIT && !racing && chapter+1==itinerary[9] && (!radio || !more())
                && (press&J_SELECT)) {
                chapter=0;full_run=racing=1;restart();continue;
            }
#endif
            if (radio && more()) {
                if (tick>12 && (press&(J_A|J_START))) {
                    ++radio;tick=0;dirty=1;tone(1770,0xa3);
                }
            } else if (tick>24 && (press&(radio?J_START:(J_START|J_A)))) {
#ifdef TT_JOURNEY
                if (++chapter>=itinerary[9]) chapter=racing=0;
#endif
                restart();continue;
            }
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
                } else if (dial && pulses()) {
                    if (press&(J_A|J_B)) lock_signal((press&J_A)?'A':'B');
                } else if ((keys&J_B) && (keys&(J_LEFT|J_RIGHT))) {
#ifdef TT_CAMERA
                    if (airborne || CAN_TURN) turn=
#else
                    if (CAN_TURN) turn=
#endif
                        (keys&J_RIGHT)?1:-1;
                    blocked=0;dirty=1;
                }
                else if (dial) {
                    if (press&J_A) lock_signal(compass[bearing/QUARTER]);
                }
#ifdef TT_CAMERA
                else if (airborne) {if (!(keys&J_B))walk(keys&15);}
#endif
                else if (auto_walk && (keys&J_A) && !hold_a) walk(guide_key);
                else if (!(keys&J_B)) walk(keys&15);
            }
#ifdef TT_CAMERA
            uint8_t danger_was=danger;
            if (ghost && !turn && !dial && scene==PLAY && target_grade==grade &&
                    haunt(step>5?departure:cell) && !airborne) {
                /* Hold the impact on screen, then return to the last pickup.
                 * Time still runs. Never replay pickup dialogue or lose cargo. */
                step=blocked=0;
                hold_a=keys&J_A;
                caught=54;
                tone(1200,0xd5);
                dirty=1;
            }
            if (!airborne && danger_was!=danger) dirty=1;
#endif
            if (step) {
                const uint8_t *p=point(cell);
                --step;
                px=between(from_x,p[0]);py=between(from_y,FOOT_Y(p));
                if (!step) {
#ifdef TT_CAMERA
                    if (airborne) dirty=1;
                    else
#endif
                    arrive();
                }
            }
        }
#ifdef TT_CAMERA
        if (scene==WON && radio>=6 && postcard && postcard!=radio) {
            postcard=radio;
            upload(0);
            actors();
            vsync();
            daylight=0;expose(16);present();
            hud();
            continue;
        }
#endif
        if (dirty) hud();
        if (turn) {orbit();continue;}
        busy=step;
        actors();
        vsync();
        present();
    }
}

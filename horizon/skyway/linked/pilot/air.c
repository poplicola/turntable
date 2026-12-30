/* Flightway. Double-speed CGB, MBC5, no SRAM.
 *
 * Signed background tile addressing leaves the bottom 128 indices in each
 * pattern bank exclusively for 8 x 16 objects. Bank zero carries the sky and
 * type. Bank one carries the projected valley. A fresh pair of SCX/SCY tables
 * goes live with the valley map and hardware objects in VBlank.
 */
#include <gb/gb.h>
#include "pair_link.h"
#include <gb/cgb.h>
#include <gb/isr.h>
#include <stdint.h>
#include <string.h>
#ifdef ATLAS
void atlas_flight_panel(const uint8_t *course,uint8_t keys,uint8_t guidance) __banked;
void atlas_record_clear(uint8_t route,uint16_t score,uint8_t clean,uint8_t cache) __banked;
uint8_t atlas_records_read(void) __banked;
void atlas_records_begin(void) __banked;
void atlas_records_step(void) __banked;
extern volatile uint8_t atlas_record_busy;
extern uint8_t atlas_flags[32],atlas_clean;
extern uint16_t atlas_best[32];
void atlas_panel(uint8_t helping,const uint8_t *course,uint8_t route_count) __banked;
void atlas_save_campaign(uint8_t route_count) __banked;
void atlas_read_campaign(uint8_t route_count) __banked;
void atlas_escape_tick(void) __banked;
void atlas_relief(uint8_t *chapter) __banked;
uint8_t atlas_patrol_menu(uint8_t edge,uint8_t helping) __banked;
uint8_t atlas_patrol_award(const uint8_t *course) __banked;
uint8_t atlas_obstacle(const uint8_t *course,uint8_t keys,uint8_t edge) __banked;
extern volatile uint8_t tide,surge;
static uint8_t terrain_base;
#define PANEL_LOCAL
#else
#define PANEL_LOCAL static
#endif
#ifndef ATLAS
#include "glyphs.h"
#endif
#define SCORE_RACE
#include "score.h"

#define INTRO 0
#define PLAY 1
#define REST 2
#define WON 3
#define LOST 4
#define PASS 1
#define PERFECT 2
#define MISS 3
#define QUALIFY 4
#define ENABLED (LCDCF_ON|LCDCF_BGON|LCDCF_OBJON|LCDCF_OBJ16|LCDCF_WINON|LCDCF_WIN9C00)
#define ROM_BANK (*(volatile uint8_t *)0x2000)
#define TITLE ((const char *)0x4000)
#define ROUTES (*(const uint8_t *)0x4010)
#define MAP_OFFSETS ((const uint8_t *)0x7800)
#define MULTIPLIER ((const uint8_t *)0x5d00)
#define POSE ((const uint8_t *const *)0x6000)
#define HEIGHTS ((const uint8_t *)0x4800)
#define FONT 82
#ifdef ATLAS
#define ORDERED_RESCUE (mission_kind==0 || mission_kind==3)
#define GATE(i) (course + 32 + 3u * (ORDERED_RESCUE?(site*2+((i)&1)):(i)))
#else
#define GATE(i) (course + 32 + 3u * (i))
#endif
#define HUD ((uint8_t *)0xc800)
#ifdef ATLAS
#define DELIVERY (mission_kind==1 || (gate&1))
#else
#define DELIVERY (gate&1)
#endif
#define XMAX 52
#define YMIN 8
#define YMAX 48

volatile uint8_t __at(0xc500) screen;
volatile int8_t __at(0xc501) lane;
volatile uint8_t __at(0xc502) altitude;
volatile uint8_t __at(0xc503) phase;
volatile uint8_t __at(0xc504) gate;
volatile uint8_t __at(0xc505) rings;
volatile uint8_t __at(0xc506) speed;
volatile uint8_t __at(0xc507) route;
volatile uint8_t __at(0xc508) tick;
volatile uint8_t __at(0xc509) missed;
volatile int8_t __at(0xc50a) target_x;
volatile uint8_t __at(0xc50b) target_h;
volatile uint8_t __at(0xc50c) message;
volatile uint8_t __at(0xc50d) need;
volatile uint8_t __at(0xc50e) goals;
volatile int8_t __at(0xc50f) roll;
volatile uint16_t __at(0xc510) points;
volatile uint16_t __at(0xc512) elapsed;
volatile uint8_t __at(0xc514) chain;
volatile uint8_t __at(0xc515) flash;
volatile uint8_t __at(0xc516) draw_ly;
volatile uint8_t __at(0xc517) show_ly;
volatile uint8_t __at(0xc518) loop_time;
volatile uint8_t __at(0xc519) late;
volatile uint8_t __at(0xc51a) emitted;
volatile uint8_t __at(0xc51b) active;
volatile uint8_t __at(0xc51c) radius;
volatile uint8_t __at(0xc51d) aligned;
volatile int8_t __at(0xc51e) vx;
volatile int8_t __at(0xc51f) vy;
volatile uint16_t __at(0xc520) travel;
volatile uint8_t __at(0xc522) stage_mask;
volatile uint8_t __at(0xc523) record;
volatile uint16_t __at(0xc524) best[6];
volatile uint8_t __at(0xc530) pose[32];
volatile uint8_t __at(0xc560) shown_route;
volatile uint8_t __at(0xc561) shown_strip;
volatile uint8_t __at(0xc562) ridge_banks[4];
volatile uint8_t __at(0xc566) shown_art;
#ifdef RESCUE
volatile uint8_t __at(0xc567) hovering;
#endif
uint8_t __at(0xc600) pages[512];
static const uint8_t *course;
static uint8_t iobj,oldcount,used[18];
static uint8_t target_first,target_last,foreground;
static int16_t target_screen_x,target_screen_y;
static uint8_t target_extent;
#ifdef RESCUE
static uint8_t near_pilot;
#ifdef ATLAS
volatile uint8_t __at(0xc568) crew;
volatile uint8_t __at(0xc569) pilot;
volatile uint8_t __at(0xc56a) unlocked;
volatile uint8_t __at(0xc56b) save_ok;
volatile uint8_t __at(0xc56c) supplies;
volatile uint8_t __at(0xc56d) action_taken;
volatile uint8_t __at(0xc56e) mission_kind;
volatile uint8_t __at(0xc56f) hot_wins;
volatile uint8_t __at(0xc570) muted;
volatile uint8_t __at(0xc571) shown_palette;
volatile uint8_t __at(0xc572) guard_time;
volatile uint8_t __at(0xc573) guard_cool;
volatile uint8_t __at(0xc574) hazard_done;
volatile int8_t __at(0xc575) rock_x;
volatile uint8_t __at(0xc576) rock_h;
volatile uint8_t __at(0xc577) caches;
volatile uint8_t __at(0xc578) impacts;
volatile uint8_t __at(0xc579) guards;
volatile uint8_t __at(0xc57b) practice;
volatile uint8_t __at(0xc57c) restocking;
volatile uint8_t __at(0xc57d) failure_reason;
volatile uint8_t __at(0xc57e) fast_passes;
volatile uint8_t __at(0xc57f) last_fast;
volatile uint8_t __at(0xc5e1) site;
volatile uint16_t __at(0xc5e2) rescued_sites;
/* New scratch belongs to this flight. Never serialized. */
volatile uint8_t __at(0xc5e4) slack;
volatile uint8_t __at(0xc5e5) wing_hits;
volatile uint8_t __at(0xc5e6) threat;
volatile uint8_t __at(0xc5e7) spoiled;
volatile uint16_t __at(0xc5e8) festival;
volatile uint8_t __at(0xc5ea) twilight;
volatile uint8_t __at(0xc5eb) patrol;
volatile uint8_t __at(0xc5ec) precise;
volatile uint8_t __at(0xc5ed) early_call;
volatile uint8_t __at(0xc5ee) shown_patrol;
volatile uint8_t __at(0xc5f0) shown_relief;
static uint8_t ridge_rom;
static uint16_t ridge_start;
static uint8_t book_page,next_press,route_fault;
volatile uint8_t __at(0xc5f1) rocket_x;
#define WING 14
#define RUSH 15
uint8_t __at(0xcc00) chapter[256];
uint8_t __at(0xcd00) story[256];
static void save_campaign(void){CURRENT_BANK=1;atlas_save_campaign(ROUTES);}
static void read_campaign(void){CURRENT_BANK=1;atlas_read_campaign(ROUTES);}

#endif
#endif
static uint8_t object_swap[64];
static uint8_t keys,edge,previous,change,load,painted=255;
#ifdef ATLAS
uint8_t select_hold;
uint8_t first_drop;
#endif
static uint8_t frame_bank,frame_hi,frame_lo,horizon,eye;
static uint8_t valley_bank,valley_hi,valley_lo;
static int8_t look,camera_x;
static uint8_t draw_height;
static uint8_t row_height[2],row_night[2],row_residual[2];
static int16_t xprec,yprec;
static int8_t bend,target_bend;
static uint8_t prev_time,helping,guidance,logo_size;
static uint8_t planey,planex,window_top,completed;
static uint8_t strip,step,period,part_step;
static uint8_t custom,ridge_left,tower_x,landmarks,art_bank;
#ifndef ATLAS
#define ridge_rom (custom+8)
#define ridge_start 0x7800u
#endif
static uint8_t shadow_x[2],shadow_y[2];
static const uint8_t *strip_start;

/* HBlank writes two scroll registers. A single byte changes which 256-byte
 * page it sees. The lower sixteen lines show the stationary window. */
void raster(void) __naked {
    __asm
        push af
        push hl
        ldh a,(#0x44)
        inc a
        and #127
        ld l,a
        ld a,(_active)
        ld h,a
        ld a,(hl)
        ldh (#0x43),a
        set 7,l
        ld a,(hl)
        ldh (#0x42),a
        pop hl
        pop af
        reti
    __endasm;
}
ISR_VECTOR(VECTOR_STAT,raster)

static void dma(uint16_t from,uint16_t to,uint8_t blocks) {
    HDMA1_REG=from>>8;HDMA2_REG=(uint8_t)from;
    HDMA3_REG=(to>>8)&31;HDMA4_REG=(uint8_t)to;
    HDMA5_REG=blocks-1;
}
/* The sky map at row 22 shares the horizon and dictionary with row zero.
 * Changing route never stops the LCD clock. */
static void sky(void){
    ROM_BANK=2;VBK_REG=0;
    dma(0x5000,0x8800,128);dma(0x5800,0x9000,82);
    dma(0x5d20,0x9800,16);dma(0x5e20,0x9ac0,16);
    VBK_REG=1;
    dma(0x5f20,0x9800,16);dma(0x5f20,0x9ac0,16);
    VBK_REG=0;ROM_BANK=1;
}
static void palette(const uint8_t *inks) __naked {
    inks;
    __asm
        ld h,d
        ld l,e
        ld a,#0x80
        ldh (#0x68),a
        ld c,#0x69
        .rept 64
        ld a,(hl+)
        ldh (c),a
        .endm
        ret
    __endasm;
}

static void sunset(const uint8_t *inks) __naked {
    inks;
    __asm
        ld h,d
        ld l,e
        ld a,#0xa8
        ldh (#0x6a),a
        ld c,#0x6b
        .rept 24
        ld a,(hl+)
        ldh (c),a
        .endm
        ret
    __endasm;
}

#ifndef ATLAS
PANEL_LOCAL uint8_t glyph(char c){
    if(c>='A' && c<='Z')return FONT+c-'A'+1;
    if(c>='0' && c<='9')return FONT+(c=='0'?36:c-'0'+26);
    switch(c){
        case '/':return FONT+37;
        case '*':return FONT+38;
        case '<':return FONT+39;
        case '>':return FONT+40;
        case '@':return FONT+41;
        case '-':return FONT+42;
    }
    return FONT;
}
#endif
/* The cartridge title stays editable. Shape it on the console at boot,
 * leaving ten spare 8 x 16 cells in VRAM bank one for a slanted wordmark.
 * A long custom name uses two straight lines in the same space. */
static void wordmark(void){
#ifdef ATLAS
    static const uint8_t letters[]={23,9,14,4,0,1,20,12,1,19};
    logo_size=10;VBK_REG=1;ROM_BANK=2;
    for(uint8_t i=0;i<10;i++)dma(0x6800u+((uint16_t)letters[i]<<5),0x86c0u+((uint16_t)i<<5),2);
    VBK_REG=0;ROM_BANK=1;
#else
    uint8_t n=(uint8_t)strlen(TITLE),cut=(n+1)>>1;
    uint8_t buf[32],name[16],start[2]={0,cut},length[2]={cut,n-cut};
    /* Prefer a balanced word boundary whose two lines fit ten cells.
     * Long single words retain the character split. Center each line in
     * pixels, including half-cell offsets for odd length differences. */
    if(n>10){
        uint8_t best=255;
        for(uint8_t i=1;i<n-1;i++)if(TITLE[i]==' '){
            uint8_t right=n-i-1,delta=i>right?i-right:right-i;
            if(i<=10 && right<=10 && delta<best){
                best=delta;length[0]=i;length[1]=right;start[1]=i+1;
            }
        }
    }
    for(uint8_t i=0;i<=n;i++)name[i]=glyph(TITLE[i])-FONT;
    VBK_REG=1;ROM_BANK=2;
    logo_size=n<=10?n:(length[0]>length[1]?length[0]:length[1]);
    for(uint8_t i=0;i<logo_size;i++){
        if(n<=10){
            dma(0x6800u+((uint16_t)name[i]<<5),0x86c0u+((uint16_t)i<<5),2);
        }else{
            memset(buf,0,32);
            for(uint8_t j=0;j<2;j++){
                int8_t left=(int8_t)(i<<3)-(int8_t)((logo_size-length[j])<<2);
                uint16_t rows[8]={0,0,0,0,0,0,0,0};
                for(uint8_t y=0;y<7;y++){
                    for(int8_t x=-1;x<=8;x++){
                        int8_t px=left+x;
                        if(px>=0 && px<(length[j]<<3)){
                            uint8_t col=px&7;
                            if(col>=1 && col<=5 &&
                               (alphabet[name[start[j]+(px>>3)]][y] & (1u<<(5-col))))
                                rows[y]|=1u<<(8-x);
                        }
                    }
                }
                for(uint8_t y=0;y<8;y++){
                    uint8_t v=rows[y]>>1,at=(j<<4)+(y<<1);
                    uint8_t edge=rows[y]|(rows[y]>>2);
                    if(y)edge|=rows[y-1]>>1;
                    if(y<7)edge|=rows[y+1]>>1;
                    buf[at]=(edge&~v)|(y<4?v:0);buf[at+1]=v;
                }
            }
            set_sprite_data(108+(i<<1),2,buf);
        }
    }
    VBK_REG=0;ROM_BANK=1;
#endif
}
#ifndef ATLAS
PANEL_LOCAL void line(uint8_t at,const char *s){
    while(*s)HUD[at++]=glyph(*s++);
}
PANEL_LOCAL void center(uint8_t row,const char *s){
    line((row<<5)+((20-(uint8_t)strlen(s))>>1),s);
}
static void pair(uint8_t at,uint8_t n){
    HUD[at]=glyph('0'+n/10);
    HUD[at+1]=glyph('0'+n%10);
}
static void number(uint8_t at,uint16_t n){
    static const uint16_t places[]={10000,1000,100,10,1};
    for(uint8_t i=0;i<5;i++){
        uint16_t place=places[i];
        uint8_t digit=0;
        while(n>=place){n-=place;digit++;}
        HUD[at++]=glyph('0'+digit);
    }
}
#endif
#ifdef ATLAS
static void panel(void){
    window_top=screen==PLAY?128:104;
    /* All direct bank switches restore bank1 before panel rendering. */
    CURRENT_BANK=1;
    if(screen==PLAY)atlas_flight_panel(course,keys,guidance);
    else atlas_panel(helping,course,ROUTES);
    change=2;
}
#else
static void panel(void){
    window_top=screen==PLAY?128:screen==INTRO&&!helping?112:104;
#ifdef ATLAS
    if(screen==PLAY)memset(HUD,FONT,64);
#else
    memset(HUD,FONT,screen==PLAY?64:160);
#endif
#ifdef RESCUE
#ifdef ATLAS
    if(screen==PLAY && mission_kind!=1 && mission_kind!=2){
#else
    if(screen==INTRO && !helping){
        center(0,(const char *)course);
        if(ROUTES>1){line(0,"<");line(19,">");}
        if(stage_mask&(1<<route))HUD[1]=FONT+43;
        center(1,course[25]?"HOLD STEADY TO LIFT":"SAVE THE PILOTS");
        center(2,"B LIFT   A DELIVER");
        center(3,"START FLY   B HELP");
    }else if(screen==PLAY){
#endif
#ifndef ATLAS
        line(0,"SAFE");pair(5,gate>>1);line(7,"/");pair(8,goals>>1);
        line(12,"TRIES");HUD[18]=glyph('3'-missed);
#endif
        if(hovering){
            line(32,DELIVERY?"LOWERING":"WINCHING");
            /* Six stable cells show transfer progress at a glance. */
            for(uint8_t n=0;n<6;n++)
                HUD[42+n]=FONT+((uint16_t)hovering*6u>=(uint16_t)(n+1)*course[25]?44:45);
            line(49,DELIVERY?"A":"B");HUD[51]=FONT+43;
#ifdef ATLAS
            if(course[29] && hovering>=course[25]/2 && hovering<course[25]/2+course[125])line(49,"A B");
#endif
        }else{
        line(32,message==PASS?"ON BOARD":message==PERFECT?"SAVED":
             message==MISS?"MISSED":message==QUALIFY?"WRONG KEY":
             guidance==0?"GO RIGHT":guidance==1?"GO LEFT":
             guidance==2?"CLIMB":guidance==3?"DIVE":
             course[25] && phase<240?"LINED UP":DELIVERY?"AT BASE":"AT RAFT");
        if((keys&(J_A|J_B))==(DELIVERY?J_A:J_B)){
            line(42,DELIVERY?"A DELIVER":"B LIFT");
            HUD[51]=FONT+43;
        }else line(42,DELIVERY?"HOLD A":"HOLD B");
        }
    }
#ifndef ATLAS
    else if(screen==INTRO || screen==REST){
        center(0,screen==INTRO?(course[25]?"FOLLOW THE ARROW":"RESCUE FLIGHT"):"PAUSED");
        center(1,course[25]?"HOLD UNTIL COMPLETE":"FOLLOW THE ARROW");
        center(2,"DIVE TO RAFT HOLD B");
        center(3,"CLIMB TO H   HOLD A");
        center(4,screen==INTRO?"START FLY   B BACK":"START FLY   B EXIT");
    }else{
        center(0,screen==LOST?"OUT OF TRIES":completed?"ALL PILOTS SAFE":"CREW SAFE");
        line(32,"SAFE");pair(37,gate>>1);line(39,"/");pair(40,goals>>1);
        line(45,"*");number(47,points);
        line(67,"BEST");number(74,best[route]);
        center(3,screen==LOST?"A RETRY":completed?"A FLY AGAIN":"A NEXT");
        center(4,"B FOR ROUTES");
    }
#endif
#else
    if(screen==INTRO && !helping){
        center(0,(const char *)course);
        if(ROUTES>1){line(0,"<");line(19,">");}
        if(stage_mask&(1<<route))HUD[1]=FONT+43;
        line(35,"@");pair(37,need);line(40,"OF");pair(43,goals);line(46,"RINGS");
        center(2,"DPAD TO STEER");
        center(3,"A FLY     B HELP");
    }else if(screen==PLAY){
        if(rings>=need){line(0,"BONUS");pair(6,goals-gate);}
        else{line(0,"@");pair(2,rings);line(4,"/");pair(5,need);}
        line(9,"X");HUD[10]=glyph('0'+(chain?chain:1));
        line(13,"*");number(15,points);
        line(32,message==QUALIFY?"QUALIFIED":message==PASS?"GOT IT":
             message==PERFECT?"BULLSEYE":message==MISS?"MISSED":
             guidance==0?"BANK RIGHT":guidance==1?"BANK LEFT":
             guidance==2?"CLIMB":guidance==3?"DIVE":
             speed==6?"BOOST":speed==2?"BRAKE":gate?"LINED UP":"A FAST B SLOW");
        for(uint8_t n=0;n<6;n++)
            HUD[46+n]=FONT+(n<speed?44:45);
    }else if(screen==INTRO || screen==REST){
        center(0,screen==INTRO?"CHASE GOLD RINGS":"PAUSED");
        center(1,"UP CLIMB  DOWN DIVE");
        center(2,"A BOOST  B BRAKE");
        center(3,screen==INTRO?"FOLLOW THE ARROW":"START TO RESUME");
        center(4,screen==INTRO?"A FLY     B BACK":"B TO LEAVE");
    }else{
        center(0,screen==LOST?"TRY AGAIN":completed?"ALL ROUTES CLEAR":record?"NEW RECORD":"ROUTE CLEAR");
        line(32,"RINGS");pair(38,rings);line(40,"/");pair(41,goals);
        line(45,"*");number(47,points);
        line(67,"BEST");number(74,best[route]);
        center(3,screen==LOST?"A RETRY":completed?"A FLY AGAIN":"A NEXT");
        center(4,"B FOR ROUTES");
    }
#endif
#ifdef ATLAS
    if(screen==PLAY){
        line(0,"SAFE");pair(5,gate>>1);line(7,"/");pair(8,goals>>1);
        line(11,"K");HUD[12]=glyph('0'+supplies);line(14,"TRY");HUD[18]=glyph('3'-missed);
        if(message==5){memset(HUD+32,FONT,32);line(32,"SUPPLY USED");}
        if(mission_kind==1 || mission_kind==2 || mission_kind==5){
            memset(HUD,FONT,64);
            line(0,mission_kind==1?"PACKS":"VIEWS");pair(6,rings);line(8,"/");pair(9,goals);
            line(12,"K");HUD[13]=glyph('0'+supplies);line(15,"TRY");HUD[19]=glyph('3'-missed);
            line(32,action_taken?"CONFIRMED":message==6?"TOO SOON":message==7?"ALIGN FIRST":message==8?"TOO LATE":message==5?"KIT USED  RETRY":message==MISS?"MISSED  TRY AGAIN":!aligned?"ALIGN WITH BEACON":phase<180?"WAIT FOR CLOSE":phase<244?"TAP A NOW":"CIRCLE BACK");
        }else if(mission_kind==3 && (tick&127)>=64 && (tick&127)<112 && !hovering && !message){
            memset(HUD+32,FONT,32);line(32,(gate&2)?"GUST LEFT  B BRACE":"GUST RIGHT B BRACE");
        }
    }
    if(screen==PLAY && course[31]){
        if(message>=9 && message<=11){
            memset(HUD+32,FONT,32);line(32,message==9?"ROCK HIT KIT LOST":message==10?"GUARD HELD BONUS":"CACHE FOUND PLUS KIT");
        }else if(phase<160 && !hovering){
            memset(HUD+32,FONT,32);
            line(32,guard_time?"GUARD ACTIVE":guard_cool?"GUARD RECHARGING":phase>=72?"ROCK AHEAD A B GUARD":"A BOOST  B BRAKE");
        }
    }
    if(screen!=PLAY){
        window_top=104;
        /* Direct ROM writes elsewhere restore bank 1. Keep the SDK's bank
         * tracker in sync before its banked call/return trampoline. */
        CURRENT_BANK=1;
        atlas_panel(helping,course,ROUTES);
    }
#endif
    change=2;
}

#endif

/* Stream OAM directly. The byte pairs are already centered on each pose.
 * The offset and the final low byte are sufficient, even over a ROM page
 * boundary, since an entire pose occupies at most 64 bytes. */
static uint8_t center_x,center_y,attr_flip,last_byte;
static void cells(const uint8_t *p) __naked {
    p;
    __asm
        ld h,d
        ld l,e
        ld a,(_iobj)
        ld e,a
        ld d,#0xc0
        ld a,(_center_y)
        ld b,a
        ld a,(_center_x)
        ld c,a
100$:
        ld a,(hl+)
        add a,b
        ld (de),a
        ld a,(hl+)
        add a,c
        cp #168
        jr nc,101$
        or a
        jr z,101$
        inc e
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(_attr_flip)
        xor a,(hl)
        inc hl
        ld (de),a
        inc e
        jr 102$
101$:
        xor a
        ld (de),a
        inc hl
        inc hl
102$:
        ld a,(_last_byte)
        cp a,l
        jr nz,100$
        ld a,e
        ld (_iobj),a
        ret
    __endasm;
}
#ifdef ATLAS
/* Native sprite reservation. SDCC supplies the pose ID in A, x in E,
 * y at SP+2. The pose table lives at 0x6000 and has fewer than 128 IDs.
 * Allocate all touched 8-line bands atomically. A rejected crest or
 * landmark cannot take a slot away from the next signal. The C version
 * below is kept as the executable reference for the starter cartridge. */
static void stamp(uint8_t id,uint8_t x,uint8_t y) __naked {
    id;x;y;
    __asm
        ; Capture both coordinates and locate this pose in the fixed table.
        ld hl,#_center_x
        ld (hl),e
        ldhl sp,#2
        ld d,(hl)
        ld hl,#_center_y
        ld (hl),d
        add a,a
        ld l,a
        ld h,#0x60
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        ; C = widest row, B = half height, E = OAM bytes.
        ld a,(hl+)
        ld c,a
        ld a,(hl+)
        ld b,a
        ld a,(hl+)
        ld e,a
        ld a,(_iobj)
        add e
        cp #161
        jr nc,104$
        ld a,l
        add e
        ld (_last_byte),a
        ; Reject hidden poses and convert visible bounds to band numbers.
        ld a,d
        sub b
        ld e,a
        ld a,(_window_top)
        cp e
        jr c,104$
        jr z,104$
        ld a,d
        add b
        dec a
        cp #144
        jr nc,104$
        srl e
        srl e
        srl e
        swap a
        rlca
        and #31
        sub e
        jr c,104$
        inc a
        push hl
        ld b,a
        ld d,#0
        ld hl,#_used
        add hl,de
        ld d,b
100$:
        ld a,(hl+)
        add c
        cp #11
        jr nc,103$
        dec d
        jr nz,100$
101$:
        dec hl
        ld a,(hl)
        add c
        ld (hl),a
        dec b
        jr nz,101$
        pop de
        call _cells
        jr 104$
103$:
        pop hl
104$:
        pop hl
        inc sp
        jp (hl)
    __endasm;
}
#else
static uint8_t fit(uint8_t a,uint8_t b,uint8_t w){
    uint8_t *start=used+a,*end=used+b;
    for(uint8_t *p=start;p<=end;p++)if((uint8_t)(*p+w)>10)return 0;
    do{*start+=w;}while(++start<=end);
    return 1;
}
static void stamp(uint8_t id,uint8_t x,uint8_t y){
    const uint8_t *p=POSE[id];
    uint8_t w=*p++,half=*p++,bytes=*p++;
    if((uint8_t)(iobj+bytes)>160)return;
    uint8_t start=y-half,end=y+half-1;
    if(start>=window_top || end>=144 || !fit(start>>3,end>>3,w))return;
    center_x=x;center_y=y;
    last_byte=(uint8_t)((uint16_t)p+bytes);
    cells(p);
}
#endif
/* OAM allocation still protects the player and target. A near landmark
 * moves ahead of accepted distant objects only after its budget is known.
 * Three front-to-back landmarks need no general-purpose scene sorter. */
static void promote(uint8_t first,uint8_t before){
    uint8_t n=iobj-first;
    uint8_t *oam=(uint8_t *)shadow_OAM;
    memcpy(object_swap,oam+first,n);
    memmove(oam+before+n,oam+before,first-before);
    memcpy(oam+before,object_swap,n);
    if(target_first>=before){target_first+=n;target_last+=n;}
}
static int16_t project_x(int8_t x,uint8_t scale){
    return 80-look+(((x-camera_x+look)*scale+32)>>6);
}
static int16_t project_y(uint8_t height,uint8_t scale){
    return horizon+(((eye-height)*scale+32)>>6);
}
#ifdef RESCUE
/* Rescue approach. Each pair is one low airlift and one high delivery.
 * Keep the marker in the same projected space as the aircraft. */
static void beacon(void){
    uint8_t scale=MULTIPLIER[340u-phase];
    uint8_t step=scale<19?0:scale<24?1:scale<31?2:scale<44?3:4;
    near_pilot=scale>=31 && (screen==INTRO || !(DELIVERY));
    target_screen_x=project_x(screen==INTRO?0:target_x,scale);
    target_screen_y=project_y(screen==INTRO?23:target_h,scale);target_extent=16;
    if(course[25] && screen!=INTRO)target_screen_y+=12;
#ifdef ATLAS
    if(mission_kind==5 && screen!=INTRO){
        near_pilot=0;
        if(DELIVERY){
            stamp(48,target_screen_x,target_screen_y+6);
            if(!action_taken){attr_flip=65;stamp(7+((tick>>3)&1),target_screen_x,target_screen_y-5);attr_flip=0;}
            else stamp(19,target_screen_x,target_screen_y);
        }else{
            stamp(19,target_screen_x-5,target_screen_y+3);
            stamp(19,target_screen_x+3,target_screen_y+3);
            stamp(15,target_screen_x,target_screen_y-10);
        }
        return;
    }
    if((mission_kind==2 || mission_kind==4) && screen!=INTRO){
        near_pilot=0;target_extent=24;
        stamp(12,target_screen_x-(scale>30?18:8),target_screen_y);
        stamp(13,target_screen_x+(scale>30?18:8),target_screen_y);
        stamp(17+(scale>30),target_screen_x,target_screen_y);
        if(mission_kind==2 && aligned && phase>=180 && phase<244){
            stamp(15,target_screen_x,target_screen_y-14);
        }
        return;
    }
    if(mission_kind==1)near_pilot=0;
    if(route==30 && screen==PLAY && action_taken){
        uint8_t d=6+((phase-172)>>2);
        stamp(17,target_screen_x-d,target_screen_y-d);
        stamp(17,target_screen_x+d,target_screen_y-d);
        stamp(18,target_screen_x,target_screen_y-d-5);
    }
#endif
    if(screen==INTRO)stamp(20+step,target_screen_x,target_screen_y);
    else if((DELIVERY) && scale>=28 && scale<37)stamp(30,target_screen_x,target_screen_y);
    else stamp((DELIVERY?25:20)+step,target_screen_x,target_screen_y);
#ifdef ATLAS
    if(course[127] && !DELIVERY && scale>=24)
        stamp(19,target_screen_x-((tick>>3)&3),target_screen_y+(scale>>2));
#endif
}
#else
static void ring(uint8_t i,uint16_t z,uint8_t fx){
    const uint8_t *p=GATE(i);
    uint8_t scale=MULTIPLIER[z];
    uint8_t size=((uint16_t)(radius+4)*scale+32)>>6;
    if(size<4)size=4;
    if(size>20)size=20;
    attr_flip=fx;
    target_screen_x=project_x((int8_t)p[0],scale);
    target_screen_y=project_y(p[1],scale);target_extent=size<=8?8:size<=16?16:size;
    stamp(size>16?27+size:16+size,target_screen_x,target_screen_y);
    attr_flip=0;
}
#endif
static void monument(uint16_t z,uint8_t side){
    uint8_t k=MULTIPLIER[z],v=k<17?0:k<22?1:k<28?2:k<35?3:k<41?4:k<47?5:k<52?6:k<59?7:8;
    int8_t world=tower_x+(side&4)+(side&2?9:0);
    int16_t x=project_x(side&1?world:-world,k);
    if(x < -16 || x>=176)return;
#ifdef RESCUE
    /* Moor watchtowers to the bank. Keep air traffic clear of the winch. */
    int16_t y=project_y(25,k);
#else
    int16_t y=project_y(58+(side&2?7:0),k);
#endif
    uint8_t before=iobj;
    if(art_bank && !load && (landmarks==1 || (side&2)))
        stamp(k<18?50:k<26?51:k<36?52:k<48?53:54,x,y);
#ifdef RESCUE
    else stamp(33+v,x,y);
#else
    else stamp(33+v,x,y+(screen==INTRO?10:0));
    if(iobj>before && z<308 && screen==PLAY){
        uint8_t ix=z>=180;
        int16_t ground=project_y(0,k);
        if(ground<128){
            shadow_x[ix]=(uint8_t)x-(k>>3);
            shadow_y[ix]=(uint8_t)ground-1;
        }
    }
#endif
    if(screen==PLAY && course[24]==1 && iobj>before){
        uint8_t n=iobj-before;
        uint8_t extent=v?(v<4?16:v<7?24:32):8;
        uint8_t horizontal=(extent>>1)+target_extent,vertical=extent+target_extent;
        /* Screen clipping bounds each difference below 200. Unsigned
         * interval tests avoid four signed 16-bit comparisons per tower. */
        uint8_t dx=(uint8_t)x-planex+27,dy=(uint8_t)y-planey+extent+7;
        uint8_t tx=(uint8_t)x-(uint8_t)target_screen_x+horizontal-1;
        uint8_t ty=(uint8_t)y-(uint8_t)target_screen_y+vertical-1;
        if(z<84 && dx<55 && dy<(uint8_t)((extent<<1)+28)){
            promote(before,foreground);foreground+=n;
        }else if(z<340u-phase && target_last>target_first && tx<(uint8_t)((horizontal<<1)-1) && ty<(uint8_t)((vertical<<1)-1)){
            promote(before,target_first);
        }
    }
}
#ifdef RESCUE
static void delivery_pier(void){
#ifdef ATLAS
    if(mission_kind==2 || mission_kind==4 || mission_kind==5)return;
#endif
    if(screen!=PLAY || !(DELIVERY))return;
    uint8_t k=MULTIPLIER[340u-phase];
    if(k<28)return;
    int16_t ground=project_y(0,k);
    int16_t top=target_screen_y+(k<31?6:k<44?10:14);
    if(target_screen_x<8 || target_screen_x>151 || top<8)return;
    if(ground>window_top-8)ground=window_top-8;
    if(ground<=top || ground<16)return;
    /* Anchor the bottom to water even for gaps shorter than one cell.
     * The already allocated H roof masks the upper overlap. */
    uint8_t width=2;
    for(uint8_t row=(ground-16)>>3;row<=ground>>3;row++){
        if(used[row]>=10)return;
        if(used[row]>=9)width=1;
    }
    stamp(width==2?48:49,target_screen_x,ground-8);
}
#endif
#ifdef ATLAS
/* Obstacles cross the aircraft before the objective. Caches are optional. */
static void hazard_objects(void){
    if(screen!=PLAY || !course[31] || phase<24 || phase>=176 || hazard_done)return;
    uint8_t k=MULTIPLIER[228u-phase];
    int16_t x=project_x(rock_x,k),y=project_y(rock_h,k);
    /* A bright fissure separates the falling rock from harmless piers.
     * Active volcanoes leave a small lick of flame above the rock. */
    stamp(58,x,y);
    if(course[31]>=2){attr_flip=65;stamp(7+((tick>>2)&1),x,y-10);attr_flip=0;}
    int8_t cache_x=rock_x>=0?-32:32;
    stamp(17+((tick>>3)&1),project_x(cache_x,k),project_y(14,k));
}
#endif
static void guidance_mark(void){
    if(screen==PLAY && guidance<4){
        uint8_t cue=guidance;
        stamp(12+cue,planex+(cue==0?18:cue==1?-18:0),planey+(cue<2?0:cue==3?14:-14));
    }
}
#ifdef ATLAS
/* Keep the ending inside the playable world. Four escorts fall into formation
 * as the pilot crosses the inlet. One rocket is enough to fill the skyline
 * and leaves OAM available for the boats, the pilot and distant landmarks. */
static void parade(void){
    uint8_t spread=festival<56?56-festival:0;
    uint8_t y=44+(planey>>3);
    uint8_t gap=21+spread;
    stamp(56,planex-gap,y+((tick>>4)&1));
    stamp(56,planex+gap,y+((tick>>4)&1));
    if(festival>24){
        gap=42+spread;
        stamp(56,planex-gap,y-12+((tick>>4)&1));
        stamp(56,planex+gap,y-12+((tick>>4)&1));
    }
    uint8_t t=tick&63;
    uint8_t x=(tick&64)?(tick&128?121:96):(tick&128?58:33);
    if(rocket_x){x=rocket_x;if(t==58)rocket_x=0;}
    y=30;
    attr_flip=(tick&128)?1:6;
    if(t<16){
        stamp(18,x,75-3*t);
        if(t>3)stamp(17,x,84-3*t);
    }else if(t<58){
        uint8_t d=3+((t-16)>>1),r=d-(d>>2);
        uint8_t dot=t>40?18:17;
        if(t>40)y+=(t-40)>>1;
        stamp(dot,x-d,y);stamp(dot,x+d,y);
        stamp(dot,x,y-d);stamp(dot,x,y+d);
        attr_flip=0;
        stamp(dot,x-r,y-r);stamp(dot,x+r,y-r);
        stamp(dot,x-r,y+r);stamp(dot,x+r,y+r);
    }
    attr_flip=0;
}
#endif
static void objects(void){
    memset(used,0,sizeof(used));
    iobj=0;target_first=target_last=foreground=0;
#ifdef RESCUE
    near_pilot=0;
#endif
    if(screen==INTRO){
        used[0]=used[1]=used[2]=logo_size;
        uint8_t left=88-4*logo_size;
        volatile uint8_t *letters=(volatile uint8_t *)&shadow_OAM[0];
        for(uint8_t i=0;i<logo_size;i++){
            *letters++=19;*letters++=left;*letters++=108+(i<<1);*letters++=11;
            left+=8;iobj+=4;
        }
    }
    if(course[24]==1)guidance_mark();
    foreground=iobj;
    uint8_t jet=roll>7 || roll< -7?2:roll?1:vy>2?3:vy< -2?4:0;
    stamp(roll<0 && (jet==1 || jet==2)?41+jet:jet,planex,planey);
    #ifdef ATLAS
    hazard_objects();
    if(guard_time && phase>=24){stamp(17,planex-20,planey);stamp(17,planex+20,planey);}
#endif
    target_first=iobj;
#ifdef RESCUE
    if(screen<=REST)beacon();
#else
    if((screen==PLAY || screen==REST) && gate<goals)ring(gate,340u-phase,0);
    if(screen==INTRO){
        uint8_t scale=MULTIPLIER[340u-phase],r=(19u*scale+32)>>6;
        stamp(r>16?27+r:16+r,project_x(0,scale),project_y(39,scale));
    }
#endif
    target_last=iobj;
#ifdef RESCUE
    if(hovering){
        /* A single moving load connects the landing marker to the craft.
         * Draw it before scenery so the lift owns its scanline budget. */
        uint8_t progress=DELIVERY?hovering:course[25]-hovering;
        int16_t x=planex+((target_screen_x-planex)*progress)/course[25];
        int16_t y=planey+((target_screen_y-planey)*progress)/course[25];
        stamp(31+((tick>>3)&1),x,y);
#ifdef ATLAS
        if(y>planey+13){
            stamp(57,(x+planex)>>1,planey+12);
            if(y>planey+23)stamp(57,x,y-8);
        }
#endif
    }
#ifdef ATLAS
    else if(screen==PLAY && (mission_kind==0 || mission_kind==3 || mission_kind==5) && (gate&1)){
        stamp(mission_kind==5?19:31+((tick>>4)&1),planex-roll/2,planey+13);
    }
#endif
    else if(near_pilot){
        stamp(31+((tick>>3)&1),target_screen_x,target_screen_y);
    }
#endif
    if(course[24]!=1)guidance_mark();
#ifdef ATLAS
    /* People stay at the destination after a rescue. These use the native
     * passenger art and are allocated after the craft and active target. */
    if(screen==WON || (screen==INTRO && restocking)){
        uint8_t bob=(tick>>4)&1;
        stamp(31+bob,24,80+bob);stamp(32-bob,136,81-bob);
        if(screen==WON && (!completed || festival>=4)){
            stamp(20,24,86+bob);stamp(20,136,87-bob);
            if(completed)parade();
        }
    }
#endif
#ifdef RESCUE
    if(!hovering)
#endif
    stamp(5+(speed>=5?2:0)+((tick>>1)&1),planex,planey+13);
    stamp(9+(altitude>36?2:altitude>22?1:0),planex+2,(int16_t)horizon+eye-1);
#ifdef ATLAS
    if(screen==PLAY && mission_kind==4 && tide>=32){
        /* The center and each curl fit independently. Nearby spray
         * must never evict the player's plane or the next channel. */
        uint8_t wx=planex+((tick>>2)&3),wy=137-(tide>>2);
        stamp(55,wx,wy);
        if(tide>=54){
            stamp(59,wx-24,wy-2+((tick>>2)&3));
            stamp(59,wx+24,wy+1-((tick>>2)&3));
        }
    }
    /* The escort flies above our wing, clear of the target and cues.
     * Its charge can break one rock on a committed A approach. */
    if(screen==PLAY && !hovering && chain==2)
        stamp(56,planex-29-(roll>>2),planey-23+((tick>>3)&3));
#endif
    shadow_y[0]=shadow_y[1]=0;
    uint16_t z=179u-(uint8_t)(travel&127);
    uint8_t which=(uint8_t)(travel>>7);
    if(tower_x
#ifdef ATLAS
       && screen!=INTRO
#endif
    ){
#ifdef ATLAS
        if(!course[31] || phase<24 || phase>=176){
#endif
        monument(z,which);
        monument(z+128u,which+1);
#ifdef ATLAS
        }
#endif
        monument(z+256u,which+2);
    }
#ifndef RESCUE
    if(screen==PLAY && gate+1<goals && phase>=138)ring(gate+1,596u-phase,7);
#endif
    if(screen==PLAY && flash>10 && message!=MISS
#ifdef ATLAS
       && message!=9
#endif
#ifdef RESCUE
       && message!=QUALIFY
#endif
    ){
        uint8_t d=29-flash;
#ifdef ATLAS
        if(message==WING){
            stamp(56,planex+(d<<1),planey-d-5);
            stamp(56,planex-(d<<1),planey-d-5);
        }
        if(flash>26)d=3;
#endif
        attr_flip=1;
        stamp(17+(flash<18),planex-(d<<1),planey-d);
        stamp(17+(flash<18),planex+(d<<1),planey-d);
        stamp(18+(flash<18),planex-d,planey+d);
        stamp(18+(flash<18),planex+d,planey+d);
        attr_flip=0;
    }
#ifdef RESCUE
    delivery_pier();
#endif
    if(shadow_y[0])stamp(49,shadow_x[0],shadow_y[0]);
    if(shadow_y[1])stamp(48,shadow_x[1],shadow_y[1]);
    for(uint8_t j=(iobj>>2);j<oldcount;j++)move_sprite(j,0,0);
    emitted=oldcount=iobj>>2;
}

#ifdef ATLAS
/* Chapter pages are aligned and exactly256bytes. Copy sixteen bytes per
 * loop, avoiding a16-bit length test and destination carry for every byte. */
static void copy_chapter(void) __naked {
    __asm
        ld a,(_book_page)
        add a,a
        add a,#0x40
        ld h,a
        ld l,#0
        ld de,#0xcc00
        ld b,#16
150$:
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        dec b
        jr nz,150$
        ret
    __endasm;
}
#endif
static void prepare(void){
#ifdef ATLAS
    /* The patrol board occupies nine 512-byte pages after the dusk
     * palettes, with separate art and optional new raster geometry. */
    book_page=patrol?patrol+3:route;
    ROM_BANK=patrol?61:60;
    copy_chapter();
    memcpy(story,(const void *)(0x4100u+((uint16_t)book_page<<9)),63);
    memcpy(story+84,(const void *)(0x4154u+((uint16_t)book_page<<9)),63);
    ROM_BANK=1;course=chapter;mission_kind=course[27];action_taken=hot_wins=precise=early_call=0;
    if(patrol)route=course[119];
    /* The clear badge belongs to Willow Relay itself. A pilot can skip
     * the supply fork and come back for this lesson much later. */
    first_drop=!patrol && route==2 && !(atlas_flags[2]&1);
    guard_time=guard_cool=hazard_done=caches=impacts=guards=failure_reason=fast_passes=last_fast=0;
    tide=mission_kind==4?54:24;surge=rocket_x=0;festival=0;select_hold=slack=wing_hits=threat=spoiled=route_fault=next_press=0;
    site=0;rescued_sites=0;
    CURRENT_BANK=1;atlas_relief(chapter);
#else
    course=(const uint8_t *)(0x4100u+((uint16_t)route<<8));
#endif
    custom=course[21];tower_x=custom?course[22]:70;
#ifdef ATLAS
    terrain_base=course[126]?course[126]:custom;
    /* Residency is resolved just once, before the first transfer. The
     * packed art bank holds complete aligned DMA sheets, never deltas. */
    if(custom&128){
        ridge_rom=62;ridge_start=0x4000u+((uint16_t)(custom&127)*0x600u);
    }else{ridge_rom=custom+8;ridge_start=0x7800u;}
#endif
    landmarks=course[23];
    art_bank=screen!=INTRO && landmarks?custom:0;
    change=1;load=(custom?custom:course[19])!=painted;
#ifdef ATLAS
    if(course[30]!=shown_palette || twilight)load=1;
#endif
    goals=course[16];need=course[17];speed=course[18];radius=course[20];
    target_x=(int8_t)course[32];target_h=course[33];
    bend=0;target_bend=(int8_t)course[34];
    tick=gate=rings=missed=message=chain=flash=elapsed=points=record=completed=0;
    lane=xprec=roll=vx=vy=0;phase=0;
#ifdef ATLAS
    /* All nine wings earn an escort on story takeoffs. Patrol still
     * starts unassisted, so every medal remains repeatable on equal terms. */
    if(!patrol && screen==PLAY && atlas_best[31]==0xbbffu)chain=2;
#endif
#ifdef RESCUE
    hovering=0;
#endif
    altitude=screen==INTRO?39:26;yprec=(uint16_t)altitude<<3;
    travel=0;aligned=1;guidance=4;helping=0;
    if(custom){
        strip_start=(const uint8_t *)0x7e00;
        step=course[18];period=160;
    }else{
        strip_start=MAP_OFFSETS+(course[19]==0?0:course[19]==1?576u:1056u);
        step=3+course[19];period=course[19]==0?192:160;
    }
    strip=part_step=0;
    tune(course+128);
}
static int8_t adjust(int8_t value,int8_t want){
    if(value<want)return value+3>want?want:value+3;
    if(value>want)return value-3<want?want:value-3;
    return value;
}
static void steer(void){
#ifdef ATLAS
    uint8_t carried=(mission_kind==0 || mission_kind==3 || mission_kind==5) && (gate&1);
    int8_t lateral=carried?10:12,vertical=carried?8:9;
    vx=adjust(vx,keys&J_LEFT?-lateral:keys&J_RIGHT?lateral:0);
    vy=adjust(vy,keys&J_UP?vertical:keys&J_DOWN?-vertical:0);
#else
    vx=adjust(vx,keys&J_LEFT?-12:keys&J_RIGHT?12:0);
    vy=adjust(vy,keys&J_UP?9:keys&J_DOWN?-9:0);
#endif
    xprec+=vx;yprec+=vy;
    if(xprec< -XMAX*8){xprec=-XMAX*8;vx=0;}
    if(xprec>XMAX*8){xprec=XMAX*8;vx=0;}
    if(yprec<YMIN*8){yprec=YMIN*8;vy=0;}
    if(yprec>YMAX*8){yprec=YMAX*8;vy=0;}
    lane=(xprec+4)>>3;altitude=(yprec+4)>>3;
    roll=adjust(roll,vx);
}
static void proximity(void){
    int16_t dx=target_x-lane,dy=target_h-altitude;
    uint16_t squared=dx*dx+dy*dy;
    aligned=squared<=36?2:squared<=radius*radius?1:0;
#ifdef RESCUE
    /* A wide beginner radius must still require a dive and a climb. */
#ifdef ATLAS
    if(mission_kind!=2 && mission_kind!=4)
#endif
    if((DELIVERY)?altitude<26:altitude>18)aligned=0;
#endif
    uint8_t next=aligned?4:(dx<0?-dx:dx)>(dy<0?-dy:dy)?(dx<0?1:0):(dy<0?3:2);
    if(next!=guidance)change=1;
    guidance=next;
}
static void check_gate(void){
    change=1;flash=26;
#ifdef RESCUE
    uint8_t delivering=DELIVERY;
    if(
#ifdef ATLAS
       (mission_kind==4)?!aligned:(mission_kind==1 || mission_kind==2 || mission_kind==5)?!action_taken:
#endif
       (!aligned || (keys&(J_A|J_B))!=(delivering?J_A:J_B)
       || (course[25] && hovering<course[25]))){
        /* A missed landing keeps the passenger on board. Circle back to
         * this same beacon until the pilot succeeds or runs out of tries. */
        message=aligned && (keys&(J_A|J_B))!=(delivering?J_A:J_B)?QUALIFY:MISS;effect(BUZZ);
#ifdef ATLAS
        failure_reason=!aligned?1:(mission_kind==1 || mission_kind==2 || mission_kind==5)?4:(keys&(J_A|J_B))!=(delivering?J_A:J_B)?2:3;
        chain=0;spoiled=route_fault=1;
        if(patrol==7){failure_reason=10;screen=LOST;return;}
        if(supplies && !patrol){--supplies;message=5;return;}
#endif
        if(++missed>=3)screen=LOST;
        return;
    }
#ifdef ATLAS
    action_taken=0;
    if(mission_kind==1 && !patrol && supplies<3)++supplies;
    if(patrol==3 && !(gate&1)){
        if(site+1!=course[121+(gate>>1)]){
            failure_reason=9;screen=LOST;effect(BUZZ);return;
        }
        ++precise;
    }
    /* Two clean approaches call the Tern patrol. Keep them flying for
     * a line bonus or commit to A at the next rock to break through. */
    if(!spoiled){
        if(chain<2)++chain;
        else points+=75;
    }
    spoiled=0;
#endif
    ++rings;
#ifdef ATLAS
    if(ORDERED_RESCUE && !(gate&1))rescued_sites|=1u<<site;
#endif
    points+=(delivering?200u:50u)+(aligned==2?25u:0u);
    message=delivering?PERFECT:PASS;
#ifdef ATLAS
    if(chain==2 && gate==1)effect(FLOCK_CUE);
    else
#endif
    effect(delivering?PICKUP:LIFT);
#else
    if(aligned){
        ++rings;if(chain<9)++chain;
        points+=(50u+(uint16_t)speed*5u+(aligned==2?30u:0u))*chain;
        message=rings==need?QUALIFY:aligned==2?PERFECT:PASS;
        effect(rings==need?PICKUP:PING);
    }else{
        ++missed;chain=0;message=MISS;
        effect(BUZZ);
    }
#endif
#ifdef ATLAS
    hazard_done=0;
#endif
    ++gate;
    if(gate>=goals){
        if(rings<need)screen=LOST;
        else{
            screen=WON;
#ifdef ATLAS
            if(patrol){
                CURRENT_BANK=1;
                uint8_t outcome=atlas_patrol_award(course);
                if(!outcome){failure_reason=8;screen=LOST;return;}
                completed=outcome==2;
                if(completed)tick=0;
                if(crew)pilot^=1;
                save_campaign();atlas_records_begin();
                return;
            }
            if(stage_mask<route+1)stage_mask=route+1;
#else
            stage_mask|=(1<<route);
            completed=stage_mask==((1<<ROUTES)-1);
            if(points>best[route]){best[route]=points;record=1;}
#endif
#ifdef ATLAS
            if(route+1<ROUTES && route+1>unlocked)unlocked=route+1;
            if(course[28] && route+2<ROUTES && route+2>unlocked)unlocked=route+2;
            if(crew)pilot^=1;
            save_campaign();
            CURRENT_BANK=1;atlas_record_clear(route,points,!route_fault && !impacts && !restocking,caches!=0);
            completed=practice==2?atlas_clean==31:route==ROUTES-1;
            if(completed)tick=0;
            atlas_records_begin();
#endif
        }
    }else{
#ifdef ATLAS
        if(ORDERED_RESCUE && !(gate&1)){
            site=0;while(rescued_sites&(1u<<site))++site;
        }
#endif
        const uint8_t *p=GATE(gate);
        target_x=(int8_t)p[0];target_h=p[1];
        bend=target_bend;target_bend=(int8_t)p[2];
        proximity();
    }
}
static void advance(uint8_t amount){
    travel+=amount;
    part_step+=amount;
    while(part_step>=step){
        part_step-=step;
        if(++strip==period)strip=0;
    }
}
#ifdef ATLAS

#endif
#ifdef ATLAS
static void choose_site(void){
    if(!ORDERED_RESCUE || route<3 || (gate&1) || phase>=96)return;
        uint8_t before_site=site;
        do{if(++site>=goals/2)site=0;}while((rescued_sites&(1u<<site)) && site!=before_site);
        const uint8_t *p=GATE(gate);
        target_x=(int8_t)p[0];target_h=p[1];target_bend=(int8_t)p[2];
        change=1;effect(CLICK);
}
#endif
static void move(void){
#ifdef ATLAS
    /* A new result press can arrive while the backup is still being
     * committed. Never treat a held rescue button as a fresh request. */
    if(screen==WON){
        if(atlas_record_busy && !next_press)
            next_press=edge&(J_START|J_A|J_B|(course[28] && practice!=2?J_RIGHT:0));
        if(!atlas_record_busy && next_press){edge=next_press;next_press=0;}
    }
    /* Only menu edges enter the board. Flight controls and the link
     * pilot/engineer contract never depend on extra button combinations. */
    if(edge && (screen==INTRO || (screen>=WON && !atlas_record_busy))){
        /* The atlas can queue just the original missions that still
         * need a clean pass. A from the result card advances the hunt.
         * Kit-assisted finishes keep the route on the list. */
        uint8_t op;
        if(!patrol && ((screen==INTRO && helping==2 && stage_mask==31 && atlas_clean<31 && (edge&J_B)) ||
                       (screen==WON && practice==2 && (edge&(J_A|J_START))))){
            if(atlas_clean==31){practice=0;op=2;}
            else{
                do{if(++route==31)route=0;}while(atlas_flags[route]&2);
                practice=2;op=1;
            }
        }else if(!patrol && screen==WON && practice==2 && (edge&J_DOWN)){
            op=0;if(!completed){practice=0;op=2;}
        }else{CURRENT_BANK=1;op=atlas_patrol_menu(edge,helping);}
        if(op){
            if(op!=3){
                screen=INTRO;prepare();if(op==2)helping=2;effect(CLICK);
            }
            return;
        }
    }
#endif
    if(screen==INTRO){
#ifdef ATLAS
        if(edge&J_SELECT){crew^=1;change=1;effect(CLICK);}
        if((edge&J_UP) && save_ok && (atlas_flags[route]&1) && (restocking || mission_kind==0 || mission_kind==3 || mission_kind==5)){practice=!practice;prepare();effect(CLICK);}
        if(edge&J_B){helping=helping==1?0:1;change=1;effect(CLICK);}
        if(edge&J_DOWN){helping=helping==2?0:2;change=1;effect(CLICK);}
        if((!helping || helping==2) && (edge&(J_LEFT|J_RIGHT))){
            route=(route+(edge&J_LEFT?unlocked:1))%(unlocked+1);practice=0;
            uint8_t keep_chart=helping==2;
            prepare();if(keep_chart)helping=2;effect(CLICK);
#else
        if(edge&J_B){helping^=1;change=1;effect(CLICK);}
        if(!helping && (edge&(J_LEFT|J_RIGHT))){
            route=(route+(edge&J_LEFT?ROUTES-1:1))%ROUTES;
            prepare();effect(CLICK);
#endif
        }
        /* The arriving pilot accepts a shared flight. Engineer A cannot
         * accidentally bypass the handheld handoff or briefing. */
        if(edge&(
#ifdef ATLAS
            crew?J_START:
#endif
            (J_A|J_START))){screen=PLAY;prepare();proximity();effect(START_CUE);return;}
        ++tick;advance(step);phase+=step;
        roll=tick<128?(tick>>3)-8:23-(tick>>3);
        return;
    }
    if(screen==REST){
#ifdef ATLAS
        if(edge&J_SELECT)choose_site();
        if(edge&J_A){muted^=1;change=1;}
#endif
        if(edge&J_START){screen=PLAY;change=1;}
        else if(edge&J_B){screen=INTRO;prepare();}
        return;
    }
    if(screen>=WON){
#ifdef ATLAS
        if(screen==WON && (atlas_record_busy || (!(edge&(J_A|J_B|J_START)) && (completed || !(edge&J_RIGHT))))){
            ++tick;
            advance(completed?3:1);
            if(completed){
                /* Fire a salute above the plane you are steering. */
                if(edge&J_SELECT){
                    rocket_x=planex;tick=(tick+64)&192;effect(FLOCK_CUE);
                }
                steer();
                if(yprec<24*8){yprec=24*8;altitude=24;vy=0;}
                if(festival<480){
                    ++festival;
                    if(festival==193 || festival==385)change=1;
                }
            }
        }
        if(atlas_record_busy){CURRENT_BANK=1;atlas_records_step();if(!atlas_record_busy)change=1;return;}
        if(screen==WON && practice!=2 && course[28] && (edge&J_RIGHT)){route+=2;practice=0;screen=INTRO;prepare();return;}
#endif
        if(edge&J_B){screen=INTRO;prepare();}
        else if(edge&(J_A|J_START)){
#ifdef ATLAS
            if(screen==WON){
                route=(route+1)%ROUTES;practice=0;
                if(crew || !route || !(edge&J_START)){screen=INTRO;prepare();return;}
                /* Solo Start takes the next flight directly. A preserves the briefing. */
            }
#else
            if(screen==WON)route=(route+1)%ROUTES;
#endif
            screen=PLAY;prepare();proximity();effect(START_CUE);
        }
        return;
    }
    if(edge&J_START){
#ifdef ATLAS
        select_hold=0;
#endif
        screen=REST;change=1;return;}
    ++tick;++elapsed;
#ifdef ATLAS
    /* Tap selects a raft on release. Holding Select locks approach depth
       but leaves the D-pad live. The escape wave cannot be frozen. */
    if(keys&J_SELECT){
        if(select_hold<10 && ++select_hold==10)change=1;
    }else if(select_hold){
        if(select_hold<10)choose_site();
        select_hold=0;change=1;
    }
#endif
    if(flash && !--flash){message=0;change=1;}
#ifdef ATLAS
    if(mission_kind==3 && !hovering && altitude>26 && (tick&127)>=80 && (tick&127)<112 && !(keys&J_B))
        xprec+=(gate&2)?-4:4;
#endif
    steer();
#ifdef ATLAS
    /* A slow triangle wave is visible on the native beacon. The pilot must
     * match the drifting ferry throughout the lift; delivery pads stay put. */
    if(course[127] && !(gate&1)){
        uint8_t drift=(tick>>(course[127]==2?2:1))&63;
        int8_t offset=(drift<32?drift:63-drift)-16;
        target_x=(int8_t)GATE(gate)[0]+offset;
    }
#endif
    proximity();
#ifdef ATLAS
    if(select_hold==10 && mission_kind!=4 && !hovering){
        speed=1;return;
    }
    if(course[31]){CURRENT_BANK=1;change|=atlas_obstacle(course,keys,edge);}
    if(screen==LOST)return;
    /* On the first falling rock the pilot can practice the chord or
     * bank clear. The water keeps running. Later rocks never wait. */
    if(route==13 && !gate && !(atlas_flags[13]&1) && phase>=114 && phase<140 && threat && !guard_time)goto glide;
    if(!action_taken && (mission_kind==1 || mission_kind==2 || mission_kind==5) && (edge&(mission_kind==5 && !DELIVERY?J_B:J_A)) && !(keys&(mission_kind==5 && !DELIVERY?J_A:J_B))){
        /* Four braking frames of input lead absorb the cue's LCD delay. */
        if(aligned && phase>=172 && phase<244){
            if(patrol==2){early_call=phase<216;if(early_call)++precise;}
            action_taken=1;message=0;flash=18;effect(mission_kind==5?(DELIVERY?DROP:LIFT):mission_kind==1?LIFT:PING);}
        else{message=!aligned?7:phase<180?6:8;flash=20;effect(CLICK);}
        change=1;
    }
    if((mission_kind==1 || mission_kind==2 || mission_kind==5) && ((phase>=174 && phase<186) || (phase>=244 && phase<250)))change=1;
    if(mission_kind==3 && !(tick&15))change=1;
    if(mission_kind==3 && (tick&127)==(atlas_flags[22]&1?48:64) && !hovering)effect(ALERT);
#endif
#ifdef RESCUE
    uint8_t goal=keys&J_B?2:
#ifdef ATLAS
        course[31] && (phase<160 || mission_kind==4) && (keys&J_A)?6:
#endif
        course[18];
#else
    uint8_t goal=keys&J_B?2:keys&J_A?6:course[18];
#endif
    if(speed!=goal && !(tick&3)){
        change=1;speed+=speed<goal?1:-1;
        if(speed==6 && !cue)effect(BOOST);
        else if(speed==2)effect(DROP);
    }
#ifdef ATLAS
    if(mission_kind==4){
        CURRENT_BANK=1;atlas_escape_tick();if(!(tick&7))change=1;
        if(tide>=72 && !(tick&31))effect(ALERT);
        if(screen==LOST){effect(HURT);return;}
    }
#endif
#ifdef RESCUE
#ifdef ATLAS
    /* The first rescue teaches positioning and the two-button transfer before
     * asking for time pressure. It waits without taking control of steering. */
    if(!patrol && route==0 && (!save_ok || !(atlas_flags[0]&1)) && phase>=210 && (!aligned || (keys&(J_A|J_B))!=(DELIVERY?J_A:J_B))){
        if(hovering){hovering=0;change=1;}goto glide;
    }
    /* The first chart teaches a fresh timed press without spending the
     * shared crew's kits while they learn the new visual signal. */
    if(route==1 && !(atlas_flags[1]&1) && phase>=210 && !action_taken)goto glide;
    /* The first pack stays in reach while the pilot lines up and makes
     * a fresh A press. Brake and Select have already handled this frame. */
    if(first_drop && !gate && phase>=210 && !action_taken)goto glide;
    /* The first water scoop teaches releasing the brake for a fresh B tap.
     * Subsequent scoops and saved-flight practice keep normal time pressure. */
    if(!patrol && route==14 && !gate && !(atlas_flags[14]&1) && phase>=210 && !action_taken)goto glide;
#endif
    if(course[25] && phase>=240){
#ifdef ATLAS
        if(course[29] && aligned && hovering && (keys&(DELIVERY?J_A:J_B)) && (edge&(DELIVERY?J_B:J_A))){
            if(hovering>=course[25]/2 && hovering<course[25]/2+course[125]){
                hovering=course[25];keys&=~(DELIVERY?J_B:J_A);
                if(!patrol && supplies<3)++supplies;
                chain=2;slack=0;++hot_wins;
                phase=0;check_gate();hovering=0;
                if(screen==PLAY)message=RUSH;
                effect(BOOST);goto glide;
            }
            /* An off-beat chord no longer drops a passenger. Keep holding. */
            effect(CLICK);change=1;goto glide;
        }
#endif
        if(aligned && (keys&(J_A|J_B))==(DELIVERY?J_A:J_B)){
            /* Keep steering live while the winch arrests approach depth. */
            change=1;
#ifdef ATLAS
            slack=0;
            if(hovering==0)effect(RATCHET_CUE);
            else if(hovering==course[25]/2)effect(course[29]?READY_CUE:RATCHET_CUE);
#endif
            if(++hovering>=course[25]){
                phase=0;check_gate();hovering=0;
            }
            goto glide;
        }
    }
    if(hovering){
#ifdef ATLAS
        /* A ferry can reverse under the cable. Leave four extra frames
         * to correct. The boat keeps moving even while the winch slips. */
        if(slack<(course[127] && !(gate&1)?12:8)){++slack;change=1;goto glide;}
        slack=0;
#endif
        hovering=0;change=1;
    }
#endif
    advance(speed);
    uint8_t before=phase;
    phase+=speed;
#ifdef ATLAS
    /* Expire raft-choice text even if no directional input arrives. */
    if((before<72 && phase>=72) || (before<96 && phase>=96) || (before<172 && phase>=172))change=1;
    if((mission_kind==1 || mission_kind==2 || mission_kind==5) && before<180 && phase>=180)effect(READY_CUE);
#endif
    if(phase<before)check_gate();
    return;
#ifdef RESCUE
glide:
    /* Pin only the target depth while learning or reeling. Keep the
       terrain moving at half braking speed, including during retries. */
    advance(1);
#endif
}
static void music(void){
    uint8_t mix=TITLE_MIX;
    if(screen==PLAY)mix=speed>=5?RUSH_MIX:FIELD_MIX;
    if(screen==REST)mix=PAUSE_MIX;
    if(screen==LOST)mix=LOSS_MIX;
    if(screen==WON)mix=completed?FINISH_MIX:WIN_MIX;
    play_score(mix);
#ifdef ATLAS
    if(muted)NR51_REG=0;
#endif
}

/* One fixed-point addition per line. The destination is an aligned page. */
static void slope_rows(uint8_t *out,int16_t slope) __naked {
    out;slope;
    __asm
        ld a,(_horizon)
        ld e,a
        ld a,(_look)
        add a,#48
        ld h,a
        ld l,#128
110$:
        ld a,h
        ld (de),a
        add hl,bc
        inc e
        bit 7,e
        jr z,110$
        ret
    __endasm;
}
/* Residual forward travel samples the previous baked ground projection.
 * The table inverts y = focal * eye / z for 1–4 world units of travel.
 * Terrain heights remain an approximation: this is a motion experiment. */
static const uint8_t forward_rows[320]={
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,3,3,3,3,3,3,3,3,3,
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,3,3,3,3,3,3,3,3,3,4,4,4,4,4,4,4,4,4
};
static void interpolate_rows(uint8_t *out) __naked {
    out;
    __asm
        ld a,(_part_step)
        or a
        ret z
        dec a
        swap a
        push de
        ld c,a
        ld b,#0
        ld h,b
        ld l,c
        add hl,hl
        add hl,hl
        add hl,bc
        ld bc,#_forward_rows
        add hl,bc
        ld b,h
        ld c,l
        pop de
        ld a,(_horizon)
        or a,#128
        ld e,a
120$:
        ld a,(de)
        add a,e
        sub a,#192
        ld l,a
        ld h,#0
        add hl,bc
        ld a,(de)
        sub a,(hl)
        ld (de),a
        inc e
        jr nz,120$
        ret
    __endasm;
}
/* The vertical projection occupies one aligned half-page in ROM and
 * WRAM. Copy it without a loop counter or general memcpy address work. */
static void height_rows(uint8_t *out) __naked {
    out;
    __asm
        ld a,(_draw_height)
        sub a,#8
        srl a
        ld h,a
        ld a,#0
        rra
        ld l,a
        ld a,h
        add a,#0x48
        ld h,a
        ld e,#128
        ld b,#128
121$:
        ld a,(hl+)
        ld (de),a
        inc e
        dec b
        jr nz,121$
        ret
    __endasm;
}
static const uint8_t horizon_by_height[41]={57,57,57,56,56,55,55,55,54,54,53,53,53,52,52,51,51,51,50,50,49,49,49,48,48,47,47,47,46,46,45,45,45,44,44,43,43,43,42,42,41};
static const uint8_t eye_by_height[41]={56,57,57,57,58,58,58,59,59,59,60,60,60,61,61,61,62,62,62,63,63,63,64,64,64,65,65,65,66,66,66,67,67,67,68,68,68,69,69,69,70};
/* Legal lanes, bends and banking bound abs(camera_x-look) at 42,
 * below every eye height (56..70). Divide this fractional numerator by
 * emitting eight quotient bits, then restore C's truncating sign. */
static int16_t slope_value(void) __naked {
    __asm
        ld a,(_look)
        ld c,a
        ld a,(_camera_x)
        sub a,c
        ld b,a
        bit 7,a
        jr z,130$
        cpl
        inc a
130$:
        ld h,a
        ld a,(_eye)
        ld c,a
        ld a,h
        ld e,#0
        add a,a
        sla e
        cp a,c
        jr c,131$
        sub a,c
        inc e
131$:
        add a,a
        sla e
        cp a,c
        jr c,132$
        sub a,c
        inc e
132$:
        add a,a
        sla e
        cp a,c
        jr c,133$
        sub a,c
        inc e
133$:
        add a,a
        sla e
        cp a,c
        jr c,134$
        sub a,c
        inc e
134$:
        add a,a
        sla e
        cp a,c
        jr c,135$
        sub a,c
        inc e
135$:
        add a,a
        sla e
        cp a,c
        jr c,136$
        sub a,c
        inc e
136$:
        add a,a
        sla e
        cp a,c
        jr c,137$
        sub a,c
        inc e
137$:
        add a,a
        sla e
        cp a,c
        jr c,138$
        sub a,c
        inc e
138$:
        ld d,#0
        bit 7,b
        jr z,139$
        xor a
        sub a,e
        ld e,a
        sbc a,a
        ld d,a
139$:
        ld b,d
        ld c,e
        ret
    __endasm;
}
static void draw(uint8_t *out){
    int8_t pitch=altitude-vy;
    uint8_t h=pitch<YMIN?YMIN:pitch>YMAX?YMAX:pitch;
    horizon=horizon_by_height[h-8];
    eye=eye_by_height[h-8];
    camera_x=((int16_t)lane*3)>>3;
    look=bend+(((int16_t)(target_bend-bend)*phase)>>8)+roll/2;
    if(screen==INTRO)look=roll*2;
    planex=80+lane-camera_x;planey=horizon+eye-altitude;
#ifdef ATLAS
    if(message==9 && flash>18){look+=(flash&1)?2:-2;planey+=(flash&1)?1:-1;}
    /* A brief recoil, never a full-screen flash or frozen input. */
    if(message==WING && flash>18){look+=(flash&2)?3:-3;planey+=(flash-18)>>1;}
#endif
#ifdef RESCUE
    if(course[25] && screen!=INTRO)planey-=18;
#endif
    uint8_t sky=48+(uint8_t)(travel>>7)+(look>>2);
    memset(out,sky,horizon-32);
    memset(out+horizon-32,48+(uint8_t)(travel>>6)+(look>>1),16);
    memset(out+horizon-16,48+(uint8_t)(travel>>5)+look,16);
    /* Each alternating raster page owns its vertical-projection cache.
     * No other writer touches these 128 bytes. Zero-initialized heights
     * cannot match a legal camera height, including the first boot draw. */
    uint8_t page=((uint16_t)out>>8)&1;
    uint8_t night=course[19]==2,residual=course[26]?part_step:0;
    if(row_height[page]!=h || row_night[page]!=night || row_residual[page]!=residual){
        draw_height=h;height_rows(out);
        if(night)memset(out+128,240-horizon,horizon);
        if(residual)interpolate_rows(out);
        row_height[page]=h;row_night[page]=night;row_residual[page]=residual;
    }
    /* Choose a different lateral sample of the same landscape per row.
     * The interpolation meets the plane's world x at its ground shadow. */
    int16_t slope=slope_value();
    slope_rows(out,slope);
    objects();
    const uint8_t *p=strip_start+3u*strip;
    frame_bank=p[0]+
#ifdef ATLAS
        terrain_base;
#else
        custom;
#endif
    frame_hi=p[1];frame_lo=p[2];
}
/* Three contiguous sections of the same ROM page. Switch bank only once
 * and leave a full scanline free, including when the two HUD rows change. */
static void valley(void) __naked {
    __asm
        ld a,(_frame_bank)
        ld (#0x2000),a
        ld a,(_frame_hi)
        ld h,a
        ld a,(_frame_lo)
        ld l,a
        ld de,#320
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x19
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#19
        ldh (#0x55),a
        ld a,#1
        ldh (#0x4f),a
        add hl,de
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x19
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#19
        ldh (#0x55),a
        add hl,de
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x17
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#15
        ldh (#0x55),a
        xor a
        ldh (#0x4f),a
        inc a
        ld (#0x2000),a
        ret
    __endasm;
}
static void present(void){
    active^=1;
    uint8_t *r=(uint8_t *)((uint16_t)active<<8);
    SCX_REG=r[0];SCY_REG=r[128];
    shown_route=route;shown_strip=strip;
#ifdef ATLAS
    shown_patrol=patrol;shown_relief=restocking;
#endif
    if(load){
        if(custom || (painted>=3 && painted!=255))ridge_left=4;
        load=0;
#ifdef ATLAS
        twilight=0;
#endif
        if(custom){
            painted=custom;ROM_BANK=ridge_rom;
#ifdef ATLAS
            shown_palette=course[30];
            if(shown_palette){
                ROM_BANK=shown_palette;
                palette((const uint8_t *)0x4000);sunset((const uint8_t *)0x4040);
            }else
#endif
            {
                palette((const uint8_t *)(ridge_start+0x400));
                sunset((const uint8_t *)(ridge_start+0x440));
            }
            ROM_BANK=1;
        }else{
            painted=course[19];
            palette((const uint8_t *)(0x4700u+((uint16_t)painted<<6)));
            sunset((const uint8_t *)(0x4040u+((uint16_t)painted<<5)));
        }
    }else if(shown_art!=art_bank){
        /* The menu letters and the player's stamps share 12 object cells.
         * Keep the menu in WRAM so leaving a flight also fits in VBlank. */
        VBK_REG=1;
        if(art_bank){
            ROM_BANK=ridge_rom;dma(ridge_start+0x460,0x8680,24);ROM_BANK=1;
        }else dma(0xc900,0x8680,24);
        VBK_REG=0;shown_art=art_bank;
    }else if(ridge_left){
        /* Replace a quarter of the horizon per VBlank. Tile order keeps
         * each 64 x 16 slice whole even while the next course loads. */
        uint8_t col=4-ridge_left--;
        uint16_t pos=(uint16_t)col<<8;
        ridge_banks[col]=custom;
        ROM_BANK=custom?ridge_rom:2;
        dma((custom?ridge_start:0x5920u)+pos,0x9120u+pos,16);
        ROM_BANK=1;
    }
#ifdef ATLAS
    /* The final harbor darkens steadily. Elsewhere only a successful
     * rescue, dousing or crossing earns the next two ink steps. */
    if(!(tick&7) && (screen==PLAY || screen==WON) &&
       ((!patrol && route==30 && twilight<(screen==PLAY?12:24)) ||
        (course[118] && gate && twilight<course[118]+(gate<<1)))){
        if(!twilight)twilight=course[118];
        ROM_BANK=61;
        palette((const uint8_t *)(0x4200u+((uint16_t)twilight<<6)));
        ROM_BANK=1;++twilight;
    }
#endif
    if(change==2){
        WY_REG=window_top;
        dma(0xc800,0x9c00,screen==PLAY?4:10);
        change=0;
    }
    /* A held rescue, paused flight or slow approach can reuse the same
     * complete terrain page. Its bank and address identify the map,
     * attributes and escape patterns together. Other VBlank work above
     * still runs, including route palettes, ridges, art and the HUD. */
    if(frame_bank!=valley_bank || frame_hi!=valley_hi || frame_lo!=valley_lo){
        valley();
        valley_bank=frame_bank;valley_hi=frame_hi;valley_lo=frame_lo;
    }
    show_ly=LY_REG;
}
void skyway(void) BANKED;
void main(void){
    cpu_fast();DISPLAY_OFF;LCDC_REG=0;
    CURRENT_BANK=1;skyway();
    memset((uint8_t *)0xc500,0,80);
    ROM_BANK=1;
    VBK_REG=0;dma(0x6800,0x8000,128);
    VBK_REG=1;dma(0x7000,0x8000,128);
    ROM_BANK=2;dma(0x4000,0x8800,128);dma(0x4800,0x9000,112);
    ROM_BANK=1;
    memset(HUD,135,160);dma(0xc800,0x9c00,10);
    VBK_REG=0;set_sprite_palette(0,8,(const palette_color_t *)0x64c0);
#ifdef ATLAS
    crew=pilot=unlocked=save_ok=supplies=muted=shown_palette=practice=restocking=twilight=patrol=0;read_campaign();CURRENT_BANK=1;atlas_records_read();atlas_record_busy=0;
#endif
    sky();wordmark();dma(0x6500,0x9520,46);
    VBK_REG=1;memcpy((void *)0xc900,(const void *)0x8680,384);VBK_REG=0;shown_art=0;
    prepare();panel();draw(pages);
    memcpy(pages+256,pages,256);active=0xc7;WX_REG=7;
    STAT_REG=STATF_MODE00;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    pair_init();
    present();
    memset((uint8_t *)ridge_banks,custom,4);
    if(custom){
        ROM_BANK=ridge_rom;dma(ridge_start,0x9120,64);ROM_BANK=1;
        ridge_left=0;
    }
    LCDC_REG=ENABLED;prev_time=(uint8_t)sys_time;
    for(;;){
        vsync();
        present();
        loop_time=(uint8_t)sys_time-prev_time;
        prev_time=(uint8_t)sys_time;
        if(loop_time>1 && screen==PLAY)late++;
        keys=pair_input(joypad(), screen==PLAY);edge=keys&~previous;
#ifdef RESCUE
        if(screen==PLAY && ((keys^previous)&(J_A|J_B)))change=1;
#endif
        previous=keys;
        move();music();
        if(change)panel();
        DISABLE_OAM_DMA;
        draw((uint8_t *)((uint16_t)(active^1)<<8));
        memcpy((uint8_t *)pose,(const uint8_t *)0xc500,32);
        ENABLE_OAM_DMA;
        draw_ly=LY_REG;
    }
}

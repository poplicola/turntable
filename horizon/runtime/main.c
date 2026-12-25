/* Turntable. The input and display loop runs from fixed ROM. Orbit frames
 * live in switchable ROM. Only the inactive video page is updated. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "definition.h"
#include "encounter.h"
#ifndef TT_CAMERA
#include "pixels.h"
#include "glyphs.h"
#endif


#define END_PROMPT (chapter+1<itinerary[9]?"START NEXT ISLAND":"START FOR MAP")
static uint16_t view_offset;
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
#define INKS ((const palette_color_t *)(config+1506))
#define ALL ((1 << ITEM_COUNT) - 1)
#define NORMAL (LCDCF_ON | LCDCF_WINON | LCDCF_OBJ16 | LCDCF_OBJON | LCDCF_BGON)
#define STAND 0
#define STRIDE 4
#define TOKEN 8
#define PORTAL 10
#define MARK 126
static const uint8_t *actor_base;
static uint8_t sparse;
#define SLOT(index) (sparse?config[1280u+(index)]:(index))
#define ACTOR(index) actor_base[SLOT(index)]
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
uint8_t active_rule, auto_walk;
/* A public, read-only probe for tests. The input path is joypad only. */
volatile uint8_t __at(0xc500) scene;
volatile uint8_t __at(0xc501) cell;
volatile uint8_t __at(0xc502) bearing;
volatile uint8_t __at(0xc503) collected;
volatile uint8_t __at(0xc504) busy;
volatile uint8_t __at(0xc505) guide_key;
static const uint8_t buttons[4] = {J_RIGHT,J_DOWN,J_LEFT,J_UP};
static const int8_t delta[4] = {1,15,-1,-15};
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
#define FOOT_Y(p) (deck ? ACTOR(deck-1) : (p)[1])
#define HERO_TILE (deck ? ACTOR(deck+2) : ACTOR(cell))
#define CAN_TURN (heights[cell]<4 || heights[cell]>=8)
static uint8_t frames_left,last_frame,clock_dirty;
static const char compass[]="NESW";

static uint8_t px,py,cam_x,cam_y;
static uint8_t from_x, from_y, flipped;
uint8_t tick, prev, pending, hint, total, next_goal, hold_a, blocked;

uint8_t dirty, nobj, bridge_hint, gates;
/* Entries 4..7 encode zero-height bridges and their open quarter. */
static uint8_t locked(uint8_t at) {
    uint8_t h=heights[at];
    return h>=4 && h<8 && h!=4+bearing/QUARTER;
}
uint8_t line[4][20], attr[4][20];
/* The banked soundtrack reads gameplay state once per update. */
#define tone(period,envelope) ((void)0)
#define chime(note,envelope) ((void)0)
void music(void) BANKED;
#define start_music() ((void)0)
#ifdef TT_CAMERA
#include "director.h"
#else
#include "tiles.h"
#endif

#include "cover.h"
void write_at(uint8_t row,uint8_t col,const char *s) {
    while (*s && col<20) {
        char c=*s++;
        uint8_t id=c=='0'?15:glyph(c);
        line[row][col]=112+(id&15);
        attr[row][col++]=(id>=16 ? 15 : 7) | 128;
    }
}
#if defined(TT_CAMERA) && !defined(TT_JOURNEY) && VIEWS == 128
#define TT_FAST_SKY
#else
static
#endif
void center(uint8_t row,const char *s) {
    write_at(row,(20-strlen(s))>>1,s);
}
uint8_t more(void) {
    return radio<8 && *PAGE(radio+1);
}
uint8_t pulses(void) {
    return CODE[0]=='A' || CODE[0]=='B';
}
/* Sprite clipping and window position must agree when a message opens. */
#ifdef TT_CAMERA
#define SHORT_HUD ((scene==PLAY && !radio && !dial && !battle) || scene==OPENING)
#else
#define SHORT_HUD (scene==PLAY && !radio && !dial)
#endif
#define HUD_TOP (SHORT_HUD ? 128:112)
uint8_t clip_bottom;
void clock_digits(void) {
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
#include "progress.h"
volatile uint8_t __at(0xc538) strides;
uint8_t dive_pending,journal,at_tide;
volatile uint8_t __at(0xc53b) riding;
volatile uint8_t __at(0xc53c) board_here;
#ifdef TT_JOURNEY
#define DMA_OFFSET view_offset
#else
#define DMA_OFFSET 0
#endif
/* Start HDMA during the active picture, never during mode 0. The GBC
 * copies one 16-byte block per hblank while the CPU does other work. */
static void dma(uint16_t src,uint16_t dst,uint8_t blocks,uint8_t hblank) {
    HDMA1_REG=src>>8;
    HDMA2_REG=(uint8_t)src;
    HDMA3_REG=(dst>>8)&31; HDMA4_REG=(uint8_t)dst;
    if (hblank) {
        while (LY_REG>=144 || !(STAT_REG&3)) {}
        HDMA5_REG=0x80|(blocks-1);
    } else HDMA5_REG=blocks-1;
}
static void drain(void) {
    while (!(HDMA5_REG & 0x80)) {}
}
#include "archive.h"
#include "lookout.h"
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
    return LOOK+(uint16_t)SLOT(where)*2;
}
static uint8_t scroll(uint8_t n,uint8_t half) {
    if (n<=half) return 0;
    if (n>=half+96) return 96;
    return n-half;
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
#include "duel.h"
static void draw_actors(void) {
    uint8_t i,pose=step>=3 && step<=7;
    /* Lift into a glide on movement, banking highest mid-turn. This
     * keeps the wing and the beacon coherent across camera transfers. */
    uint8_t bob=airborne?(pose || (turn && (bearing&31)>=8 && (bearing&31)<=24)):((tick>>3)&1);
    const uint8_t *p;
    if (clock_dirty) {clock_dirty=0;clock_digits();}
    nobj=0;
    cam_x=scroll(px,80);
    cam_y=scroll(py,72);
    if (battle) {cam_y=scroll(py,92);duel_actors();return;}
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
    if (scene==SPAWN) {
        cam_x=48;cam_y=32;
#ifdef TT_CAMERA
        /* The sky cover takes row 6 rather than 8 after its title. */
        if (grade==8) cam_y=16;
#endif
    }
#ifdef TT_CAMERA
    if (riding) {
        int16_t x=(int16_t)px-cam_x,y=(int16_t)py-cam_y;
        if (grade==8) obj(x-4,y-13,78,15);
        else {
            if (!grade) obj(x-4,y-24,76,9);
            pair(x,y-(grade?2:3),72,15);
        }
    } else if (airborne) {
        int16_t x=(int16_t)px-cam_x;
        int16_t y=(int16_t)py-cam_y;
        /* The far sea corner at Sky can project two pixels below the
         * play area. Keep both the landing mark and wing above the HUD. */
        if (y>=clip_bottom) y=clip_bottom-1;
        if (y<25) y=25;
        pair(x,y-8-bob,6,13|flipped);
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
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-bob,TOKEN,1);
        else if (
#ifdef TT_CAMERA
            (!ghost || ITEM_COUNT<5 || total) &&
#endif
            !dial && (turn || tick<50 || HERO_TILE>=42))
            obj((int16_t)px-cam_x-4,(int16_t)py-cam_y-26-bob,MARK,1);
    }
#ifdef TT_CAMERA
    if (ghost && (scene==PLAY || scene==HELP)) specter();
#endif
    for (i=0;i<ITEM_COUNT;++i) {
        if (IS_STORM) break;
        if ((collected&(1<<i)) || carrying) continue;
        if (active_rule==SEQUENCE && i!=next_goal) continue;
        p=point(items[i]);
        obj((int16_t)p[0]-cam_x-4,(int16_t)p[1]-cam_y-12-bob,TOKEN+ACTOR(items[i]),1);
    }
    if (IS_STORM) {
        if (total<ITEM_COUNT) {
            p=point(ring_pos);
            int16_t x=(int16_t)p[0]-cam_x, y=(int16_t)p[1]-cam_y-9-bob;
            pair(x,y,66,altitude==grade && (night_run!=2 || config[1224+total]==(bearing>>5))?9:15);
        }
        if (airborne && cell!=ring_pos && (gust<=55 || draft)) {
            uint8_t a=(tick<<2)&127;
            if (wind_side) a=127-a;
            obj(a,17,64,13);obj(a+14,82,64,13);
        }
        if (ring_flash && (ring_flash&4)) {
            obj(px-cam_x-14,py-cam_y-19,64,9);
            obj(px-cam_x+6,py-cam_y-19,64,9);
        }
    }
    p=point(EXIT_CELL);
    pair((int16_t)p[0]-cam_x,(int16_t)p[1]-cam_y,PORTAL+ACTOR(EXIT_CELL),(collected==ALL || carrying)?3:2);
    if (scene==PLAY && !turn && !radio && !dial && (collected==ALL || carrying)
#ifdef TT_CAMERA
            && !airborne
#endif
            ) obj((int16_t)p[0]-cam_x-4,(int16_t)p[1]-cam_y-27-bob,MARK,1);
    while (nobj<OBJECTS) {move_sprite(nobj,0,0);++nobj;}
    /* Finish any background map transfer before entering HALT. */
    if (LCDC_REG & 0x80) drain();
}
/* If an interrupt lands in the middle of a multi-sprite pose, keep the
 * previous pose on the LCD. Never DMA a half-built Wyrm. */
static void actors(void) {
    DISABLE_OAM_DMA;
    if (journal==1) {
        for (uint8_t j=0;j<15;j++)move_sprite(j,0,0);
    } else draw_actors();
    ENABLE_OAM_DMA;
}
static void anchor(void) {
    const uint8_t *p=point(cell);
    px=p[0];py=FOOT_Y(p);
}
#ifdef TT_CAMERA
/* Each view has enough spare space for sixteen 7-palette colour keys.
 * Keep the window text, OBJ palettes and transfer workload unchanged. */
#define SKY_KEYS ((const uint8_t *)0xd000)
volatile uint8_t __at(0xc51c) daylight;
static void expose(uint8_t light) {
    if (light==daylight) return;
    daylight=light;
    const uint8_t *p=light>=16 ? (const uint8_t *)INKS : SKY_KEYS+1+(uint16_t)light*56;
    /* 56 sequential 5-cycle transfers during VBlank or with LCD off. */
    BCPS_REG=0x80;
#define TT_INK BCPD_REG=*p++; BCPD_REG=*p++;
#define TT_QUAD TT_INK TT_INK TT_INK TT_INK
#ifdef TT_FAST_SKY
    for (uint8_t i=0;i<7;++i) { TT_QUAD }
#else
    TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD TT_QUAD
#endif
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
    if (journal==1) {
        SCX_REG=0;SCY_REG=32;WY_REG=112;
        LCDC_REG=NORMAL | (display_page?0:LCDCF_BG9C00);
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
static uint8_t sand(uint8_t at) {
    for(uint8_t i=0;i<HAS_TIDES;i++) if(config[1245+i]==at) return 1;
    return 0;
}
static void route(void) {
    uint8_t slot=deck?224+deck:cell;
    next_goal=0;
    while (next_goal<ITEM_COUNT && (collected&(1<<next_goal))) ++next_goal;
    if (carrying) next_goal=ITEM_COUNT;
    if (cell==EXIT_CELL && collected==ALL) guide_key=0;
    else guide_key=buttons[(ROUTE_AT(next_goal,slot)+bearing/QUARTER)&3];
    bridge_hint=0;at_tide=0;board_here=0;
    if (TRIP && (cell==NEAR_STOP || cell==FAR_STOP)) {
        uint8_t via=cell+delta[ROUTE_AT(next_goal,slot)];
        board_here=via==NEAR_GAP || via==FAR_GAP?2:1;
    }
    if (gates && guide_key) {
        uint8_t at=cell+delta[ROUTE_AT(next_goal,slot)];
        if (locked(at)) {
            bridge_hint=(heights[at]-bearing/QUARTER)&3;
            at_tide=sand(at);
        } else if (HAS_TIDES) at_tide=sand(cell) || sand(at);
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
static void atlas(uint8_t sail) {
    cross_water();
    scene=SPAWN;
    embark(sail);hud();vsync();chart_show();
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
    riding=board_here=journal=dive_pending=strides=menu=confirm_for=award=battle=quarter_turns=0;
    gust=wind_side=draft=buffeted=braced=ring_flash=ring_pos=altitude=0;
    hp=hearts=aim=countdown_ticks=enemy_at=gap=flash_count=0;
    archive_bank=1+chapter*47;
    SWITCH_ROM_MBC5(night_run==1?TAIL_BANK(255):TAIL_BANK(253));
    memcpy((void *)config,(const void *)((night_run==1?0x4800u:0x4000u)+(uint16_t)chapter*2048u),1876);
    if (night_run==2) prepare_sky();
    if (!chapter && !night_run) memcpy((void *)SKY_KEYS,(const void *)0x6800,897);
    deck=gates=radio=dial=0;
    for(k=15;k<21;k++) move_sprite(k,0,0);
    seconds_left=TIME_LIMIT;frames_left=60;
    for (k=0;k<225;k++) if (heights[k]>=4 && heights[k]<8) gates=1;
    active_rule=RULE; auto_walk=AUTO_WALK;
    scene=SPAWN;
    collected=total=step=busy=bearing=turn=hold_a=blocked=flipped=pending=tick=carrying=0;
    hint=!night_run || IS_STORM;
    cell=START_CELL;
#ifdef TT_CAMERA
#ifdef TT_FAST_SKY
    ready=0; /* Timeout can interrupt the turn after a prefetch. */
#endif
    film_angle=flight_hint=grade=airborne=target_grade=0;
    reel=caught=0;refuge=cell;
#endif
#ifdef TT_CAMERA
    /* Every set of crossings starts with map tag 8 or 9. */
    tunnels=0;
    for (k=0;k<225;k++) if ((heights[k]>>1)==4) {tunnels=1;break;}
    prepare_film(HERO,ITEM,SPACE_THEME);
    if (!(LCDC_REG&0x80)) init_art();
    launch_at=config[991];
    memcpy(landing,config+992,225);
    can_zoom=config[1243];
    if (chapter || night_run) film_length=0;
    if (IS_STORM) {gust=config[1218];ring_pos=items[0];altitude=config[1219];}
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
    if (film_length && SKY_KEYS[0]==0x71) expose(0);

#endif
    WX_REG=7;
    present();
}

static void victory(void) {
    if (GOAL==2) award=quarter_turns<=3;
    if (GOAL==3) award=strides==PAR;
    if (!GOAL) award=0;
    cleared_island();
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
    if (IS_STORM) {dirty=1;return;}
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
        if (IS_WYRM) {
            deck=target_grade=0;
            if (grade) dive_pending=1;
            else {cell=config[1233];anchor();enter_duel();}
        } else if (CODE[0]) dial=1;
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
    if (TRIP && (to==NEAR_GAP || to==FAR_GAP)) {blocked=30;dirty=1;return;}
    here=heights[cell];there=heights[to];
    /* Border cells are always blocked. Crossings admit both approaches
     * but cannot connect orthogonal streets or change stories in place. */
    if (there==255 || locked(to) ||
        (here>=8 && (((here^face)&1)==0) != (deck!=0)) ||
        (here<8 && there<8 && ((there>=4?0:there)>(here>=4?0:here)+1 || (here>=4?0:here)>(there>=4?0:there)+1))) {
        if (!blocked) {tone(960,0x62);dirty=1;}
        if (to<225 && locked(to)) {at_tide=sand(to);bridge_hint=(heights[to]-bearing/QUARTER)&3;}
        blocked=20;
        return;
    }
    blocked=0;
    if (strides<255) ++strides;
    deck=there>=8 && !((there^face)&1) ? (there-6)>>1 : 0;
    from_x=px;from_y=py;
    cell=to;step=STEP_TIME;
}
static uint8_t between(uint8_t a,uint8_t b) {
    return a+((int16_t)b-a)*(STEP_TIME-step)/STEP_TIME;
}
static void orbit(void) {
    uint8_t next=(bearing+turn*increment())&(VIEWS-1);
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
    if (grade) {vsync();music();latch_start();vsync();latch_start();}
    vsync();
    bearing=next;
    present();
#ifdef TT_FAST_SKY
    sky_prefetch();
#endif
#ifdef TT_CAMERA
    if (!(bearing&31) && quarter_turns<255) ++quarter_turns;
    if (!turn && IS_STORM && airborne) flight_course();
    else if (!turn && (airborne || battle)) dirty=1;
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
    if (scene!=PLAY || radio || dial || battle) return;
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
    memset((void *)0xc500,0,66);
    load_progress();
    NR52_REG=0;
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
        /* Pause sprite animation along with the simulation clock. */
        if(scene!=HELP)++tick;
        if (TIME_LIMIT) countdown();
        /* Full tile loads must begin by line 150. Service wide lenses
         * in their spare frame. A quarter stop catches up on the next tick. */
        if (scene!=PLAY) music();
        if (hold_a && !(keys&J_A)) {
            hold_a=0;
            dirty=1;
        }
        if (scene==SPAWN) {
            if (menu) {
                if (title_keys(keys,press)) {restart();continue;}
                if (dirty) hud();
                vsync();
                continue;
            }
            if (press&J_SELECT) {atlas(0);continue;}
            if (unlocked && (press&J_B)) {change_run();restart();continue;}
            if (press&(J_LEFT|J_RIGHT)) {
                if (press&J_LEFT) chapter=(chapter?chapter:itinerary[9])-1;
                else if (++chapter>=itinerary[9]) chapter=0;
                restart();continue;
            }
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
                atlas(1);continue;
            }
        } else if (radio) {
            if (press&(J_A|J_START)) {
                radio=pending=0;hold_a=keys&J_A;dirty=1;
            }
        } else if (scene==HELP) {
            if (journal==2) {
                if (press&J_A) {restart();continue;}
                if (press&(J_B|J_START|J_SELECT)) {journal=0;dirty=1;}
            } else if (!journal && (press&J_UP)) {panorama();dirty=1;}
            else if (press&J_SELECT) {journal=2;dirty=1;}
            else if (press&J_A) {journal^=1;dirty=1;}
            else if (press&(J_START|J_B)) {journal=0;scene=PLAY;dirty=1;}
        } else {
            if (battle) {
                pending|=press&J_START;
                if (battle==LOST || battle==READY) pending=0;
                if (!turn && pending) {pending=0;scene=HELP;dirty=1;}
                else {
                    if (duel_step(press)) victory();
                    else if (battle==HUNT && !turn && (keys&J_B) && (keys&(J_LEFT|J_RIGHT))) {
                        turn=(keys&J_RIGHT)?1:-1;dirty=1;
                    }
                }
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
            if (IS_STORM && airborne && !turn && !pending) {
                if(ring_flash && !--ring_flash)dirty=1;
                if(draft && !--draft)dirty=1;
                if (cell!=ring_pos && gust && --gust==55) dirty=1;
                if (!gust && !step && cell!=ring_pos) {
                    gust=config[1218];draft=24;dirty=1;
                    braced=keys&J_A;
                    if (!braced) {
                        buffeted=1;
                        walk(wind_side?J_LEFT:J_RIGHT);
                    }
                    wind_side^=1;
                }
            }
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
                else if (board_here && (press&J_A)) {
                    from_x=px;from_y=py;
                    cell=cell==NEAR_STOP?FAR_STOP:NEAR_STOP;
                    riding=dirty=1;step=64;blocked=0;
                    strides=strides>255-TRIP?255:strides+TRIP;
                }
                else if (auto_walk && (keys&J_A) && !hold_a) walk(guide_key);
                else if (!IS_STORM && !(keys&J_B)) walk(keys&15);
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
                if (riding) {
                    /* Length is a power of two so absolute coordinates
                     * can be interpolated without a costly division. */
                    uint8_t t=64-step;
                    px=from_x+(((int16_t)p[0]-from_x)*t>>6);
                    py=from_y+(((int16_t)p[1]-from_y)*t>>6);
                    if (!step) riding=0;
                } else {
                    px=between(from_x,p[0]);py=between(from_y,FOOT_Y(p));
                }
                if (!step) {
#ifdef TT_CAMERA
                    if (airborne && IS_STORM) flight_course();
                    else if (airborne) dirty=1;
                    else
#endif
                    arrive();
                }
            }
        }
        }
        /* A duel redraw can occupy the whole frame. Defer the attack
         * cue to the next update so button timing stays deterministic. */
        if(scene==PLAY && !turn && !(dirty && battle))music();
        if (dirty) hud();
        if (turn) {
            if (ready) music();
            orbit();continue;
        }
        busy=step;
        actors();
        vsync();
        present();
    }
}

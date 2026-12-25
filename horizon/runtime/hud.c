#ifdef TT_SMALL
#pragma bank 123
#else
#pragma bank 251
#endif
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#define TT_REMOTE
#include "definition.h"
#include "progress.h"
#include "encounter.h"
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

/* A public, read-only probe for tests. The input path is joypad only. */
extern volatile uint8_t __at(0xc500) scene;
extern volatile uint8_t __at(0xc501) cell;
extern volatile uint8_t __at(0xc502) bearing;
extern volatile uint8_t __at(0xc503) collected;
extern volatile uint8_t __at(0xc504) busy;
extern volatile uint8_t __at(0xc505) guide_key;
extern volatile uint8_t __at(0xc506) report_x;
extern volatile uint8_t __at(0xc507) report_y;
extern volatile uint8_t __at(0xc508) report_px;
extern volatile uint8_t __at(0xc509) report_py;
extern volatile uint8_t __at(0xc50a) step;
extern volatile int8_t __at(0xc50b) turn;
extern volatile uint8_t __at(0xc50c) carrying;
extern volatile uint8_t __at(0xc50d) radio; /* 1..5 = pickup, 6..8 = ending */
extern volatile uint8_t __at(0xc50e) dial;  /* next compass letter, one based */
extern volatile uint8_t __at(0xc515) seconds_left;
extern volatile uint8_t __at(0xc51d) deck;
#define TT_FAST_SKY
/* Director state is visible to the controller-only validation suite.
 * Grade 0/4/8 = walking, ridge and aerial lenses respectively. */
#define OPENING 4
extern volatile uint8_t __at(0xc50f) grade;
extern volatile uint8_t __at(0xc510) airborne;
extern volatile uint8_t __at(0xc511) target_grade;
extern volatile uint16_t __at(0xc512) reel;

extern volatile uint8_t __at(0xc514) film_angle;
extern uint8_t flight_hint;
/* Read-only QA probes. The ghost occupies the nearest point on its lane. */
extern volatile uint8_t __at(0xc516) ghost;
extern volatile uint8_t __at(0xc517) caught;
extern volatile uint8_t __at(0xc518) refuge;
extern uint8_t source_cell, target_cell, phase;
uint8_t haunt(uint8_t at) BANKED;
extern uint8_t danger, can_zoom, tunnels, postcard, launch_at, shot_x, shot_y, shot_lens, repeat_view;
extern uint16_t film_length;
extern uint8_t landing[225];
void prepare_film(uint8_t who,uint8_t token,uint8_t space) BANKED;
void read_shot(uint16_t frame) BANKED;
void draw_receiver(const char *code,uint8_t dial,uint8_t blocked,uint8_t turn,char direction) BANKED;
static const uint8_t buttons[4] = {J_RIGHT,J_DOWN,J_LEFT,J_UP};
static const char * const words[4] = {"RIGHT","DOWN","LEFT","UP"};
static const char compass[]="NESW";

/* Sprite clipping and window position must agree when a message opens. */
#ifdef TT_CAMERA
#define SHORT_HUD ((scene==PLAY && !radio && !dial && !battle) || scene==OPENING)
#else
#define SHORT_HUD (scene==PLAY && !radio && !dial)
#endif
#define END_PROMPT (cleared==((1<<itinerary[9])-1)?"START TO RETURN":chapter+1<itinerary[9]?"START TO SAIL":"START FOR MAP")

extern uint8_t tick, pending, hint, total, next_goal, hold_a, blocked,dirty,bridge_hint,gates,auto_walk,active_rule,clip_bottom;
extern uint8_t line[4][20],attr[4][20];
void center(uint8_t row,const char *text);
void write_at(uint8_t row,uint8_t col,const char *text);
void clock_digits(void);
uint8_t more(void);
uint8_t pulses(void);
static void start_prompt(uint8_t row) {
    char prompt[]="1 OF 2   PRESS START";
    prompt[0]+=(char)chapter;
    prompt[5]+=(char)(itinerary[9]-2);
    center(row,prompt);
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
static void receiver(void) {
#ifdef TT_FAST_SKY
    draw_receiver(CODE,dial,blocked,turn,compass[bearing/QUARTER]);
#else
#define TT_RADIO_CODE CODE
#define TT_DIRECTION compass[bearing/QUARTER]
#define TT_PULSES pulses()
#include "receiver.h"
#endif
}
/* Use the sprite digit tiles for 6..9, absent from the compact HUD font. */
static void digits(uint8_t id,uint8_t col,uint8_t value) {
    do {
        set_sprite_tile(id,12+2*(value%10));
        set_sprite_prop(id,9);
        move_sprite(id,8*col+8,136);
        id++;col--;value/=10;
    } while (value);
}
extern uint8_t display_page;
#include "survey.h"
static void logbook(void) {
    if (journal==2) {
        center(0,"LEAVE THIS ISLAND");
        center(1,"THIS ENDS YOUR RUN");
        center(2,"YOUR SAVE IS SAFE");
        center(3,"A LEAVE    B STAY");
        return;
    }
    local_map(display_page^1);
    center(0,(medals&(1<<chapter))?"MEDAL ALREADY WON":GOAL?"ISLAND MEDAL":"ISLAND LOG");
    if (GOAL==1) {
        center(1,award?"LANDED SAFELY":"FLY AND LAND");
        center(2,"A LAND ON OPEN PATH");
    } else if (GOAL==2 || GOAL==3) {
        if (GOAL==2) {write_at(1,1,"TURNS");write_at(1,11,"MAX");}
        else {write_at(1,1,"STEPS");write_at(1,11,"PAR");}
        uint8_t used=GOAL==2?quarter_turns:strides;
        uint8_t cap=GOAL==2?3:PAR;
        digits(15,8,used);digits(18,17,cap);
        center(2,used>cap?"TRY AGAIN NEXT RUN":GOAL==2?"USE UP TO 3 TURNS":"TAKE THE SHORT ROUTE");
    } else if (GOAL==4) {
        center(1,"BLOCK EVERY GUST");
        center(2,buffeted?"TRY AGAIN NEXT RUN":"NO DRIFT SO FAR");
    } else if (GOAL==5) {
        center(1,"WIN WITH ALL HEARTS");
        center(2,"AIM BEFORE FIRING");
    } else {
        center(1,"REACH THE GATE");
        center(2,"SELECT TOGGLE GUIDE");
    }
    center(3,"B RESUME SELECT QUIT");
}
void hud(void) BANKED {
    uint8_t i,rows=SHORT_HUD ? 2:4;
    char sofar[]="0 OF 0";
    clip_bottom=scene==SPAWN ? (*PAGE(0) ? 112:120) : (rows==2 ? 128:112);
#ifdef TT_FAST_SKY
    /* Draw the four victory rows in time to finish sprites before
     * VBlank. A space uses tile 112 and priority palette 7. */
    if (scene==WON) {
        memset(line,112,sizeof line);
        memset(attr,135,sizeof attr);
    } else
#endif
    for (i=0;i<rows;i++) write_at(i,0,"                    ");
#ifdef TT_CAMERA
    /* The gold map digits are sprites. Latch them only after the full
     * display is prepared. actors() turns DMA back on before presentation. */
    if (scene==HELP) DISABLE_OAM_DMA;
    if (!turn) for (i=15;i<21;i++)move_sprite(i,0,0);
    if (menu) {
        chart_text();
    } else if (scene==HELP && journal) {
        logbook();
    } else if (battle && scene==HELP) {
        center(0,"WYRM DUEL PAUSED");center(1,"B LEFT OR B RIGHT");
        center(2,"LOCK THEN TAP A");center(3,"A MAP UP VIEW B BACK");
    } else if (battle) {
        duel_text();
    } else if (scene==OPENING) {
        center(0,"ISLAND APPROACH");center(1,"A OR START TO SKIP");
    } else if (IS_STORM && scene==HELP) {
        center(0,"B UP HIGH B DOWN LOW");
        center(1,night_run==2?"B LEFT OR RIGHT TURN":"RED  CHANGE HEIGHT");
        center(2,"HOLD A TO BLOCK WIND");
        center(3,"A MAP UP VIEW B BACK");
    } else if (IS_STORM && scene==PLAY) {
        storm_text();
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
        center(3,"A MAP UP VIEW B BACK");
    } else
#endif
    if (scene==TIMEOUT) {
        center(0,"TIME UP");
        center(1,SPACE_THEME?"BOARD THE SHIP":"REACH THE GATE");
        center(3,"START TO RETRY");
    } else if (scene==SPAWN && *PAGE(0)) {
        speech(0,0);
        center(2,unlocked?(night_run==1 && sky_open?"B SKY    SELECT MAP":night_run?"B DAY    SELECT MAP":"B NIGHT  SELECT MAP"):"SELECT FOR MAP");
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
        center(3,"A MAP UP VIEW B BACK");
    } else if (scene==HELP && dial) {
        center(0,"MATCH EACH BAND");
        center(1,"B LEFT OR B RIGHT");
        center(2,"A TO LOCK EACH ONE");
        center(3,"A MAP UP VIEW B BACK");
    } else if (scene==HELP) {
        center(0,"PAD TO WALK");
        center(1,"B WITH LEFT OR RIGHT");
        center(2,gates?"TO REVEAL BRIDGES":"TO TURN THE ISLAND");
        center(3,"A MAP UP VIEW B BACK");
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
        else if (scene==WON && award) center(0,"MEDAL EARNED");
        else center(0,scene==WON?(chapter+1<itinerary[9]?"MISSION CLEAR":"FINAL BEACON LIT"):"TRANSMISSION");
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
        else center(1,landing[cell]==2?"A TO LAND HERE":"FLY TO A CLEAR PATH");
#endif
    } else if (riding) {
        center(0,"CABLE CAR");
        center(1,cell==FAR_STOP?"TO STATION 2":"TO STATION 1");
    } else if (scene==WON) {
        center(0,award?"MEDAL EARNED":"MISSION CLEAR");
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
        if (board_here==2 || (board_here && blocked)) write_at(0,10,"CABLE CAR");
        else if (hint && bridge_hint) write_at(0,seconds_left?13:9,at_tide?(seconds_left?"TIDE":"HIGH TIDE"):(seconds_left?"BRIDGE":"BRIDGE GAP"));
        else if (hint && guide_key) {
            for (i=0;i<4;++i) if (guide_key==buttons[i]) break;
            write_at(0,seconds_left?12:10,"GO");write_at(0,seconds_left?15:13,words[i]);
        } else if (seconds_left) write_at(0,14,"SELECT");
        else write_at(0,8,"SELECT GUIDE");
        if (board_here==2 || (board_here && blocked)) center(1,"A TO RIDE ACROSS");
        else if (bridge_hint) {
            if (bridge_hint==2) center(1,at_tide?"B LEFT TWICE":"B RIGHT TWICE");
            else center(1,bridge_hint==3?"B LEFT TO CROSS":"B RIGHT TO CROSS");
        }

        else if (at_tide) center(1,"LOW TIDE  CROSS NOW");
        else if (heights[cell]>=8) center(1,deck?"ON THE BRIDGE":"UNDER THE BRIDGE");
        else if (heights[cell]>=4) center(1,"CROSS BEFORE TURN");
#ifdef TT_CAMERA
        else if (danger) center(1,"WAIT OR GO AROUND");
        else if (blocked && flight_hint) center(1,"COLLECT MORE TO FLY");
#endif
        else if (blocked) center(1,"TRY ANOTHER WAY");
        else if (auto_walk && hold_a) center(1,total==launch_at && !award?"B AND A TO FLY":"RELEASE A");
        else if (total==launch_at && GOAL==1 && !award) center(1,"B AND A TO FLY");
        else if (auto_walk && hint) center(1,"HOLD A TO FOLLOW");
#ifdef TT_CAMERA

        else if (SPACE_THEME && (total==ITEM_COUNT || carrying) && total<launch_at) center(1,"RETURN TO SHIP");
        else if (carrying) center(1,"TAKE KEY TO GATE");
        else if (total>=launch_at) center(1,"B A FLY  START HELP");
        else if (ghost && !total) center(1,"DODGE THE RED GHOST");
        else if (!hint && !total && cell==START_CELL && guide_key) {
            for (i=0;i<4;++i) if (buttons[i]==guide_key) break;
            write_at(1,1,"D PAD   WALK");
            write_at(1,14,words[i]);
        }
        else if (!hint) center(1,"START THEN A FOR MAP");
        else if (can_zoom) center(1,board_here?"A TO RIDE BACK":"B UP DOWN TO ZOOM");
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
    if (TIME_LIMIT && !menu) {
        clock_digits();
        if (scene==SPAWN) write_at(*PAGE(0)?3:2,3,"S  PRESS START");
        else if (scene==WON && !radio) write_at(2,3,"S LEFT");
        else if (scene==PLAY && !radio && !dial) write_at(0,3,"S");
    }
    /* Enter a four-row signal prompt early enough to retire the guide
     * sprite before the window becomes visible. */
    if ((menu || scene==HELP || (scene==PLAY && dial)) && LY_REG>=42 && LY_REG<144) vsync();
    for (i=0;i<rows;++i) {
        VBK_REG=1; set_tiles(0,i,20,1,(uint8_t *)0x9800,attr[i]);
        VBK_REG=0; set_tiles(0,i,20,1,(uint8_t *)0x9800,line[i]);
    }
    dirty=0;
}

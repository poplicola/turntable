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
#define SHORT_HUD ((scene==PLAY && !radio && !dial && !battle && !q_page) || scene==OPENING)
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
/* Route calculation and island transitions read only the current WRAM
 * mission. Run them here so they don't occupy the fixed camera bank. */
extern uint8_t locked(uint8_t at);
extern uint8_t sand(uint8_t at);
static const int8_t delta[4]={1,15,-1,-15};
/* Only the route planner and walking code use these direction tables.
 * Neither needs to see the active projection, so share the HUD bank. */
extern uint8_t px,py,from_x,from_y,flipped,departure;
void walk(uint8_t key) BANKED {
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
        if (!blocked) dirty=1;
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

void plan_route(void) BANKED {
    uint8_t slot=deck?224+deck:cell;
    next_goal=0;
    while (next_goal<ITEM_COUNT && (collected&(1<<next_goal))) ++next_goal;
    if (carrying) next_goal=ITEM_COUNT;
    if (cell==EXIT_CELL && collected==ALL) guide_key=0;
    else guide_key=buttons[(ROUTE_AT(next_goal,slot)+bearing/QUARTER)&3];
    trail=0;
    bridge_hint=0;at_tide=0;board_here=0;
    if (TRIP && (cell==NEAR_STOP || cell==FAR_STOP)) {
        uint8_t via=cell+delta[ROUTE_AT(next_goal,slot)];
        board_here=via==NEAR_GAP || via==FAR_GAP?2:1;
    }
    if (guide_key && (gates || next_goal==ITEM_COUNT)) {
        uint8_t at=cell+delta[ROUTE_AT(next_goal,slot)];
        if (gates && locked(at)) {
            bridge_hint=(heights[at]-bearing/QUARTER)&3;
            at_tide=sand(at);
        } else {
            if (HAS_TIDES) at_tide=sand(cell) || sand(at);
            if (next_goal==ITEM_COUNT && at!=EXIT_CELL && board_here!=2 && !IS_STORM)
                trail=at;
        }
    }
    dirty=1;
}
/* Keep the panel live while the director paints the next cover. The
 * lower half of map 1 is untouched by the cover or the page 0 load. */
void cross_water(void) BANKED {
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
/* sys_time advances once per VBlank, even inside multi-frame camera transfers.
 * Subtract modulo 256 so crossing an 8-bit boundary costs nothing extra. */
extern uint8_t frames_left,last_frame,clock_dirty;
void countdown(void) BANKED {
    uint8_t now=(uint8_t)sys_time;
    uint8_t elapsed=now-last_frame;
    last_frame=now;
    if (scene!=PLAY || radio || dial || battle || q_page) return;
    if (elapsed>=frames_left) {
        frames_left+=60;
        if (!--seconds_left) {
            dirty=1;
            scene=TIMEOUT;
            turn=step=busy=0;
#ifdef TT_CAMERA
            target_grade=grade;
#endif
        } else {
            /* Defer the division and OAM writes until after terrain DMA.
             * Doing that work before upload misses the VBlank deadline. */
            clock_dirty=1;
        }
    }
    frames_left-=elapsed;
}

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
/* Keep the custom pickup name on-screen while walking. Short goals
 * in the form FIND THE LAMPS share the existing art record. Seven cells
 * for progress, seven for the name, one space, five for the direction. */
static uint8_t named_goal(void) {
    const char *goal=(const char *)custom_art+8;
    for (uint8_t i=0;i<9;i++) if (goal[i]!="FIND THE "[i]) return 0;
    return goal[9] && strlen(goal+9)<=7;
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
#include "quest_hud.h"
static void logbook(void) {
    if (journal==2) {
        center(0,"LEAVE THIS ISLAND");
        center(1,"THIS ENDS YOUR RUN");
        center(2,"YOUR SAVE IS SAFE");
        center(3,"A LEAVE    B STAY");
        return;
    }
    if (quest && q_bag) {quest_bag(display_page^1);return;}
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
    /* The space glyph and its priority bits are constant. Clear the
     * whole staging area in RAM before the HUD reaches the scanline. */
    memset(line,112,sizeof line);
    memset(attr,135,sizeof attr);
#ifdef TT_CAMERA
    /* The gold map digits are sprites. Latch them only after the full
     * display is prepared. actors() turns DMA back on before presentation. */
    if (scene==HELP) DISABLE_OAM_DMA;
    if (!turn) for (i=15;i<21;i++)move_sprite(i,0,0);
    if (menu) {
        chart_text();
    } else if (q_page) {
        quest_card();
    } else if (quest && scene==SPAWN) {
        quest_cover();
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
        else if (total>=launch_at) center(2,landing[cell]?"B AND A TO FLY":"WALK TO A CLEAR PATH");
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
#ifdef TT_SOLO
        else if (scene==WON && plain_ending()) center(0,"MISSION CLEAR");
#endif
        else center(0,scene==WON?(chapter+1<itinerary[9]?"MISSION CLEAR":"FINAL BEACON LIT"):"TRANSMISSION");
        speech(radio,1);
        if (scene==PLAY && auto_walk) center(3,"PRESS A TO CONTINUE");
        else if (scene==PLAY && SPACE_THEME && total==ITEM_COUNT) center(3,"A   RETURN TO SHIP");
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
            if (!seconds_left && !carrying && total<ITEM_COUNT && named_goal() && !(quest && next_goal==1 && STOP.enemy)) {
                write_at(0,7,(const char *)custom_art+17);
                /* Avoid reading the counter as "zero of two lamps left". */
                if (i==2 && !custom_art[22]) write_at(0,13,"GO LEFT");
                else write_at(0,15,words[i]);
            } else {
                write_at(0,seconds_left?12:10,"GO");
                write_at(0,seconds_left?15:13,words[i]);
            }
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
        else if (detour) center(1,hint?"GO AROUND THE LEDGE":"GATE ON ANOTHER PATH");
        else if (blocked) center(1,"TRY ANOTHER WAY");
        else if (auto_walk && hold_a) center(1,hold_a<J_A?"HOLD A TO FOLLOW":"LET GO THEN HOLD A");
        else if (total==launch_at && GOAL==1 && !award && landing[cell]) center(1,auto_walk?"A WALK   B AND A FLY":"B AND A TO FLY");
        else if (auto_walk && hint) center(1,"HOLD A TO FOLLOW");
#ifdef TT_CAMERA

        else if (SPACE_THEME && (total==ITEM_COUNT || carrying) && total<launch_at) center(1,"RETURN TO SHIP");
        else if (carrying) center(1,custom_art[8]?"RETURN TO THE GATE":"TAKE KEY TO GATE");
        else if (total>=launch_at) center(1,landing[cell]?"B A FLY  START HELP":"WALK TO A CLEAR PATH");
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
    if (quest && scene==HELP && !journal) {
        say(3,"A MAP  RIGHT BAG  B");
    }
    if (quest && scene==PLAY && !IS_STORM && !q_page && !radio && !dial && !battle &&
        !turn && !caught && !airborne && !riding && !carrying && hint &&
        !bridge_hint && board_here!=2 && !seconds_left && guide_key && next_goal<ITEM_COUNT) {
        if (!next_goal) {
            if (!blocked && !danger && !at_tide && heights[cell]<4) {
                if (auto_walk && !hold_a) {
                    write_at(1,0,"HOLD A FOR          ");
                    write_at(1,11,STOP.npc);
                } else if (!auto_walk) {
                    write_at(1,0,"MEET                ");
                    write_at(1,5,STOP.npc);
                }
            }
        } else if (next_goal==1 && STOP.enemy) {
            write_at(0,7,STOP.enemy==1?"CLAW  ":"MOTH  ");
        }
    }
    if (TIME_LIMIT && !menu) {
        clock_digits();
        if (scene==SPAWN) write_at(*PAGE(0)?3:2,3,"S  PRESS START");
        else if (scene==WON && !radio) write_at(2,3,"S LEFT");
        else if (scene==PLAY && !radio && !dial) write_at(0,3,"S");
    }
    /* A victory may write two battery slots before drawing its reward.
     * Leave time for all four rows, including the last line of buttons,
     * to reach VRAM before the LCD starts scanning the window. */
    if ((menu || scene==HELP || scene==WON || (scene==PLAY && dial))
            && LY_REG>=42 && LY_REG<144) vsync();
    for (i=0;i<rows;++i) {
        VBK_REG=1; set_tiles(0,i,20,1,(uint8_t *)0x9800,attr[i]);
        VBK_REG=0; set_tiles(0,i,20,1,(uint8_t *)0x9800,line[i]);
    }
    dirty=0;
}

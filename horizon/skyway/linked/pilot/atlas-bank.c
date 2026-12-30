/* Campaign HUD, panels and checked saves live in MBC5 bank 59. */
#pragma bank 59
#include <gb/gb.h>
#include <stdint.h>
#include <string.h>
#define SCORE_RACE
#define ATLAS_SCORE_LIBRARY
#include "score.h"
#define INTRO 0
#define REST 2
#define WON 3
#define HUD ((uint8_t *)0xc800)
#define FONT 82
extern volatile uint8_t screen,route,unlocked,crew,pilot,muted,mission_kind,altitude,save_ok;
extern volatile int8_t lane,rock_x,target_x;
extern uint8_t select_hold,first_drop;
extern uint8_t story[256],atlas_flags[32];
extern uint16_t atlas_best[32];
extern uint8_t atlas_home,atlas_clears,atlas_clean;
extern volatile uint8_t site,gate,phase;
extern volatile uint16_t festival;
extern volatile uint8_t atlas_record_busy,practice,restocking,failure_reason,last_fast;
static void score_number(uint8_t at,uint16_t n){
    uint16_t place=10000;
    for(uint8_t i=0;i<5;i++){uint8_t digit=0;while(n>=place){n-=place;++digit;}HUD[at+i]=108+(digit?digit:10);place/=10;}
}
/* A direct lookup avoids per-character calls when changing every HUD
 * line, especially after a full five-row briefing or medal update. */
static const uint8_t tiles[64]={82,82,82,82,82,82,82,82,82,82,120,125,82,124,82,119,118,109,110,111,112,113,114,115,116,117,82,82,121,82,122,82,123,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,82,82,82,82,82};
#define glyph(c) tiles[(uint8_t)(c)-32]
static void line(uint8_t at,const char *s){
    uint8_t *dst=HUD+at;
    while(*s)*dst++=glyph(*s++);
}
static void center(uint8_t row,const char *s){line((row<<5)+((20-(uint8_t)strlen(s))>>1),s);}
static void pair(uint8_t at,uint8_t n){HUD[at]=glyph('0'+n/10);HUD[at+1]=glyph('0'+n%10);}

static void story_line(uint8_t row,uint8_t offset){
    memcpy(HUD+((uint16_t)row<<5),story+offset,20);
}
/* Patrol flights are optional branches, unlocked by the main story.
 * A tagged nine-bit medal field fits the unused score slot.
 * Existing campaign scores, route flags and both checksums stay intact. */
extern volatile uint8_t patrol,precise,early_call,hot_wins;
extern volatile uint8_t stage_mask,fast_passes,caches,guards,wing_hits,impacts,missed;
static uint8_t return_route,from_story,show_parade;
static uint16_t medals(void){
    return (atlas_best[31]&0xfe00u)==0xba00u?atlas_best[31]&511u:0;
}
static uint8_t medal_count(void){
    uint8_t n=0;
    for(uint16_t bits=medals();bits;bits>>=1)n+=bits&1;
    return n;
}
static uint8_t patrol_limit(void){
    static const uint8_t thresholds[9]={2,5,8,13,16,19,24,28,31};
    uint8_t n=0;
    while(n<9 && stage_mask>=thresholds[n])++n;
    return n;
}
static uint8_t tally(void){
    switch(patrol){
        case 1:return hot_wins;
        case 2:case 3:return precise;
        case 4:return fast_passes;
        case 5:return guards;
        case 6:return caches;
        case 7:return (impacts || missed)?0:gate>>1;
        case 8:return wing_hits;
        default:return precise;
    }
}
uint8_t atlas_patrol_award(const uint8_t *course) __banked {
    if(tally()<course[120])return 0;
    uint16_t before=medals();
    atlas_best[31]=0xba00u|before|(1u<<(patrol-1));
    show_parade=(patrol==9 || (before!=511 && medals()==511));
    return show_parade?2:1;
}
uint8_t atlas_patrol_menu(uint8_t edge,uint8_t helping) __banked {
    /* Down is a steering input throughout the interactive flypast. */
    if(screen==WON && (route==30 || (patrol && show_parade)))edge&=~J_DOWN;
    if(!patrol){
        if(!((screen==INTRO && helping==2 && (edge&J_UP)) ||
             (screen==WON && (edge&J_DOWN))))return 0;
        uint8_t n=patrol_limit();
        if(!n)return 3;
        from_story=screen==WON;
        return_route=route;
        patrol=n;
        return 1;
    }
    if((edge&J_DOWN) || (screen==WON && show_parade && (edge&J_START))){route=return_route;patrol=0;return 2;}
    if(from_story && screen==WON && (edge&(J_A|J_START))){
        route=return_route+1;practice=0;patrol=0;return 1;
    }
    if(screen==INTRO && (edge&J_UP))return 3;
    if((screen==INTRO && (edge&(J_LEFT|J_RIGHT))) ||
       (screen==WON && (edge&(J_A|J_START)))){
        uint8_t n=patrol_limit();
        if(edge&J_LEFT){if(!--patrol)patrol=n;}
        else if(++patrol>n)patrol=1;
        return 1;
    }
    return 0;
}
static void patrol_card(const uint8_t *course,uint8_t helping){
    if(screen==INTRO && !helping){
        center(0,(const char *)course);
        if(patrol_limit()>1){line(0,"<");line(19,">");}
        story_line(1,0);story_line(2,42);
        line(96,"WING");HUD[101]=glyph('0'+patrol);
        if(medals()&(1u<<(patrol-1)))HUD[102]=FONT+38;
        line(104,"DOWN ATLAS");
        center(4,crew?(pilot?"P2 START FLY B TIPS":"P1 START FLY B TIPS"):"START FLY  B TIPS");
    }else if(screen==INTRO){
        story_line(0,21);
        center(1,patrol==1?"HOLD A TAP B TO LAND":patrol==2?"FIRST HALF COUNTS":patrol==3?"SELECT RAFT AT START":
               patrol==4?"PASS AT BOOST SPEED":patrol==5?"THEN RELEASE TO TAP":patrol==6?"OPPOSITE THE LAVA":
               patrol==7?"ONE CHANCE PER LIFT":patrol==8?"A SENDS YOUR WING":"RAM THE NEXT ROCK");
        center(2,"KITS STAY IN HARBOR");
        line(99,"WINGS EARNED");HUD[112]=glyph('0'+medal_count());line(113,"/9");
        center(4,"B BACK  START FLY");
    }else if(screen==WON){
        if(show_parade && medals()==511){
            center(0,"ALL NINE WINGS");
            center(1,"YOU LEAD THE PATROL");
            center(2,festival<193?"STEER THE FLYPAST":festival<385?"SELECT FIREWORKS":"ESCORT AT TAKEOFF");
        }else{
            story_line(0,84);story_line(1,105);
            if(patrol==9 && medals()!=511)center(2,"EARN ALL NINE WINGS");
            else story_line(2,126);
        }
        line(96,"WINGS");HUD[102]=glyph('0'+medal_count());line(103,"/9");
        line(106,from_story?"A STORY":"A NEXT");
        center(4,atlas_record_busy?"SAVING FLIGHT":show_parade?"START ATLAS B REPLAY":"DOWN ATLAS B REPLAY");
    }else{
        center(0,failure_reason==9?"WRONG RAFT":failure_reason==10?"BROKEN STREAK":
                 failure_reason==8?"ONE MORE RUN":"CREW SAFE");
        story_line(1,0);story_line(2,21);
        center(3,"A RETRY  B BRIEF");
        center(4,"DOWN TO THE ATLAS");
    }
}
/* The atlas counts completed records, so returning to a destination never
 * invents more rescued people or rewrites the campaign save format. */
static void chart(void){
    static const uint8_t borders[9]={0,3,6,9,13,16,20,24,29};
    static const char *const places[9]={"THE TERN COAST","WILLOW AND FEN","LANTERN WATER","THE GLASS HEIGHTS","CINDER AND ORCHARD","THE BELL NARROWS","THE NORTHERN LIGHTS","THE STORM CROWN","THE WAY HOME"};
    uint8_t district=0;
    for(uint8_t i=0;i<9;i++)if(route>=borders[i])district=i;
    center(0,places[district]);
    for(uint8_t i=0;i<9;i++){
        uint8_t at=33+2*i;
        HUD[at]=glyph(i==district?'V':unlocked>=borders[i]?'O':'-');
        if(i<8)HUD[at+1]=glyph('-');
    }
    line(64,"HOME");pair(69,atlas_home);line(71,"/42");line(75,"WIN");pair(79,atlas_clears);line(81,"/31");
    line(96,"CLEAN");pair(102,atlas_clean);line(104,stage_mask==31 && atlas_clean<31?"/31 B NEXT":" DOWN CLOSE");
    if(patrol_limit()){
        line(128,"UP PATROL");line(139,"WINGS");HUD[145]=glyph('0'+medal_count());line(146,"/9");
    }else center(4,"B DETAILS START FLY");
}
static void route_choice(uint8_t at,const uint8_t *course){
    int8_t x=(int8_t)course[32+6*site];
    line(at,"RAFT");HUD[at+5]=glyph('1'+site);
    line(at+7,x< -12?"LEFT BANK":x>12?"RIGHT BANK":"MIDSTREAM");
}
void atlas_panel(uint8_t helping,const uint8_t *course,uint8_t route_count) __banked {
        memset(HUD,FONT,160);
        if(patrol && screen!=REST){patrol_card(course,helping);return;}
        if(screen==INTRO && helping==2){chart();}
        else if(screen==INTRO && !helping){
            center(0,(const char *)course);
            if(unlocked){line(0,"<");line(19,">");}
            if(restocking){center(1,"PEOPLE ARE HOME SAFE");center(2,"UP FOR ORIGINAL JOB");}
            else{
                if(first_drop)center(1,"ONLY PAD 1 WAITS");else story_line(1,0);
                if(practice)center(2,practice==2?"NO HITS OR MISSES":"UP FOR RELIEF RUN");else story_line(2,42);
            }
            center(3,crew?(pilot?"PILOT 2  B TIPS":"PILOT 1  B TIPS"):"SELECT 2P  B TIPS");
            center(4,"START FLY DOWN ATLAS");
        }else if(screen==INTRO || screen==REST){
            if(screen==REST)center(0,"PAUSED");else story_line(0,21);
            center(1,screen==REST?(muted?"A SOUND ON":"A MUTE SOUND"):mission_kind==5?"TAP B LOW A HIGH":mission_kind==4?"USE THE OPEN CHANNEL":mission_kind==1 || mission_kind==2?"TAP A AT THE CHIME":"B LIFT LOW A LAND");
            center(2,screen==REST && mission_kind!=4?"HOLD SELECT TO HOVER":route==0?"B SLOWS THE PLANE":course[127]?"FOLLOW THE BOAT LOW":course[31]?(atlas_flags[15]&1?"A B GUARD  A WING":"A B AT ROCK NOW"):mission_kind==3?"LOW OR B BRACES WIND":course[29]?"MID BAR TAP OTHER":"HOLD SELECT TO HOVER");
            if(screen==INTRO && crew)center(3,pilot?"P2 STEERS  P1 @ +":"P1 STEERS  P2 @ +");
            else if(screen==INTRO && route==0 && !save_ok)center(3,"BRING ALL 42 HOME");
            else if(screen==INTRO){line(96,"BEST");score_number(101,atlas_best[route]);line(108,atlas_flags[route]&4?"CACHE":atlas_flags[route]&2?"CLEAN":atlas_flags[route]&1?"CLEAR":"NEW");}
            else center(3,"B LEAVE  START FLY");
            center(4,screen==INTRO?"DOWN ATLAS  B BACK":"SAVE AT DESTINATION");
            if(screen==REST && route>=3 && (mission_kind==0 || mission_kind==3) && !(gate&1) && phase<96){
                memset(HUD+64,FONT,32);route_choice(64,course);
                memset(HUD+128,FONT,32);center(4,"SELECT CHOOSES RAFT");
            }
        }else if(screen==WON){
            if(practice==2){
                center(0,(atlas_flags[route]&2)?"CLEAN FLIGHT":"TRY A CLEAN FLIGHT");
                line(33,"CLEAN ROUTES");pair(46,atlas_clean);line(48,"/31");
                center(2,atlas_clean==31?"MASTER OF THE COAST":"NO HITS OR MISSES");
                center(3,atlas_clean==31?"SELECT FIREWORKS":"DOWN ATLAS");
                center(4,atlas_record_busy?"SAVING FLIGHT":atlas_clean==31?"A ATLAS  B REPLAY":"A NEXT  B REPLAY");
                return;
            }
            if(route==route_count-1){
                if(festival<193){
                    story_line(0,84);story_line(1,105);
                    pair(66,atlas_home);line(69,"PEOPLE HOME");
                }else if(festival<385){
                    center(0,"THE TERN PATROL");
                    line(33,"ROUTES FLOWN");pair(46,atlas_clears);line(48,"/31");
                    line(65,"CLEAN ROUTES");pair(78,atlas_clean);line(80,"/31");
                }else{
                    center(0,"WIND ATLAS");
                    center(1,atlas_clean==31?"31 CLEAN ROUTES":"THE HARBOR IS OPEN");
                    center(2,atlas_clean==31?"MASTER OF THE COAST":atlas_clears<31?"FLY THE LOST ROUTES":"TRY A CLEAN FLIGHT");
                }
                center(3,festival<193?"STEER THE FLYPAST":"SELECT FIREWORKS");
                center(4,atlas_record_busy?"SAVING FLIGHT":"A HOME  B REPLAY");
                return;
            }
            if(restocking){center(0,"FRESH FOOD DELIVERED");center(1,"THEY REMEMBER YOU");center(2,"THE ROUTE STAYS OPEN");}
            else{story_line(0,84);story_line(1,105);story_line(2,126);}
            center(3,route==route_count-1?"A HOME  B REPLAY":course[28]?"A SUPPLY  RIGHT GO":crew?"A NEXT  B REPLAY":"A BRIEF  START FLY");
            if(atlas_record_busy)center(4,"SAVING FLIGHT");
            else if((route==1 || route==4 || route==7 || route==12 || route==15 || route==18 || route==23 || route==27) && !restocking)
                center(4,"DOWN TO FLY PATROL");
            else if(mission_kind==0 || mission_kind==3){
                line(128,"HOME");pair(133,atlas_home);line(135,"/42");
                line(139,"PTS");score_number(143,atlas_best[route]);
            }else{line(128,"BEST");score_number(133,atlas_best[route]);line(140,atlas_flags[route]&4?"CACHE":atlas_flags[route]&2?"CLEAN":"SAVED");}
        }else{
            center(0,"CIRCLE BACK");center(1,"YOUR CREW IS SAFE");
            center(2,failure_reason==7?"BOOST PAST THE WAVE":failure_reason==4?"TAP WHEN PROMPTED":"RELEASE STEER EARLY");center(3,"A RETRY FLIGHT");
            center(4,"B RETURN TO HARBOR");
        }
}

extern volatile uint8_t stage_mask,supplies,chain,spoiled;
volatile uint8_t __at(0xc5e0) tide;
volatile uint8_t __at(0xc5ef) surge;
extern volatile uint8_t speed,tick,message,flash,impacts;
/* Boost opens breathing room from the broken spillway. A shared kit buys
 * a second chance if the water catches a slow aircraft. */
void atlas_escape_tick(void) __banked {
    /* Three sluices open in sequence. Fast routes get to see the wave
     * too. Speed clears it before the next rock, steering stays live. */
    uint8_t next=1+(gate>>2);
    if(surge<next){
        uint8_t height=next==1?54:next==2?67:78;
        surge=next;
        if(tide<height)tide=height;
        effect(FOAM);
    }
    if(tick&7)return;
    if(speed>=5){if(tide>2)tide-=2;}
    else if(speed<=2)++tide;
    else if(speed==3 && !(tick&63))++tide;
    if(tide>=96){
        chain=0;spoiled=1;++impacts;
        if(supplies && !patrol){--supplies;tide=48;message=13;flash=36;}
        else{failure_reason=7;screen=4;}
    }
}
/* The next visit delivers relief supplies to a rescued crew. Only the
 * active WRAM chapter changes. The map and story in ROM stay reusable. */
void atlas_relief(uint8_t *chapter) __banked {
    restocking=!patrol && save_ok && !practice && (atlas_flags[route]&1) && (mission_kind==0 || mission_kind==3 || mission_kind==5);
    if(restocking){
        chapter[16]>>=1;chapter[17]=chapter[16];
        uint8_t *to=chapter+32,*from=chapter+35;
        for(uint8_t j=0;j<chapter[16];j++){*to++=*from++;*to++=*from++;*to++=*from++;from+=3;}
        if(route==14)chapter[21]=chapter[126];
        chapter[25]=chapter[29]=chapter[31]=chapter[118]=chapter[127]=0;chapter[27]=mission_kind=1;
    }
}
static uint8_t valid_save(volatile uint8_t *s,uint8_t route_count){
    return s[0]==0x57 && s[1]==0x41 && s[2]==2 && s[3]<=route_count && s[4]<route_count && s[5]<2 && s[6]<2 && s[8]<4 &&
       s[7]==(s[1]^s[2]^s[3]^s[4]^s[5]^s[6]^s[8]^0x5a);
}
void atlas_save_campaign(uint8_t route_count) __banked{
    volatile uint8_t *s=(volatile uint8_t *)0xa000;
    *(volatile uint8_t *)0x0000=0x0a;
    *(volatile uint8_t *)0x4000=0;
    /* Keep a complete previous save before invalidating the live record.
     * Power loss during the backup copy leaves the live record valid. */
    if(valid_save(s,route_count)){
        s[16]=0;
        for(uint8_t i=1;i<9;i++)s[16+i]=s[i];
        s[16]=0x57;
    }
    s[0]=0;s[1]=0x41;s[2]=2;s[3]=stage_mask;s[4]=unlocked;s[5]=crew;s[6]=pilot;s[8]=supplies;
    s[7]=s[1]^s[2]^s[3]^s[4]^s[5]^s[6]^s[8]^0x5a;
    s[0]=0x57;
    *(volatile uint8_t *)0x0000=0;
    save_ok=1;
}
void atlas_read_campaign(uint8_t route_count) __banked{
    volatile uint8_t *s=(volatile uint8_t *)0xa000;
    *(volatile uint8_t *)0x0000=0x0a;
    *(volatile uint8_t *)0x4000=0;
    if(!valid_save(s,route_count))s+=16;
    if(valid_save(s,route_count)){
        stage_mask=s[3];route=unlocked=s[4];crew=s[5];pilot=s[6];supplies=s[8];save_ok=1;
    }
    *(volatile uint8_t *)0x0000=0;
}

#define PLAY 1
#define PASS 1
#define PERFECT 2
#define MISS 3
#define QUALIFY 4
#define drop (gate&1)
#define wrong (keys&(drop?J_B:J_A))
extern volatile uint8_t gate,goals,hovering,phase,message,missed,rings,action_taken,aligned,tick,guard_time,guard_cool;
extern volatile uint8_t site;
extern volatile uint8_t slack,wing_hits,threat,hazard_done;
#define WING 14
#define RUSH 15
/* Font aliases select the native button tiles, including their fill. */
#define A_KEY "@"
#define B_KEY "+"
static const char *direction(uint8_t guidance){
    return guidance==0?"GO RIGHT":guidance==1?"GO LEFT":
           guidance==2?"CLIMB":guidance==3?"DIVE":"ON LINE";
}
static void record_line(const uint8_t *course){
    uint8_t n=patrol?tally():0;
    if(n>course[120])n=course[120];
    if(mission_kind==4){
        pair(0,rings);HUD[2]=FONT+37;pair(3,goals);
        line(6,"WAVE");pair(10,tide);
        if(patrol){
            line(13,"PAIR");
            HUD[17]=glyph('0'+n);HUD[18]=FONT+37;HUD[19]=glyph('0'+course[120]);
        }else{
            line(14,supplies?"KIT":"TRY");HUD[18]=glyph(supplies?'0'+supplies:'3'-missed);
        }
        return;
    }
    uint8_t paired=mission_kind==0 || mission_kind==3 || mission_kind==5;
    uint8_t at=patrol?0:5;
    HUD[at]=glyph('0'+(paired?gate>>1:rings));HUD[at+1]=FONT+37;
    HUD[at+2]=glyph('0'+(paired?goals>>1:goals));
    if(patrol){
        static const char *const tag[9]={"RUSH","BEAT","ORDER","FAST","GUARD","CACHE","SAFE","RAM","PAIR"};
        line(5,tag[patrol-1]);
        HUD[11]=glyph('0'+n);HUD[12]=FONT+37;HUD[13]=glyph('0'+course[120]);
        line(16,"TRY");HUD[19]=glyph('0'+(patrol==7?1:3-missed));
    }else{
        line(0,mission_kind==5?"FIRE":mission_kind==2?"MAP":mission_kind==1?(route==30?"LAMP":"DROP"):"SAFE");
        if(message==RUSH)line(10,"RUSH BONUS");
        else if(message==WING)line(9,last_fast?"RAM 350 PTS":"RAM 250 PTS");
        else if(message==11)line(9,last_fast?"CACHE 250":"CACHE 150");
        else if(chain && (route==0 || (chain==2 && course[31] && phase>=24 && phase<140))){
            line(10,chain<2?"WING 1/2":course[31]?"WING READY":"WING 75PTS");
        }else{
            line(9,"KIT");HUD[13]=glyph('0'+supplies);line(15,"TRY");HUD[19]=glyph('3'-missed);
        }
    }
}
/* Keep the next decision on screen even when a bonus is still sparkling. */
void atlas_flight_panel(const uint8_t *course,uint8_t keys,uint8_t guidance) __banked {
    memset(HUD,FONT,64);
    if(select_hold==10 && mission_kind!=4 && !hovering){
        line(0,"HOVER");line(8,direction(guidance));line(32,"LET GO TO FLY");return;
    }
    /* This panel only tests the gate parity on paired rescue and
     * fire jobs. An unpaired mail drop has its own tap branch. */
    if(hovering){
        /* The meter gets its own verb, separate from the next action. */
        line(0,"SAFE");HUD[5]=glyph('0'+(gate>>1));HUD[6]=FONT+37;
        HUD[7]=glyph('0'+(goals>>1));line(9,drop?"LAND":"LIFT");
        uint16_t progress=(uint16_t)hovering*6u,at=course[25];
        for(uint8_t n=0;n<6;n++){
            HUD[14+n]=FONT+(progress>=at?44:45);at+=course[25];
        }
        if(slack){
            if(wrong)goto release_extra;
            line(32,aligned?"SLIPPING":direction(guidance));
            line(42,drop?"HOLD " A_KEY:"HOLD " B_KEY);
        }else if(course[127] && !drop && (target_x-lane>5 || lane-target_x>5))
            line(32,target_x<lane?"GO LEFT   HOLD " B_KEY:"GO RIGHT  HOLD " B_KEY);
        else if(course[29] && hovering>=course[25]/2 && hovering<course[25]/2+course[125])
            line(32,drop?"HOLD " A_KEY " TAP " B_KEY " TO RUSH":"HOLD " B_KEY " TAP " A_KEY " TO RUSH");
        else if(course[127] && !drop)
            line(32,"HOLD " B_KEY "  FOLLOW BOAT");
        else line(32,drop?"KEEP HOLDING " A_KEY:"KEEP HOLDING " B_KEY);
        return;
    }
    record_line(course);
    if(mission_kind==4 && ((tide>=72 && (phase<24 || phase>=174 || tide>=91)) || message==13)){
        line(32,message==13?"WAVE HIT KIT USED":"WAVE CLOSE " A_KEY " BOOST");return;
    }
    if(course[31] && phase>=24 && phase<140 && !hazard_done){
        uint8_t early=phase<(speed>=5?54:84);
        uint8_t need_guard=(patrol==9 && !early_call) || (patrol==5 && guards<course[120]);
        if(patrol==8 && chain==2 && !guard_time)goto ram;
        if(patrol==6 && caches<course[120]){
            int8_t dx=(rock_x>=0?-32:32)-lane;
            if(dx< -6 || dx>6)line(32,dx<0?"DIVE LEFT TO STAR":"DIVE RIGHT TO STAR");
            else line(32,altitude>19?"DIVE TO THE STAR":"ON STAR   " B_KEY " BRAKE");
            return;
        }
        if(guard_time)line(32,"GUARDED");
        /* In a no-miss ferry run a low prize is a distraction. Keep
         * broadcasting the position of the moving target instead. */
        else if(!threat && patrol<7 && mission_kind!=4 && (rock_x>=0?lane< -18:lane>18) && altitude<24)line(32,"LOW CACHE");
        else if(!threat && patrol!=8 && mission_kind!=4)line(32,aligned?"CLEAR":direction(guidance));
        /* In Wing Command and the spillway, a rock can cross only a
         * few frames before impact. Forecast it and keep steering live. */
        else if(early)line(32,aligned?"ROCK":direction(guidance));
        else if(chain==2 && (!need_guard || guard_cool)){
ram:        line(32,aligned?"WING READY":direction(guidance));
            line(43,(keys&J_B)?"RELEASE " B_KEY:"HOLD " A_KEY);return;
        }else if(guard_cool){line(32,rock_x>=0?"DODGE LEFT":"DODGE RIGHT");return;}
        else{
            line(32,aligned?(need_guard?"GUARD":"ROCK"):direction(guidance));
            line(42,(keys&(J_A|J_B))==(J_A|J_B)?"RELEASE":"PRESS " A_KEY " " B_KEY);return;
        }
        line(42,guard_time?direction(guidance):patrol==4?A_KEY " BOOST":
             chain==2 && !need_guard?A_KEY " RAM":
             early?A_KEY " " B_KEY " SOON":mission_kind==4?A_KEY " BOOST":B_KEY " BRAKE");
        return;
    }
    if(message>=9 && message<=WING && message!=13 && phase>=140 && phase<172){
        line(32,message==9?(failure_reason==6?"HIT LOST ONE TRY":"ROCK HIT KIT USED"):
             message==10?"GUARD HELD":message==WING?"WING STRIKE":
             message==12?"FAST CLEAR":"CACHE FOUND");
        if(message!=9)line(44,direction(guidance));
        return;
    }
    if(message==5 || message==MISS || message==QUALIFY){
        /* The next pass has already started. Spend these 26 frames
         * on the correction. Rafts need short taps to stop oversteer. */
        line(32,failure_reason==1?(course[127] || (course[25] && !drop)?"TAP THE D PAD":direction(guidance)):failure_reason==2?"KEEP HOLDING":
                failure_reason==3?"HOLD LONGER":"TAP AT CHIME");
        line(46,message==5?"KIT -1":"TRY -1");return;
    }
    if(mission_kind==4){
        line(32,aligned?"CHANNEL CLEAR":direction(guidance));
        if(!aligned)line(42,"TO CHANNEL");
        return;
    }
    if(mission_kind==1 || mission_kind==2 || mission_kind==5){
        uint8_t scoop=mission_kind==5 && !drop;
        if(action_taken){
            line(32,patrol==2?(early_call?"ON THE BEAT":"CHARTED BUT LATE"):mission_kind==5?(scoop?"WATER ABOARD":"FIRE OUT"):
                 mission_kind==2?"CHARTED":route==30?"BEACON LIT":route==2?"KIT SAVES ONE TRY":"PACK DROPPED");return;
        }
        if((keys&(J_A|J_B))==(J_A|J_B)){
            line(32,"LET GO OF BOTH FIRST");return;
        }
        if(!aligned){
            line(32,direction(guidance));
            line(42,scoop?"THEN TAP " B_KEY:"THEN TAP " A_KEY);return;
        }
        if(phase>=244){line(32,"TOO LATE  COME BACK");return;}
        if(keys&(scoop?J_B:J_A)){
            if(phase<172)line(32,scoop?"RELEASE " B_KEY " THEN WAIT":"RELEASE " A_KEY " THEN WAIT");
            else line(32,scoop?"RELEASE " B_KEY " THEN TAP " B_KEY:"RELEASE " A_KEY " THEN TAP " A_KEY);
            return;
        }
        if(phase<180){line(32,message==6?"WAIT FOR THE CHIME":scoop?"ON LINE  WAIT":"ON LINE  " B_KEY " BRAKE");return;}
        if(!scoop && (keys&J_B)){line(32,"RELEASE " B_KEY " THEN TAP " A_KEY);return;}
        if(scoop && (keys&J_A)){line(32,"RELEASE " A_KEY " THEN TAP " B_KEY);return;}
        line(32,scoop?"TAP " B_KEY " NOW TO SCOOP":mission_kind==5?"TAP " A_KEY " NOW TO DOUSE":
             mission_kind==2?"TAP " A_KEY " NOW TO CHART":route==30?"TAP " A_KEY " NOW TO LIGHT":"TAP " A_KEY " NOW TO DROP");
        return;
    }
    if(mission_kind==3 && phase<166 && (tick&127)>=(atlas_flags[22]&1?48:64) && (tick&127)<112 && !message){
        line(32,(gate&2)?"GUST LEFT  " B_KEY " BRACE":"GUST RIGHT " B_KEY " BRACE");return;
    }
    if(patrol==3 && !drop && phase<96 && site+1!=course[121+(gate>>1)]){
        line(32,"NEED");HUD[37]=glyph('0'+course[121+(gate>>1)]);
        line(39,"NOW");HUD[43]=glyph('1'+site);
        line(45,"SELECT");
        return;
    }
    if(!patrol && route>=3 && !drop && phase<72 && !message && !course[31]){
        line(9,"RAFT     ");HUD[14]=glyph('1'+site);line(16,"SEL ");
    }
    /* Carry the correction until the spare button is actually up.
     * A rock or a live rush has already had first choice of the chord. */
    if(wrong && (aligned || phase>=172 || (keys&(J_A|J_B))==(J_A|J_B) || message==PASS || message==PERFECT)){
release_extra:
        line(32,aligned?(drop?"HOLD " A_KEY:"HOLD " B_KEY):
             message==PASS?"ON BOARD":message==PERFECT?"SAVED":direction(guidance));
        line(41,drop?"LET GO OF " B_KEY:"LET GO OF " A_KEY);
        return;
    }
    line(32,message==PASS && (aligned || route>=10)?"ON BOARD":message==PERFECT && (aligned || route>=10)?"SAVED":
         aligned && course[127] && !drop?"FOLLOW":direction(guidance));
    line(42,drop?"HOLD " A_KEY:"HOLD " B_KEY);
}

/* Flight obstacle rules share bank59 with the campaign. Course and score
 * data stay in the current WRAM chapter. */
extern volatile uint8_t rock_h,caches,impacts,guards,fast_passes;
extern volatile uint8_t target_h;
extern volatile uint16_t points;
#define LOST 4
uint8_t atlas_obstacle(const uint8_t *course,uint8_t keys,uint8_t edge) __banked{
    static uint8_t fast_guard;
    uint8_t changed=0;
    if(!course[31])return 0;
    if(guard_time && !--guard_time)changed=1;
    if(guard_cool && !--guard_cool)changed=1;
    if((phase>=24 && phase<30) || (phase>=84 && phase<90) || (speed>=5 && phase>=54 && phase<60) || (phase>=172 && phase<178))changed=1;
    rock_x=target_x;rock_h=target_h;
    if(course[31]==3)rock_x+=(phase&64)?6:-6;
    if(patrol==6 && !hazard_done && caches<course[120])changed=1;
    if(phase<146 && !hazard_done){
        int8_t dx=lane-rock_x,dy=altitude-rock_h;
        uint8_t danger=dx>-(12+(course[31]<<1)) && dx<12+(course[31]<<1) && dy>-11 && dy<11;
        if(threat!=danger){threat=danger;changed=1;}
    }
    if((keys&(J_A|J_B))==(J_A|J_B) && (edge&(J_A|J_B)) && !guard_cool && phase<174){
        fast_guard=speed>=5;
        guard_time=30;guard_cool=(atlas_flags[15]&1)?66:90;effect(GUARD_CUE);changed=1;
    }
    if(phase>=72 && phase<140 && !(tick&15)){changed=1;if(phase<84 && !guard_time)effect(ALERT);}
    if(phase>=140 && !hazard_done){
        int8_t cx=lane-(rock_x>=0?-32:32),cy=altitude-14;
        hazard_done=1;last_fast=speed>=5;
        /* In Wing Command the entrusted squadron intercepts a rock on
         * the pilot's signal even when the lead plane is already clear.
         * An unarmed miss stays a safe dodge, never a wider hitbox. */
        if(threat || (patrol==8 && chain==2 && (keys&(J_A|J_B))==J_A)){
            if(guard_time){
                ++guards;points+=75;message=10;effect(HIT);
                /* At full speed a perfect guard buys the next crossing.
                 * This makes a guard/wing relay possible in the spillway. */
                if(last_fast || fast_guard)chain=2;
            }
            else if(chain==2 && (keys&(J_A|J_B))==J_A){
                ++wing_hits;chain=0;points+=250;message=WING;effect(WING_CUE);
            }
            else{chain=0;spoiled=1;++impacts;message=9;failure_reason=supplies && !patrol?5:6;effect(HURT);speed=2;
                if(patrol==7){screen=LOST;failure_reason=10;}
                else if(supplies && !patrol)--supplies;else if(++missed>=3)screen=LOST;
            }
            flash=26;changed=1;
        }else if(cx>-12 && cx<12 && cy>-10 && cy<10){
            ++caches;points+=150;if(!patrol && supplies<3)++supplies;chain=2;
            message=11;flash=26;effect(PICKUP);changed=1;
        }else{points+=25;if(last_fast){message=12;flash=18;effect(BOOST);changed=1;}}
        if(patrol==9){
            /* A pair is a real combination, not two unrelated totals.
             * Hit a guarded rock followed immediately by an escort ram. */
            if(threat && message==WING && early_call){
                ++precise;points+=200;
                if(tide>14)tide-=12;
            }
            early_call=(threat && message==10);
        }
        if(last_fast && message!=9){points+=100;++fast_passes;}
    }
    return changed;
}

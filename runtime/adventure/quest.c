#pragma bank 253
#include <gb/gb.h>
#include <stdint.h>
#include <string.h>
#include "definition.h"
#include "quest.h"
#include "models.h"
uint8_t spans[4],nspan,pushed,oldpos;
extern volatile uint8_t __at(0xc500) scene;
extern volatile uint8_t __at(0xc501) cell;
extern volatile uint8_t __at(0xc50d) radio;
extern volatile uint8_t __at(0xc517) caught;
extern volatile uint8_t __at(0xc516) ghost;
extern uint8_t danger;
uint8_t airbattle,direct,night,bolt,aim,shot,attacker,origin,miss,impact;
extern volatile uint8_t __at(0xc510) airborne;
static uint8_t cooldown,thrower,nearby,shield;
char lines[4][21];
uint8_t panel,props[4],hp,flash,lift,weather,unready;
static uint8_t hearts,stage,cycle,blessing,spoke,lit,wait,oldcrate;
const uint8_t quests[656]={'T','T','Q','U','E','S','T','2'};
#define SPEC (quests+16+128u*stage)
#define TEXT(n) ((const char *)(SPEC+12+21u*(n)))
#define RECORD ((volatile uint8_t *)0xa000)
static uint8_t valid(uint8_t s) {
    volatile uint8_t *p=RECORD+s;
    return p[0]==0xad && p[1]<quests[8] && p[2]==(uint8_t)(255-p[1]) &&
        p[3]==quests[9] && p[4]==quests[10] && p[5]==quests[11] && p[6]==quests[12] &&
        p[7]<=2 && p[8]==(uint8_t)(255-p[7]);
}
uint8_t load_game(void) BANKED {
    ENABLE_RAM_MBC5;
    uint8_t s=valid(0)?0:16;
    uint8_t level=0;
    blessing=0;
    if(valid(s)) {level=RECORD[s+1];blessing=RECORD[s+7];}
    DISABLE_RAM_MBC5;
    return level;
}
void clear_game(void) BANKED {
    ENABLE_RAM_MBC5;
    RECORD[0]=RECORD[16]=blessing=0;
    DISABLE_RAM_MBC5;
}
void save_game(uint8_t ch) BANKED {
    ENABLE_RAM_MBC5;
    /* Preserve the copy load_game would choose until its replacement is valid. */
    uint8_t first=valid(0)?16:0;
    if (!ch) blessing=0;
    for (uint8_t i=0;i<32;i+=16) {
        volatile uint8_t *p=RECORD+(i^first);
        p[0]=0;p[1]=ch;p[2]=255-ch;
        for(uint8_t j=3;j<7;j++) p[j]=quests[j+6];
        p[7]=blessing;p[8]=255-blessing;p[0]=0xad;
    }
    DISABLE_RAM_MBC5;
}
/* Each 8x16 object has transparent padding below its footprint. */
static const uint8_t symbols[6][32]={
 {60,0,126,60,255,126,189,102,189,102,126,60,255,90,126,36,102,0},
 {255,0,129,126,189,126,153,126,153,126,189,126,129,126,255,0},
 {0,0,0,0,0,0,60,0,126,60,255,126,129,126,255,0},
 {0,0,126,0,255,126,129,126,255,126,66,0,66,0,66,0},
 {1,1,6,6,12,12,24,24,24,24,12,12,6,6,1,1},
 {0,0,0,0,0,8,0,8,0,16}
};
static void check_gate(void) {
    unready=(props[0]&&!spoke)||(props[1]&&!lit)||hp;
}
void quest_init(uint8_t ch) BANKED {
    stage=ch;
    nspan=pushed=oldpos=0;
    for (uint8_t j=0;j<225;j++)
        if (heights[j]>=4 && heights[j]<=7 && nspan<4) spans[nspan++]=j;
    memcpy(props,SPEC,4);
    airbattle=SPEC[7];direct=SPEC[8];thrower=SPEC[9];night=SPEC[10];
    cooldown=72;bolt=shot=nearby=miss=impact=shield=0;
    oldcrate=props[1]; hp=SPEC[4];weather=SPEC[5];
    spoke=cycle=lift=panel=flash=lit=wait=0;
    hearts=blessing==2?4:3;
    check_gate();
    VBK_REG=1;
    set_sprite_data(44,12,(const uint8_t *)symbols);
    set_sprite_data(56,28,models);
    VBK_REG=0;
}
static uint8_t close(uint8_t at,uint8_t range) {
    if (!at) return 0;
    uint8_t a=cell%15,b=at%15,c=cell/15,d=at/15;
    return (a>b?a-b:b-a)+(c>d?c-d:d-c)<=range;
}
uint8_t interact(uint8_t foe) BANKED {
    if (hp && airbattle) return 1;
    if (hp && close(foe,blessing==1?3:2)) {
        if (!flash) {flash=20;--hp;check_gate();}
        return 1;
    }
    if (close(props[0],1)) {panel=1;return 1;}
    if (props[1]&&!lit && cell!=oldcrate && !close(props[1],1)) {props[1]=oldcrate;return 1;}
    if (hp) {miss=16;return 1;}
    return 0;
}
uint8_t answer(uint8_t key) BANKED {
    if (!(key&(J_A|J_B))) return 0;
    if (panel==1) {
        spoke=1; blessing=(key&J_A)?1:2;
        hearts=blessing==2?4:3;
        panel=2;check_gate();
    } else panel=0;
    return 1;
}
uint8_t obstruct(uint8_t to,uint8_t face) BANKED {
    if (props[3] && to==props[3] && lift) {wait=1;return 1;}
    if (to==props[1]&&!lit){
        static const int8_t dir[]={1,15,-1,-15};
        uint8_t next=to+dir[face];
        if (heights[next]!=heights[to] || next==props[0] || next==EXIT_CELL) return 1;
        pushed=10;oldpos=to;
        props[1]=next;
        if (next==props[2]) {lit=1;props[1]=props[2]=0;check_gate();panel=3;}
    }
    return 0;
}
void launch(void) BANKED {
    if (!shot && hp && !shield) {shot=1;origin=cell;}
}
uint8_t advance(void) BANKED {
    impact=0;
    if (pushed) --pushed;
    if(miss) --miss;
    if (shield && origin!=cell) {shield=0;return 1;}
    if(shot && ++shot==17){
        shot=0;flash=16;
        if (hp) --hp;
        if (!hp) bolt=0;
        else if (thrower) shield=1;
        check_gate();
        return 1;
    }
    if (hp && thrower) {
        if (bolt) {
            if (++bolt>=63) {
                if (aim==cell && (!airborne || airbattle)) impact=1;
                bolt=0;cooldown=50;
                return 1;
            }
        } else if (!cooldown) {
            aim=cell;attacker=ghost;bolt=1;return 1;
        } else --cooldown;
    }
    if (hp && nearby!=close(ghost,blessing==1?3:2)) {nearby=!nearby;return 1;}
    if (flash) --flash;
    if ((hp && flash==1) || miss==1) return 1;
    if (props[3]){
        if (++cycle>=128) cycle=0;
        uint8_t v=cycle<64?cycle:127-cycle;
        lift=v>31?(v-32)>>2:0;
        if (!lift && wait) {wait=0;return 1;}
    }
    return 0;
}
void hurt(void) BANKED {
    shield=shot=bolt=0;cooldown=72;
    if (hearts) --hearts;
    if (!hearts) {hearts=blessing==2?4:3;hp=SPEC[4];check_gate();}
}
#define put(n,s) strcpy(lines[n],s)
void quest_text(uint8_t ch,uint8_t count,uint8_t guide,uint8_t blocked,uint8_t bridge,uint8_t flying,int8_t turn) BANKED {
    for (uint8_t j=0;j<4;j++) lines[j][0]=0;
    if(panel==5) {put(0,"ERASE CHECKPOINT");put(1,"HOLD START TAP A");put(3,"B CANCEL");}
    else if(scene==0) {
        put(2,ch?"START TO CONTINUE":"PRESS START");
        put(3,ch?"SELECT TO ERASE":"B LEFT RIGHT TO TURN");
    }
    else if(scene==4) {put(0,"THE APPROACH");put(1,"A TO SKIP");}
    else if(scene==3) {
        put(0,"PAD WALK  B LR TURN");put(1,"B UP DOWN ZOOM");
        put(2,airbattle?(flying?"HOLD B TAP A TO LAND":"HOLD B TAP A TO FLY"):props[1]?"A TO RESET THE BOX":hp?"A STRIKES NEARBY":SPEC[6]?"HOLD B TAP A TO FLY":"SAVE AT NEXT AREA");
        put(3,"START TO RETURN");
    }
    else if(scene==2) {
        put(0,title);
        put(3,radio && radio<8 && *PAGE(radio+1)?"A TO CONTINUE":ch+1<quests[8]?"START NEXT AREA":"START PLAY AGAIN");
    }
    else if(radio){put(0,title);put(3,"A TO CONTINUE");}
    else if(panel==1) {
        put(0,TEXT(0));put(1,TEXT(1));put(2,"A LONGER STRIKE");put(3,"B EXTRA HEART");
    }
    else if(panel) {
        put(0,panel==2?(blessing==1?"LONG STRIKE":"EXTRA HEART"):panel==3?"GEARS ENGAGED":"GATE LOCKED");
        put(1,panel==2?TEXT(2):panel==3?TEXT(3):hp?"BEAT THE GUARD":!spoke&&props[0]?"FIND THE KEEPER":"PUSH BOX ON PLATE");
        put(3,"A TO CONTINUE");
    }
    else if(caught){put(0,"THE GUARD HIT YOU");put(1,"A TO STRIKE FIRST");}
    else if(turn){put(0,"TURNING");put(1,"RELEASE TO STOP");}
    else if(bridge && !flying && !hp && !props[1] && !unready){
        put(0,"LINE UP THE BRIDGE");
        put(1,bridge==2?"B RIGHT TWICE":bridge==3?"B LEFT TO CROSS":"B RIGHT TO CROSS");
    }
    else if(flying){
        if (airbattle && hp) {
            put(0,"AIR GUARD   3 HITS");lines[0][12]='0'+hp;
            if (shield || (bolt && aim==cell)) put(1,"MOVE TO DODGE");
            else put(1,"TAP A TO FIRE");
        } else {
            put(0,"IN FLIGHT");put(1,airbattle?"HOLD B TAP A TO LAND":"A LAND ON PATH");
        }
    }
    else {
        if (wait) put(0,"WAIT FOR LIFT");
        else if (props[0]&&!spoke) put(0,close(props[0],1)?"A TALK TO KEEPER":TEXT(4));
        else if (props[1]) put(0,"PUSH BOX ON PLATE");
        else if (hp) {put(0,"LIFE 3     GUARD 3");lines[0][5]='0'+hearts;lines[0][17]='0'+hp;}
        else if (count<ITEM_COUNT) {put(0,"KEYS   1 OF 3");lines[0][7]='0'+count;lines[0][12]='0'+ITEM_COUNT;}
        else put(0,"ENTER THE GATE");
        if (hp && airbattle) put(1,"HOLD B TAP A TO FLY");
        else if (hp && bolt && aim==cell) put(1,"DODGE NOW");
        else if (hp && miss>1) put(1,"TOO FAR   MOVE IN");
        else if (hp) put(1,close(ghost,blessing==1?3:2)?"A STRIKE NOW":"GET CLOSE THEN TAP A");
        else if (props[1]) put(1,"A RESET FROM AFAR");
        else if (props[0]&&!spoke) put(1,TEXT(0));
        else if (blocked) put(1,bridge?"B LR TURN BRIDGE":"TRY ANOTHER PATH");
        else if (airbattle || (SPEC[6] && count>=SPEC[6])) put(1,"HOLD B TAP A TO FLY");
        else put(1,guide==J_RIGHT?"RIGHT    START HELP":guide==J_LEFT?"LEFT     START HELP":guide==J_UP?"UP       START HELP":guide==J_DOWN?"DOWN     START HELP":"START HELP");
    }
}

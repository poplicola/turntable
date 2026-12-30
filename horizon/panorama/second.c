// Link just the unused tail of a graphics bank. All calls are synchronous.
#pragma bank 1
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "second.h"

typedef struct {
    const char *name;
    Byte room, group, power, delay, a,b,c;
    Word pattern, answer;
    Byte moves, rule;
} Route;
// Power 0 refills on calls, 1 at the arch, 2 never. Pickup masks name
// the moths in the map. Repeat the same two bits for either pickup order.
static const Route routes[]={
    {"FORKED TIDE",1,2,0,2, 3,3,4, 410,82,5,0},
    {"EAST WIND",2,3,0,3, 2,4,1, 418,389,5,0},
    {"GLASS LOOP",4,3,0,4, 2,4,1, 208,82,5,1},
    {"COAL RUN",3,2,0,5, 3,3,4, 155,179,6,1},
    {"LONG NIGHT",0,3,0,6, 1,4,2, 410,389,5,2},
    {"LAST EMBER",5,1,1,7, 1,6,6, 257,443,7,2},
    {"DARK TIDE",1,3,2,5, 1,4,2, 89,349,6,0},
    {"SINGLE SPARK",4,3,1,6, 2,1,4, 163,462,6,1},
    {"ECLIPSE",2,3,2,7, 2,1,4, 23,383,8,2}
};
static const Word flips[3][9]={
    {11,23,38,89,186,308,200,464,416},
    {17,42,20,138,341,162,80,168,272},
    {27,63,54,219,511,438,216,504,432}
};
static const char *const goals[]={"","Bring 1 blue","Bring 2 gold","Bring all 3"};
static const char *const types[]={"@ Flip a cross","@ Flip an X","@ Flip a square"};
#define BOOK ((volatile Byte *)0xbfc0)
static Byte check(volatile Byte *r){
    Byte k=0xad;
    for(Byte i=1;i<7;i++)k=(k<<1)^(k>>7)^r[i];
    return k;
}
static Byte valid(volatile Byte *r){
    return r[0]==77 && r[1]==50 && r[2]<=6 && (r[3]>>3)<=5 && r[5]<2 &&
           r[6]<=36 && r[7]==check(r);
}
void quest_load(void){
    memset((void*)&quest,0,sizeof(Quest));
    ENABLE_RAM;SWITCH_RAM(0);
    for(Byte i=0;i<2;i++){
        volatile Byte *r=BOOK+i*8;
        if(!valid(r))continue;
        if(r[2]>quest.completed)quest.completed=r[2];
        quest.trials|=r[3]&7;quest.ticket=r[3]>>3;
        quest.wings|=r[4]|((Word)r[5]<<8);
        if(r[6]>quest.best)quest.best=r[6];
    }
    DISABLE_RAM;
    quest.mode=1;
}
void quest_save(void){
    ENABLE_RAM;SWITCH_RAM(0);
    for(Byte i=0;i<2;i++){
        volatile Byte *r=BOOK+i*8;
        r[0]=0;r[1]=50;r[2]=quest.completed;r[3]=quest.trials|(quest.ticket<<3);
        r[4]=quest.wings;r[5]=quest.wings>>8;r[6]=quest.best;
        r[7]=check(r);r[0]=77;
    }
    DISABLE_RAM;
}
void quest_pick(Byte input){
    if(input&(J_B|J_SELECT|J_UP|J_DOWN)){
        if(input&J_UP)quest.mode=SECOND;
        else if(input&J_DOWN)quest.mode=TRIAL;
        else quest.mode=quest.mode==1?0:!quest.mode?SECOND:quest.mode==SECOND?TRIAL:1;
        quest.stage=quest.mode==TRIAL?6:quest.completed<6?quest.completed:5;
    }else if(quest.mode>=SECOND){
        Byte lo=quest.mode==TRIAL?6:0;
        Byte hi=lo?8:quest.completed<6?quest.completed:5;
        if(input&J_LEFT)quest.stage=quest.stage==lo?hi:quest.stage-1;
        if(input&J_RIGHT)quest.stage=quest.stage==hi?lo:quest.stage+1;
    }
}
static Byte wing(void){return (quest.wings&(1u<<quest.stage))!=0;}
static Byte count_wings(void){
    Word m=quest.wings;Byte n=0;
    while(m){n+=m&1;m>>=1;}
    return n;
}
void quest_menu(void){
    if(quest.mode<SECOND){
        text(0,quest.mode?"NIGHT WATCH":"QUIET TRAIL");
        text(1,quest.mode?"18 moths":"No shade");
        text(3,"@ Play # Mode");
        text(4,"^ Second Watch");text(5,"~ Trials");
    }else if(LOCKED_TRIAL){
        text(0,"= TRIAL 1/3");panel[15]=glyph('1'+quest.stage-6);
        text(1,routes[quest.stage].name);
        text(3,"^ Second Watch");
        text(4,"Clear stage 2");panel[32*4+19]=glyph('0'+TRIAL_GATE);
        text(5,"Locked # Back");
    }else{
        Byte trial=quest.mode==TRIAL;
        text(0,trial?"TRIALS":"SECOND WATCH");
        text(1,trial?"Trial 1/3":"Stage 1/6");
        panel[32+13]=glyph('1'+quest.stage-(trial?6:0));
        if(wing())panel[32+18]=46;
        else if(trial ? quest.trials&(1<<(quest.stage-6)):quest.stage<quest.completed)panel[32+18]=48;
        text(3,routes[quest.stage].name);
        text(4,quest.stage && quest.stage==quest.ticket?"= 2 flashes":trial?"= Pick trial":"= Pick stage");
        text(5,"@ Play # Mode");
    }
}
void quest_start(void){
    const Route *r=routes+quest.stage;
    quest.award=quest.stage && quest.stage==quest.ticket;
    quest.finale=0;
    quest.room=r->room;quest.first=r->group;quest.power=r->power;
    quest.speed=r->delay;quest.order[0]=r->a;quest.order[1]=r->b;
    quest.order[2]=r->c;quest.order[3]=0;
    quest.seed=r->pattern;quest.solution=r->answer;
    quest.limit=r->moves;quest.rule=r->rule;
}
void quest_plan(Byte focused){
    Byte first=quest.first;
    text(0,routes[quest.stage].name);
    if(first==3)text(1,focused?"1 trip  @Call":"1 trip  ^Walk");
    else text(1,focused?"2 trips @Call":"2 trips =Turn");
    memset(panel+71,47,12);
    text(3,first==3?"Bring all 3":first==2?"Bring 2 gold":"Bring 1 blue");
    text(4,"to the arch");
    text(5,first==3?"together":first==2?"Then 1 blue":"Then 2 gold");
}
void quest_pause(Byte help){
    if(help==0){
        text(0,"PAUSED");text(1,"= Field guide");
        text(2,music_off?"Select BGM Off":"Select BGM On ");
        text(3,"Start Resume");text(4,"@ Retry room");text(5,"# Title");
    }else if(help==1){
        text(0,"CONTROLS  1/3");text(1,"= Turn ^ Walk");
        text(2,"#+= Fine aim");
        text(3,"@ Call moth");text(4,!quest.mode?"Select  Pins":quest.mode>=SECOND && quest.power==2?"No flashes":"# Stun shade");
        text(5,"Start Resume");
    }else if(help==2){
        text(0,"RESCUE    2/3");
        if(quest.mode>=SECOND){
            if(quest.first<3){
                text(1,quest.first==2?"2 gold first":"1 blue first");
                text(2,quest.first==2?"Then 1 blue":"Then 2 gold");
                text(3,"Walk through");
                text(4,"other moths");
            }else{
                text(1,"To the arch");text(2,"All 3 at once");
                memset(panel+103,47,12);text(4,"Find lit pins");
            }
        }else if(quest.mode){
            text(1,"Find lit pins");text(2,"At the arch");text(3,"Bag   1  2  3");text(4,"Pts   1  3  6");
        }else{
            text(1,"Find lit pins");text(2,"Call them all");text(3,"then head for");text(4,"the arch");
        }
        text(5,"Start Resume");
    }else{
        text(0,"GATES     3/3");text(1,"Start resets");
        if(quest.mode>=SECOND){
            if(wing()){text(2,"* Wing saved");text(3,"Keep it even");text(4,"with a hint");}
            else if(quest.caught){text(2,"Caught!");text(3,"Retry room");text(4,"for a wing");}
            else{text(2,"* Win a wing");text(3,"No catches");text(4,"No hints");}
        }else if(quest.mode){
            text(2,"First Sun");text(3,"30 points");text(4,"No hints");
        }else{
            text(2,"@ Flip lamps");text(3,"Hold # Hint");text(4,"Light all");
        }
        text(5,"Start Resume");
    }
}
void quest_goal(Byte need,Byte carried,Byte loss){
    text(0,routes[quest.stage].name);
    if(loss && !carried && !wing()){text(5,"Wing missed");return;}
    text(5,carried==need?"Bag full":need==2 && carried?"1 more gold":goals[need]);
}
Word quest_flip(Byte cursor){return flips[quest.rule][cursor];}
void hint_controls(void){
    line(2,"Hold # Hint");
    if(quest.hold && quest.hold<HINT_TICKS){
        memset(panel+100,47,HINT_TICKS);
        memset(panel+100,46,quest.hold);
    }else line(3,"Start Reset");
}
void quest_board(Byte moves,Byte hint){
    line(0,"LIGHT ALL  0 MOVES");panel[12]=glyph('0'+moves);
    if(!moves){line(2,"The gate went dark");line(4,"Start  Retry");return;}
    line(1,hint?"@ Flip this lamp":types[quest.rule]);
    hint_controls();
    if(wing())line(4,"* Wing already won");
    else if(quest.caught)line(4,"Caught: no wing");
    else line(4,quest.hinted?"Hint used: no wing":"No wing with a hint");
    if(quest.stage<5)line(5,quest.hinted?"No bonus flash":"No hint: +1 flash");
    else if(quest.hinted && (quest.caught || wing()))line(5,"Hint used");
}
void quest_finish(void){
    quest.unlocked=0;
    if(quest.stage<6){
        if(quest.stage==quest.completed){
            ++quest.completed;
            quest.unlocked=!(quest.completed&1);
        }
        quest.ticket=quest.award?quest.stage+1:0;
    }else quest.trials|=1<<(quest.stage-6);
    quest.finale=quest.stage==5?8:0;
    if(!quest.caught && !quest.hinted){
        quest.wings|=1u<<quest.stage;
        if(count_wings()==9)quest.finale=9;
    }
    quest_save();
}
void quest_result(void){
    Byte t=quest.stage;
    line(0,t==5?"SECOND WATCH CLEAR":t>=6?"TRIAL CLEAR":"GATE OPEN");
    if(quest.finale==9)line(1,"* All nine wings *");
    else if(!quest.caught && !quest.hinted)line(1,"* Wing won  0/9");
    else line(1,"Wings 0/9");
    if(quest.finale!=9)panel[32+(!quest.caught && !quest.hinted?14:11)]=glyph('0'+count_wings());
    if(quest.award)line(2,"Next: 2 flashes");
    else if(quest.finale)line(2,quest.finale==9?"The sky is yours":"Six beacons burn");
    if(quest.caught || quest.hinted){
        if(wing())line(3,"* Wing still saved");
        else line(3,quest.caught?"Caught: no wing":"Hint used: no wing");
    }
    if(quest.unlocked)line(4,t==1?"Trial 1 unlocked":t==3?"Trial 2 unlocked":"Trial 3 unlocked");
    else if(t<5)line(4,routes[t+1].name);
    else line(4,routes[t].name);
    line(5,t<5?"@ Next    # Title":"@ Title");
}

// Remap stone, glass, flame and gate highlights with the LCD off.
// Geometry, navigable space and the three moth colors remain unchanged.
static const Word colours[][32]={
    {0x1002,0x1c26,0x304c,0x5155, 0x1403,0x24ad,0x3db3,0x5edf,
     0x10a3,0x1d69,0x2a75,0x4fbf, 0x1084,0x21b2,0x36dd,0x63ff,
     0x1003,0x2053,0x29df,0x42ff, 0x1065,0x1c79,0x1ebf,0x6bff,
     0x1403,0x2cf1,0x4dbb,0x5a9f, 0x1002,0x292e,0x371f,0x6fff},
    {0x1001,0x14c2,0x2584,0x426b, 0x1022,0x2184,0x32b0,0x5ff6,
     0x0c82,0x20e3,0x4a05,0x7f90, 0x1481,0x2da2,0x43a5,0x77f2,
     0x1003,0x4110,0x6dd6,0x7efc, 0x1c24,0x40ad,0x36f8,0x63ff,
     0x1421,0x30a7,0x55b1,0x7f6a, 0x0c22,0x2607,0x3b5e,0x73fe},
    {0x1002,0x2846,0x44aa,0x694f, 0x1803,0x38e9,0x59b3,0x7efb,
     0x1065,0x38c8,0x6dd1,0x7efb, 0x2084,0x59ad,0x7e8e,0x7ffb,
     0x1441,0x306f,0x5096,0x7d9c, 0x1424,0x3cb4,0x5ddf,0x73fe,
     0x2004,0x3d0a,0x76b0,0x7ff5, 0x1022,0x30ec,0x3afc,0x73fe}
};
void quest_light(void){set_bkg_palette(0,8,colours[(quest.stage+quest.stage/6)%3]);}
void quest_clock(Byte wait){
    Byte left=1;
    while(wait>30){wait-=30;++left;}
    text(2,"Wakes in 0s");
    panel[80]=glyph('0'+left);
}

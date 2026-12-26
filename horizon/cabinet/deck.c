#pragma bank 1
#include "arc.h"
#include "score.h"
#ifndef FINISH_MIX
#define FINISH_MIX WIN_MIX
#endif
void select_track(void) BANKED{
    tune(SCORE);
}
void audio(uint8_t fx) BANKED{
    if(fx)effect(fx);
    uint8_t mix=TITLE_MIX;
    if(g.state==PLAY)mix=g.mode==TACTICS?FINAL_MIX:(g.mode==FLIGHT || (g.mode==GOLF && g.anim))?RUSH_MIX:FIELD_MIX;
    else if(g.state==PAUSE || g.state==GUIDE)mix=PAUSE_MIX;
    else if(g.state==WON)mix=GAME_END?FINISH_MIX:WIN_MIX;
    else if(g.state==LOST)mix=LOSS_MIX;
    play_score(mix);
}
/* ASCII 32..90 to signed background tile. */
static const uint8_t tile[]={86,127,86,86,86,86,86,86,86,86,86,123,86,86,86,86,122,113,114,115,116,117,118,119,120,121,86,86,124,126,125,86,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112};
static void text(uint8_t y,uint8_t x,const char* s){
    uint8_t *at=LINE+32*y+x;
    while(*s && x++<20){
        char c=*s++;
        *at++=tile[c-' '];
    }
}
static void mid(uint8_t y,const char *s){text(y,(20-strlen(s))>>1,s);}
static void num(uint8_t y,uint8_t x,uint8_t n){
    char b[3]={'0'+n/10,'0'+n%10,0};
    text(y,x,b);
}
static const char* goals[]={"KEYS THEN ARCH","SINK THE BALL","RINGS THEN ARCH","CLEAR THEN EXIT","FILL ALL PADS"};
static const char* moves[]={"A WAIT   B+LR TURN","AIM LR  POWER UD","A HEIGHT  B+LR TURN","A HIT   B+A HEAL","MOVE TO PUSH"};
static const char* guides[][3]={
    {"GET EVERY KEY","DODGE PATROL MARKS","A TO WAIT ONE TURN"},
    {"LEFT RIGHT TO AIM","UP DOWN FOR POWER","UPHILL NEEDS POWER"},
    {"TAKE RINGS IN ORDER","A HIGH OR LOW","GREEN = RIGHT HEIGHT"},
    {"A HITS NEXT TO YOU","B+A HEAL ONCE","FOES STEP THEN HIT"},
    {"PUSH BOXES TO PADS","ICE KEEPS THEM GOING","SELECT RESTORES ROOM"}
};
static const char *compass[]={"UP","RIGHT","DOWN","LEFT","UP RIGHT","DOWN RIGHT","DOWN LEFT","UP LEFT"};
static const uint8_t order[]={0,2,4,6,1,3,5,7};
static const uint8_t compass_index[]={0,4,1,5,2,6,3,7};
static void lesson(void){
    if(g.used>=PAR){mid(2,"FINISH");return;}
    uint8_t d=HINT&7;
    if(g.mode==GOLF){
        uint8_t a=(order[d]+2*(g.angle>>4))&7;
        text(2,0,compass[compass_index[a]]);
        text(2,11,"POWER");num(2,17,HINT>>3);
        mid(3,g.notice==9?"MATCH AIM AND POWER":g.aim==a && g.force==(HINT>>3)?"PRESS A TO PUTT":"LR AIM   UD POWER");
    }else{
        const char *s=d<4?compass[(d+(g.angle>>4))&3]:
            g.mode==VAULT?"A TO WAIT":g.mode==TACTICS?(d==5?"B+A TO HEAL":"A TO HIT"):g.phase?"A TO DIVE":"A TO CLIMB";
        mid(2,s);mid(3,g.notice==9?"TRY THE MOVE ABOVE":g.mode==TACTICS?(g.phase?"FOES HIT NEXT":"FOES MOVE NEXT"):"GUIDE   START PAUSE");
    }
}
void hud(void) BANKED{
    memset(LINE,86,128);
    uint8_t mode=g.mode;
    if(g.state==TITLE){
        mid(0,HEADER);mid(1,goals[mode]);mid(2,"START PLAY   A HELP");
        mid(3,g.stage_count>FIELD(2)?"< GAME >  SEL STAGES":"SELECT STAGE  B TURN");
    }else if(g.state==PICK){
        text(0,0,LABEL);num(0,18,FIELD(1));
        if(!g.best)text(1,0,"NEW");
        else if(g.best==ASSISTED)text(1,0,"GUIDED");
        else{text(1,0,"BEST");num(1,5,g.best);}
        text(1,11,"PAR");num(1,15,PAR);
        mid(2,"< STAGE >    A PLAY");mid(3,g.best?"B BACK  SELECT ERASE":"B BACK");
    }else if(g.state==CONFIRM){
        mid(0,"ERASE THIS RECORD");mid(1,LABEL);mid(2,"B KEEP");mid(3,"START TO ERASE");
    }else if(g.state==GUIDE){
        for(uint8_t i=0;i!=3;i++)mid(i,guides[mode][i]);
        mid(3,"B+LR TURN   A PLAY");
    }else if(g.state==PAUSE){
        mid(0,LABEL);mid(1,g.coach?"A STOP GUIDE":g.detour?"A RESTART WITH GUIDE":"A SHOW NEXT MOVE");
        mid(2,"SELECT RETRY");mid(3,"START BACK    B MENU");
    }else if(g.state==WON){
        mid(0,GAME_END?"JOURNEY COMPLETE!":"STAGE CLEAR");
        mid(1,LABEL);text(2,0,mode==GOLF?"SHOTS":"TURNS");num(2,6,g.used);
        if(g.helped)text(2,11,"GUIDED");else if(g.used==PAR)text(2,11,"PERFECT!");else{text(2,11,"PAR");num(2,17,PAR);}
        mid(3,GAME_END?"START FOR MENU":"START NEXT STAGE >");
    }else if(g.state==LOST){
        mid(0,g.notice==8?"GUARD CAUGHT YOU":g.hp?"OUT OF MOVES":"OUT OF HEARTS");
        mid(1,LABEL);mid(2,"A TO RETRY");mid(3,"B FOR MENU");
    }else{
        text(0,0,LABEL);num(0,18,FIELD(1));
        text(1,0,mode==GOLF?"SHOTS":mode==FLIGHT?"FUEL":"TURNS");
        num(1,6,g.limit-g.used);
        if(mode==GOLF){text(1,10,"POWER");num(1,17,g.force);}
        else if(mode==TACTICS){text(1,10,"HEARTS");num(1,17,g.hp);}
        else {text(1,9,mode==VAULT?"KEYS":mode==SLIDE?"PADS":g.phase?"HIGH":"LOW");LINE[46]=86+(g.items?26+g.items:36);text(1,16,"OF");LINE[51]=86+26+COUNT;}
        if(g.coach){lesson();return;}
        if(g.notice)mid(2,g.notice==1?"BLOCKED":g.notice==2?"KEY FOUND":g.notice==3?"RING CLEAR":g.notice==4?"HEALED":g.notice==5?"TOO FAR":g.notice==6?"HIT":g.notice==7?"NEED MORE HEIGHT":"TRY ANOTHER WAY");
        else if(mode==TACTICS)mid(2,g.phase?"FOES ATTACK NEXT":"FOES MOVE NEXT");
        else if(mode==FLIGHT)mid(2,g.items==COUNT?"LAND AT ARCH":TOKEN(g.items*2+1)?"NEXT HIGH RING":"NEXT LOW RING");
        else if(mode==GOLF)mid(2,"LR AIM    UD POWER");
        else mid(2,g.items==COUNT && mode==VAULT?"REACH THE ARCH":goals[mode]);
        mid(3,mode==TACTICS && !g.potion?"A HIT   HEAL USED":mode==GOLF?"A PUTT    B+LR TURN":mode==SLIDE?"PUSH   B+LR TURN":moves[mode]);
    }
}

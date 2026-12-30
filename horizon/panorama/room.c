/* Mothlight, Lanterns. Compact panorama reader using three bands.
 * SCX gives pixel yaw between tile boundaries. Switch the strip,
 * map, actors and fine scroll on the same vertical blank. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <gb/isr.h>
#include <stdint.h>
#include <string.h>
#include "tables.h"
typedef uint8_t U;
typedef int8_t I;
typedef uint16_t W;
typedef int16_t S;
#include "room.h"
#define UPPER 0x87
#define NONE 255
#define actorPal 8
typedef struct {
    W angle;
    U range, width;
    W open,folded;
    U clear,index;
} Figure;
typedef struct {
    U x,y;
    W next[9];
    Figure object[4];
    W camera,spare;
} Spot;
typedef struct {
    W bank,angle;
    U state,mask,challenge,focus,found,guide,x,y,objects,late,delay,peak;
    W views;
    U hits,blocked,seam,clear,thin,left,right,maxrow,status;
} State;
volatile State __at(0xc500) g;
U __at(0xc800) attr[384];
U __at(0xca00) panel[192];
static Spot room;
#ifdef AFTERGLOW
#define CAMERA room.camera
#else
#define CAMERA (g.bank-16)
#endif
volatile U __at(0xc51b) level;
// The shade advances one cell at a time. Each viewpoint stores the
// bearing, visibility and next hop for each possible shade position.
typedef struct { W bearing; U range,next; } Chase;
typedef struct {
    U cargo,carried,safe,shade,wait,stun,flare,loss,score,prior,banner,best;
    Chase sight;
    U contact;
} Watch;
volatile Watch __at(0xc51c) w;
static Level active;
U bases[3];
static void enter(U index,U state);
static volatile U display,scroll;
static U page,prev,keys,press,pending,beat,waiting,notice,blink,choice,saved[2],clock0,flash;
#ifdef AFTERGLOW
#include "second.h"
#define choice quest.mode
#define EXTRA (choice>=SECOND)
#define POWER quest.power
#define SPARE quest.reserve
#define MAP_QUEST bank(levels[0].native)
static U briefing;
// Run while the DMA source is in WRAM. The next expansion selects
// its own low bank byte and all six rooms fit in the low 4 MiB.
static void score(void){
    U danger=0;
    if(g.state==PLAY && w.carried && !w.stun && !(POWER==2 && w.shade==active.den && w.wait))
        danger=w.sight.range<=10?2:1;
    rROMB0=MUSIC_BANK;
    nocturne(g.state,danger);
}
static U needed(void){return w.safe?3-w.safe:quest.first;}
static U eligible(void){
    if(!EXTRA)return g.mask;
    if(w.carried>=needed())return 0;
    return g.mask & quest.order[g.found];
}
#else
#define POWER 0
#define SPARE 0
#define eligible() g.mask
#endif
static U onScreen[2],distance[2],tileUpload[2],castX,castY;
static I rotation;
static S carryX,carryY;
void chart_line(void) __naked {
    __asm
        push af
        ld a,#0x97
        ldh (#0x40),a
        xor a
        ldh (#0x43),a
        pop af
        reti
    __endasm;
}
ISR_VECTOR(VECTOR_STAT,chart_line)
static void start_scene(void){LCDC_REG=display;SCX_REG=scroll;}
static void bank(W b){rROMB1=(U)(b>>8);rROMB0=(U)b;}
static void finish(void){while(!(HDMA5_REG&128)){}}
static void send(W from,W to,U n,U h){
    HDMA1_REG=from>>8;HDMA2_REG=from;
    HDMA3_REG=(to>>8)&31;HDMA4_REG=to;
    if(h){
        while(LY_REG>=144 || !(STAT_REG&3)){}
        HDMA5_REG=0x80|(n-1);
    }else HDMA5_REG=n-1;
}
/* 256 collision records per bank. View numbers start at 16. */
static const U *metadata(W b){
    W id=b-16;
    bank(active.meta+(id>>8));
    return (const U *)(0x4000u+((U)id*64u));
}
static void indices(U col){
    W record=CAMERA;
    bank(active.indices+(record>>3));
    const U *first=(const U *)(0x4000u+((record&7)<<11));
    if(w.carried){
        const Chase *route=(const Chase *)(first+1920);
        w.sight=route[w.shade];
    }
    U before=col>59?80-col:21;
    W len=(W)before*24;
    memcpy((void*)0xc200,first+(W)col*24,len);
    if(before!=21)memcpy((void*)(0xc200u+len),first,504-len);
}
volatile U __at(0xc540) timing[12];
static void stamp(U index){
    U row=LY_REG;
    if(row<144&&timing[index]<row)timing[index]=row;
}
static void locate(W b){
    memcpy(&room,metadata(b),sizeof(Spot));
    g.bank=b;g.x=room.x;g.y=room.y;
}
static I sine(W a) {
    if(a>=320)return a>=480?-wave[640-a]:-wave[a-320];
    return a>=160?wave[320-a]:wave[a];
}
static S angle(W target){
    S d=(S)target-(S)g.angle;
    if(d>319)d-=640;
    if(d<-320)d+=640;
    return d;
}
static void turn(I inc){
    S a=(S)g.angle+inc;
    if(a<0){a+=640;g.seam++;}
    if(a>=640){a-=640;g.seam++;}
    g.angle=(W)a;
}
static I step(S *r,I v){
    *r+=v;
    if(*r>=64){*r-=128;return 1;}
    if(*r< -64){*r+=128;return -1;}
    return 0;
}
// A zero link is a wall. Moths only participate in aim() and calls.
static void walk(void){
    I x=sine(g.angle),y=sine(g.angle>=160?g.angle-160:g.angle+480);
    if(keys&J_DOWN){x=-x;y=-y;}
    I dx=step(&carryX,x),dy=step(&carryY,y);
    if(!dx&&!dy)return;
    W h=room.next[4+dx],v=room.next[4+3*dy];
    U canX=dx&&h,canY=dy&&v;
    if(dx&&!canX)carryX=0;
    if(dy&&!canY)carryY=0;
    W b=room.next[4+dx+3*dy];
    if(canX&&canY&&b)locate(b);
    else if(canX)locate(h);
    else if(canY)locate(v);
    else{g.blocked++;}
}
static void chirp(U gain,U speed){
    NR10_REG=0x16;NR11_REG=0x80;NR12_REG=gain;NR13_REG=speed;NR14_REG=0x86;
}
static void aim(void){
    g.focus=NONE;g.clear=0;g.thin=0;
    U closest=255,targets=eligible();
    for(U i=0;i<3;i++)if(targets&(1<<i)){
        Figure *p=room.object+i;
        S d=angle(p->angle);
        if(p->clear)g.clear|=1<<i;
        else if(p->open || p->folded)g.thin|=1<<i;
        if(d<0)d=-d;
        if((!choice || p->range<=58) && p->clear && d<=(p->width>>1)+2 && p->range<closest){
            closest=p->range;g.focus=i;
        }
    }
}
static U flash_grace;
static void empty_lamp(void){
    flash_grace=0;
    w.carried=w.cargo=w.stun=w.contact=0;
    w.shade=active.den;
#ifdef AFTERGLOW
    if(POWER==2)w.wait=quest.stage==6?150:240;
    else
#endif
    w.wait=level?36:55;
    w.flare=POWER!=2;w.sight.bearing=65535;
}
static void restart(void){
#ifdef AFTERGLOW
    briefing=EXTRA;
    quest.reserve=quest.award;quest.caught=0;
#endif
    empty_lamp();w.safe=w.banner=w.loss=0;w.score=w.prior;
    locate(active.entry);
    g.angle=active.yaw;g.mask=choice?7:active.trail;g.found=g.hits=0;g.guide=1;
    g.challenge=choice;carryX=carryY=rotation=blink=notice=flash=0;aim();
}
#ifdef AFTERGLOW
static U help_page;
static void story(void);
static void begin_board(void);
volatile U __at(0xc550) help_used;
#endif
static void update(void){
    ++beat;
    // Sample twice per panorama. Keep a brief press during the other frame,
    // but never add another step on release of a held direction.
    keys=joypad()|pending;pending=0;
    press=keys&~prev;prev=keys;
#ifdef AFTERGLOW
    if(g.state==HOME && (EXTRA || level>=3)){begin_board();return;}
    if(g.state>=SEALS){story();return;}
    if(g.state==TITLE){
        help_used=0;
        if(press&(J_B|J_SELECT|J_UP|J_DOWN) || (EXTRA && (press&(J_LEFT|J_RIGHT)))){
            MAP_QUEST;quest_pick(press);restart();
        }
        if(EXTRA){
            if((press&(J_A|J_START)) && !LOCKED_TRIAL){
                MAP_QUEST;quest_start();enter(quest.room,PLAY);
            }
            return;
        }
    }
#endif
    if(g.state==TITLE){
#ifndef AFTERGLOW
        if(press&(J_B|J_SELECT)){choice^=1;restart();}
#endif
        if(press&(J_A|J_START)){restart();g.state=PLAY;chirp(0x62,0x62);}
        else if(keys&J_LEFT)turn(-3);
        else if(keys&J_RIGHT)turn(3);
        else if(!(beat&1))turn((beat&0x40)?-1:1);
        return;
    }
    if(g.state==HOME){
        if(press&(J_A|J_START)){
            if(level+1<ROOMS){w.prior=w.score;enter(level+1,PLAY);}
            else enter(0,TITLE);
        }
        return;
    }
    if(g.state==PAUSE){
#ifdef AFTERGLOW
        if(!help_page && (press&J_SELECT))music_off^=1;
        if(press&J_LEFT)help_page=(help_page+3)&3;
        if(press&J_RIGHT)help_page=(help_page+1)&3;
        if(help_page){
            if(press&J_START)g.state=PLAY;
            return;
        }
#endif
        if(press&J_B){enter(0,TITLE);}
        else if(press&J_A){restart();g.state=PLAY;}
        else if(press&J_START)g.state=PLAY;
        return;
    }
#ifdef AFTERGLOW
    // Leave the trip plan up until play begins. The first input still acts.
    if(briefing && (press || (keys&(J_UP|J_DOWN|J_LEFT|J_RIGHT))))briefing=0;
#endif
    if(press&J_START){
#ifdef AFTERGLOW
        help_page=0;
#endif
        flash_grace=0;g.state=PAUSE;return;
    }
#ifdef AFTERGLOW
    if(!EXTRA)
#endif
    if(press&J_SELECT)g.guide^=1;
    if(w.banner)--w.banner;
    if(w.loss)--w.loss;
    if(notice)--notice;
    if(blink)--blink;
    if(flash)--flash;
    I dir=(keys&J_RIGHT)?1:(keys&J_LEFT)?-1:0;
    if(!dir)rotation=0;
    else{
        if(keys&J_B)rotation=dir;
        else{
            // 3+4+6+8+9, then thirteen 10s land exactly on a quarter turn.
            I rate=dir>0?rotation:-rotation;
            rate=rate<3?3:rate==3?4:rate<8?rate+2:rate<10?rate+1:10;
            rotation=dir>0?rate:-rate;
        }
        turn(rotation);
    }
    if(keys&(J_UP|J_DOWN))walk();
    else carryX=carryY=0;
    aim();
    if(press&J_A){
        if(g.focus!=NONE){
            castX=(U)(80+angle(room.object[g.focus].angle));castY=48;
            if(choice){w.cargo|=1<<g.focus;++w.carried;if(!POWER)w.flare=1;}
            g.mask&=~(1<<g.focus);g.found++;g.hits++;
            blink=16;notice=0;chirp(0x94,0x94);aim();
        }else{notice=18;flash=4;chirp(0x31,0x24);}
    }
    if(!choice && !g.mask && room.object[3].range<=9){
        g.state=HOME;chirp(0x95,0xd9);
    }
}
// Run after the first transfer. Nothing here changes the camera while
// the background is being built. Keep banked moths safe after a catch.
static void hunt(void){
    if(!w.carried || g.state!=PLAY)return;
    if(room.object[3].range<=9
#ifdef AFTERGLOW
       && (!EXTRA || w.carried==needed())
#endif
    ){
        w.score+=w.carried==3?6:w.carried;
        if(w.carried==2)++w.score;
        w.safe+=w.carried;
        empty_lamp();w.banner=36;blink=0;
        if(!g.mask){
            g.state=HOME;
#ifndef AFTERGLOW
            if(level+1==ROOMS && w.score>w.best)w.best=w.score;
#endif
        }
        chirp(0x95,0xd9);return;
    }
    // B alone fires immediately. When already turning, allow two more
    // 30 Hz updates to release the direction while holding B. Starting
    // a fresh turn with B is deliberate fine aim and never spends a flash.
    if(!(keys&J_B) || (press&(J_RIGHT|J_LEFT)))flash_grace=0;
    else if((press&J_B) && (w.flare || SPARE))flash_grace=3;
    if(flash_grace && (keys&(J_RIGHT|J_LEFT)))--flash_grace;
    else if(flash_grace){
        flash_grace=0;
#ifdef AFTERGLOW
        if(!w.flare)quest.reserve=0;
#endif
        w.flare=w.contact=0;w.stun=90;w.wait=16;flash=12;
        chirp(0xa3,0xf1);return;
    }
    if(w.stun){--w.stun;return;}
    // A short grace period makes an ambush escapable, even mid-turn.
    if(w.sight.range<=5 && w.sight.bearing!=65535 && w.shade!=active.den){
        if(!w.contact)chirp(0x51,0x40);
        ++w.contact;
    }else w.contact=0;
    if(w.contact>=10){
#ifdef AFTERGLOW
        quest.caught=1;
#endif
        g.mask|=w.cargo;g.found=w.safe;
        empty_lamp();w.loss=42;w.banner=blink=0;
        chirp(0xb4,0x10);aim();return;
    }
    if(w.wait){--w.wait;return;}
    w.shade=w.sight.next;
    w.wait=(w.carried==1?30:w.carried==2?21:15)-(level>0?3:0);
#ifdef AFTERGLOW
    if(EXTRA)w.wait-=quest.speed;
#endif
    if(w.sight.range>5 && w.sight.range<13)chirp(0x51,0x40);
}
U glyph(U c){
#ifdef AFTERGLOW
    if(c>='a'&&c<='z')return 100+c-'a';
    if(c=='@')return 41;
    if(c=='#')return 42;
    if(c=='^')return 43;
    if(c=='~')return 44;
    if(c=='=')return 45;
    if(c=='*')return 46;
    if(c=='+')return 49;
#endif
    if(c>='A'&&c<='Z')return c-'A'+1;
    if(c>='1'&&c<='9')return c-'1'+27;
    if(c=='0')return 36;
    if(c=='-')return 37;
    if(c=='/')return 38;
    if(c==':')return 39;
    if(c=='!')return 40;
    return 0;
}
void text(U row,const char *str){
    U len=strlen(str);
#ifdef AFTERGLOW
    U *p=panel+32*row+(len==14?6:7);
#else
    U *p=panel+32*row+6+((14-len)>>1);
#endif
    while(*str)*p++=glyph(*str++);
}
static const char *const compass[]={"N","NE","E","SE","S","SW","W","NW"};
void tally(U row,U x,U n){
    U tens=0;
    while(n>=10){n-=10;++tens;}
    panel[row*32+x]=glyph('0'+tens);
    panel[row*32+x+1]=glyph('0'+n);
}
#ifdef AFTERGLOW
static void panel_text(void){
    for(U i=0;i<6;i++)memset(panel+32*i+6,0,14);
    MAP_QUEST;
    if(g.state==TITLE || g.state==PAUSE){
        if(g.state==TITLE)quest_menu();else quest_pause(help_page);
        if(g.state==TITLE)memset(panel+71,47,12);
        return;
    }
    if(g.state==HOME){
        if(EXTRA || level>=3){text(0,"GATE");text(3,"Light it up");return;}
        text(0,"ROOM CLEAR");
        if(choice){text(1,"Score    00");tally(1,16,w.score);}
        else text(1,g.found==1?"Moth safe":"2 moths safe");
        memset(panel+71,47,12);
        text(3,"Next room");text(4,levels[level+1].name);text(5,"@ Enter");return;
    }
    U ready=EXTRA && w.carried==needed();
    if(briefing){quest_plan(g.focus!=NONE);return;}
    if(EXTRA)quest_goal(needed(),w.carried,w.loss);
    else text(0,active.name);
    if(!choice){
        text(1,"Moths  0/0");
        panel[46]=glyph('0'+g.found);panel[48]=glyph('0'+active.count);
        memset(panel+71,47,12);
        text(3,!g.mask?"Find the arch":blink?"Called!":g.focus!=NONE?"@ Call moth":notice?"Aim at moth":g.guide?"Find lit pin":"Find a moth");
        text(4,rotation?"# Fine turn":"^ Walk = Turn");
        text(5,"Room 1/6");panel[172]=glyph('1'+level);
        const char *dir=compass[((g.angle+40)/80)&7];
        panel[178]=glyph(*dir);panel[179]=glyph(dir[1]);return;
    }
    text(1,"Safe 0  Bag 0");panel[44]=glyph('0'+w.safe);panel[51]=glyph('0'+w.carried);
    if(w.loss)text(2,"Moths escaped");
    else if(w.banner)text(2,"Home safe!");
    else if(w.stun){text(2,"Stunned  3s");panel[80]=glyph('1'+(w.stun>60?2:w.stun>30?1:0));}
    else if(POWER==2 && w.carried && w.shade==active.den && w.wait)quest_clock(w.wait);
    else if(w.carried)text(2,w.sight.range<=10?"Shade close!":"Shade hunts");
    else memset(panel+71,47,12);
    if(g.focus!=NONE)text(3,"@ Call moth");
    else if(ready || (!EXTRA && w.carried))text(3,!EXTRA && g.mask?"More or arch":"Go to arch");
    else if(EXTRA && notice && quest.first<3)text(3,needed()==2?"Aim at gold":"Aim at blue");
    else if(EXTRA || g.guide)text(3,notice?"Aim at pin":"Find lit pin");
    else text(3,"Find a moth");
    if(w.carried)text(4,SPARE && w.flare?"# 2 flashes":(SPARE||w.flare)?"# 1 flash":POWER==2?"No flash":!POWER&&g.mask?"Call to fill":"Flash spent");
    else text(4,SPARE?"2 flashes":POWER==2?"No flash":POWER?"1 per trip":g.focus==NONE?"Start  Guide":"^ Walk = Turn");
    if(EXTRA)return;
    text(5,"Rm 1/6 Pts 00");panel[170]=glyph('1'+level);tally(5,18,w.score);
}
#else
static void night_panel(void){
    text(0,active.name);
    if(w.loss)text(1,"SHADE TOOK IT");
    else if(w.banner)text(1,"BANKED!");
    else if(g.focus!=NONE)text(1,"A  CALL MOTH");
    else if(w.carried)text(1,"GO TO ARCH");
    else if(notice)text(1,"AIM OR MOVE IN");
    else text(1,"FIND A MOTH");
    text(2,"SAFE 0  BAG 0");
    panel[75]=glyph('0'+w.safe);panel[82]=glyph('0'+w.carried);
    if(w.carried){
        if(w.stun){text(3,"STUN 3");panel[111]=glyph('1'+(w.stun>60?2:w.stun>30?1:0));}
        else text(3,w.sight.range<=10?"SHADE CLOSE!":"SHADE HUNTS");
        text(4,SPARE&&w.flare?"B  2 FLASHES":(SPARE || w.flare)?"B  1 FLASH":POWER==2?"NO FLASH":!POWER&&g.mask?"CALL TO REFILL":"FLASH SPENT");
    }else text(4,SPARE?"2 FLASHES":POWER==2?"NO FLASH":POWER?"1 PER TRIP":"UP  WALK");
    text(5,"ROOM 1  PT 00");panel[171]=glyph('1'+level);tally(5,17,w.score);
}
static void panel_text(void){
    for(U i=0;i<6;i++)memset(panel+32*i+6,0,14);
    if(g.state==TITLE){
        text(0,"MOTHLIGHT");
        text(1,choice?"NIGHT WATCH":"QUIET TRAIL");
        text(2,"A   BEGIN");text(3,"B   CHANGE");
        text(4,choice?"CARRY TO ARCH":"FIND THE LIGHT");
        text(5,choice?"B STUN SHADE":"THEN THE ARCH");
    }else if(g.state==PAUSE){
        text(0,"PAUSED");text(1,"START RESUME");text(2,"A RETRY");
        text(3,"B TITLE");
        text(4,choice?"BAG  1  2  3":"SELECT GUIDE");
        text(5,choice?"PTS  1  3  6":"B SLOW TURN");
    }else if(g.state==HOME){
        if(choice){
            text(0,level+1<ROOMS?"ROOM CLEAR":"ALL NINE HOME");
            text(1,"SCORE   00");tally(1,16,w.score);
            if(level+1<ROOMS){text(3,"NEXT");text(4,levels[level+1].name);text(5,"A  ENTER");}
            else{text(2,"BEST    00");tally(2,16,w.best);text(4,w.score==18?"PERFECT RUN":"TRY FOR 18");text(5,"A   TITLE");}
        }else if(level+1<ROOMS){
            text(0,"ROOM CLEAR");text(1,g.found==1?"MOTH SAVED":g.found==2?"2 MOTHS SAVED":"3 MOTHS SAVED");
            text(3,"NEXT");text(4,levels[level+1].name);text(5,"A  ENTER");
        }else{
            text(0,"BACK HOME");text(1,"ALL SAFE");
            text(3,"A   TITLE");text(5,g.challenge?"":"B FOR MORE");
        }
    }else if(choice)night_panel();
    else{
        text(0,g.mask?active.name:"GATE OPEN");
        if(blink)text(1,"CALLED!");
        else if(!g.mask)text(1,"FIND THE ARCH");
        else if(g.focus!=NONE)text(1,"A  CALL MOTH");
        else if(notice)text(1,"AIM AT MOTH");
        else text(1,g.thin?"LIGHT NEARBY":g.guide?"FIND LIT PINS":"FIND THE MOTHS");
        if(g.mask){
            text(2,"MOTHS 0/1");
            panel[2*32+16]=glyph('0'+(g.challenge?3:active.count));
            panel[2*32+14]=glyph('0'+g.found);
        }else text(2,"ENTER ARCH");
        // Leave one blank row between the objective and the controls.
        text(4,rotation?"B   FINE TURN":"UP   WALK");
        text(5,"ROOM 1/1      ");
        panel[171]=glyph('1'+level);panel[173]=glyph('0'+ROOMS);
        const char *dir=compass[((g.angle+40)/80)&7];
        panel[178]=glyph(*dir);panel[179]=glyph(dir[1]);
    }
}
#endif
static U slot;
static void icon(I xneg,U x,U y,U tile,U pal){
    /* X passed in hardware coordinates so an off-screen left edge cannot
       wrap to the other side of the 160-pixel display. */
    if(xneg||!x||x>=168)return;
    if(slot>=40){g.status=255;return;}
    set_sprite_tile(slot,tile);
    set_sprite_prop(slot,pal|actorPal);
    move_sprite(slot,x,y);
    slot++;
}
static U moth_palette(U i){
#ifdef AFTERGLOW
    if(EXTRA && g.state!=TITLE && quest.first<3){
        // The two-moth pickup mask is fixed for the entire room.
        U pair=quest.order[quest.first==2?0:1];
        return pair&(1u<<i)?0:6;
    }
#endif
    return i==0?0:i==1?5:6;
}
static void actor(U j,U index){
    Figure *p=room.object+index;
    S center=80+angle(p->angle);
    U palette=index==3?(g.mask?2:3):moth_palette(index);
    U base=j<<4;
    tileUpload[j]=(U)((beat&4)?p->folded:p->open);
    for(U y=0;y<2;y++){
        for(U x=0;x<4;x++){
            S pos=center-8+8*x;
            icon(pos<0,(U)pos,48+16*y,base,palette);
            base+=2;
        }
    }
}
static U draw_shade(void){
    if(!w.carried || w.stun || w.sight.bearing==65535 || g.state!=PLAY)return 0;
    S center=80+angle(w.sight.bearing);
    if(center< -12 || center>=172)return 0;
    U r=w.sight.range;
    U cols=r<10?3:r<24?2:1;
    U rows=r<16?2:1;
    U id=r<10?98:r<16?110:r<24?118:122;
    S left=center+8-cols*4;
    for(U y=0;y<rows;++y)for(U x=0;x<cols;++x){
        S pos=left+x*8;
        icon(pos<0,(U)pos,64-rows*8+y*16+((beat>>2)&1),id,1);
        id+=2;
    }
    return 1;
}
static void stage(void){
    slot=0;
    onScreen[0]=onScreen[1]=distance[0]=distance[1]=255;
    tileUpload[0]=tileUpload[1]=255;
    for(U i=0;i<4;i++){
        if(i<3 && !(g.mask&(1<<i)))continue;
        Figure *p=room.object+i;
        if(!p->open&&!p->folded)continue;
        S d=angle(p->angle);
        if(d<=-96||d>=96)continue;
        U z=p->range;
        if(z<distance[0]){
            distance[1]=distance[0];onScreen[1]=onScreen[0];
            distance[0]=z;onScreen[0]=i;
        }else if(z<distance[1]){
            distance[1]=z;onScreen[1]=i;
        }
    }
    if(draw_shade())onScreen[1]=255;
    for(U j=0;j<2;j++)if(onScreen[j]!=255)actor(j,onScreen[j]);
    g.left=onScreen[0];g.right=onScreen[1];
    if(g.state==TITLE){
        for(U i=0;i<9;i++)icon(0,52+8*i,15,80+2*i,0);
    }else if(g.state==PLAY){
        if(w.stun>77){
            U r=4+(90-w.stun)*4;
            icon(0,84-r,56,70,5);icon(0,84+r,56,70,5);
        }else if(blink){
            U r=17-blink;
            icon(0,castX+4-r,castY+7-r,70,0);icon(0,castX+4+r,castY+7-r,70,5);
        }else{
            U p=g.focus!=NONE?3:flash?1:2;
            icon(0,65,56,66,p);icon(0,103,56,66,p|32);
        }
        U off=blink?1:0;
        for(U i=0;i<4;i++)icon(0,135+(i&1)*8,80+(i>>1)*16+off,72+2*i,blink?3:4);
    }
    U direction=((g.angle+20)/40)&15;
    icon(0,4+plot[g.x],104+plot[g.y],32+2*direction,0);
    if(w.carried && (!w.stun || (beat&4))){
        const U *pin=active.dots+2*w.shade;
        icon(0,*pin,pin[1],124,1);
    }
    if(g.guide||!g.mask||g.state==PAUSE){
        U targets=eligible();
        if(targets&1)icon(0,active.pin[0],active.pin[1],64,moth_palette(0));
        if(targets&2)icon(0,active.pin[2],active.pin[3],64,moth_palette(1));
        if(targets&4)icon(0,active.pin[4],active.pin[5],64,moth_palette(2));
        icon(0,active.pin[6],active.pin[7],68,(g.mask&&!w.carried)?2:3);
    }
    g.objects=slot;
    if(slot>g.peak)g.peak=slot;
    while(slot<waiting){hide_sprite(slot);slot++;}
    waiting=g.objects;
}
W palette_source;
U palette_column, palette_flag, palette_width;
static void transpose(void) __naked {
__asm
push bc
ld a,(_palette_flag)
ld c,a
ld a,(_palette_width)
ld b,a
ld a,(_palette_column)
ld e,a
ld d,#0xc8
ld hl,#_palette_source
ld a,(hl+)
ld h,(hl)
ld l,a
00009$:
push de
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
inc d
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl)
and #7
or c
ld (de),a
ld a,e
add a,#32
ld e,a
ld a,(hl+)
swap a
and #7
or c
ld (de),a
pop de
inc e
dec b
jp nz,00009$
pop bc
ret
__endasm;
}
static void palette_map(U col){
    W id=CAMERA;
    bank(active.palettes+(id>>5));
    const U *start=(const U *)(0x4000u+((id&31)<<9));
    U first=col>59?80-col:21;
    palette_source=(W)(start+6u*col);
    palette_width=first;
    palette_flag=page?8:0;
    palette_column=0;
    transpose();
    if(first!=21){
        palette_source=(W)start;
        palette_width=21-first;
        palette_column=first;
        transpose();
    }
}
/* indices() selects the high MBC5 bit for the entire room. The expansion
 * loop changes only the low eight bits, using three room-local offsets. */
#include "expand.h"
static void present(void){
    page^=1;
    W begin=g.angle>=80?g.angle-80:g.angle+560;
    U col=begin>>3;
    stamp(0);
    indices(col);
    stamp(1);
    expand_0();
    stamp(2);
    VBK_REG=page;
    /* The input and collision paths vary in cost. Only the first 60 tiles
     * need to finish before VBlank. Keep the remaining 12 in WRAM and send
     * them at the next two stages, where there is more timing headroom. */
    if(LY_REG>=82&&LY_REG<144)g.late++;
    send(0xcc00,0x8800,60,1);
    pending=joypad()&~keys;
    expand_1();
#ifdef AFTERGLOW
    score();
#endif
    stamp(3);
    finish();
    vsync();
    send(0xcfc0,0x8bc0,96,0);
    if(LY_REG<144)g.delay++;
    expand_2();
    stamp(4);
    if(LY_REG>=46&&LY_REG<144)g.late++;
    send(0xd5c0,0x91c0,96,1);
    palette_map(col);
    stamp(5);
    if(choice)hunt();
    panel_text();
    stamp(6);
    stage();
    stamp(7);
    finish();
    display=UPPER|(page?8:0);scroll=begin&7;
    vsync();
    VBK_REG=1;send((W)attr,page?0x9c00:0x9800,24,0);
    for(U i=0;i<2;i++){
        U idx=tileUpload[i];
        if(idx!=255 && saved[i]!=idx){
            bank(active.actors+(idx>>6));send(0x4000u+((W)(idx&63)<<8),0x8000u+((W)i<<8),16,0);
            saved[i]=idx;
        }
    }
    VBK_REG=0;send((W)panel,0x9980,12,0);
    if(LY_REG<144)g.delay++;
    if(g.views && (U)(sys_time-clock0)!=2)g.status++;
    clock0=sys_time;g.views++;
}
#ifdef AFTERGLOW
#include "afterglow.h"
#endif
static void enter(U index,U state){
    DISPLAY_OFF;LCDC_REG=0;
    level=index;
#ifdef AFTERGLOW
    if(state==TITLE){quest.award=quest.power=0;}
    if(EXTRA)w.prior=0;
#endif
    if(index==0)w.prior=0;
    memcpy(&active,&levels[index],sizeof(Level));
    memcpy(bases,active.base,3);
    memset(shadow_OAM,0,160);
    memset((void*)0xfe00,0,160);
    scroll=0;
    bank(active.native);VBK_REG=0;send(0x4000,0x8000,128,0);
    VBK_REG=1;send(0x4800,0x8000,128,0);
    set_bkg_palette(0,8,(const uint16_t *)0x5000);
    set_sprite_palette(0,8,(const uint16_t *)0x5040);
#ifdef AFTERGLOW
    if(EXTRA && state==PLAY){MAP_QUEST;quest_light();}
#endif
    memset(panel,0,192);
    for(U y=0;y<6;y++)for(U x=0;x<6;x++)panel[y*32+x]=64+y*6+x;
#ifdef AFTERGLOW
    for(U y=0;y<6;y++)for(U x=0;x<20;x++)attr[y*32+x]=x<6?2:7;
#else
    for(U y=0;y<6;y++)for(U x=0;x<20;x++)attr[y*32+x]=x<6?2:y==0?7:y==1?3:y==2?5:y==5?2:1;
#endif
    send((W)attr,0x9980,12,0);
    VBK_REG=0;send((W)panel,0x9980,12,0);
    memset(attr,0,384);
    for(U x=0;x<21;x++)for(U y=0;y<12;y++)attr[32*y+x]=128+12*x+y;
    send((W)attr,0x9800,24,0);send((W)attr,0x9c00,24,0);
    memset(attr,0,384);VBK_REG=1;
    send((W)attr,0x9800,24,0);send((W)attr,0x9c00,24,0);
    VBK_REG=0;
    saved[0]=saved[1]=255;page=0;
    beat=1;g.views=0;g.state=state;
    restart();
    SCX_REG=SCY_REG=0;
    LYC_REG=96;STAT_REG=STATF_LYC;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    // The cleared attributes select bank zero until the first flip.
    // Erase the old panorama there while the LCD is off. All 252 tiles
    // of bank one will be replaced by present() before they are visible.
    memset((void*)0x8800,0,4032);
    display=UPPER|8;
    LCDC_REG=display;
    vsync();
}
void main(void){
    DISPLAY_OFF;LCDC_REG=0;
    cpu_fast();
    NR52_REG=0x80;NR50_REG=0x66;NR51_REG=0x11;
    memset((void *)&g,0,sizeof(State));
    memset((void*)timing,0,12);
    add_VBL(start_scene);
#ifdef AFTERGLOW
    MAP_QUEST;quest_load();w.best=quest.best;
    bank(MUSIC_BANK);nocturne_start();
#else
    choice=1;w.best=0;
#endif
    enter(0,TITLE);beat=0;
    while(1){
        update();
#ifdef AFTERGLOW
        if(g.state>=SEALS){score();show_story();}
        else
#endif
        present();
    }
}

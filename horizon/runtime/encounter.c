#ifdef TT_SMALL
#pragma bank 124
#else
#pragma bank 252
#endif
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#define TT_REMOTE
#include "definition.h"
#include "encounter.h"
#include "progress.h"
#include "monster_tiles.h"
#include "quest_tiles.h"
volatile uint8_t __at(0xc528) battle;
volatile uint8_t __at(0xc529) hp;
volatile uint8_t __at(0xc52a) hearts;
volatile uint8_t __at(0xc52b) aim;
volatile uint8_t __at(0xc52c) countdown_ticks;
volatile uint8_t __at(0xc52d) enemy_at;
volatile uint8_t __at(0xc52e) gap;
extern volatile uint8_t __at(0xc502) bearing;
extern volatile int8_t __at(0xc50b) turn;
extern uint8_t dirty;
extern void center(uint8_t row,const char *text);
uint8_t flash_count,quarter_turns,next_perch,blend,arc;
/* One automatic block per streak. Only an active block or the start of
 * another duel can arm the next shield, even with several wards saved. */
volatile uint8_t __at(0xc54b) guard_spent;
static const palette_color_t jade[]={
    RGB(0,0,0),RGB(3,1,6),RGB(4,25,23),RGB(31,31,24),
    RGB(0,0,0),RGB(3,1,6),RGB(30,6,3),RGB(31,28,15)
};
void init_art(void) BANKED {
    VBK_REG=1;set_sprite_data(50,sizeof encounter_tiles/16,encounter_tiles);
    set_sprite_data(124,4,trail_sprites);
    if (BOOK->enabled) install_crew();
    VBK_REG=0;
    set_sprite_palette(4,1,jade);set_sprite_palette(7,1,jade+4);
}
#include "quest_actions.h"
static void target(void) {
    aim=config[1219+config[1218]-hp];
    enemy_at=config[1224+aim];
    countdown_ticks=config[1228+config[1218]-hp];
    if (quest && !ALLY) countdown_ticks=countdown_ticks>207?255:countdown_ticks+48;
    gap=(aim-(bearing>>5))&3;
    dirty=1;
}
void enter_duel(void) BANKED {
    battle=READY;hp=config[1218];hearts=3;flash_count=guard_spent=0;target();
}
uint8_t duel_step(uint8_t press) BANKED {
    if ((battle==READY || battle==LOST) && press==J_B) {
        battle=0;dirty=1;return 2;
    }
    if (battle==LOST) {
        if(press&(J_A|J_START)) {enter_duel();battle=HUNT;}
        return 0;
    }
    if (battle==READY) {
        if (press&(J_A|J_START)) {battle=HUNT;dirty=1;}
        return 0;
    }
    if(flash_count) {
        if (!--flash_count) dirty=1;
    }
    if (battle==HUNT) {
        gap=(aim-(bearing>>5))&3;
        if (!turn && (press&J_A)) {
            if (!gap) {
                countdown_ticks=16; battle=SHOT;flash_count=0;dirty=1;
                return 0;
            }
            flash_count=14;dirty=1;
        }
        if(countdown_ticks && !--countdown_ticks)dirty=1;
        if (!countdown_ticks && !turn) {battle=FLAME;countdown_ticks=24;dirty=1;}
        else if (!turn && !(countdown_ticks&31)) dirty=1;
        return 0;
    }
    if (battle==BREATH) {
        if (press&J_B) {
            guard_spent=0;battle=PARRY;countdown_ticks=20;dirty=1;
        } else if (!--countdown_ticks) {
            battle=FLAME;countdown_ticks=24;dirty=1;
        } else if (!(countdown_ticks&31)) dirty=1;
        return 0;
    }
    if (battle==RECOIL) {
        /* A short shock, then a continuous leap to the next perch. */
        uint8_t h=countdown_ticks>21?0:21-countdown_ticks;
        blend=(uint16_t)h*64/20;
        arc=((uint16_t)h*(20-h))>>2;
    }
    if (--countdown_ticks) return 0;
    dirty=1;
    if (battle==SHOT) {
        --hp;
        if (hp) {
            next_perch=config[1224+config[1219+config[1218]-hp]];
            blend=arc=0;
        }
        battle=hp?RECOIL:FALL;countdown_ticks=hp?26:64;
    } else if (battle==RECOIL) {
        battle=HUNT;target();
        if (quest) {battle=BREATH;countdown_ticks=ALLY?85:128;}
    } else if (battle==PARRY) {
        battle=HUNT;target();
    } else if (battle==FLAME) {
        if (quest && !guard_spent && take_hit()) {
            guard_spent=1;battle=PARRY;countdown_ticks=60;quest_save();
        } else {
            --hearts; battle=hearts?BURN:LOST;countdown_ticks=30;
        }
    } else if (battle==BURN) {
        battle=HUNT;target();
    } else if (battle==FALL) {
        award=(hearts==3);
        battle=0;return 1;
    }
    return 0;
}
void duel_text(void) BANKED {
    char status[]="WYRM 4     HEARTS 3";
    if (battle==READY) {
        center(0,"THE REEF WYRM");
        center(1,"B LEFT OR B RIGHT");
        center(2,quest?"A FIRE   B GUARD":"A FIRES WHEN LOCKED");
        center(3,"A FIGHT    B RETREAT");
        return;
    }
    if (battle==LOST) {
        center(0,"THE WYRM GOT YOU");
        center(1,"PICKUPS ARE SAFE");
        center(3,"A RETRY    B RETREAT");
        return;
    }
    if (battle==FALL) {
        center(1,"THE WYRM SINKS");center(2,"THE SEA IS STILL");return;
    }
    status[5]='0'+hp;status[18]='0'+hearts;center(0,status);
    if (battle==BREATH) {
        center(1,"A WAVE OF FIRE");
        center(2,"TAP B TO BLOCK");
        if (countdown_ticks<32) center(3,"NOW");
        else if (guard_spent || (!q_shield && !LOG->wards)) center(3,"A MISS COSTS A HEART");
        else center(3,q_shield?"GUIDE BLOCK READY":"WARD READY");
    } else if (battle==PARRY) {
        if (guard_spent) {
            center(1,used_partner?"GUIDE TOOK THE HIT":"WARD USED");
            center(2,"NEXT MISS HURTS");
            center(3,LOG->wards?"BLOCK TO REARM WARD":"TAP B ON NEXT WAVE");
        } else {
            center(1,"FIRE BLOCKED");
            center(2,LOG->wards?"WARD READY":"FIND THE NEXT PERCH");
        }
    } else if (battle==FLAME) center(2,"INCOMING FIRE");
    else if (battle==BURN) center(2,"YOU LOST A HEART");
    else if (battle==SHOT) center(2,"SHOT AWAY");
    else if (battle==RECOIL) {
        center(1,"DIRECT HIT");
        uint8_t d=(config[1219+config[1218]-hp]-(bearing>>5))&3;
        center(2,d==2?"IT CIRCLES BEHIND":d==1?"IT SWINGS RIGHT":d==3?"IT SWINGS LEFT":"IT HOLDS ITS GROUND");
    }
    else {
        uint8_t need=(aim-(bearing>>5))&3;
        if(turn) center(1,"TURNING");
        else if(!need) {center(1,"LOCKED");center(2,"A TO FIRE");}
        else {
            center(1,need==2?"B RIGHT TWICE":need==1?"B RIGHT TO AIM":"B LEFT TO AIM");
            if(flash_count)center(2,"LINE UP FIRST");
        }
        char meter[]="WYRM FIRES IN 1";
        uint8_t count=(countdown_ticks+59u)/60u;
        meter[14]='0'+count;center(3,meter);
    }
}

volatile uint8_t __at(0xc530) gust;
volatile uint8_t __at(0xc531) wind_side;
volatile uint8_t __at(0xc532) buffeted;
volatile uint8_t __at(0xc533) draft;
volatile uint8_t __at(0xc534) braced;
volatile uint8_t __at(0xc535) ring_flash;
volatile uint8_t __at(0xc536) ring_pos;
volatile uint8_t __at(0xc537) altitude;
extern volatile uint8_t __at(0xc501) cell;
extern volatile uint8_t __at(0xc503) collected;
extern volatile uint8_t __at(0xc505) guide_key;
extern volatile uint8_t __at(0xc50f) grade;
extern volatile uint8_t __at(0xc510) airborne;
extern uint8_t total, next_goal;
static const char *const compass_words[]={"RIGHT","DOWN","LEFT","UP"};
static const uint8_t pad[]={J_RIGHT,J_DOWN,J_LEFT,J_UP};
extern void write_at(uint8_t row,uint8_t col,const char *s);
void flight_course(void) BANKED {
    if(total<ITEM_COUNT && cell==items[total] && grade==config[1219+total] &&
            (night_run!=2 || (bearing>>5)==config[1224+total])) {
        collected|=1<<total;total++;ring_flash=24;gust=config[1218];
        if (quest) quest_save();
        dirty=1;
    }
    next_goal=total;
    ring_pos=total==ITEM_COUNT?EXIT_CELL:items[total];
    altitude=total==ITEM_COUNT?0:config[1219+total];
    int8_t dx=ring_pos%15-cell%15;
    int8_t dz=ring_pos/15-cell/15;
    uint8_t h=dx<0?-dx:dx,v=dz<0?-dz:dz;
    uint8_t dir=h>v?(dx>0?0:2):(dz>0?1:3);
    guide_key=cell==ring_pos?0:pad[(dir+(bearing>>5))&3];
    dirty=1;
}
void storm_text(void) BANKED {
    if (!airborne) {
        center(0,"B AND A TO LAUNCH");
        center(1,"FLY THROUGH RINGS");return;
    }
    if (turn) {center(0,"BANKING");center(1,"RELEASE TO STOP");return;}
    char ring[]="RING 1 OF 4";
    ring[5]+=total;ring[10]='0'+ITEM_COUNT;
    if(total==ITEM_COUNT)write_at(0,0,"GATE");
    else write_at(0,0,ring);
    if(guide_key) {
        uint8_t j=0;
        while(j<3 && pad[j]!=guide_key)++j;
        write_at(0,12,"GO");write_at(0,15,compass_words[j]);
    }
    /* Gusts stop while hovering. Always explain how to finish the current ring. */
    if (cell==EXIT_CELL && total==ITEM_COUNT)center(1,"A TO DOCK");
    else if (cell!=ring_pos && ring_flash)center(1,"RING CLEARED");
    else if (cell!=ring_pos && draft)center(1,braced?"GUST BLOCKED":"WIND PUSHED YOU");
    else if (cell!=ring_pos && gust<=55)center(1,"GUST SOON   HOLD A");
    else if (altitude && grade!=altitude) center(1,grade<altitude?"B UP TO CLIMB":"B DOWN TO DESCEND");
    else if(night_run==2 && total<ITEM_COUNT && config[1224+total]!=(bearing>>5)) {
        uint8_t q=(config[1224+total]-(bearing>>5))&3;
        center(1,q==2?"B RIGHT TWICE":q==1?"B RIGHT TO ALIGN":"B LEFT TO ALIGN");
    }
    else if(total==ITEM_COUNT)center(1,"FLY TO THE GATE");
    else center(1,grade==8?"HIGH RING":"LOW RING");
}

#include "island_audio.h"

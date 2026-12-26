#ifdef TT_SMALL
#pragma bank 122
#else
#pragma bank 250
#endif
#include <gb/gb.h>
#include <stdint.h>
#include <string.h>
#include <gb/cgb.h>
#define TT_REMOTE
#include "definition.h"
#include "progress.h"
#include "encounter.h"
extern uint16_t film_length;
volatile uint8_t __at(0xc520) cleared;
volatile uint8_t __at(0xc521) medals;
volatile uint8_t __at(0xc522) best;
volatile uint8_t __at(0xc523) award;
uint8_t menu,confirm_for;
extern uint8_t dirty;
static const uint8_t islands[8+181]={'T','T','A','T','L','A','S','0'};
volatile uint8_t __at(0xc539) night_run;
volatile uint8_t __at(0xc53a) unlocked;
#define BASE ((volatile uint8_t *)0xbfc0)
volatile uint8_t __at(0xc53d) sky_open;
#define RECORD (night_run==2?BASE-32:BASE+(night_run?32:0))
#define COMPLETE (cleared==((1<<itinerary[9])-1))
static const uint8_t version[8]={'T','I','D','E','S','0','0','1'};
#include "quest_saves.h"
static uint8_t valid(volatile uint8_t *p) {
    if (p[0]!=0xd6 || p[1]>=(1<<itinerary[9]) || (p[1]^p[2])!=255 ||
        (p[3]&~p[1]) || (p[3]^p[4])!=255) return 0;
    for (uint8_t j=0;j<8;j++) if(p[5+j]!=version[j])return 0;
    return 1;
}
static void choose(void) {
    best=0;
    if (quest) {
        for (uint8_t i=0;i<itinerary[9];i++) {
            uint8_t dest=ROUTE[i];
            if (!Q_DONE(dest)) {best=dest;break;}
        }
        return;
    }
    while (best<itinerary[9] && (cleared&(1<<best))) best++;
    if(best==itinerary[9]) best=0;
}
static void read_slot(void) {
    ENABLE_RAM_MBC5;
    SWITCH_RAM_MBC5(0);
    quest=BOOK->enabled && !night_run;
    if (quest) {
        read_log();
        DISABLE_RAM_MBC5;
        choose();chapter=best;return;
    }
    volatile uint8_t *p=RECORD;
    cleared=medals=0;
    if (!valid(p)) p+=16;
    if (valid(p)) {cleared=p[1];medals=p[3];}
    DISABLE_RAM_MBC5;
    choose();chapter=best;
}
void load_progress(void) BANKED {
    sky_open=0;night_run=0;read_slot();
    unlocked=islands[188] && COMPLETE;
    if (unlocked) {
        night_run=1;read_slot();
        if (islands[188]==2 && COMPLETE) {
            sky_open=1;
            night_run=2;read_slot();
        }
        if (!cleared || COMPLETE) {night_run=0;read_slot();}
    }
}
void change_run(void) BANKED {
    if (++night_run>(sky_open?2:1)) night_run=0;
    read_slot();
}
void cleared_island(void) BANKED {
    cleared|=(uint8_t)(1<<chapter);
    if (!night_run && COMPLETE && islands[188]) unlocked=1;
    if (night_run==1 && COMPLETE && islands[188]==2) sky_open=1;
    if (award) medals|=(uint8_t)(1<<chapter);
    ENABLE_RAM_MBC5;
    SWITCH_RAM_MBC5(0);
    if (quest) {
        LOG->gifts=cleared;LOG->stars=medals;
        memset(&CAMP,0,sizeof(Camp));
        write_log();
        DISABLE_RAM_MBC5;
        choose();return;
    }
    /* Commit a new record before touching the last valid one.
     * Invalidate the tag first and restore it last. */
    uint8_t first=valid(RECORD)?16:0;
    for (uint8_t i=0;i<32;i+=16) {
        volatile uint8_t *p=RECORD+(i^first);
        p[0]=0;p[1]=cleared;p[2]=~cleared;p[3]=medals;p[4]=~medals;
        for (uint8_t j=0;j<8;j++) p[5+j]=version[j];
        p[0]=0xd6;
    }
    DISABLE_RAM_MBC5;
    choose();
}
/* The last 81 bytes after the day layout describe another course.
 * Keep all terrain, overrides and art anchors on their original pages. */
void prepare_sky(void) BANKED {
    uint8_t *w=(uint8_t *)config;
    const uint8_t *src=w+1795;
    w[9]=1;w[12]=0;w[15]=src[0];
    memcpy(w+33,src+2,5);
    memset(w+605,0,387);
    strcpy((char *)w+613,"SKY TRIAL");
    strcpy((char *)w+634,"TURN TO ALIGN RINGS");
    memset(w+992,2,225);
    memset(w+1217,0,63);
    w[1217]=1;w[1218]=src[1];
    memcpy(w+1219,src+7,10);
    w[1234]=4;w[1243]=1;
    memcpy(w+1506,src+17,64);
}
#include "atlas.h"
#include "harbor.h"
volatile uint8_t __at(0xc524) selected;
static uint8_t tide,from,journey,leaving;
extern void center(uint8_t row,const char *text);
#ifdef TT_SOLO
#define FERRY 2
static const char day_clear[]="ALL ISLANDS CLEAR";
/* The postcard installer replaces this slot with ALL STOPS CLEAR on
 * every authored arc, including single-island edits of a pitch. */
uint8_t plain_ending(void) BANKED {
    const volatile char *caption=day_clear;
    return !islands[188] && !quest && caption[4]=='I';
}
#else
#define day_clear "ALL ISLANDS CLEAR"
#endif
void chart_text(void) BANKED {
    if (menu==4) {
#ifdef TT_SOLO
        if (plain_ending()) {
            static const char *const names[]={"GEM","STAR","KEY"};
            char result[20]="1 ";
            center(0,title);
            if (custom_art[8] || EVENT) center(1,"MISSION COMPLETE");
            else {
                result[0]='0'+ITEM_COUNT;
                strcpy(result+2,names[ITEM]);
                if (ITEM_COUNT>1) result[strlen(result)]='S';
                strcpy(result+strlen(result),RULE==FERRY?" DELIVERED":" COLLECTED");
                center(1,result);
            }
            center(2,award?"MEDAL EARNED":"WELL DONE");
            center(3,"START FOR TITLE");
            return;
        }
#endif
        center(0,night_run==2?"SKY TRIALS CLEAR":night_run?"DAWN BREAKS":"THE FLEET RETURNS");
        center(1,(medals==cleared)?"ALL MEDALS EARNED":night_run?"BOTH VOYAGES CLEAR":day_clear);
        if (sky_open && night_run==1) {
            center(2,"SKY TRIALS OPEN");center(3,"A SKY    B TITLE");
        } else if (unlocked && !night_run) {
            center(2,"NIGHT VOYAGE OPEN");
            center(3,"A NIGHT   B TITLE");
        } else {
            center(2,"THE END");
            center(3,"START FOR TITLE");
        }
    } else if (menu==3) {
        center(0,"ERASE ALL PROGRESS");
        center(1,"HOLD A AND START");
        center(2,confirm_for>=60?"OOOO":confirm_for>=45?"OOO":confirm_for>=30?"OO":confirm_for>=15?"O":" ");
        center(3,"B TO CANCEL");
    } else if (menu==2) {
        char done[]="CLEARED   1 2 3 4 5";
        char stars[]="MEDALS    1 2 3 4 5";
        for (uint8_t i=0;i<5;i++) {
            if (!(cleared&(1<<i))) done[10+2*i]=' ';
            if (!(medals&(1<<i))) stars[10+2*i]=' ';
        }
        center(0,night_run==2?"SKY RECORD":night_run?"NIGHT RECORD":"DAY RECORD");
        center(1,done);center(2,stars);
        center(3,"A ERASE   B BACK");
    } else {
        char tag[]="ISLAND 1 OF 5   L R";
        const uint8_t *trip=islands+8+(night_run==1?90:0);
        tag[7]+=selected;tag[12]='0'+itinerary[9];
        static const char *const goals[]={"LEFT RIGHT TO CHOOSE","MEDAL  FLY AND LAND","MEDAL  MAX 3 TURNS","MEDAL  SHORTEST WALK","MEDAL  NO WIND DRIFT","MEDAL  KEEP 3 HEARTS"};
        if (night_run==2) memcpy(tag,"TRIAL ",6);
        else if (night_run) {tag[0]='N';tag[1]='I';tag[2]='G';tag[3]='H';tag[4]='T';tag[5]=' ';}
        center(0,tag);center(1,(const char *)(trip+17*selected));
        if (quest && Q_LOCK(selected)) {
            center(2,"LOCKED   FINISH");
            center(3,BOOK->stop[best].place);
        } else if (leaving) {
            if (quest && PIN_READY) center(2,"WIND PIN ON ISLE 1");
            else if (unlocked && COMPLETE) center(2,night_run?"BOTH VOYAGES CLEAR":"NIGHT UNLOCKED");
            else center(2,"PROGRESS SAVED");
            center(3,"START TO LAND");
        } else {
            center(2,quest?BOOK->stop[selected].gift:goals[night_run==2?4:trip[85+selected]]);
            center(3,"A PICK SELECT RECORD");
        }
    }
}
static void symbol(uint8_t n,uint8_t tile,uint8_t x,uint8_t y,uint8_t ink) {
    set_sprite_tile(n,tile);set_sprite_prop(n,8|ink);move_sprite(n,x+8,y+16);
}
static void fleet(void) {
    /* Long gentle arcs. The lead vessel sails into the channel. */
    DISABLE_OAM_DMA;
    for (uint8_t i=0;i<3;i++) {
        uint8_t t=tide+(uint8_t)(i*82);
        uint8_t x=54+(t<128?t:255-t)/2;
        uint8_t y=56+10*i+((t>>4)&1);
        symbol(2*i,40,x,y,0);symbol(2*i+1,42,x+8,y,0);
    }
    ENABLE_OAM_DMA;
}
static void draw_boat(void) {
    uint8_t i;
    uint8_t x=mooring[2*selected],y=mooring[2*selected+1];
    DISABLE_OAM_DMA;
    symbol(2,48,x-4,y-30+((tide>>4)&1),1);
    if (journey) {
        uint8_t a=mooring[2*from],b=mooring[2*from+1];
        x+=(int16_t)(a-x)*journey/32;
        y+=(int16_t)(b-y)*journey/32;
    }
    x-=8;y+=9+((tide>>3)&1);
    symbol(0,40,x,y,0);symbol(1,42,x+8,y,0);
    for(i=0;i<itinerary[9];i++) {
        uint8_t mask=1<<i;
        if (cleared&mask) symbol(3+i,medals&mask?46:44,mooring[i*2]-15,mooring[i*2+1]-17,medals&mask?1:0);
    }
    ENABLE_OAM_DMA;
}
void embark(uint8_t sail) BANKED {
    from=chapter;leaving=sail;tide=0;menu=1;
    if (sail) {
        selected=quest?best:chapter+1;
        if (selected>=itinerary[9]) selected=best;
    } else selected=chapter;
    journey=sail?32:0;
    for (uint8_t i=0;i<20;i++) move_sprite(i,0,0);
    VBK_REG=1;
    set_sprite_data(40,10,voyage_sprites);
    if (sail && COMPLETE) {
        menu=4;
        set_tiles(0,4,20,14,(uint8_t *)0x9800,harbor_attrs);
        VBK_REG=0;
        set_data((uint8_t *)0x8800,harbor_tiles,sizeof harbor_tiles);
        set_tiles(0,4,20,14,(uint8_t *)0x9800,harbor_ids);
        fleet();dirty=1;return;
    }
    set_tiles(0,4,20,14,(uint8_t *)0x9800,atlas_attrs);
    VBK_REG=0;
    set_data((uint8_t *)0x8800,atlas_tiles,sizeof atlas_tiles);
    set_tiles(0,4,20,14,(uint8_t *)0x9800,atlas_ids);
    draw_boat();
    dirty=1;
}
void chart_show(void) BANKED {
    SCX_REG=0;SCY_REG=32;WY_REG=112;
    LCDC_REG=LCDCF_ON | LCDCF_WINON | LCDCF_OBJ16 | LCDCF_OBJON | LCDCF_BGON;
    set_bkg_palette(0,7,menu==4?(night_run?dawn_colors:harbor_colors):atlas_colors);
}
uint8_t title_keys(uint8_t keys,uint8_t press) BANKED {
    ++tide;
    if (menu==4) {
        if (press&(J_START|J_A|J_B)) {
            if (((unlocked && !night_run) || (sky_open && night_run==1)) && (press&J_A)) change_run();
            else chapter=best;
            return 1;
        }
        fleet();return 0;
    }
    if(journey) --journey;
    if(menu==1) {
        if (press&J_B) return 1;
        if (press&(J_LEFT|J_UP|J_RIGHT|J_DOWN)) {
            from=selected;
            if(press&(J_LEFT|J_UP)) selected=(selected?selected:itinerary[9])-1;
            else if(++selected>=itinerary[9])selected=0;
            journey=12;leaving=0;dirty=1;
        }
        if ((press&(J_START|J_A)) || (leaving && tide>=96)) {
            chapter=quest && Q_LOCK(selected)?best:selected;
            return 1;
        }
        if (press&J_SELECT) {leaving=0;menu=2;dirty=1;}
    } else if (press&(J_B|J_SELECT)) {
        --menu;confirm_for=0;dirty=1;
    } else if (menu==2) {
        if (press&J_A) {menu=3;confirm_for=0;dirty=1;}
    } else if ((keys&(J_A|J_START))==(J_A|J_START)) {
        ++confirm_for;
        if (confirm_for==75) {
            ENABLE_RAM_MBC5;SWITCH_RAM_MBC5(0);
            if (BOOK->enabled) {
                SAVES[0]=SAVES[64]=0;
                memset(LOG,0,sizeof(QuestLog));quest=1;
            }
            BASE[-32]=BASE[-16]=BASE[0]=BASE[16]=BASE[32]=BASE[48]=0;
            sky_open=night_run=unlocked=0;
            DISABLE_RAM_MBC5;
            chapter=cleared=medals=best=menu=confirm_for=0;
            return 1;
        }
        if (!(confirm_for%15)) dirty=1;
    } else if (confirm_for) {
        confirm_for=0;dirty=1;
    }
    draw_boat();
    return 0;
}

/* Reset local movement and challenge state when loading an island.
 * The mission is already in main RAM, so this can share the atlas bank. */
extern uint8_t gates,active_rule,auto_walk,hold_a,blocked,pending,tick,hint,flight_hint,tunnels;
extern volatile uint8_t __at(0xc500) scene;
extern volatile uint8_t __at(0xc502) bearing;
extern volatile uint8_t __at(0xc504) busy;
extern volatile uint8_t __at(0xc50a) step;
extern volatile int8_t __at(0xc50b) turn;
extern volatile uint8_t __at(0xc50d) radio;
extern volatile uint8_t __at(0xc50e) dial;
extern volatile uint8_t __at(0xc50f) grade;
extern volatile uint8_t __at(0xc510) airborne;
extern volatile uint8_t __at(0xc511) target_grade;
extern volatile uint16_t __at(0xc512) reel;
extern volatile uint8_t __at(0xc514) film_angle;
extern volatile uint8_t __at(0xc515) seconds_left;
extern volatile uint8_t __at(0xc517) caught;
extern volatile uint8_t __at(0xc51d) deck;
void prepare_island(void) BANKED {
    uint8_t k;
    riding=board_here=journal=dive_pending=strides=menu=confirm_for=award=battle=quarter_turns=0;
    gust=wind_side=draft=buffeted=braced=ring_flash=ring_pos=altitude=0;
    hp=hearts=aim=countdown_ticks=enemy_at=gap=flash_count=0;
    deck=gates=radio=dial=0;
    for(k=15;k<21;k++) move_sprite(k,0,0);
    seconds_left=TIME_LIMIT;
    active_rule=RULE; auto_walk=AUTO_WALK;
    scene=0;
    collected=total=step=busy=bearing=turn=hold_a=blocked=pending=tick=carrying=0;
    hint=!night_run || IS_STORM;
    cell=START_CELL;
    film_angle=flight_hint=grade=airborne=target_grade=0;
    reel=caught=0;refuge=cell;
    tunnels=0;
    for(k=0;k<225;k++) {
        uint8_t h=heights[k];
        if(h>=4 && h<8) gates=1;
        if((h>>1)==4) tunnels=1;
    }
}

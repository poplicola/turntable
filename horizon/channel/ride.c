/* Channel: native CGB raster bends with projected gates and wakes. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <gb/isr.h>
#include <stdint.h>
#include <string.h>
#include "glyphs.h"
#include "tables.h"

#define COVER 0
#define RUN 1
#define REST 2
#define WIN 3
#define LOST 4
#define PASS 224
#define FONT 130
#define LIMIT 48
volatile uint8_t __at(0xc500) race_state;
volatile int8_t __at(0xc501) lane;
volatile int8_t __at(0xc502) bend;
volatile uint8_t __at(0xc503) phase;
volatile uint8_t __at(0xc504) gate;
volatile uint8_t __at(0xc505) score;
volatile uint8_t __at(0xc506) speed;
volatile uint8_t __at(0xc507) course;
volatile uint8_t __at(0xc508) tick;
volatile uint8_t __at(0xc509) missed;
volatile uint8_t __at(0xc50a) active;
volatile uint8_t __at(0xc50b) last;
volatile uint8_t __at(0xc50c) goals;
volatile uint8_t __at(0xc50d) target;
volatile uint8_t __at(0xc50e) must;
volatile uint8_t __at(0xc50f) loop_time;
volatile uint8_t __at(0xc510) best[3];
volatile uint8_t __at(0xc513) message;
volatile uint8_t __at(0xc514) pace;
volatile uint8_t __at(0xc515) steer;
uint8_t __at(0xc600) lines[512];

static uint8_t changed, fading, nobj, oldobj, previous, passed, hud[60], key, edge;
static uint8_t wave;
static uint8_t water,level;
static const uint8_t *track;
static uint8_t paint,record;
static uint16_t elapsed,fastest[3];
#define GATE(i) track[19+(i)]
#define CURVE(i) ((int8_t)track[39+(i)])
#define INKS ((const palette_color_t *)(track+64))
/* HBlank writes the next row's horizontal position. Each table lives in
 * a separate aligned page, swapped only at the vertical blank. */
void waterline(void) __naked {
    __asm
        push af
        push hl
        ldh a,(#0x44)
        inc a
        ld l,a
        ld a,(_active)
        ld h,a
        ld a,(hl)
        ldh (#0x43),a
        pop hl
        pop af
        reti
    __endasm;
}
ISR_VECTOR(VECTOR_STAT,waterline)

static void letterset(void) {
    uint8_t ink[16];
    for (uint8_t i=0;i<37;i++) {
        for (uint8_t j=0;j<7;j++) ink[2*j]=ink[2*j+1]=alphabet[i][j]<<2;
        ink[14]=ink[15]=0;
        set_bkg_data(FONT+i,1,ink);
    }
    memset(ink,0,16);
    ink[10]=ink[11]=ink[12]=ink[13]=0x18;
    set_bkg_data(FONT+37,1,ink);
}
static uint8_t glyph(char c) {
    if (c>='A') return FONT+1+c-'A';
    if (c==' ') return FONT;
    return FONT+(c=='0'?36:26+c-'0');
}
static void text(uint8_t at,const char *str) {
    while (*str && at<60) hud[at++]=glyph(*str++);
}
static void mid(uint8_t row,const char *s) {
    text(row*20+((20-(uint8_t)strlen(s))>>1),s);
}
static void number(uint8_t at,uint8_t v){
    hud[at]=glyph('0'+v/10);hud[at+1]=glyph('0'+v%10);
}
static void clock_reading(uint8_t at,uint16_t frames){
    number(at,frames/60);
    hud[at+2]=FONT+37;
    hud[at+3]=glyph('0'+(frames%60)/6);
    hud[at+4]=glyph('S');
}
static void panel(void){
    memset(hud,FONT,60);
    if(race_state==COVER){
        if(best[course]){
            text(1,"BEST");number(6,best[course]);text(9,"TIME");clock_reading(14,fastest[course]);
        }else mid(0,"WAKEBREAK");
        mid(1,(const char *)track);
        mid(2,"LEFT RIGHT    A GO");
    }else if (race_state==REST){
        mid(0,"RACE PAUSED");
        mid(1,"START TO RESUME");
        mid(2,"B TO LEAVE");
    }else if (race_state>=WIN){
        mid(0,race_state==LOST?"TRY AGAIN":
            best[0] && best[1] && best[2] && course==2?"ALL COURSES CLEAR":
            record?"NEW BEST":"COURSE CLEAR");
        text(21,"GATES");number(27,score);text(30,"TIME");clock_reading(35,elapsed);
        mid(2,race_state==WIN?"A NEXT    B MENU":"A RETRY   B MENU");
    }else{
        text(0,"GATES");number(6,score);text(9,"NEED");number(14,must);
        if(!passed){
            int8_t d=lane-((int8_t)target-2)*16;
            text(17,d>15?"L":d< -15?"R":"OK");
        }
        mid(1,message==1?"CLEAN PASS":message==2?"MISSED GATE":gate?"A BOOST    B BRAKE":"STEER BETWEEN FLAGS");
    }
    changed=2;
}
static void object(int16_t x,uint8_t y,uint8_t tile,uint8_t ink){
    if(x<=-8 || x>=160 || y>=144 || nobj==40)return;
    set_sprite_tile(nobj,tile);set_sprite_prop(nobj,8|ink);
    move_sprite(nobj,(uint8_t)x+8,y+16);++nobj;
}
static void boat(void) {
    int8_t x=68+lane/2;
    uint8_t y=84+((tick>>3)&1);
    uint8_t base=steer?BANKING:HULL;
    for(uint8_t j=0;j<3;j++)for(uint8_t i=0;i<3;i++)
        object(x+8*i,y+8*j,base+3*j+(steer==1?2-i:i),steer==1?32:0);
    for (uint8_t j=0;j<3;j++){
        uint8_t offset=(water+5*j)&15;
        uint8_t v=y+20+offset;
        object(x+2-offset/2,v,SPRAY0+((tick+j)&3),4);
        object(x+14+offset/2,v,SPRAY0+((tick+j+2)&3),36);
    }
}
static void marker(int16_t x,uint8_t y,uint8_t size,uint8_t ink){
    uint8_t tile=FLAG0+2*size;
    if(size>2)object(x-4,y-15,tile,ink);
    object(x-4,y-7,tile+1,ink);
}
static void hoop(uint8_t *table,uint8_t u,uint8_t where) {
    uint8_t y=projection[u],h=y-55;
    if(y>126)return;
    int16_t x=128-(int16_t)table[y]+crossing[88u*where+h];
    uint8_t r=4+(h>>2),size=h<2?0:h<6?1:h<10?2:h<19?3:h<32?4:5;
    marker(x-r,y,size,2);
    marker(x+r,y,size,3);
    object(x-4,y-6, h<10?GOLD2:h<30?GOLD1:GOLD0,5);
}
static void scenery(uint8_t *table){
    boat();
    if(gate<goals)hoop(table,phase,GATE(gate));
    for(uint8_t j=0;j<6;j++){
        uint8_t d=water+j*43;
        uint8_t y=projection[d],h=y-55;
        int16_t x=128-(int16_t)table[y];
        uint8_t r=8+h-(h>>3);
        uint8_t v=h<12?3:h<22?2:h<36?1:0;
        object(x-r-5,y-6,ROCK0+v,6);
        object(x+r-3,y-6,ROCK0+v,38);
        object(x-4+(j&1?-1:1)*(r>>1),y,STAR0+((j+tick/4)&3),4);
    }
    for (uint8_t i=nobj;i<oldobj;i++) move_sprite(i,0,0);
    oldobj=nobj;nobj=0;
}
static void draw(uint8_t *out) {
    uint8_t j;
    const uint8_t *c=banking+88u*(bend>=0?bend:-bend);
    const uint8_t *x=lateral+88u*(lane>=0?lane:-lane);
    memset(out,48-bend,56);
    uint8_t *p=out+56;
    if (lane>=0){
        if (bend>=0)for(j=88;j;j--) *p++=48+*x++-*c++;
        else for(j=88;j;j--) *p++=48 + *x++ + *c++;
    }else{
        if (bend>=0)for(j=88;j;j--) *p++=48-*x++-*c++;
        else for(j=88;j;j--) *p++=48 - *x++ + *c++;
    }
    scenery(out);
}
static void prepare_race(void){
    track=config+8+((uint16_t)course<<7);paint=1;elapsed=record=0;tick=water=0;level=CURVE(0)<0;
    gate=score=missed=passed=message=steer=phase=lane=pace=fading=0;
    speed=16;
    bend=CURVE(0);goals=track[16];must=track[17];
    target=GATE(gate);
    changed=1;
}
static void simulate(void){
    uint8_t goal;
    if(race_state==COVER){
        if(edge&(J_LEFT|J_RIGHT)){
            course=(course+(edge&J_LEFT?2:1))%3;prepare_race();
        }
        if(edge&(J_START|J_A)){race_state=RUN;prepare_race();}
        else if(!(tick&3)){bend+=level?1:-1;if(bend>=26)level=0;else if(bend<=-26)level=1;}
        water++;return;
    }
    if(race_state==REST){
        if(edge&J_START){race_state=RUN;changed=1;}
        else if(edge&J_B){race_state=COVER;prepare_race();}
        return;
    }
    if(race_state>=WIN){
        if(edge&J_B){race_state=COVER;prepare_race();}
        else if(edge&(J_START|J_A)){
            if(race_state==WIN)course=(course+1)%3;
            race_state=RUN;prepare_race();
        }
        return;
    }
    if(edge&J_START){race_state=REST;changed=1;return;}
    ++elapsed;
    if(fading && !--fading){message=0;changed=1;}
    steer=(key&J_LEFT)?1:(key&J_RIGHT)?2:0;
    int8_t gap=lane-((int8_t)target-2)*16;
    if(steer==1 && lane>-LIMIT)--lane;
    if(steer==2 && lane<LIMIT)++lane;
    if((steer==1 && (gap==16 || gap== -15)) ||
       (steer==2 && (gap== -16 || gap==15)))changed=1;
    goal=(key&J_B)?10:(key&J_A)?34:track[18];
    if(speed<goal)speed++;else if(speed>goal)speed--;

    pace+=speed;
    uint8_t amount=pace>>3;pace&=7;
    water+=amount;
    uint8_t before=phase;phase+=amount;
    if(phase>=PASS && !passed){
        int8_t delta=lane-((int8_t)target-2)*16;
        if(delta<0)delta=-delta;
        if(delta<=15){score++;message=1;}
        else {missed++;message=2;}
        passed=1;fading=36;changed=1;
    }
    if(phase<before){
        gate++;passed=0;changed=1;
        if(gate==goals){
            race_state=score>=must?WIN:LOST;
            if(race_state==WIN && (score>best[course] ||
                    (score==best[course] && elapsed<fastest[course]))){
                best[course]=score;fastest[course]=elapsed;record=1;
            }
            changed=1;
        }else target=GATE(gate);
    }
    // Tie curvature to distance, so the course holds its shape at any speed.
    if(gate<goals){
        int8_t from=CURVE(gate);
        int16_t delta=(int16_t)CURVE(gate+1)-from;
        bend=from+((delta*phase+128)>>8);
    }
}
static void set_light(void){
    // All three panoramas share the same tile map. Only the first
    // patterns change, in one aligned transfer during vertical blank.
    uint8_t style=track[60];
    VBK_REG=0;
    HDMA1_REG=style==0?0x50:style==1?0x68:0x6c;
    HDMA2_REG=HDMA3_REG=HDMA4_REG=0;
    HDMA5_REG=sizeof(ice)/16-1;
    set_bkg_palette(0,8,INKS);
    paint=0;
}
#include "motor.h"
void main(void) {
    cpu_fast();DISPLAY_OFF;LCDC_REG=LCDCF_BG8000;
    memset((uint8_t *)0xc500,0,32);
    VBK_REG=0;set_bkg_data(0,0,scene);
    VBK_REG=1;set_bkg_data(0,sizeof(scene)/16-256,scene+4096);
    set_sprite_data(180,sizeof(objects)/16,objects);
    letterset();
    set_sprite_palette(0,8,pens);
    set_tiles(0,0,32,18,(uint8_t *)0x9800,attrs);
    memset(hud,15,60);set_tiles(0,0,20,3,(uint8_t *)0x9c00,hud);
    VBK_REG=0;set_tiles(0,0,32,18,(uint8_t *)0x9800,patterns);
    active=0xc6;prepare_race();set_light();panel();draw(lines);memcpy(lines+256,lines,144);
    set_tiles(0,0,20,3,(uint8_t *)0x9c00,hud);
    SCX_REG=lines[0];SCY_REG=0;WX_REG=7;WY_REG=120;
    STAT_REG=STATF_MODE00;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    LCDC_REG=LCDCF_ON|LCDCF_BG8000|LCDCF_BGON|LCDCF_OBJON|LCDCF_WINON|LCDCF_WIN9C00;
    uint8_t prev=sys_time;
    for(;;){
        vsync();
        active^=1;
        SCX_REG=*((uint8_t *)((uint16_t)active<<8));
        uint8_t busy=paint || changed;
        if(paint){set_light();}
        if(changed==2){
            WY_REG=race_state==RUN?128:120;
            set_tiles(0,0,20,3,(uint8_t *)0x9c00,hud);
            changed=0;
        }
        uint8_t frame=(water>>2)&15;
        if(!busy && frame!=wave){
            VBK_REG=1;
            // General DMA from aligned ROM into six water tiles in bank 1.
            uint16_t src=(uint16_t)ripples+96u*frame;
            HDMA1_REG=src>>8;HDMA2_REG=(uint8_t)src;
            HDMA3_REG=7;HDMA4_REG=0xc0;HDMA5_REG=5;
            VBK_REG=0;
            wave=frame;
        }
        ENABLE_OAM_DMA;
        loop_time=sys_time-prev;prev=sys_time;
        key=joypad();edge=key&~previous;previous=key;
        if(race_state!=REST)++tick;
        simulate();
        water_audio();
        if(changed)panel();
        DISABLE_OAM_DMA;
        draw((uint8_t *)((uint16_t)(active^1)<<8));
        ENABLE_OAM_DMA;
    }
}

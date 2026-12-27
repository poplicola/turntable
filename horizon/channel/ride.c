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
#define FONT 130u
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
volatile uint8_t __at(0xc516) render_ly;
volatile uint8_t __at(0xc517) show_ly;
// Bench reads this completed pose with its raster page after VBlank.
// Ordinary game variables may already be advancing to the next frame.
uint8_t __at(0xc520) pose[28];
uint8_t __at(0xc800) hud[96];
uint8_t __at(0xc600) lines[512];

static uint8_t changed, fading, nobj, oldobj, previous, passed, clip, key, edge;
static uint8_t wave,critical;
static uint16_t rivals[2];
uint8_t __at(0xc580) occupancy[128];
static uint8_t water,level;
volatile uint32_t __at(0xc518) heading;
static int8_t wake[8];
static const uint8_t *track;
static uint8_t painted=255,paint,record;
static uint16_t elapsed,fastest[3];
#define GATE(i) track[19+(i)]
#define CURVE(i) ((int8_t)track[39+(i)])
#define INKS ((const palette_color_t *)(track+64))
/* The first half of each aligned page holds horizontal offsets. The
 * second half selects a surface map with SCY. Swap pages in VBlank. */
void waterline(void) __naked {
    __asm
        push af
        push hl
        ldh a,(#0x44)
        inc a
        and #127
        ld l,a
        ld a,(_active)
        ld h,a
        ld a,(hl)
        ldh (#0x43),a
        set 7,l
        ld a,(hl)
        ldh (#0x42),a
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
    set_bkg_data((uint8_t)(FONT+37),1,ink);
    set_bkg_data((uint8_t)(FONT+38),sizeof(gauge)/16,gauge);
}
static uint8_t glyph(char c) {
    if (c>='A') return FONT+1+c-'A';
    if (c==' ') return FONT;
    return FONT+(c=='0'?36:26+c-'0');
}
static void text(uint8_t at,const char *str) {
    while (*str && at<96) hud[at++]=glyph(*str++);
}
static void mid(uint8_t row,const char *s) {
    text(row*32+((20-(uint8_t)strlen(s))>>1),s);
}
static void number(uint8_t at,uint8_t v){
    hud[at]=glyph('0'+v/10);hud[at+1]=glyph('0'+v%10);
}
static void clock_reading(uint8_t at,uint16_t frames){
    number(at,frames/60);
    hud[at+2]=(uint8_t)(FONT+37);
    hud[at+3]=glyph('0'+(frames%60)/6);
    hud[at+4]=glyph('S');
}
static void panel(void){
    memset(hud,FONT,sizeof(hud));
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
        text(33,"GATES");number(39,score);text(42,"TIME");clock_reading(47,elapsed);
        mid(2,race_state==WIN?"A NEXT    B MENU":"A RETRY   B MENU");
    }else{
        text(0,"GOT");number(4,score);text(7,"NEED");number(12,must);
        text(15,"SPD");number(18,speed);
        text(32,message==1?"CLEAN PASS":message==2?"MISSED GATE":
                speed>=30?"BOOST":speed<=11?"BRAKING":
                gate?"A FAST B SLOW":"BETWEEN FLAGS");
        uint8_t bars=speed-10;
        for(uint8_t i=46;i!=52;i++){
            uint8_t fill=bars>4?4:bars;
            hud[i]=FONT+38+fill;
            bars-=fill;
        }
    }
    changed=2;
}
/* Admit only objects that fit the CGB's exact ten-per-scanline budget.
 * Inline admission avoids saving the arguments around a second call. */
static void object(int16_t x,uint8_t y,uint8_t tile,uint8_t ink) __naked {
    x;y;tile;ink;
    __asm
        ld c,a
        ld a,e
        ld h,d
        add #7
        ld l,a
        jr nc,99201$
        inc h
99201$:
        ld a,h
        or a
        jp nz,99203$
        ld a,l
        cp #167
        jp nc,99203$
        ld a,(_clip)
        sub c
        jp c,99203$
        ld a,(_nobj)
        cp #40
        jp z,99203$
        ld a,c
        or #0x80
        ld l,a
        ld h,#0xc5
        ld a,(_critical)
        or a
        jr z,99204$
        ld a,l
        add #7
        ld l,a
        jr 99202$
99204$:
        .rept 7
        ld a,(hl)
        or a
        jr z,99203$
        inc l
        .endm
        ld a,(hl)
        or a
        jr z,99203$
99202$:
        .rept 8
        dec (hl)
        dec l
        .endm
        ld a,(_nobj)
        inc a
        ld (_nobj),a
        dec a
        rlca
        rlca
        add #<_shadow_OAM
        ld l,a
        ld a,#>_shadow_OAM
        adc #0
        ld h,a
        ld a,c
        add #16
        ld (hl+),a
        ld a,e
        add #8
        ld (hl+),a
        ld c,l
        ld b,h
        ldhl sp,#2
        ld a,(hl+)
        ld (bc),a
        inc bc
        ld a,(hl)
        or #8
        ld (bc),a
99203$:
        pop hl
        pop af
        jp (hl)
    __endasm;
}
static void boat(void) {
    int8_t x=68+lane/2;
    uint8_t y=84+((tick>>3)&1);
    uint8_t base=steer?BANKING:HULL;
    uint8_t left=steer==1?2:0,right=2-left,ink=steer==1?32:0;
    object(x,y,base+left,ink);object(x+8,y,base+1,ink);object(x+16,y,base+right,ink);
    object(x,y+8,base+3+left,ink);object(x+8,y+8,base+4,ink);object(x+16,y+8,base+3+right,ink);
    object(x,y+16,base+6+left,ink);object(x+8,y+16,base+7,ink);object(x+16,y+16,base+6+right,ink);
    // Hold the current target on the crossing frame, then lead into the
    // next gate while the posts sweep astern.
    uint8_t cue=gate+passed-last;
    if(race_state==RUN && cue<goals){
        int8_t gap=((int8_t)GATE(cue)-2)*16-lane;
        if(gap>15)object(x+24,y-1,ARROW,3);
        else if(gap< -15)object(x-8,y-1,ARROW,35);
        else object(x+8,y-8,CHECK,7);
    }
}
static void foam(void){
    int8_t x=68+lane/2;
    uint8_t y=84+((tick>>3)&1);
    uint8_t froth=speed>=30?TURBO0:SPRAY0;
    wake[tick&7]=lane;
    for (uint8_t j=0;j<3;j++){
        uint8_t offset=((water>>1)&3)+5*j;
        uint8_t v=105+offset;
        uint8_t spread=speed>=30?offset:speed>=14?offset>>1:offset>>2;
        int8_t trail=x+ (wake[(tick-1-3*j)&7]-lane);
        object(trail+1-spread,v,froth+((tick+j)&3),4);
        object(trail+15+spread,v,froth+((tick+j+2)&3),36);
    }
    if(speed>=30)object(x+8,y+24,JET0+(tick&1),4);
}
static void marker(int16_t x,uint8_t y,uint8_t size,uint8_t ink){
    uint8_t tile=FLAG0+2*size;
    if(size>2)object(x-4,y-15,tile,ink);
    object(x-4,y-7,tile+1,ink);
}
static void hoop(uint8_t *table,uint8_t u,uint8_t where) {
    uint8_t y=projection[u],h=y-55;
    if(y>126)return;
    int16_t x=128-(int16_t)table[y]+crossing[72u*where+h];
    uint8_t r=4+(h>>2),size=h<2?0:h<6?1:h<10?2:h<19?3:h<32?4:5;
    marker(x-r,y,size,2);
    marker(x+r,y,size,3);
    if(!passed && !(track[61] && (rivals[0]>=198u*8 || (track[61]>1 && rivals[1]>=198u*8))))
        object(x-4,y-6,h<10?GOLD2:h<30?GOLD1:GOLD0,5);
}
/* Course traffic has independent forward pace. Boosting closes the gap;
 * braking lets it pull away. It never changes gates or collision scoring. */
static void traffic(uint8_t *table){
    uint8_t j=track[61]>1 && rivals[1]>rivals[0];
    for(uint8_t n=0;n<track[61];n++,j^=1){
        uint8_t d=rivals[j]>>3;
        uint8_t y=d<240?projection[d]:projection[240]+3*(d-240),h=y-55;
        int16_t x=128-(int16_t)table[y<128?y:127]+(j?1:-1)*(int16_t)((h+4)>>1);
        uint8_t ink=j?7:1;
        if(d<152)object(x-4,y-7,RIVAL8,ink);
        else if(d<198){
            object(x-8,y-15,RIVAL12,ink);object(x,y-15,(uint8_t)(RIVAL12+1),ink);
            object(x-8,y-7,(uint8_t)(RIVAL12+2),ink);object(x,y-7,(uint8_t)(RIVAL12+3),ink);
        }else if(d<224){
            object(x-8,y-15,RIVAL16,ink);object(x,y-15,(uint8_t)(RIVAL16+1),ink);
            object(x-8,y-7,(uint8_t)(RIVAL16+2),ink);object(x,y-7,(uint8_t)(RIVAL16+3),ink);
        }else{
            object(x-12,y-23,HULL,ink);object(x-4,y-23,(uint8_t)(HULL+1),ink);object(x+4,y-23,(uint8_t)(HULL+2),ink);
            object(x-12,y-15,(uint8_t)(HULL+3),ink);object(x-4,y-15,(uint8_t)(HULL+4),ink);object(x+4,y-15,(uint8_t)(HULL+5),ink);
            object(x-12,y-7,(uint8_t)(HULL+6),ink);object(x-4,y-7,(uint8_t)(HULL+7),ink);object(x+4,y-7,(uint8_t)(HULL+8),ink);
        }
    }
}
static void scenery(uint8_t *table){
    memset(occupancy,10,sizeof(occupancy));
    clip=race_state==RUN?120:112;
    uint8_t defer_wake=track[61] && (rivals[0]>=224u*8 || (track[61]>1 && rivals[1]>=224u*8));
    critical=1;
    boat();
    if(!defer_wake)foam();
    if(gate<goals)hoop(table,last?PASS:phase,GATE(gate));
    critical=0;
    uint8_t base=76+(track[60]<<4);
    uint8_t ink=track[60]==0?1:track[60]==1?7:6;
    // Spend remaining OAM on the closest shore landmarks first.
    uint8_t j=water<=30 || water>245?5:water<=73?4:water<=116?3:water<=159?2:water<=202?1:0;
    for(uint8_t n=0;n<6;n++,j=j?j-1:5){
        if(n==1){traffic(table);if(defer_wake)foam();}
        uint8_t d=water+j*43;
        if(d<42 || d>245)continue;
        uint8_t y=projection[d],h=y-55;
        int16_t center=128-(int16_t)table[y];
        // Keep the trunk just outside the beach through the bend.
        // Wider at the horizon, tighter against the hull in the foreground.
        uint8_t r=h+21+(h>52?((h-52)>>1):0);
        int16_t x=center+(j&1?-r:r);
        if(d<150)object(x-4,y-7,base+(d>=108),ink);
        else if(d<184){
            object(x-4,y-15,base+2,ink);
            object(x-4,y-7,base+3,ink);
        }else{
            uint8_t start=base+(d>=206?8:4);
            uint8_t rows=d<206?2:d<219?3:4;
            uint8_t v=y-(rows<<3)+1;
            while(rows--){
                object(x-8,v,start++,ink);
                object(x,v,start++,ink);
                v+=8;
            }
        }
        if(h>=12 && y<77)
            object(center-4+(j&1?-(h>>1):h>>1),y,STAR0+((j+(tick>>2))&3),4);
    }
    for (uint8_t i=nobj;i<oldobj;i++) move_sprite(i,0,0);
    oldobj=nobj;nobj=0;
}
/* The hull takes half the steer, rounded toward zero. At y=103 the
 * bank takes the other half, rounding ties away from zero. Even with
 * an odd lane the distance to a post now matches the collision test. */
static void perspective(uint8_t *p) __naked {
    p;
    __asm
        push de
        ld a,(_lane)
        bit 7,a
        jr nz,90110$
        ld b,a
        ld d,#52
        ld e,#48
        ld c,#5
90101$:
        ld a,d
        add a,b
        cp #104
        jr c,90102$
        sub #104
        inc e
90102$:
        ld d,a
        dec c
        jr nz,90101$
        pop hl
        ld c,#72
90103$:
        ld a,e
        ld (hl+),a
        ld a,d
        add a,b
        cp #104
        jr c,90104$
        sub #104
        inc e
90104$:
        ld d,a
        dec c
        jr nz,90103$
        ret
90110$:
        cpl
        inc a
        ld b,a
        ld d,#52
        ld e,#48
        ld c,#5
90111$:
        ld a,d
        add a,b
        cp #104
        jr c,90112$
        sub #104
        dec e
90112$:
        ld d,a
        dec c
        jr nz,90111$
        pop hl
        ld c,#72
90113$:
        ld a,e
        ld (hl+),a
        ld a,d
        add a,b
        cp #104
        jr c,90114$
        sub #104
        dec e
90114$:
        ld d,a
        dec c
        jr nz,90113$
        ret
    __endasm;
}
static void curve(uint8_t *p) __naked {
    p;
    __asm
        push de
        ld a,(_bend)
        ld c,a
        bit 7,a
        jr z,90201$
        cpl
        inc a
90201$:
        ld l,a
        ld h,#0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        ld e,l
        add hl,hl
        add hl,de
        ld de,#_banking
        add hl,de
        ld d,h
        ld e,l
        pop hl
        ld b,#48
        bit 7,c
        jr nz,90203$
90202$:
        ld a,(de)
        inc de
        ld c,a
        ld a,(hl)
        sub c
        ld (hl+),a
        dec b
        jr nz,90202$
        ret
90203$:
        ld a,(de)
        inc de
        ld c,a
        ld a,(hl)
        add a,c
        ld (hl+),a
        dec b
        jr nz,90203$
        ret
    __endasm;
}
static void draw(uint8_t *out) {
    // The boat turns through the bend, so scenery keeps moving on
    // constant-radius arcs. Let nearby headlands pass four times faster.
    memset(out,48+(uint8_t)(heading>>10)-(bend>>3)+(lane>>3),24);
    memset(out+24,48+(uint8_t)(heading>>8)-(bend>>1)+(lane>>1),32);
    memcpy(out+184,swells+72u*(water&31),72);
    perspective(out+56);
    curve(out+56);
    scenery(out);
}
static void prepare_race(void){
    track=config+8+((uint16_t)course<<7);paint=(painted!=course);elapsed=record=0;tick=water=0;level=CURVE(0)<0;
    gate=score=missed=passed=message=steer=phase=lane=pace=fading=last=0;
    speed=16;heading=0;memset(wake,0,sizeof(wake));
    rivals[0]=176u*8;rivals[1]=80u*8;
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
        if(edge&(J_START|J_A)){race_state=RUN;prepare_race();return;}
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
    if(steer==1 && lane>-LIMIT)--lane;
    if(steer==2 && lane<LIMIT)++lane;
    goal=(key&J_B)?10:(key&J_A)?34:track[18];
    if(speed!=goal){speed+=speed<goal?1:-1;changed=1;}
    last=0;
    for(uint8_t j=0;j<2;j++){
        int16_t next=(int16_t)rivals[j]+speed-track[18]+(j?-2:3);
        rivals[j]=next<48*8?48*8:next>252*8?64*8:next;
    }
    // Keep the second boat beyond the near boat's expensive sprite range.
    if(track[61]>1){
        uint8_t near=rivals[1]>rivals[0],far=near^1;
        uint16_t limit=rivals[near]>144u*8?rivals[near]-96u*8:48u*8;
        if(rivals[far]>limit)rivals[far]=limit;
    }
    pace+=speed;
    uint8_t amount=pace>>3;pace&=7;
    heading+=(int16_t)bend*amount;
    water+=amount;
    uint8_t before=phase;phase+=amount;
    if(phase>=PASS && !passed){
        int8_t delta=lane-((int8_t)target-2)*16;
        if(delta<0)delta=-delta;
        if(delta<=15){score++;message=1;}
        else {missed++;message=2;}
        last=passed=1;fading=36;changed=1;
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
// CGB palette RAM is open throughout VBlank. Stream all 32 colors
// in 256 machine cycles instead of polling STAT per color.
static void light(const uint8_t *inks) __naked {
    inks;
    __asm
        ld h,d
        ld l,e
        ld a,#0x80
        ldh (#0x68),a
        ld c,#0x69
        .rept 64
        ld a,(hl+)
        ldh (c),a
        .endm
        ret
    __endasm;
}
static void set_light(void){
    // Switch sky and palette in VBlank. All three sets of shoreline
    // objects are already resident in VRAM bank one (tiles 76..123).
    uint8_t style=track[60];
    VBK_REG=0;
    HDMA1_REG=style==0?0x50:style==1?0x68:0x6c;
    HDMA2_REG=HDMA3_REG=HDMA4_REG=0;
    HDMA5_REG=sizeof(ice)/16-1;
    light((const uint8_t *)INKS);
    paint=0;painted=course;
}
#include "motor.h"
void main(void) {
    cpu_fast();DISPLAY_OFF;LCDC_REG=LCDCF_BG8000;
    memset((uint8_t *)0xc500,0,32);
    VBK_REG=0;set_bkg_data(0,0,scene);
    VBK_REG=1;set_bkg_data(0,sizeof(scene)/16-256,scene+4096);
    set_sprite_data(76,48,trees);
    set_bkg_data(124,6,ripples);
    set_sprite_data(180,sizeof(objects)/16,objects);
    letterset();
    set_sprite_palette(0,8,pens);
    set_tiles(0,0,32,32,(uint8_t *)0x9800,attrs);
    memset(hud,15,sizeof(hud));set_tiles(0,0,32,3,(uint8_t *)0x9c00,hud);
    VBK_REG=0;set_tiles(0,0,32,32,(uint8_t *)0x9800,patterns);
    memset(lines,0,sizeof(lines));
    active=0xc6;prepare_race();set_light();panel();draw(lines);memcpy(lines+256,lines,256);
    set_tiles(0,0,32,3,(uint8_t *)0x9c00,hud);
    SCX_REG=lines[0];SCY_REG=0;WX_REG=7;WY_REG=120;
    STAT_REG=STATF_MODE00;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    LCDC_REG=LCDCF_ON|LCDCF_BG8000|LCDCF_BGON|LCDCF_OBJON|LCDCF_WINON|LCDCF_WIN9C00;
    uint8_t prev=sys_time;
    for(;;){
        vsync();
        active^=1;
        SCX_REG=*((uint8_t *)((uint16_t)active<<8));SCY_REG=0;
        if(paint){set_light();}
        if(changed==2){
            WY_REG=race_state==RUN?128:120;
            HDMA1_REG=0xc8;HDMA2_REG=0;
            HDMA3_REG=0x1c;HDMA4_REG=0;HDMA5_REG=5;
            changed=0;
        }
        uint8_t frame=speed>=30?16+((water>>1)&7):(water-(water>>2))&15;
        if(frame!=wave){
            VBK_REG=1;
            // General DMA from aligned ROM into six water tiles in bank 1.
            uint16_t src=frame<16?(uint16_t)ripples+96u*frame:(uint16_t)spray+96u*(frame-16);
            HDMA1_REG=src>>8;HDMA2_REG=(uint8_t)src;
            HDMA3_REG=7;HDMA4_REG=0xc0;HDMA5_REG=5;
            VBK_REG=0;
            wave=frame;
        }
        show_ly=LY_REG;
        ENABLE_OAM_DMA;
        loop_time=sys_time-prev;prev=sys_time;
        key=joypad();edge=key&~previous;previous=key;
        if(race_state<REST)++tick;
        simulate();
        water_audio();
        if(changed)panel();
        DISABLE_OAM_DMA;
        draw((uint8_t *)((uint16_t)(active^1)<<8));
        memcpy(pose,(const uint8_t *)0xc500,sizeof(pose));
        ENABLE_OAM_DMA;
        render_ly=LY_REG;
    }
}

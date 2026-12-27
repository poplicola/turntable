/* Mothlight. A complete signed 20 x 12 viewport in each CGB VRAM bank.
 * The chart uses unsigned tile numbers in the first bank at line 96.
 * Every camera sample is independent. Backing up needs no reversed movie. */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <gb/isr.h>
#include <stdint.h>
#include <string.h>
#include "score.h"

#define COVER 0
#define RUN 1
#define WON 2
#define REST 3
#define BAD 255
#define TURN 10
#define COVER_ART (2000u+((uint16_t)g.night<<1))
#define UPPER (LCDCF_ON|LCDCF_BGON|LCDCF_OBJON|LCDCF_OBJ16)
#define INFO ((uint8_t*)0xc600)
#define LABEL ((char*)INFO)
#define NIGHTS INFO[16]
#define WALK INFO[17]
#define EDGE(p,d) INFO[64+((uint16_t)(p)<<2)+(d)]
#define MAPX(p) INFO[256+((uint16_t)(p)<<1)]
#define MAPY(p) INFO[257+((uint16_t)(p)<<1)]
#define FIRST(p,d) ((uint16_t*)(INFO+384))[4*(p)+(d)]
#define SPEC ((uint8_t*)0xc900)
#define REQUIRED SPEC[3]
#define NEED SPEC[4]
#define COUNT SPEC[5]
#define GATE SPEC[6]
#define PAR SPEC[7]
#define ITEM(i) SPEC[8+(i)]
#define NIGHT ((char*)SPEC+16)
#define PANEL ((uint8_t*)0xca00)
#define ATTR ((uint8_t*)0xcb00)
#define SLOTS ((uint8_t*)0xcd00)
#define BIT ((uint8_t*)0xcd10)
#define PLAYKEYS (J_LEFT|J_RIGHT|J_UP|J_DOWN)

typedef struct {
    uint8_t state,night,cell,facing,mask,used,found,motion,step,wait,clock,guide;
    uint8_t advice,notice,age,flair,aim,page,travel,loop,late,helped;
    uint16_t view;
} Game;
#define g (*(volatile Game*)0xc500)
static uint8_t keys,press,previous,queue,blocked,dirty,oldcount,objects,next_cell;
static volatile uint8_t top;
static uint8_t prev_time,best[5],motion_key,new_light,casting,breath;
static uint16_t begin;
/* Capture the projected actor before take() removes it from the scene. */
static int16_t cast_x;
static uint8_t cast_y,cast_size;

/* The interrupt only changes LCDC. Both the 3D picture and the chart
 * already exist in VRAM. A missed frame still gets a clean raster split. */
void chart_line(void) __naked {
    __asm
        push af
        ld a,#0x97
        ldh (#0x40),a
        pop af
        reti
    __endasm;
}
ISR_VECTOR(VECTOR_STAT,chart_line)
static void start_scene(void) {
    LCDC_REG=top;
}
static void dma(uint16_t from,uint16_t to,uint8_t blocks,uint8_t during) {
    HDMA1_REG=from>>8;HDMA2_REG=from;
    HDMA3_REG=(to>>8)&31;HDMA4_REG=to;
    if(during){
        while(LY_REG>=144 || !(STAT_REG&3)){}
        HDMA5_REG=0x80|(blocks-1);
    } else HDMA5_REG=blocks-1;
}
static void complete(void) {
    while(!(HDMA5_REG&128)){}
}
static uint8_t glyph(char c) {
    if(c>='A' && c<='Z')return c-'A'+1;
    if(c>='0' && c<='9')return c=='0'?36:c-'0'+26;
    switch(c) {
        case '/':return 37; case ':':return 38;
        case '!':return 39; case '?':return 40;
        case '*':return 41; case '^':return 42;
        case 'v':return 43; case '<':return 44;
        case '>':return 45; case '-':return 46;
        case '.':return 47;
    }
    return 0;
}
static void text(uint8_t y,uint8_t x,const char *s) {
    uint8_t *p=PANEL+6+32*y+x;
    while(*s && x++<14)*p++=glyph(*s++);
}
static void center(uint8_t y,const char *s) {
    text(y,(14-(uint8_t)strlen(s))>>1,s);
}
static void number(uint8_t y,uint8_t x,uint8_t n) {
    uint8_t *p=PANEL+6+32*y+x;
    if(n>99){p[-1]=glyph('0'+n/100);n%=100;}
    *p++=glyph('0'+n/10);*p=glyph('0'+n%10);
}
static const char* advice(void) {
    switch(g.advice){
        case 1:return "A  LIGHT";
        case 2:return "^  WALK";
        case 3:return "<  TURN";
        case 4:return ">  TURN";
        case 5:return "v  BACKSTEP";
    }
    return "FIND THE ARCH";
}
/* A direct line to a moth can also be the cheapest way to walk home.
 * Don't suggest spending an extra action when the route goes through it. */
static const char *lamp_hint(void) {
    if(!(g.aim&REQUIRED))return "A  BURN BRIAR";
    return g.advice==2?"WALK OR CALL":"A  CALL MOTH";
}
static const char *prompt(void) {
    if(g.wait && casting==1)return "CALLING MOTH";
    if(g.wait && casting==2)return "BURNING BRIAR";
    if(!g.wait && g.aim && g.notice>=4 && g.notice<=6)
        return lamp_hint();
    if(g.notice==1)return "STONE WALL";
    if(g.notice==2)return "ARCH LOCKED";
    if(g.notice==3)return g.aim && !(g.aim&REQUIRED)?"A  BURN BRIAR":"FACE THE BRIAR";
    if(g.notice==4)return "MOTH SAFE!";
    if(g.notice==5)return g.flair?"ARCH OPENING":"ARCH OPEN!";
    if(g.notice==6)return "BRIAR GONE!";
    if(g.notice==7)return "AIM DOWN HALL";
    if(g.aim)return lamp_hint();
    if(!(g.mask&REQUIRED))return "TO GREEN ARCH";
    return "FIND MOTHS";
}
static void hud(void) {
    for(uint8_t row=1;row<=4;row++)memset(PANEL+6+32*row,0,14);
    if(g.state==COVER){
        text(1,2,"NIGHT");PANEL[46]=glyph('1'+g.night);
        PANEL[47]=37;PANEL[48]=glyph('0'+NIGHTS);
        center(2,NIGHT);
        if(NIGHTS>1){text(2,0,"<");text(2,13,">");}
        center(3,"SAVE THE MOTHS");
        center(4,"A  PLAY");
    }else if(g.state==REST){
        center(1,"PAUSED");
        center(2,"START RESUME");
        center(3,"A RETRY NIGHT");
        center(4,"B MENU");
    }else if(g.state==WON){
        center(1,g.night+1==NIGHTS?"ALL MOTHS SAFE":"LIGHT RESTORED");
        text(2,1,"YOU");number(2,5,g.used);text(2,8,"PAR");number(2,12,PAR);
        if(g.helped)center(3,"GUIDED");
        else if(g.used==PAR)center(3,"PERFECT!");
        else {text(3,3,"BEST");number(3,8,best[g.night]);}
        center(4,g.night+1==NIGHTS?"A MENU B RETRY":"A NEXT B RETRY");
    }else{
        text(1,0,"MOTHS");PANEL[44]=glyph('0'+g.found-((g.wait && casting==1)?1:0));
        PANEL[45]=37;PANEL[46]=glyph('0'+NEED);PANEL[49]=48;number(1,12,g.used);
        center(2,prompt());
        if(g.guide){
            center(3,advice());
            center(4,"B  HIDE GUIDE");
        }else{
            center(3,"<> TURN  ^v GO");
            center(4,"A LAMP B GUIDE");
        }
    }
    dirty=1;
}
static void send_hud(void) {
    if(!dirty)return;
    VBK_REG=0;dma((uint16_t)PANEL,0x9980,12,0);
    dirty=0;
}
static void put(int16_t x,uint8_t y,uint8_t tile,uint8_t style) {
    if(objects>=40 || x<=-8 || x>=160)return;
    set_sprite_tile(objects,tile);set_sprite_prop(objects,8|style);
    move_sprite(objects,x+8,y+16);++objects;
}
/* The narrowest budget is the ten objects on one scanline. A stack
 * uses one slot per column regardless of height. Queue sparks until
 * the real sprites and the whole halo have their slots. */
static uint8_t columns,queued,ember_x,ember_y;
static struct { int16_t x; uint8_t y,tile,pal; } sparks[5];
static void enqueue(int16_t x,uint8_t y,uint8_t tile,uint8_t pal){
    if(queued>=5)return;
    sparks[queued].x=x;
    sparks[queued].y=y;
    sparks[queued].tile=tile;
    sparks[queued++].pal=pal;
}
static void shape(int16_t x,uint8_t y,uint8_t size,uint8_t index,uint8_t style){
    uint8_t t=index*20;
    if(!size){put(x-4,y-8,t,style);return;}
    if(size==1){
        put(x-8,y-8,t+2,style);put(x,y-8,t+2,style|32);return;
    }
    t+=size==2?4:12;
    x-=size==2?12:16;
    y-=16;
    for(uint8_t k=0;k!=2;k++){
        put(x,y,t,style);
        put(x+8,y,t+2,style);
        if(size==3)put(x+16,y,t+2,style|32);
        put(x+size*8,y,t,style|32);
        t+=4;y+=8*2;
    }
}
/* The two leaves part after the final rescue. The same columns and
 * tile pairs are retained; no extra sprite slots are needed. */
static void exit_arch(int16_t x,uint8_t size){
    uint8_t locked=g.mask&REQUIRED;
    uint8_t opening=locked?0:g.flair>24?0:g.flair>16?1:g.flair>8?2:3;
    uint8_t style=locked || g.flair>16?2:3;
    uint8_t gap=(opening*(size+1))>>1;
    if(!opening || !size){shape(x,52,size,3,style);return;}
    if(size==1){
        put(x-8-gap,44,62,style);put(x+gap,44,62,style|32);return;
    }
    uint8_t tile=size==2?64:72;
    int16_t left=x-(size==2?12:16);
    for(uint8_t row=0;row<2;row++){
        uint8_t y=36+16*row;
        put(left-gap,y,tile,style);
        if(size==3){
            put(left+8-gap,y,tile+2,style);
            put(left+16+gap,y,tile+2,style|32);
        }else if(opening<3)put(left+8,y,tile+2,style);
        put(left+size*8+gap,y,tile,style|32);
        tile+=4;
    }
}
static const uint8_t arrow[]={100,104,102,104,100,104,102,104};
static const uint8_t mirror[]={0,0,0,64,64,96,32,32};
static const int8_t drift[]={0,1,2,2,2,1,0,-1,-2,-2,-2,-1};
static void chart_objects(void) {
    uint8_t facing=g.facing*2,p=g.cell,px=MAPX(p),py=MAPY(p);
    if(g.motion){
        if(motion_key==J_LEFT || motion_key==J_RIGHT) {
            uint8_t offset=g.step<3?0:g.step<8?1:2;
            facing=(facing+(motion_key==J_LEFT?8-offset:offset))&7;
        }else{
            uint8_t travel=(5*g.step+(WALK>>1))/WALK;
            if(px!=MAPX(next_cell))px+=px<MAPX(next_cell)?travel:-travel;
            if(py!=MAPY(next_cell))py+=py<MAPY(next_cell)?travel:-travel;
        }
    }
    put(px-3,py+89,arrow[facing],6|mirror[facing]);
    uint8_t bit=1;
    for(uint8_t i=0;i<COUNT;i++,bit<<=1){
        if(!(g.mask&bit))continue;
        p=ITEM(i);put(MAPX(p)-3,MAPY(p)+89,i<NEED?106:108,i<NEED?0:1);
    }
    put(MAPX(GATE)-3,MAPY(GATE)+89,110,g.mask&REQUIRED?2:3);
}
static void scene_actors(void) {
    uint8_t t=g.clock;
    int16_t prior=-100, glow=-100;
    uint8_t radius=0, fire_y=46+drift[(t>>2)%12];
    /* A packed atrium can have seven simultaneous targets. Hold
     * the centre for the object the lamp will actually hit. */
    uint8_t reserve=0;
    if(!g.motion && g.aim){
        for(uint8_t i=0;i<16 && SLOTS[i];i+=2){
            if(BIT[SLOTS[i+1]&63]==g.aim){
                reserve=1+(SLOTS[i+1]>>6);
                break;
            }
        }
    }
    for(uint8_t i=0;i<16;i+=2){
        if(!SLOTS[i])break;
        uint8_t p=SLOTS[i+1]&63,sz=SLOTS[i+1]>>6;
        int16_t x=(int16_t)SLOTS[i]-16;
        if((p!=GATE && !(g.mask & BIT[p])) || (x>prior-14 && x<prior+14))continue;
        if(reserve && BIT[p]==g.aim)reserve=0;
        /* put() excludes fully offscreen columns. Count only the
         * columns it will actually submit, even at a screen edge. */
        uint8_t width=sz+1;
        /* Opening can move a leaf into view beyond the closed silhouette.
         * Count the positions exit_arch actually submits at either edge. */
        if((x<16 || x>144) && p==GATE && !(g.mask&REQUIRED)){
            uint8_t opening=g.flair>24?0:g.flair>16?1:g.flair>8?2:3;
            uint8_t gap=(opening*(sz+1))>>1;
            width=0;
            for(uint8_t col=0;col<=sz;col++){
                int16_t left;
                if(!sz)left=x-4;
                else if(sz==1)left=x-8+8*col+(col?gap:-gap);
                else if(sz==2){
                    if(col==1 && opening==3)continue;
                    left=x-12+8*col+(col==0?-gap:col==2?gap:0);
                }else left=x-16+8*col+(col<2?-gap:gap);
                if(left>-8 && left<160)++width;
            }
            if(!width)continue;
        }else if(x<16 || x>144){
            int16_t spill=(x<16?-x:x-160)+4*width;
            if(spill>=8){
                uint8_t hidden=(uint16_t)spill>>3;
                if(hidden>=width)continue;
                width-=hidden;
            }
        }
        if(columns+width+reserve>10)continue;
        columns+=width;
        if(p==GATE){
            exit_arch(x,sz);
        }else if(BIT[p]&REQUIRED){
            shape(x,fire_y,sz,((t>>3)&1),0);
            if(glow==-100 || BIT[p]==g.aim){glow=x;radius=sz;}
        }else shape(x,52,sz,2,1);
        if(!g.motion && !g.wait && ((g.aim && BIT[p]==g.aim) || (p==GATE && !(g.mask&REQUIRED)))){
            int8_t spark=5+sz*4;
            enqueue(x-4+spark,34+((t>>1)&7),114+((t>>1)&2),p==GATE?3:0);
            enqueue(x-4-spark,46-((t>>1)&7),116+((t>>2)&2),p==GATE?3:0);
        }
        prior=x;
    }
    /* Reserve every column of a halo or omit the whole glow. */
    if(glow!=-100 && radius<3){
        if(!radius && objects<=38 && columns<=8){
            columns+=2;
            put(glow-8,fire_y-8,126,7);
            put(glow,fire_y-8,126,7|32);
        }else if(radius && objects<=34 && columns<=7){
            columns+=3;
            for(uint8_t row=0;row<2;row++){
                uint8_t y=fire_y-16+16*row,attr=7|(row<<6);
                put(glow-12,y,120,attr);
                put(glow-4,y,122,attr);
                put(glow+4,y,124,attr);
            }
        }
    }
}
static void lantern(void) {
    uint8_t t=g.clock;
    uint8_t x=126+drift[(t>>3)%12],y=46+drift[((t>>3)+3)%12];
    if(g.motion){
        if(motion_key==J_LEFT)x+=4;
        else if(motion_key==J_RIGHT)x-=4;
        else y-=g.step<5?g.step:10-g.step;
    }
    if(g.wait){
        uint8_t d=g.wait>12?24-g.wait:g.wait;
        x-=d;
        y-=d>>1;
    }
    uint8_t tile=80;
    for(uint8_t j=0;j!=3;j++)for(uint8_t k=0;k!=3;k++){
        put(x+k*8,y+j*16,tile,4);
        tile+=2;
    }
    ember_x=x+((t>>3)&15);ember_y=y-5-((t>>1)&15);
}
/* A call starts at the actor's authored projection, including its depth.
 * The world camera remains fixed throughout these 24 refreshes. */
static void capture_target(void) {
    cast_x=80;cast_size=0;
    cast_y=casting==1?46+drift[(g.clock>>2)%12]:52;
    for(uint8_t i=0;i<16 && SLOTS[i];i+=2){
        if(BIT[SLOTS[i+1]&63]==g.aim){
            cast_x=(int16_t)SLOTS[i]-16;
            cast_size=SLOTS[i+1]>>6;
            break;
        }
    }
}
static void broken_briar(uint8_t age) {
    uint8_t size=cast_size;
    int16_t x=cast_x;
    uint8_t fall=(age*age)>>3;
    uint8_t gap=(age*(size+1))>>2;
    columns+=size+1;
    if(!size){put(x-4,cast_y-8+fall,40,age<3?0:1);return;}
    if(size==1){
        put(x-8-gap,cast_y-8+fall,42,age<3?0:1);
        put(x+gap,cast_y-8+fall,42,(age<3?0:1)|32);
        return;
    }
    uint8_t tile=size==2?44:52;
    x-=size==2?12:16;
    for(uint8_t row=0;row<2;row++){
        uint8_t y=cast_y-16+16*row+fall;
        /* Top and bottom fragments pull apart without extra OAM columns. */
        if(!row)y-=gap;
        put(x-gap,y,tile,age<3?0:1);
        put(x+8-(size==3?gap:0),y,tile+2,age<3?0:1);
        if(size==3)put(x+16+gap,y,tile+2,(age<3?0:1)|32);
        put(x+size*8+gap,y,tile,(age<3?0:1)|32);
        tile+=4;
    }
}
static void light_trail(void) {
    uint8_t k=24-g.wait;
    if(casting==1) {
        /* Ease the captured moth out of the hall, then into the glass.
         * A far moth grows on approach; the final fold makes it land. */
        int16_t x=cast_x+((128-cast_x)*k)/24;
        uint8_t y=cast_y+((70-cast_y)*k)/24-((k*(24-k))>>4);
        uint8_t size=cast_size;
        if(k>=6 && size<2)size++;
        if(k>=12 && size<3)size++;
        if(k>=18)size=k<21?1:0;
        columns+=size+1;
        shape(x,y,size,(g.clock>>3)&1,0);
        if(k>2)enqueue(x-9,y-4,114,0);
        if(k>6)enqueue(x-16,y-8,116,0);
    }else if(casting==2){
        if(k<12){
            columns+=cast_size+1;
            shape(cast_x,cast_y,cast_size,2,k>=9?0:1);
            /* The lamp's pulse reaches the briar before it breaks. */
            int16_t x=123+((cast_x-123)*k)/11;
            uint8_t y=60+((int16_t)(cast_y-60)*k)/11;
            enqueue(x-4,y-8,112,0);
            if(k>3)enqueue(x+4,y-4,114,0);
        }else{
            uint8_t age=k-12;
            if(age<9)broken_briar(age);
            uint8_t spread=((age+1)*(cast_size+1))>>1;
            enqueue(cast_x-4-spread,cast_y-8-age,114,1);
            enqueue(cast_x-4+spread,cast_y-8-age,114,0);
            enqueue(cast_x-4-spread,cast_y+spread,116,0);
            enqueue(cast_x-4+spread,cast_y+spread,116,1);
        }
    }else{
        enqueue(74+4*g.wait,41+g.wait,116,5);
        enqueue(82+4*g.wait,46+g.wait,114,5);
    }
}
static void release_moths(void) {
    for(uint8_t i=0;i<NEED;i++){
        uint8_t time=g.clock+39*i;
        uint8_t x=13+((time+(i<<4))&127);
        uint8_t y=31+(i&1?17:0)+3*drift[(time>>3)%12];
        uint8_t size=i%3==0?1:0;
        columns+=size+1;
        shape(x,y,size,(time>>3)&1,0);
    }
}
static void stage_objects(void) {
    objects=queued=columns=0;
    chart_objects();
    if(g.state==WON)release_moths();
    else{
        if(g.wait)light_trail();
        columns+=3;
        lantern();
        scene_actors();
        enqueue(ember_x,ember_y,116+((g.clock>>3)&2),0);
    }
    for(uint8_t i=0;i<queued && columns<10;i++,columns++)
        put(sparks[i].x,sparks[i].y,sparks[i].tile,sparks[i].pal);
    for(uint8_t k=0;k<4;k++){
        uint8_t x=((k*41)+(g.clock>>2))%160;
        uint8_t y=68-(((g.clock>>1)+k*23)&63);
        /* The first three motes are 23, 23 and 18 lines apart.
         * Only the fourth can overlap. A mote ending before row 38
         * never meets the three lamp columns. */
        if(y>22 && (columns>=10 || (columns==9 && k==3)))continue;
        put(x,y,116+(((g.clock>>3)+k)&2),k&1?0:5);
    }
    for(uint8_t i=objects;i<oldcount;i++)move_sprite(i,0,0);
    oldcount=objects;
}
static void listen(uint8_t transfer) {
    keys=joypad();
    press=keys&~previous;previous=keys;
    blocked&=keys;
    /* On the last transfer the logical step has already landed. Keep the
     * second controller sample too, so even a one-refresh tap survives. */
    if(g.state==RUN && (transfer || g.motion || g.wait)){
        if(press && (!queue || (press & J_START)))queue=press;
    }
    if(g.state==COVER){
        /* A soft rise and fall for the drifting lights on the cover. */
        if(++breath==66)breath=0;
        g.clock=breath<33?breath:65-breath;
    }else if(g.state!=REST)++g.clock;
}
static void audio(void) {
    uint8_t mix=FIELD_MIX;
    if(g.state==COVER)mix=TITLE_MIX;
    else if(g.state==WON)mix=g.night+1==NIGHTS?FINISH_MIX:WIN_MIX;
    else if(g.state==REST)mix=PAUSE_MIX;
    else if(!(g.mask & REQUIRED))mix=RUSH_MIX;
    else if(g.aim && !(g.aim&REQUIRED))mix=FINAL_MIX;
    play_score(mix);
}
static uint8_t sight(void) {
    uint8_t q=g.cell;
    for(;;){
        q=EDGE(q,g.facing);
        if(q==BAD || (q==GATE && (g.mask&REQUIRED)))return 0;
        if(BIT[q]&g.mask)return BIT[q];
    }
}
static void guide(void) {
    g.aim=sight();
    SWITCH_ROM_MBC5_8M((uint16_t)(2+g.night));
    g.advice=*((uint8_t*)(0x4000u+((uint16_t)g.mask<<8)+4*g.cell+g.facing));
    hud();
}
static void signal(uint8_t message,uint8_t sound) {
    g.notice=message;g.age=50;effect(sound);
}
static void take(uint8_t bit,uint8_t delay) {
    g.mask^=bit;
    if(bit&REQUIRED){
        ++g.found;
        if(!(g.mask&REQUIRED))g.flair=24+delay;
        signal(g.mask&REQUIRED?4:5,PICKUP);
    }else signal(6,HIT);
}
static void use_turn(void) {
    if(g.used<255)++g.used;
}
static void begin_action(uint8_t button) {
    if(button&J_START){g.state=REST;hud();return;}
    if(button&J_B){g.guide^=1;g.helped|=g.guide;g.notice=0;effect(CLICK);hud();return;}
    if(button&J_A){
        if(g.aim){
            casting=(g.aim&REQUIRED)?1:2;
            capture_target();
            use_turn();take(g.aim,24);
            g.wait=24;
        }else{
            casting=0;
            signal(7,FOAM);g.wait=10;
        }
        guide();return;
    }
    uint8_t p=g.cell,d=g.facing;
    if(button&(J_LEFT|J_RIGHT)){
        motion_key=button&J_LEFT?J_LEFT:J_RIGHT;
        begin=((uint16_t)p*4+((d+(motion_key==J_LEFT?3:0))&3))*TURN;
        g.travel=TURN;
        effect(CLICK);
    }else if(button&(J_UP|J_DOWN)){
        motion_key=button&J_UP?J_UP:J_DOWN;
        next_cell=EDGE(p,d^(motion_key==J_UP?0:2));
        if(next_cell==BAD || (next_cell==GATE && g.mask&REQUIRED) ||
           ((g.mask&BIT[next_cell]) && !(BIT[next_cell]&REQUIRED))){
            if(blocked&motion_key)return;
            blocked|=motion_key;
            signal(next_cell==BAD?1:next_cell==GATE?2:3,BUZZ);
            hud();return;
        }
        begin=FIRST(motion_key==J_UP?p:next_cell,d);
        g.travel=WALK;
        effect(TREAD);
    }else return;
    g.motion=motion_key;g.step=0;
    if(g.notice<4 || g.notice>6){g.notice=g.age=0;}
    use_turn();
}
static uint16_t anchor(void){
    return ((uint16_t)g.cell*4+g.facing)*TURN;
}
static uint16_t advance(void) {
    ++g.step;
    if(g.step<g.travel) {
        if(motion_key==J_LEFT)return begin+(TURN-g.step);
        if(motion_key==J_RIGHT)return begin+g.step;
        if(motion_key==J_DOWN)return begin+(WALK-g.step)-1;
        return begin+g.step-1;
    }
    g.motion=0;
    if(motion_key==J_LEFT)g.facing=(g.facing-1)&3;
    else if(motion_key==J_RIGHT)g.facing=(g.facing+1)&3;
    else{
        g.cell=next_cell;
        if(BIT[g.cell]&g.mask)take(BIT[g.cell],0);
        if(g.cell==GATE && !(g.mask&REQUIRED)){
            g.state=WON;queue=0;g.clock=0;
            if(!g.helped && (!best[g.night] || best[g.night]>g.used))best[g.night]=g.used;
        }
    }
    guide();
    return g.state==WON?COVER_ART+1:anchor();
}
static uint16_t source(uint16_t view) {
    uint16_t bank=8+(view>>2);
    SWITCH_ROM_MBC5_8M(bank);
    return 0x4000+((view&3)<<12);
}
static void expand(uint16_t src,uint8_t page) {
    uint8_t *read=(uint8_t*)(src+3840),*dest=ATTR;
    uint8_t v=page<<3;
    for(uint8_t y=0;y!=12;y++){
        for(uint8_t x=0;x!=20;x++)*dest++=*read++|v;
        dest+=12;
    }
    memcpy(SLOTS,read,16);
}
static void display(uint16_t view) {
    /* Two refreshes per sample. The hidden bank is never displayed until
     * both transfers and the matching OAM have reached vertical blank. */
    uint16_t src=source(view);
    uint8_t page=g.page^1;
    /* Take one snapshot. Two volatile reads can straddle line 153 -> 0
     * and classify the very start of the frame as a late transfer. */
    uint8_t row=LY_REG;
    if(row>=72 && row<144){++g.late;vsync();}
    VBK_REG=page;
    dma(src,0x8800,64,1);
    expand(src,page);
    complete();
    vsync();
    dma(src+1024,0x8c00,80,0);
    dma(src+2304,0x9100,96,1);
    listen(1);
    audio();
    stage_objects();
    complete();
    top=UPPER|(page?LCDCF_BG9C00:0);
    vsync();
    VBK_REG=1;dma((uint16_t)ATTR,page?0x9c00:0x9800,24,0);
    send_hud();
    if(new_light){set_bkg_palette(0,8,(palette_color_t*)(SPEC+32));new_light=0;}
    g.page=page;
    g.view=view;
    g.loop=sys_time-prev_time;prev_time=sys_time;
}
static void load(uint8_t state) {
    SWITCH_ROM_MBC5_8M(1);
    memcpy(SPEC,(uint8_t*)(0x4300+((uint16_t)g.night<<8)),256);
    g.state=state;g.cell=SPEC[0];g.facing=SPEC[1];g.mask=SPEC[2];
    g.used=g.found=g.motion=g.step=g.wait=g.clock=g.notice=g.age=g.guide=g.helped=0;
    g.loop=g.late=g.flair=queue=blocked=breath=0;
    memset(BIT,0,36);
    uint8_t bit=1;
    for(uint8_t i=0;i<COUNT;i++,bit<<=1)BIT[ITEM(i)]=bit;
    tune(SPEC+128);
    if(state==RUN)effect(START_CUE);
    guide();
    uint16_t initial=state==COVER?COVER_ART:anchor();
    if(LCDC_REG&128){
        new_light=1;
        display(initial);
        return;
    }
    set_bkg_palette(0,8,(palette_color_t*)(SPEC+32));
    uint16_t src=source(initial);
    g.view=initial;
    expand(src,0);
    VBK_REG=0;
    dma(src,0x8800,128,0);
    dma(src+2048,0x9000,112,0);
    VBK_REG=1;
    dma((uint16_t)ATTR,0x9800,24,0);
    send_hud();
    stage_objects();
    refresh_OAM();
    top=UPPER;
    LCDC_REG=top;
    prev_time=sys_time;
}
static void options(uint8_t button) {
    if(g.state==COVER){
        if(button&(J_START|J_A)){
            g.state=RUN;g.clock=0;effect(START_CUE);hud();display(anchor());
        }
        else if(button&(J_LEFT|J_RIGHT)){
            g.night=button&J_LEFT?(g.night?g.night-1:NIGHTS-1):(g.night+1==NIGHTS?0:g.night+1);
            load(COVER);
        }
    }else if(g.state==REST){
        if(button&J_START){g.state=RUN;hud();}
        else if(button&J_A)load(RUN);
        else if(button&J_B)load(COVER);
    }else if(g.state==WON){
        if(button&J_B)load(RUN);
        else if(button&(J_START|J_A)){
            if(++g.night==NIGHTS){g.night=0;load(COVER);}
            else load(RUN);
        }
    }
}
void main(void) {
    cpu_fast();DISPLAY_OFF;
    memset((void*)0xc500,0,48);
    SWITCH_ROM_MBC5_8M(1);
    memcpy(INFO,(void*)0x4000,768);
    VBK_REG=0;dma(0x4800,0x8000,128,0);
    VBK_REG=1;dma(0x5000,0x8000,128,0);
    set_sprite_palette(0,8,(palette_color_t*)0x5800);
    memset(ATTR,7,192);
    memset(PANEL,0,192);
    for(uint8_t y=0;y<6;y++){
        for(uint8_t x=0;x<6;x++)PANEL[y*32+x]=64+y*6+x;
    }
    for(uint8_t i=0;i<14;i++){
        PANEL[6+i]=PANEL[166+i]=100+i;
        ATTR[70+i]=3;
    }
    dma((uint16_t)ATTR,0x9980,12,0);
    for(uint8_t y=0;y<12;y++)for(uint8_t x=0;x<20;x++)ATTR[32*y+x]=128+y*20+x;
    VBK_REG=0;dma((uint16_t)ATTR,0x9800,24,0);dma((uint16_t)ATTR,0x9c00,24,0);
    SCX_REG=SCY_REG=0;
    add_VBL(start_scene);
    LYC_REG=96;STAT_REG=STATF_LYC;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    load(COVER);
    for(;;) {
        listen(0);
        if(g.state==RUN){
            if(g.flair && !--g.flair)hud();
            if(g.age && !--g.age){g.notice=0;hud();}
            if(g.wait){if(!--g.wait)hud();}
            else if(!g.motion){
                uint8_t button=queue?queue:press?press:keys&PLAYKEYS;
                queue=0;
                if(button)begin_action(button);
            }
        }else options(press);
        if(g.motion){
            uint16_t view=advance();audio();display(view);
        }else{
            audio();stage_objects();vsync();send_hud();
        }
    }
}

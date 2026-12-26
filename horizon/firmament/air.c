/* Flightway. Double-speed CGB, MBC5, no SRAM.
 *
 * Signed background tile addressing leaves the bottom 128 indices in each
 * pattern bank exclusively for 8 x 16 objects. Bank zero carries the sky and
 * type. Bank one carries the projected valley. A fresh pair of SCX/SCY tables
 * goes live with the valley map and hardware objects in VBlank.
 */
#include <gb/gb.h>
#include <gb/cgb.h>
#include <gb/isr.h>
#include <stdint.h>
#include <string.h>
#include "glyphs.h"
#define SCORE_RACE
#include "score.h"

#define INTRO 0
#define PLAY 1
#define REST 2
#define WON 3
#define LOST 4
#define PASS 1
#define PERFECT 2
#define MISS 3
#define QUALIFY 4
#define ENABLED (LCDCF_ON|LCDCF_BGON|LCDCF_OBJON|LCDCF_OBJ16|LCDCF_WINON|LCDCF_WIN9C00)
#define ROM_BANK (*(volatile uint8_t *)0x2000)
#define TITLE ((const char *)0x4000)
#define ROUTES (*(const uint8_t *)0x4010)
#define MAP_OFFSETS ((const uint8_t *)0x7800)
#define MULTIPLIER ((const uint8_t *)0x5d00)
#define POSE ((const uint8_t *const *)0x6000)
#define HEIGHTS ((const uint8_t *)0x4800)
#define FONT 82
#define GATE(i) (course + 32 + 3u * (i))
#define HUD ((uint8_t *)0xc800)
#define XMAX 52
#define YMIN 8
#define YMAX 48

volatile uint8_t __at(0xc500) screen;
volatile int8_t __at(0xc501) lane;
volatile uint8_t __at(0xc502) altitude;
volatile uint8_t __at(0xc503) phase;
volatile uint8_t __at(0xc504) gate;
volatile uint8_t __at(0xc505) rings;
volatile uint8_t __at(0xc506) speed;
volatile uint8_t __at(0xc507) route;
volatile uint8_t __at(0xc508) tick;
volatile uint8_t __at(0xc509) missed;
volatile int8_t __at(0xc50a) target_x;
volatile uint8_t __at(0xc50b) target_h;
volatile uint8_t __at(0xc50c) message;
volatile uint8_t __at(0xc50d) need;
volatile uint8_t __at(0xc50e) goals;
volatile int8_t __at(0xc50f) roll;
volatile uint16_t __at(0xc510) points;
volatile uint16_t __at(0xc512) elapsed;
volatile uint8_t __at(0xc514) chain;
volatile uint8_t __at(0xc515) flash;
volatile uint8_t __at(0xc516) draw_ly;
volatile uint8_t __at(0xc517) show_ly;
volatile uint8_t __at(0xc518) loop_time;
volatile uint8_t __at(0xc519) late;
volatile uint8_t __at(0xc51a) emitted;
volatile uint8_t __at(0xc51b) active;
volatile uint8_t __at(0xc51c) radius;
volatile uint8_t __at(0xc51d) aligned;
volatile int8_t __at(0xc51e) vx;
volatile int8_t __at(0xc51f) vy;
volatile uint16_t __at(0xc520) travel;
volatile uint8_t __at(0xc522) stage_mask;
volatile uint8_t __at(0xc523) record;
volatile uint16_t __at(0xc524) best[6];
volatile uint8_t __at(0xc530) pose[32];
volatile uint8_t __at(0xc560) shown_route;
volatile uint8_t __at(0xc561) shown_strip;
volatile uint8_t __at(0xc562) ridge_banks[4];
volatile uint8_t __at(0xc566) shown_art;
uint8_t __at(0xc600) pages[512];
static const uint8_t *course;
static uint8_t iobj,oldcount,used[18];
static uint8_t keys,edge,previous,change,load,painted=255;
static uint8_t frame_bank,frame_hi,frame_lo,horizon,eye;
static int8_t look,camera_x;
static int16_t xprec,yprec;
static int8_t bend,target_bend;
static uint8_t prev_time,helping,guidance,logo_size;
static uint8_t planey,planex,window_top,completed;
static uint8_t strip,step,period,part_step;
static uint8_t custom,ridge_left,tower_x,landmarks,art_bank;
static uint8_t shadow_x[2],shadow_y[2];
static const uint8_t *strip_start;

/* HBlank writes two scroll registers. A single byte changes which 256-byte
 * page it sees. The lower sixteen lines show the stationary window. */
void raster(void) __naked {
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
ISR_VECTOR(VECTOR_STAT,raster)

static void dma(uint16_t from,uint16_t to,uint8_t blocks) {
    HDMA1_REG=from>>8;HDMA2_REG=(uint8_t)from;
    HDMA3_REG=(to>>8)&31;HDMA4_REG=(uint8_t)to;
    HDMA5_REG=blocks-1;
}
/* The sky map at row 22 shares the horizon and dictionary with row zero.
 * Changing route never stops the LCD clock. */
static void sky(void){
    ROM_BANK=2;VBK_REG=0;
    dma(0x5000,0x8800,128);dma(0x5800,0x9000,82);
    dma(0x5d20,0x9800,16);dma(0x5e20,0x9ac0,16);
    VBK_REG=1;
    dma(0x5f20,0x9800,16);dma(0x5f20,0x9ac0,16);
    VBK_REG=0;ROM_BANK=1;
}
static void palette(const uint8_t *inks) __naked {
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

static void sunset(const uint8_t *inks) __naked {
    inks;
    __asm
        ld h,d
        ld l,e
        ld a,#0xa8
        ldh (#0x6a),a
        ld c,#0x6b
        .rept 24
        ld a,(hl+)
        ldh (c),a
        .endm
        ret
    __endasm;
}

static uint8_t glyph(char c){
    if(c>='A' && c<='Z')return FONT+c-'A'+1;
    if(c>='0' && c<='9')return FONT+(c=='0'?36:c-'0'+26);
    switch(c){
        case '/':return FONT+37;
        case '*':return FONT+38;
        case '<':return FONT+39;
        case '>':return FONT+40;
        case '@':return FONT+41;
        case '-':return FONT+42;
    }
    return FONT;
}
/* The cartridge title stays editable. Shape it on the console at boot,
 * leaving ten spare 8 x 16 cells in VRAM bank one for a slanted wordmark.
 * A long custom name uses two straight lines in the same space. */
static void wordmark(void){
    uint8_t n=(uint8_t)strlen(TITLE),cut=(n+1)>>1;
    uint8_t buf[32],name[16];
    for(uint8_t i=0;i<=n;i++)name[i]=glyph(TITLE[i])-FONT;
    VBK_REG=1;ROM_BANK=2;
    logo_size=n<=10?n:cut;
    for(uint8_t i=0;i<logo_size;i++){
        if(n<=10){
            dma(0x6800u+((uint16_t)name[i]<<5),0x86c0u+((uint16_t)i<<5),2);
        }else{
            memset(buf,0,32);
            for(uint8_t j=0;j<2;j++){
                const uint8_t *bits=alphabet[name[i+(j?cut:0)]];
                for(uint8_t y=0;y<7;y++){
                    uint8_t v=bits[y]<<2,at=(j<<4)+(y<<1);
                    buf[at]=y<4?v:0;buf[at+1]=v;
                }
            }
            set_sprite_data(108+(i<<1),2,buf);
        }
    }
    VBK_REG=0;ROM_BANK=1;
}
static void line(uint8_t at,const char *s){
    while(*s)HUD[at++]=glyph(*s++);
}
static void center(uint8_t row,const char *s){
    line((row<<5)+((20-(uint8_t)strlen(s))>>1),s);
}
static void pair(uint8_t at,uint8_t n){
    HUD[at]=glyph('0'+n/10);
    HUD[at+1]=glyph('0'+n%10);
}
static void number(uint8_t at,uint16_t n){
    static const uint16_t places[]={10000,1000,100,10,1};
    for(uint8_t i=0;i<5;i++){
        uint16_t place=places[i];
        uint8_t digit=0;
        while(n>=place){n-=place;digit++;}
        HUD[at++]=glyph('0'+digit);
    }
}
static void panel(void){
    window_top=screen==PLAY?128:screen==INTRO&&!helping?112:104;
    memset(HUD,FONT,screen==PLAY?64:160);
    if(screen==INTRO && !helping){
        center(0,(const char *)course);
        if(ROUTES>1){line(0,"<");line(19,">");}
        if(stage_mask&(1<<route))HUD[1]=FONT+43;
        line(35,"@");pair(37,need);line(40,"OF");pair(43,goals);line(46,"RINGS");
        center(2,"DPAD TO STEER");
        center(3,"A FLY     B HELP");
    }else if(screen==PLAY){
        if(rings>=need){line(0,"BONUS");pair(6,goals-gate);}
        else{line(0,"@");pair(2,rings);line(4,"/");pair(5,need);}
        line(9,"X");HUD[10]=glyph('0'+(chain?chain:1));
        line(13,"*");number(15,points);
        line(32,message==QUALIFY?"QUALIFIED":message==PASS?"GOT IT":
             message==PERFECT?"BULLSEYE":message==MISS?"MISSED":
             guidance==0?"BANK RIGHT":guidance==1?"BANK LEFT":
             guidance==2?"CLIMB":guidance==3?"DIVE":
             speed==6?"BOOST":speed==2?"BRAKE":gate?"LINED UP":"A FAST B SLOW");
        for(uint8_t n=0;n<6;n++)
            HUD[46+n]=FONT+(n<speed?44:45);
    }else if(screen==INTRO || screen==REST){
        center(0,screen==INTRO?"CHASE GOLD RINGS":"PAUSED");
        center(1,"UP CLIMB  DOWN DIVE");
        center(2,"A BOOST  B BRAKE");
        center(3,screen==INTRO?"FOLLOW THE ARROW":"START TO RESUME");
        center(4,screen==INTRO?"A FLY     B BACK":"B TO LEAVE");
    }else{
        center(0,screen==LOST?"TRY AGAIN":completed?"ALL ROUTES CLEAR":record?"NEW RECORD":"ROUTE CLEAR");
        line(32,"RINGS");pair(38,rings);line(40,"/");pair(41,goals);
        line(45,"*");number(47,points);
        line(67,"BEST");number(74,best[route]);
        center(3,screen==LOST?"A RETRY":completed?"A FLY AGAIN":"A NEXT");
        center(4,"B FOR ROUTES");
    }
    change=2;
}

/* Stream OAM directly. The byte pairs are already centered on each pose.
 * The offset and the final low byte are sufficient, even over a ROM page
 * boundary, since an entire pose occupies at most 64 bytes. */
static uint8_t center_x,center_y,attr_flip,last_byte;
static void cells(const uint8_t *p) __naked {
    p;
    __asm
        ld h,d
        ld l,e
        ld a,(_iobj)
        ld e,a
        ld d,#0xc0
        ld a,(_center_y)
        ld b,a
        ld a,(_center_x)
        ld c,a
100$:
        ld a,(hl+)
        add a,b
        ld (de),a
        ld a,(hl+)
        add a,c
        cp #168
        jr nc,101$
        or a
        jr z,101$
        inc e
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(_attr_flip)
        xor a,(hl)
        inc hl
        ld (de),a
        inc e
        jr 102$
101$:
        xor a
        ld (de),a
        inc hl
        inc hl
102$:
        ld a,(_last_byte)
        cp a,l
        jr nz,100$
        ld a,e
        ld (_iobj),a
        ret
    __endasm;
}
static uint8_t fit(uint8_t a,uint8_t b,uint8_t w){
    uint8_t *start=used+a,*end=used+b;
    for(uint8_t *p=start;p<=end;p++)if((uint8_t)(*p+w)>10)return 0;
    do{*start+=w;}while(++start<=end);
    return 1;
}
static void stamp(uint8_t id,uint8_t x,uint8_t y){
    const uint8_t *p=POSE[id];
    uint8_t w=*p++,half=*p++,bytes=*p++;
    if((uint8_t)(iobj+bytes)>160)return;
    uint8_t start=y-half,end=y+half-1;
    if(start>=window_top || end>=144 || !fit(start>>3,end>>3,w))return;
    center_x=x;center_y=y;
    last_byte=(uint8_t)((uint16_t)p+bytes);
    cells(p);
}
static int16_t project_x(int8_t x,uint8_t scale){
    return 80-look+(((x-camera_x+look)*scale+32)>>6);
}
static int16_t project_y(uint8_t height,uint8_t scale){
    return horizon+(((eye-height)*scale+32)>>6);
}
static void ring(uint8_t i,uint16_t z,uint8_t fx){
    const uint8_t *p=GATE(i);
    uint8_t scale=MULTIPLIER[z];
    uint8_t size=((uint16_t)(radius+4)*scale+32)>>6;
    if(size<4)size=4;
    if(size>20)size=20;
    attr_flip=fx;
    stamp(size>16?27+size:16+size,project_x((int8_t)p[0],scale),project_y(p[1],scale));
    attr_flip=0;
}
static void monument(uint16_t z,uint8_t side){
    uint8_t k=MULTIPLIER[z],v=k<17?0:k<22?1:k<28?2:k<35?3:k<41?4:k<47?5:k<52?6:k<59?7:8;
    int8_t world=tower_x+(side&4)+(side&2?9:0);
    int16_t x=project_x(side&1?world:-world,k);
    if(x < -16 || x>=176)return;
    int16_t y=project_y(58+(side&2?7:0),k);
    uint8_t before=iobj;
    if(art_bank && !load && (landmarks==1 || (side&2)))
        stamp(k<18?50:k<26?51:k<36?52:k<48?53:54,x,y);
    else stamp(33+v,x,y+(screen==INTRO?10:0));
    if(iobj>before && z<308 && screen==PLAY){
        uint8_t ix=z>=180;
        int16_t ground=project_y(0,k);
        if(ground<128){
            shadow_x[ix]=(uint8_t)x-(k>>3);
            shadow_y[ix]=(uint8_t)ground-1;
        }
    }
}
static void objects(void){
    memset(used,0,sizeof(used));
    iobj=0;
    if(screen==INTRO){
        used[0]=used[1]=used[2]=logo_size;
        uint8_t left=88-4*logo_size;
        volatile uint8_t *letters=(volatile uint8_t *)&shadow_OAM[0];
        for(uint8_t i=0;i<logo_size;i++){
            *letters++=19;*letters++=left;*letters++=108+(i<<1);*letters++=11;
            left+=8;iobj+=4;
        }
    }
    uint8_t jet=roll>7 || roll< -7?2:roll?1:vy>2?3:vy< -2?4:0;
    stamp(roll<0?41+jet:jet,planex,planey);
    if((screen==PLAY || screen==REST) && gate<goals)ring(gate,340u-phase,0);
    if(screen==INTRO){
        uint8_t scale=MULTIPLIER[340u-phase],r=(19u*scale+32)>>6;
        stamp(r>16?27+r:16+r,project_x(0,scale),project_y(39,scale));
    }
    if(screen==PLAY && guidance<4){
        uint8_t cue=guidance;
        stamp(12+cue,planex+(cue==0?18:cue==1?-18:0),planey+(cue<2?0:cue==3?14:-14));
    }
    stamp(5+(speed>=5?2:0)+((tick>>1)&1),planex,planey+13);
    stamp(9+(altitude>36?2:altitude>22?1:0),planex+2,(int16_t)horizon+eye-1);
    shadow_y[0]=shadow_y[1]=0;
    uint16_t z=179u-(uint8_t)(travel&127);
    uint8_t which=(uint8_t)(travel>>7);
    if(tower_x){
        monument(z,which);
        monument(z+128u,which+1);
        monument(z+256u,which+2);
    }
    if(screen==PLAY && gate+1<goals && phase>=138)ring(gate+1,596u-phase,7);
    if(screen==PLAY && flash>10 && message!=MISS){
        uint8_t d=29-flash;
        attr_flip=1;
        stamp(17+(flash<18),planex-(d<<1),planey-d);
        stamp(17+(flash<18),planex+(d<<1),planey-d);
        stamp(18+(flash<18),planex-d,planey+d);
        stamp(18+(flash<18),planex+d,planey+d);
        attr_flip=0;
    }
    if(shadow_y[0])stamp(49,shadow_x[0],shadow_y[0]);
    if(shadow_y[1])stamp(48,shadow_x[1],shadow_y[1]);
    for(uint8_t j=(iobj>>2);j<oldcount;j++)move_sprite(j,0,0);
    emitted=oldcount=iobj>>2;
}

static void prepare(void){
    course=(const uint8_t *)(0x4100u+((uint16_t)route<<8));
    custom=course[21];tower_x=custom?course[22]:70;
    landmarks=course[23];
    art_bank=screen!=INTRO && landmarks?custom:0;
    change=1;load=(custom?custom:course[19])!=painted;
    goals=course[16];need=course[17];speed=course[18];radius=course[20];
    target_x=(int8_t)course[32];target_h=course[33];
    bend=0;target_bend=(int8_t)course[34];
    tick=gate=rings=missed=message=chain=flash=elapsed=points=record=completed=0;
    lane=xprec=roll=vx=vy=0;phase=0;
    altitude=screen==INTRO?39:26;yprec=(uint16_t)altitude<<3;
    travel=0;aligned=1;guidance=4;helping=0;
    if(custom){
        strip_start=(const uint8_t *)0x7e00;
        step=course[18];period=160;
    }else{
        strip_start=MAP_OFFSETS+(course[19]==0?0:course[19]==1?576u:1056u);
        step=3+course[19];period=course[19]==0?192:160;
    }
    strip=part_step=0;
    tune(course+128);
}
static int8_t adjust(int8_t value,int8_t want){
    if(value<want)return value+3>want?want:value+3;
    if(value>want)return value-3<want?want:value-3;
    return value;
}
static void steer(void){
    vx=adjust(vx,keys&J_LEFT?-12:keys&J_RIGHT?12:0);
    vy=adjust(vy,keys&J_UP?9:keys&J_DOWN?-9:0);
    xprec+=vx;yprec+=vy;
    if(xprec< -XMAX*8){xprec=-XMAX*8;vx=0;}
    if(xprec>XMAX*8){xprec=XMAX*8;vx=0;}
    if(yprec<YMIN*8){yprec=YMIN*8;vy=0;}
    if(yprec>YMAX*8){yprec=YMAX*8;vy=0;}
    lane=(xprec+4)>>3;altitude=(yprec+4)>>3;
    roll=adjust(roll,vx);
}
static void proximity(void){
    int16_t dx=target_x-lane,dy=target_h-altitude;
    uint16_t squared=dx*dx+dy*dy;
    aligned=squared<=36?2:squared<=radius*radius?1:0;
    uint8_t next=aligned?4:(dx<0?-dx:dx)>(dy<0?-dy:dy)?(dx<0?1:0):(dy<0?3:2);
    if(next!=guidance && !message)change=1;
    guidance=next;
}
static void check_gate(void){
    change=1;flash=26;
    if(aligned){
        ++rings;if(chain<9)++chain;
        points+=(50u+(uint16_t)speed*5u+(aligned==2?30u:0u))*chain;
        message=rings==need?QUALIFY:aligned==2?PERFECT:PASS;
        effect(rings==need?PICKUP:PING);
    }else{
        ++missed;chain=0;message=MISS;
        effect(BUZZ);
    }
    ++gate;
    if(gate>=goals){
        if(rings<need)screen=LOST;
        else{
            screen=WON;
            stage_mask|=(1<<route);
            completed=stage_mask==((1<<ROUTES)-1);
            if(points>best[route]){best[route]=points;record=1;}
        }
    }else{
        const uint8_t *p=GATE(gate);
        target_x=(int8_t)p[0];target_h=p[1];
        bend=target_bend;target_bend=(int8_t)p[2];
        proximity();
    }
}
static void advance(uint8_t amount){
    travel+=amount;
    part_step+=amount;
    while(part_step>=step){
        part_step-=step;
        if(++strip==period)strip=0;
    }
}
static void move(void){
    if(screen==INTRO){
        if(edge&J_B){helping^=1;change=1;effect(CLICK);}
        if(!helping && (edge&(J_LEFT|J_RIGHT))){
            route=(route+(edge&J_LEFT?ROUTES-1:1))%ROUTES;
            prepare();effect(CLICK);
        }
        if(edge&(J_A|J_START)){screen=PLAY;prepare();proximity();effect(START_CUE);return;}
        ++tick;advance(step);phase+=step;
        roll=tick<128?(tick>>3)-8:23-(tick>>3);
        return;
    }
    if(screen==REST){
        if(edge&J_START){screen=PLAY;change=1;}
        else if(edge&J_B){screen=INTRO;prepare();}
        return;
    }
    if(screen>=WON){
        if(edge&J_B){screen=INTRO;prepare();}
        else if(edge&(J_A|J_START)){
            if(screen==WON)route=(route+1)%ROUTES;
            screen=PLAY;prepare();proximity();effect(START_CUE);
        }
        return;
    }
    if(edge&J_START){screen=REST;change=1;return;}
    ++tick;++elapsed;
    if(flash && !--flash){message=0;change=1;}
    steer();proximity();
    uint8_t goal=keys&J_B?2:keys&J_A?6:course[18];
    if(speed!=goal && !(tick&3)){
        change=1;speed+=speed<goal?1:-1;
        if(speed==6 && !cue)effect(BOOST);
        else if(speed==2)effect(DROP);
    }
    advance(speed);
    uint8_t before=phase;
    phase+=speed;
    if(phase<before)check_gate();
}
static void music(void){
    uint8_t mix=TITLE_MIX;
    if(screen==PLAY)mix=speed>=5?RUSH_MIX:FIELD_MIX;
    if(screen==REST)mix=PAUSE_MIX;
    if(screen==LOST)mix=LOSS_MIX;
    if(screen==WON)mix=completed?FINISH_MIX:WIN_MIX;
    play_score(mix);
}

/* One fixed-point addition per line. The destination is an aligned page. */
static void slope_rows(uint8_t *out,int16_t slope) __naked {
    out;slope;
    __asm
        ld a,(_horizon)
        ld e,a
        ld a,(_look)
        add a,#48
        ld h,a
        ld l,#128
110$:
        ld a,h
        ld (de),a
        add hl,bc
        inc e
        bit 7,e
        jr z,110$
        ret
    __endasm;
}
static void draw(uint8_t *out){
    int8_t pitch=altitude-vy;
    uint8_t h=pitch<YMIN?YMIN:pitch>YMAX?YMAX:pitch;
    horizon=57-((h-8)*2/5);
    eye=54+h/3;
    camera_x=((int16_t)lane*3)>>3;
    look=bend+(((int16_t)(target_bend-bend)*phase)>>8)+roll/2;
    if(screen==INTRO)look=roll*2;
    planex=80+lane-camera_x;planey=horizon+eye-altitude;
    uint8_t sky=48+(uint8_t)(travel>>7)+(look>>2);
    memset(out,sky,horizon-32);
    memset(out+horizon-32,48+(uint8_t)(travel>>6)+(look>>1),16);
    memset(out+horizon-16,48+(uint8_t)(travel>>5)+look,16);
    memcpy(out+128,HEIGHTS+((uint16_t)(h-8)<<7),128);
    if(course[19]==2)memset(out+128,240-horizon,horizon);
    /* Choose a different lateral sample of the same landscape per row.
     * The interpolation meets the plane's world x at its ground shadow. */
    int16_t slope=((int16_t)(camera_x-look)*256)/eye;
    slope_rows(out,slope);
    objects();
    const uint8_t *p=strip_start+3u*strip;
    frame_bank=p[0]+custom;frame_hi=p[1];frame_lo=p[2];
}
/* Three contiguous sections of the same ROM page. Switch bank only once
 * and leave a full scanline free, including when the two HUD rows change. */
static void valley(void) __naked {
    __asm
        ld a,(_frame_bank)
        ld (#0x2000),a
        ld a,(_frame_hi)
        ld h,a
        ld a,(_frame_lo)
        ld l,a
        ld de,#320
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x19
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#19
        ldh (#0x55),a
        ld a,#1
        ldh (#0x4f),a
        add hl,de
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x19
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#19
        ldh (#0x55),a
        add hl,de
        ld a,h
        ldh (#0x51),a
        ld a,l
        ldh (#0x52),a
        ld a,#0x17
        ldh (#0x53),a
        xor a
        ldh (#0x54),a
        ld a,#15
        ldh (#0x55),a
        xor a
        ldh (#0x4f),a
        inc a
        ld (#0x2000),a
        ret
    __endasm;
}
static void present(void){
    active^=1;
    uint8_t *r=(uint8_t *)((uint16_t)active<<8);
    SCX_REG=r[0];SCY_REG=r[128];
    shown_route=route;shown_strip=strip;
    if(load){
        if(custom || (painted>=3 && painted!=255))ridge_left=4;
        load=0;
        if(custom){
            painted=custom;ROM_BANK=custom+8;
            palette((const uint8_t *)0x7c00);
            sunset((const uint8_t *)0x7c40);
            ROM_BANK=1;
        }else{
            painted=course[19];
            palette((const uint8_t *)(0x4700u+((uint16_t)painted<<6)));
            sunset((const uint8_t *)(0x4040u+((uint16_t)painted<<5)));
        }
    }else if(shown_art!=art_bank){
        /* The menu letters and the player's stamps share 12 object cells.
         * Keep the menu in WRAM so leaving a flight also fits in VBlank. */
        VBK_REG=1;
        if(art_bank){
            ROM_BANK=art_bank+8;dma(0x7c60,0x8680,24);ROM_BANK=1;
        }else dma(0xc900,0x8680,24);
        VBK_REG=0;shown_art=art_bank;
    }else if(ridge_left){
        /* Replace a quarter of the horizon per VBlank. Tile order keeps
         * each 64 x 16 slice whole even while the next course loads. */
        uint8_t col=4-ridge_left--;
        uint16_t pos=(uint16_t)col<<8;
        ridge_banks[col]=custom;
        ROM_BANK=custom?custom+8:2;
        dma((custom?0x7800u:0x5920u)+pos,0x9120u+pos,16);
        ROM_BANK=1;
    }
    if(change==2){
        WY_REG=window_top;
        dma(0xc800,0x9c00,screen==PLAY?4:10);
        change=0;
    }
    valley();
    show_ly=LY_REG;
}
void main(void){
    cpu_fast();DISPLAY_OFF;LCDC_REG=0;
    memset((uint8_t *)0xc500,0,80);
    ROM_BANK=1;
    VBK_REG=0;dma(0x6800,0x8000,128);
    VBK_REG=1;dma(0x7000,0x8000,128);
    ROM_BANK=2;dma(0x4000,0x8800,128);dma(0x4800,0x9000,112);
    ROM_BANK=1;
    memset(HUD,135,160);dma(0xc800,0x9c00,10);
    VBK_REG=0;set_sprite_palette(0,8,(const palette_color_t *)0x64c0);
    sky();wordmark();dma(0x6500,0x9520,46);
    VBK_REG=1;memcpy((void *)0xc900,(const void *)0x8680,384);VBK_REG=0;shown_art=0;
    prepare();panel();draw(pages);
    memcpy(pages+256,pages,256);active=0xc7;WX_REG=7;
    STAT_REG=STATF_MODE00;
    set_interrupts(VBL_IFLAG|LCD_IFLAG);
    present();
    memset((uint8_t *)ridge_banks,custom,4);
    if(custom){
        ROM_BANK=custom+8;dma(0x7800,0x9120,64);ROM_BANK=1;
        ridge_left=0;
    }
    LCDC_REG=ENABLED;prev_time=(uint8_t)sys_time;
    for(;;){
        vsync();
        present();
        loop_time=(uint8_t)sys_time-prev_time;
        prev_time=(uint8_t)sys_time;
        if(loop_time>1 && screen==PLAY)late++;
        keys=joypad();edge=keys&~previous;previous=keys;
        move();music();
        if(change)panel();
        DISABLE_OAM_DMA;
        draw((uint8_t *)((uint16_t)(active^1)<<8));
        memcpy((uint8_t *)pose,(const uint8_t *)0xc500,32);
        ENABLE_OAM_DMA;
        draw_ly=LY_REG;
    }
}

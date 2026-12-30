#include <gb/gb.h>
#include <gb/cgb.h>
static volatile uint8_t keys, count, sequence, packet[6], recent, host_status, serial_age;
volatile uint8_t crew_wire[5];
#define incoming crew_wire
volatile uint8_t crew_signal,crew_voyage, crew_completed, crew_required, crew_context, crew_mission, crew_telemetry_age;
#define voyage crew_voyage
#define completed crew_completed
#define required crew_required
#define telemetry_age crew_telemetry_age
static volatile uint8_t posted;
/* 255 means the original deck. 0..11 approach, 12 finish, 13 briefing. */
volatile uint8_t crew_gate;
static void receive(void) NONBANKED {
    uint8_t in = SB_REG;
    /* Arm the next byte before we do any indexing or cue decoding. */
    if(in==0xf0) {
        SB_REG=0xa7;SC_REG=0x80;
        serial_age=0;count=1;recent=30;
        packet[1]=++sequence;packet[2]=keys;
        packet[3]=(uint8_t)~keys;packet[4]=0x5d ^ sequence ^ keys;
        return;
    }
    SB_REG=packet[count];SC_REG=0x80;serial_age=0;
    if(!count)return;
    incoming[count-1]=in;
    if(count<5){count++;return;}
    if((incoming[0]&0xf0)==0xc0 &&
        in==(uint8_t)(0xa3 ^ incoming[0] ^ incoming[1] ^ incoming[2] ^ incoming[3]) &&
        incoming[1] && incoming[1]<=99 && incoming[2]<128 && (incoming[2]&15)<=(incoming[3]&15)
        && incoming[3]<128 && (!(incoming[0]&4) || incoming[3]<32)){
        host_status=incoming[0]&15;
        voyage=incoming[1];completed=incoming[2]&15;
        required=incoming[3]&15;crew_signal=incoming[2]>>4;
        crew_context=(incoming[3]>>4)&1;crew_mission=incoming[3]>>5;
        crew_gate=255;packet[5]=0x63;
        if(!(host_status&4) && incoming[3]==0x6c &&
           (voyage==32 || (voyage>=64 && voyage<=77))) {
            if(voyage!=32)crew_gate=voyage-64;
            voyage=32;packet[5]=0x64;
        }
        ++posted;
    }
    count=0;
}
#include "patches.h"
#include "chart.h"
#include <string.h>
typedef uint8_t U;
static U page=255,beat,blink,bar,stage=255,over=255,job_type=255,carry=255,pressed=255,old_role=255,old_task=255;
static U theme=0;
static U readout[20],paint[20],prevA[11][20],prevB[11][20];
static U letter(U ch) {
    if (ch>='A' && ch<='Z') return ch-'A'+1;
    if (ch>='1' && ch<='9') return ch-'1'+27;
    return ch=='0'?36:ch=='/'?37:ch=='+'?38:ch=='-'?39:0;
}
#define BASE 16
#define NAVY 4
#define SUN 5
#define DEEP 6
#define LIT 7
static void line(U x,const char *s) {
    while(*s && x<20)readout[x++]=BASE+letter(*s++);
}
static void number(U x,U n) {
    readout[x]=BASE+letter('0'+n/10);
    readout[x+1]=BASE+letter('0'+n%10);
}
static void row(U c) {
    memset(readout,BASE,20);memset(paint,c,20);
}
static U call_dirty;
static void finish(U y) {
    U p=y-7;
    if(memcmp(prevB[p],paint,20)){
        VBK_REG=1;set_bkg_tiles(0,y,20,1,paint);VBK_REG=0;memcpy(prevB[p],paint,20);
    }
    if(memcmp(prevA[p],readout,20)){
        set_bkg_tiles(0,y,20,1,readout);memcpy(prevA[p],readout,20);
    }
}
static void center(U y,U c,const char *s) {
    row(c);line((20-strlen(s))>>1,s);finish(y);
}
static void screen(void) {
    U map[140];
    DISPLAY_OFF;
    /* The stock VBlank OAM DMA stalls the serial interrupt for 160 machine
     * cycles. This screen has only 16 actors. Copy their 64 bytes with
     * interrupts enabled instead, in the first lines of VBlank. */
    DISABLE_OAM_DMA;
    memset((void*)0xfe00,0,160);
    for (U i=0;i<140;i++)map[i]=128+i;
    VBK_REG=0;set_sprite_data(0,sizeof(actors)/16,actors);
    set_sprite_palette(0,3,actor_pal);
    set_sprite_data(52,8,plot_icons);
    set_sprite_palette(3,4,plot_pal);
    set_data((U *)0x9500,plot_art,sizeof(plot_art));
    set_data((U *)0x8800,sky_tiles,sizeof(sky_tiles));
    set_data((U *)0x9100,letters,sizeof(letters));
    fill_bkg_rect(0,7,20,11,BASE);
    set_bkg_tiles(0,0,20,7,map);
    VBK_REG=1;
    set_data((U *)0x8800,moon_tiles,sizeof(moon_tiles));
    fill_bkg_rect(0,7,20,11,NAVY);set_bkg_tiles(0,0,20,7,sky_attr);
    VBK_REG=0;
    memset(prevA,BASE,sizeof(prevA));memset(prevB,NAVY,sizeof(prevB));
    set_bkg_palette(0,8,sky_pal);
    SCX_REG=SCY_REG=0;
    LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_OBJON;
}
static void art(void) {
    VBK_REG=1;set_bkg_tiles(0,0,20,7,theme?moon_attr:sky_attr);VBK_REG=0;
    set_bkg_palette(0,4,theme?moon_pal:sky_pal);
}
/* Keep the airship and the moth visible while prompts change. No sprite
 * covers the controls, even when the winch or a lamp light flashes. */
static void figure(U k) {
    U base=theme?(beat&8?24:36):(beat&2?0:12);
    U x=117+(k?2:0),y=32+((beat>>4)&1)-((beat>>5)&1);
    if(blink>20)y-=3;
    for(U i=0;i<12;i++){
        set_sprite_tile(i,base+i);
        set_sprite_prop(i,theme);
        move_sprite(i,x+(i&3)*8,y+(i>>2)*8);
    }
    for(U j=0;j<4;j++){
        U a=beat+23*j,s=(a>>2)&3;
        set_sprite_tile(12+j,48+s);set_sprite_prop(12+j,2);
        if(blink)move_sprite(12+j,x+8+(j&1?1:-1)*(36-blink),y+6+(j<2?1:-1)*((36-blink)>>1));
        else if(theme)move_sprite(12+j,111+11*j,58-((a>>2)&31));
        else if(j<2)move_sprite(12+j,115-((a>>1)&15),44+2*j);
        else hide_sprite(12+j);
    }
}
#include "navigator.h"
static void track(U v,U done,U need) {
    if(v==stage && over==done && bar==need)return;
    if(v==stage && done>over && over!=255)blink=30;
    stage=v;over=done;bar=need;
    row(DEEP);
    line(1,plot_active?"NAVIGATOR":theme?"KEEPER":"ENGINEER");
    if(!theme && v==32)line(11,"SUNSPIRE");
    else if(v){line(10,theme?"ROOM":v>32?"PATROL":"FLIGHT");number(17,v>32?v-32:v);}
    else line(10,"CREW DECK");
    finish(7);
    row(NAVY);
    if(v && need){
        if(need>12)need=12;
        for (U j=0;j<need;j++){
            readout[1+j]=BASE+(done>j?40:41);
            paint[1+j]=done>j?SUN:NAVY;
        }
        number(14,done);line(16,"/");number(17,need);
    }else line(3,"TWO HANDHELDS");
    finish(8);
}
static void button(U y, U a,U b,U n,const char *label) {
    row(NAVY);
    if(a){readout[1]=BASE+46+((n&J_A)?2:0);paint[1]=(n&J_A)?LIT:SUN;}
    if(b){readout[a?2:1]=BASE+47+((n&J_B)?2:0);paint[a?2:1]=(n&J_B)?LIT:NAVY;}
    line(4,label);finish(y);
}
static const char *const patrol_tip[]={
    "RUSH TWO TRANSFERS",
    "MARK THREE EARLY",
    "RAFT 3 / 2 / 1",
    "PASS 3 AT SPEED",
    "GUARD THREE ROCKS",
    "TAKE TWO LOW STARS",
    "NO HITS OR MISSES",
    "RAM FOUR ROCKS",
    "GUARD THEN RAM X4"
};
static const char *const room_name[]={
    "FIRST LIGHT",
    "SPLIT HALL",
    "WAY HOME",
    "EMBER GLASS",
    "ASH GALLERY",
    "GLASS RETURN",
    "QUIET CALL",
    "TURN GLASS",
    "TWO WINDOWS",
    "PALE GARDEN",
    "ROSE WINDOW",
    "FIRST CHOIR",
    "COUNTERSONG",
    "BORROWED SKY",
    "HINGED SKY",
    "CROWN GLASS",
    "NARROW SONG",
    "AMBER BRIDGE",
    "BLUE RETURN",
    "MOON BRIDGE",
    "ROSE KEEPER",
    "LAST LANTERN",
    "AFTER BELL",
    "SILK CRADLE",
    "TIDE LOCK",
    "ROSE ANSWER",
    "MIRROR SONG",
    "EMPTY BEDS",
    "DAWN BRIDGE",
    "KEEPERS GIFT",
    "WHERE WE MET",
    "OPEN WINDOW"
};
static void guide(U v,U mission,U context,U k,U job) {
    /* Only the new bonus flight uses ID 32. The other games and
     * Wind's Patrol assignments keep the original deck. */
    if(!theme && v==32){
        button(12,1,0,k,"TAP AT EACH RING");
        center(13,NAVY,"LET GO BETWEEN TAPS");
        center(14,SUN,"LIGHT 8 OF 12 RINGS");
        center(16,NAVY,job?"PILOT STEERS":"PILOT STARTS FLIGHT");
        center(17,DEEP,"HOLD START TO REST");
        return;
    }
    if(theme) {
        button(12,1,0,k,context==1?"BURN THORN":"CALL MOTH");
        button(13,0,1,k,v && v<4?"ROUTE HINT":"SWAP LIGHT");
        center(14,SUN,!v?"FACE A MOTH":v<=3?"CALL DOWN THE HALL":v<=6?"EMBER FOR THORNS":
          v==7?"SHY NEEDS A GAP":v<12?"AT GLASS TAP A":
          v<16?"GREEN GOES NEXT":v<27?"CROWNS FLIP SKY":"SUN REVERSES SONG");
    }else {
        button(12,1,0,k,v==36?"BOOST THEN TAP":mission==1?"TAP TO DOUSE":mission==2?"BEAT THE WAVE":mission==3?"TAP AT MARK":"DROP OR BOOST");
        button(13,0,1,k,v==36?"BRAKE IF NEEDED":mission==1?"TAP TO SCOOP":mission==3?"BRAKE OR LET GO":"LIFT OR BRAKE");
        button(14,1,1,k,context?"GUARD READY":"CHARGING");
    }
    if(job && theme && v && v<=32)center(16,NAVY,room_name[v-1]);
    else if(job && !theme && v>32 && v<=41)center(16,NAVY,patrol_tip[v-33]);
    else center(16,NAVY,job?theme?"WALKER STEERS":"PILOT STEERS":theme?"MAIN CHOOSE SOLO":"PILOT PICKS FLIGHT");
    center(17,DEEP,"HOLD START TO REST");
}
static const char *order(U mission,U context,U cue) {
    if(theme){
        if(cue==6)return "A TO TURN GLASS";
        if(cue==1)return "SHY - BACK UP";
        if(cue==3)return "FIND THE NEXT MOTH";
        if(cue==5)return "TURN GLASS FIRST";
        if(cue==7)return "A TO WAKE WINDOW";
        if(cue==2)return context?"B TO SWITCH BACK":"A TO CALL";
        if(cue==4)return context?"A TO BURN":"B FOR EMBER";
        return context?"EMBER LIGHT":"CALL LIGHT";
    }
    if(stage==32)return cue==3?"MARK SET":cue==2?"TAP A NOW":"WAIT THEN TAP A";
    if(cue==1)return stage==36?"HOLD A TO BOOST":"HOLD A TO RAM";
    if(cue==7)return "HOLD B TO BRAKE";
    if(cue==3)return "HOLD B AND TAP A";
    if(cue==5)return "HOLD A AND TAP B";
    if(cue==6)return context?"A+B GUARD":"PILOT MUST DODGE";
    if(cue==4)return mission==1?"TAP B NOW":"HOLD B TO LIFT";
    if(cue==2)return mission==1 || mission==3?"TAP A NOW":mission==2?"HOLD A FOR SPEED":"HOLD A";
    return mission==1?"RELEASE BEFORE TAP":mission==2?"HOLD A FOR SPEED":
           mission==3?"WAIT THEN TAP A":"WATCH THE PILOT";
}
void main(void) {
    U nav_wait=255,gate,last_gate=255,nav,observed=0,id,k,raw,prev,old=0,flags,wire,done,need,ctx,mission,cue,v,ready,lit,role;
    cpu_fast();screen();k=joypad();
    prev=keys=(k&J_START)?0:k&(J_A|J_B);
    packet[5]=0x63; /* next idle return tells a compatible host about cues */
    add_SIO(receive);add_SIO(nowait_int_handler);IE_REG|=SIO_IFLAG;SB_REG=0x63;SC_REG=0x80;
    while(1){
        vsync();
        if(LY_REG>=144 && LY_REG<=146)memcpy((void*)0xfe00,(const void*)shadow_OAM,64);
        if(call_dirty){
            /* Present both directions from one buffered chart update. */
            set_bkg_tiles(0,12,20,2,&prevA[5][0]);call_dirty=0;
        }
        ++beat;
        k=joypad();raw=(k&J_START)?0:k&(J_A|J_B);
        keys=raw&prev;prev=raw;
        if(++serial_age>=2){SC_REG=0;SB_REG=packet[5];SC_REG=0x80;serial_age=0;}
        /* Never mask the serial IRQ for the UI. A change to posted means
           an interrupt published a new frame while we copied a sample. */
        do {
            id=posted;
            flags=host_status;v=voyage;done=completed;need=required;
            ctx=crew_context;mission=crew_mission;cue=crew_signal;gate=crew_gate;
        } while(id!=posted);
        if(id!=observed) {observed=id;telemetry_age=30;}
        else if(telemetry_age)--telemetry_age;
        wire=recent;ready=telemetry_age;
        if(recent)--recent;
        if(wire)theme=!!(flags&4);
        else if((k&J_SELECT)&&!(old&J_SELECT))theme^=1;
        old=k;
        if(!wire||!ready){v=done=need=cue=mission=0;ctx=255;}
        role=wire && ready && (flags&8);
        if(theme!=page){
            page=theme;art();stage=over=job_type=pressed=carry=old_role=old_task=255;
        }
        nav=v==32 && !theme && gate<=13;
        if(nav!=plot_active){
            chart_mode(nav);stage=over=old_task=255;
        }
        track(v,done,need);
        if(blink)--blink;
        if(nav)plot(gate,k);
        else figure(keys);
        lit=role && cue && !(k&J_START);
        center(10,lit?(nav && cue==3?1:LIT):DEEP,k&J_START?"RESTING":!wire?"CONNECT LINK CABLE":!(flags&2)?"RELEASE A AND B":
               !ready?"CONNECTING":nav && gate==12?"FLIGHT OVER":nav && gate==13?"PILOT STARTS FLIGHT":
               nav && !role?"FLIGHT PAUSED":!role?"MAIN IN MENU":order(mission,ctx,cue));
        /* On a miss, let the gold prompt clear before showing the next
           call. Both rows can otherwise be on different scans of the LCD. */
        if(nav && gate!=last_gate && last_gate<12 && prevB[10-7][0]==DEEP && !cue && nav_wait!=gate){
            nav_wait=gate;continue;
        }
        nav_wait=255;
        if(pressed!=keys || job_type!=mission || carry!=ctx || old_role!=role || old_task!=v || last_gate!=gate) {
            pressed=keys;job_type=mission;carry=ctx;old_role=role;old_task=v;
            last_gate=gate;
            if(nav)navigate(gate,keys,role);
            else guide(v,mission,ctx,keys,role);
        }
    }
}

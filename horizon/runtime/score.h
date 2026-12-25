/* Shared CGB player. Pulse 2 carries the melody. Pulse 1 answers it
 * between game cues. A rounded wave plays bass, noise marks the beat.
 * One call per game update. sys_time also counts frames spent in DMA. */
static const uint16_t pitches[]={0,44,157,263,363,457,547,631,711,786,856,923,986,1046,1102,1155,1205,1253,1297,1339,1379,1417,1452,1486,1517,1547,1575,1602,1627,1650,1673,1694,1714,1732,1750,1767,1783,1798,1812,1825,1837,1849,1860,1871,1881,1890,1899,1907,1915,1923,1930,1936,1943,1949,1954,1959,1964,1969,1974,1978,1982};
static const uint8_t swell[]={
    0x89,0xab,0xcd,0xde,0xee,0xdc,0xba,0x98,
    0x76,0x54,0x32,0x21,0x11,0x23,0x45,0x67
};
enum { QUIET, START_CUE, PICKUP, HURT, CLEAR_CUE, FAIL_CUE, CLICK, LIFT,
       DROP, PING, FIRE_CUE, HIT, BOOST, FOAM, BUZZ, TREAD, ALERT };
/* Tiny call-and-response phrases. The final two voices never have to
 * steal a note from the lead to signal a gate or a collision. */
static const uint8_t calls[][4]={
    {0,0,0,0},{25,32,37,0},{35,42,47,0},{21,16,10,0},
    {32,37,41,44},{25,20,13,0},{32,0,0,0},{25,30,37,42},
    {35,30,25,0},{42,47,0,0},{30,25,20,0},{27,39,0,0},
    {17,20,24,29},{0,0,0,0},{17,13,0,0},{0,0,0,0},{44,44,0,0}
};
static uint8_t installed,previous_frame,beat,remaining,call_step,call_age;
static const uint8_t *part;
static uint8_t wave_age;
volatile uint8_t __at(0xc550) score_flags;
volatile uint8_t __at(0xc551) cue;
volatile uint8_t __at(0xc552) cue_count;
volatile uint8_t __at(0xc553) section;
volatile uint8_t __at(0xc554) beat_count;
volatile uint8_t __at(0xc555) last_cue;

static void quiet_all(void) {
    NR12_REG=0;NR22_REG=0;NR32_REG=0;NR30_REG=0;NR42_REG=0;
    wave_age=cue=0;
}
#define TITLE_MIX 0
#define FIELD_MIX 1
#define RUSH_MIX 2
#define FINAL_MIX 3
#define PAUSE_MIX 4
#define WIN_MIX 5
#define LOSS_MIX 6
#define VISTA_MIX 7
static void tune(const uint8_t *p) {
    if(!installed){
        NR52_REG=0x80;
        NR50_REG=0x66;

        NR10_REG=0;
        NR30_REG=0;
        for(uint8_t i=0;i<16;i++)*((volatile uint8_t *)(0xff30u+i))=swell[i];
        cue_count=beat_count=section=last_cue=0;
        installed=1;
    }
    quiet_all();
    part=p;score_flags=p[0];beat=remaining=0;
    NR51_REG=score_flags && section!=PAUSE_MIX?0xff:0;
    previous_frame=(uint8_t)sys_time;
}
static void accent(uint8_t pitch,uint8_t vol) {
    uint16_t f=pitches[pitch];
    NR11_REG=0x80;NR12_REG=vol;NR13_REG=(uint8_t)f;NR14_REG=0x80|(uint8_t)(f>>8);
}
static void rustle(uint8_t color,uint8_t volume) {
    NR42_REG=volume;NR43_REG=color;NR44_REG=0x80;
}
static void effect(uint8_t id) {
    if(!(score_flags&2) || (id==CLICK && cue))return;
    if(id==FOAM || id==TREAD) {
        if(cue)return;
        rustle(id==FOAM?0x44:0x64,id==FOAM?0x22:0x21);
    }else{
        cue=id;call_step=call_age=0;
        if(id==HURT || id==FIRE_CUE || id==BUZZ)rustle(0x63,0x62);
        if(id==BOOST || id==LIFT)rustle(0x37,0x43);
    }
    ++cue_count;last_cue=id;
}
static void play_score(uint8_t mix) {
    uint8_t now=(uint8_t)sys_time,dt=now-previous_frame;
    previous_frame=now;
    if(dt>8)dt=1;
    if(section!=mix) {
        /* Disconnect both outputs during a long pause. Muting the
         * envelopes alone can leave an audible transient in mGBA. */
        if(mix==PAUSE_MIX)NR51_REG=0;
        else if(section==PAUSE_MIX && score_flags)NR51_REG=0xff;
        if(mix==PAUSE_MIX || mix==WIN_MIX || mix==LOSS_MIX)quiet_all();
        if(mix==WIN_MIX)effect(CLEAR_CUE);
        if(mix==LOSS_MIX)effect(FAIL_CUE);
        if(mix==FINAL_MIX || section>=WIN_MIX)beat=remaining=0;
        section=mix;
    }
    if(mix==PAUSE_MIX)return;
    /* A one-note cue or the last note of a phrase can clear cue below.
     * Keep the pulse free of accompaniment for the rest of this tick. */
    uint8_t occupied=cue;
    if(cue){
        if(call_age>dt)call_age-=dt;
        else {
            const uint8_t *phrase=calls[cue];
            if(cue==PICKUP || cue==PING)phrase=part+4;
            if(cue==CLEAR_CUE)phrase=part+8;
            if(cue==BUZZ || cue==HURT)phrase=part+12;
            uint8_t n=phrase[call_step];
            if(n)accent(n,cue==CLEAR_CUE?0x86:cue==CLICK?0x42:0x72);
            if(!n || ++call_step==4)cue=0;
            else call_age=cue==CLEAR_CUE?9:cue==FAIL_CUE?10:5;
        }
    }
    if(!(score_flags&1) || mix==WIN_MIX || mix==LOSS_MIX)return;
    if(wave_age){
        if(wave_age<=dt){NR32_REG=0;wave_age=0;}
        else wave_age-=dt;
    }
    if(remaining>dt){remaining-=dt;return;}
    uint8_t duration=part[1];
    if(mix==RUSH_MIX || mix==FINAL_MIX)duration-=duration>>2;
    if(mix==VISTA_MIX)duration+=duration>>2;
    remaining=duration+remaining-dt;
    if(remaining>duration || !remaining)remaining=duration;
    uint8_t i=beat;
    beat=(beat+1)&63;++beat_count;
    uint8_t lead=part[16+i];
    uint8_t intense=mix==FINAL_MIX;
    uint8_t swift=part[3] || mix==RUSH_MIX || intense;
    uint8_t soft=mix==TITLE_MIX || mix==VISTA_MIX;
    if(lead){
        if(intense && lead>24)lead-=12;
        uint16_t f=pitches[lead];
        NR21_REG=intense?0x40:(part[2]<<6);
        NR22_REG=soft?0x67:swift?((i&1)?0x53:0x64):((i&1)?0x55:0x67);
        NR23_REG=(uint8_t)f;NR24_REG=0x80|(uint8_t)(f>>8);
    }
    if(!(i&1)){
        uint8_t root=part[80+(i>>1)];
        if(root) {
            if(intense && root>12)root-=12;
            uint16_t hz=(pitches[root]>>1)+1024;
            NR30_REG=0x80;NR32_REG=0x40;
            NR33_REG=(uint8_t)hz;NR34_REG=0x80|(uint8_t)(hz>>8);
            wave_age=swift?(duration+(duration>>1)):(duration<<1);
        }
    }
    if(!occupied && ((i&3)==3 || (!lead && !swift && !(i&1))))
        accent(part[112+(i>>2)],soft?0x35:0x43);
    if(!soft && !occupied){
        if(!(i&3))rustle(0x65,intense?0x61:0x41);
        else if((i&3)==2)rustle(0x35,0x31);
        else if(swift)rustle(0x13,0x21);
    }
}

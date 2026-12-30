/* Shared CGB player. Pulse 2 carries the melody. Pulse 1 answers it
 * between game cues. A rounded wave plays bass, noise marks the beat.
 * One call per game update. sys_time also counts frames spent in DMA. */
enum { QUIET, START_CUE, PICKUP, HURT, CLEAR_CUE, FAIL_CUE, CLICK, LIFT,
       DROP, PING, FIRE_CUE, HIT, BOOST, FOAM, BUZZ, TREAD, ALERT
#ifdef ATLAS
       , GUARD_CUE=18, RATCHET_CUE=19, READY_CUE=20, WING_CUE=21, FLOCK_CUE=22
#endif
};
#define TITLE_MIX 0
#define FIELD_MIX 1
#define RUSH_MIX 2
#define FINAL_MIX 3
#define PAUSE_MIX 4
#define WIN_MIX 5
#define LOSS_MIX 6
#define VISTA_MIX 7
#define FINISH_MIX 8

/* Atlas keeps its active track in WRAM. Bank the player alongside the
 * mission director. Callers enter outside DMA, with bank 1 restored. */
#if defined(ATLAS) && !defined(ATLAS_SCORE_LIBRARY)
extern volatile uint8_t cue;
void tune(const uint8_t *p) __banked;
void effect(uint8_t id) __banked;
void play_score(uint8_t mix) __banked;
#else
static const uint16_t pitches[]={0,44,157,263,363,457,547,631,711,786,856,923,986,1046,1102,1155,1205,1253,1297,1339,1379,1417,1452,1486,1517,1547,1575,1602,1627,1650,1673,1694,1714,1732,1750,1767,1783,1798,1812,1825,1837,1849,1860,1871,1881,1890,1899,1907,1915,1923,1930,1936,1943,1949,1954,1959,1964,1969,1974,1978,1982};
/* All style data is in ROM. No interrupts or music banks are required. */
static const uint8_t score_colors[4][16]={
    {0x89,0xab,0xcd,0xde,0xee,0xdc,0xba,0x98,0x76,0x54,0x32,0x21,0x11,0x23,0x45,0x67},
    {0x89,0xbe,0xfd,0xb9,0x88,0x9a,0xba,0x98,0x76,0x54,0x45,0x67,0x76,0x42,0x01,0x46},
    {0x89,0xab,0xcd,0xef,0xed,0xcb,0xa9,0x88,0x77,0x65,0x43,0x21,0x01,0x23,0x45,0x67},
    {0x9b,0xcd,0xcd,0xee,0xed,0xcc,0xba,0x99,0x66,0x54,0x33,0x21,0x11,0x23,0x32,0x46}
};
/* Each attack is a pulse color, a strong note and an alternating weak note. */
static const uint8_t score_timbre[][3]={
    {0x80,0x57,0x45}, {0x40,0x73,0x52}, {0,0x66,0x44}, {0x40,0x65,0x54}
};
/* Noise percussion, 16 eighths per pattern. 0 leaves space, 1 thud,
 * 2 brush, 3 tick, 4 clap. The fifth row is intentionally silent. */
static const uint8_t score_rhythms[5][16]={
    {1,0,0,3,2,0,3,0, 1,0,0,3,2,0,0,0},
    {1,0,4,3,1,1,4,0, 1,0,4,0,1,3,4,3},
    {1,3,2,0,3,1,2,3, 1,3,2,3,0,1,2,0},
    {1,3,4,3,1,3,4,0, 1,3,4,1,0,3,4,3},
    {0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0}
};
/* Tiny call-and-response phrases. The final two voices never have to
 * steal a note from the lead to signal a gate or a collision. */
static const uint8_t calls[][4]={
    {0,0,0,0},{25,32,37,0},{35,42,47,0},{21,16,10,0},
    {32,37,41,44},{25,20,13,0},{32,0,0,0},{25,30,37,42},
    {35,30,25,0},{42,47,0,0},{30,25,20,0},{27,39,0,0},
    {17,20,24,29},{0,0,0,0},{17,13,0,0},{0,0,0,0},{44,44,0,0}
#ifdef ATLAS
    ,{0,0,0,0},{37,49,44,0},{22,29,0,0},{40,45,0,0},{49,32,42,54},{32,39,49,0}
#endif
};
static uint8_t installed,previous_frame,beat,remaining,call_step,call_age;
static const uint8_t *part;
static uint8_t signature_notes[3];
static uint8_t wave_age,score_tone,score_groove,score_tonic,score_intro,score_pace;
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
#ifdef ATLAS
void tune(const uint8_t *p) __banked {
#else
static void tune(const uint8_t *p) {
#endif
    if(!installed){
        NR52_REG=0x80;
        NR50_REG=0x66;

        NR10_REG=0;
        NR30_REG=0;
        cue_count=beat_count=section=last_cue=0;
        installed=1;
    }
    quiet_all();
    part=p;score_flags=p[0];beat=remaining=0;
    score_pace=p[1];score_tone=(p[2]>>2)&3;score_groove=(p[3]>>1)&7;score_tonic=1+(p[2]>>4);
    score_intro=section==TITLE_MIX;
    /* The title and finale quote this track's first three sounding
     * notes. A sparse opening resolves to the home chord. */
    signature_notes[0]=score_tonic+24;
    signature_notes[1]=score_tonic+31;
    signature_notes[2]=score_tonic+36;
    for(uint8_t i=16,j=0;i<24 && j<3;i++)
        if(p[i])signature_notes[j++]=p[i];
    for(uint8_t i=0;i<16;i++)*((volatile uint8_t *)(0xff30u+i))=score_colors[score_tone][i];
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
#ifdef ATLAS
void effect(uint8_t id) __banked {
#else
static void effect(uint8_t id) {
#endif
    if(!(score_flags&2) || (id==CLICK && cue))return;
    if(id==FOAM || id==TREAD) {
        if(cue)return;
        rustle(id==FOAM?0x44:0x64,id==FOAM?0x22:0x21);
    }else{
        cue=id;call_step=call_age=0;
        if(id==HURT || id==FIRE_CUE || id==BUZZ)rustle(0x63,0x62);
        if(id==BOOST || id==LIFT)rustle(0x37,0x43);
#ifdef ATLAS
        if(id==WING_CUE)rustle(0x45,0x75);
#endif
    }
    ++cue_count;last_cue=id;
}
/* The title uses a two-bar score_overture. The eight-note cadence closes
 * a map, the extended last verse closes each voyage or the last race.
 * Entries 1..5 outline the tonic chord and 6..8 quote the motif.
 * Zero leaves room for the previous note to decay. */
#if defined(ATLAS)
/* The patrol answers the harbor theme. Each eight-beat line lasts
 * as long as a rocket's ascent, burst and falling embers. */
static const uint8_t score_sprint[48]={
    0,0,0,3,6,7,8,3,   4,0,5,4,3,0,2,3,
    6,0,7,8,3,4,5,0,   4,3,2,1,2,0,3,0,
    6,7,8,3,4,0,5,4,   3,2,3,0,4,0,0,0
};
#define SCORE_FINAL_BEATS 48
#elif defined(SCORE_RACE)
/* Start on the throttle. No rest after the opening call. */
static const uint8_t score_sprint[14]={0,0,0,0,0,3,6,7,8,3,4,0,0,0};
#define SCORE_FINAL_BEATS 14
#else
#define SCORE_FINAL_BEATS 24
#endif
static const uint8_t score_overture[16]={6,0,7,8,0,3,2,0, 6,7,0,8,5,4,0,0};
static const uint8_t score_reprise[24]={0,0,0,0,5,3,4,0, 6,0,7,8,5,0,3,0, 1,2,3,0,4,0,0,0};
static void score_render_note(uint8_t n,uint8_t width,uint8_t level){
    uint16_t f=pitches[n];
    NR21_REG=width;NR22_REG=level;NR23_REG=(uint8_t)f;NR24_REG=0x80|(uint8_t)(f>>8);
}
static void score_play_bass(uint8_t n,uint8_t length){
    uint16_t hz=(pitches[n]>>1)+1024;
    NR30_REG=0x80;NR32_REG=0x40;
    NR33_REG=(uint8_t)hz;NR34_REG=0x80|(uint8_t)(hz>>8);
    wave_age=length;
}
static void score_phrase(uint8_t mix,uint8_t dt,uint8_t occupied){
    uint8_t i=beat&63,phase=(part[3]&16)?0:beat>>6;
    uint8_t lead=part[16+i];
    uint8_t intense=mix==FINAL_MIX;
    uint8_t swift=(part[3]&1) || mix==RUSH_MIX || intense;
    uint8_t soft=mix==TITLE_MIX || mix==VISTA_MIX;
#ifdef SCORE_RACE
    if(mix==TITLE_MIX)score_intro=0;
#endif
    uint8_t goal=part[1];
    if(mix==RUSH_MIX || intense)goal-=goal>>2;
    if(mix==VISTA_MIX)goal+=goal>>2;
    /* Keep phase on movement changes. The next beats accelerate or
     * coast back to the written tempo without restarting the bar. */
    if(score_pace<goal)++score_pace;
    else if(score_pace>goal)--score_pace;
    uint8_t length=score_pace;
    if(mix==WIN_MIX || mix==FINISH_MIX || mix==LOSS_MIX){
        if(i>=(mix==FINISH_MIX?SCORE_FINAL_BEATS:8))return;
        length=9;
#if defined(ATLAS)
        if(mix==FINISH_MIX)length=8;
#elif defined(SCORE_RACE)
        if(mix==FINISH_MIX)length=7;
#endif
    }
    remaining=length+remaining-dt;
    if(remaining>length || !remaining)remaining=length;
    ++beat;++beat_count;
    if(score_intro || mix==WIN_MIX || mix==FINISH_MIX || mix==LOSS_MIX){
        uint8_t degree;
        if(mix==LOSS_MIX){
            if(i==0 || i==2)score_play_bass(i?score_tonic:score_tonic+7,17);
            return;
        }
#ifdef SCORE_RACE
        if(mix==FINISH_MIX) {
#ifdef ATLAS
            if(i>44)return;
            if(score_groove!=4 && (i&7)==2)rustle(0x45,0x54);
            degree=score_sprint[i];
            if(i==44){
#else
            if(i>10)return;
            degree=score_sprint[i];
            if(i==10){
#endif
                score_play_bass(score_tonic,23);
                accent(score_tonic+31,0x56);
                score_render_note(score_tonic+36,0x80,0x86);
                if(score_groove!=4)rustle(0x35,0x42);
                return;
            }
        }else
#endif
        if(score_intro){
            degree=score_overture[i];
            if(i==15)score_intro=beat=0;
        }else degree=score_reprise[i];
        if(!(i&3))score_play_bass((i&4)?score_tonic+7:score_tonic,length*3);
        if(degree){
            uint8_t third=part[3]&32?3:4;
            uint8_t dist=degree==1?0:degree==2?third:degree==3?7:degree==4?12:12+third;
            uint8_t note=degree>5?signature_notes[degree-6]:score_tonic+24+dist;
            score_render_note(note,score_intro?0x80:0x40,score_intro?0x56:0x65);
        }
        return;
    }
    if(lead){
        if(intense && lead>24)lead-=12;
        uint8_t width=intense?0x40:score_timbre[score_tone][0];
        uint8_t volume=score_timbre[score_tone][1+(i&1)];
        if(soft || occupied)volume-=0x10;
        if(phase==2 && (i&8))width=part[2]<<6;
        score_render_note(lead,width,volume);
    }
    if(!(i&1)){
        uint8_t root=part[80+(i>>1)];
        if(root){
            if(intense && root>12)root-=12;
            if(phase==3 && (i&6)==6)root+=12;
            score_play_bass(root,swift?length+(length>>1):length<<1);
        }
    }
    if(occupied)return;
    uint8_t response=part[112+(i>>2)];
    /* A thinner third pass makes the returning bass and drum fill
     * audible. Never rewrite the user's pitches to vary the backing. */
    if(phase==2 && i<16 && !intense){
        if(!lead && i && part[15+i])accent(part[15+i],0x33);
        return;
    }
    if((i&3)==3 || (!lead && !swift && !(i&1)))
        accent(response,soft?0x35:0x43);
    else if((phase&1) && (i&3)==1 && !soft)
        accent(response+12,0x32);
#ifdef SCORE_RACE
    if(mix==TITLE_MIX && score_groove!=4){
        if(!(i&3))rustle(0x65,0x31);
        else if((i&3)==2)rustle(0x35,0x21);
    }
#endif
    if(soft || score_groove==4)return;
    uint8_t hit=score_rhythms[intense?1:score_groove][i&15];
    if(phase && (i&31)==31)hit=phase==3?4:2;
    if(hit==1)rustle(0x65,intense?0x61:0x41);
    else if(hit==2)rustle(0x35,0x31);
    else if(hit==3)rustle(0x13,0x21);
    else if(hit==4)rustle(0x45,0x31);
}
#ifdef ATLAS
void play_score(uint8_t mix) __banked {
#else
static void play_score(uint8_t mix) {
#endif
    uint8_t now=(uint8_t)sys_time,dt=now-previous_frame;
    previous_frame=now;
    if(dt>8)dt=1;
    if(section!=mix) {
        /* Disconnect both outputs during a long pause. Muting the
         * envelopes alone can leave an audible transient in mGBA. */
        if(mix==PAUSE_MIX)NR51_REG=0;
        else if(section==PAUSE_MIX && score_flags)NR51_REG=0xff;
        if(mix==PAUSE_MIX || mix==WIN_MIX || mix==FINISH_MIX || mix==LOSS_MIX)quiet_all();
        if(mix==WIN_MIX || mix==FINISH_MIX)effect(CLEAR_CUE);
        if(mix==LOSS_MIX)effect(FAIL_CUE);
        if(mix==TITLE_MIX || section==TITLE_MIX || mix==WIN_MIX || mix==FINISH_MIX ||
           mix==LOSS_MIX || section==LOSS_MIX){
            beat=remaining=0;score_pace=part[1];
        }
        score_intro=mix==TITLE_MIX;
        section=mix;
    }
    if(mix==PAUSE_MIX)return;
    /* A one-note cue or the last note of a phrase can clear cue below.
     * Keep the pulse free of accompaniment for the rest of this tick. */
    uint8_t occupied=cue;
    if(cue){
        if(call_age>dt)call_age-=dt;
        else {
            const uint8_t *signal=calls[cue];
            if(cue==PICKUP || cue==PING)signal=part+4;
            if(cue==CLEAR_CUE)signal=part+8;
            if(cue==BUZZ || cue==HURT)signal=part+12;
            uint8_t n=signal[call_step];
            if(n)accent(n,cue==CLEAR_CUE?0x86:cue==CLICK?0x42:0x72);
            if(!n || ++call_step==4)cue=0;
            else call_age=cue==CLEAR_CUE?9:cue==FAIL_CUE?10:5;
        }
    }
    if(!(score_flags&1))return;
    if(wave_age){
        if(wave_age<=dt){NR32_REG=0;wave_age=0;}
        else wave_age-=dt;
    }
    if(remaining>dt){remaining-=dt;return;}
    score_phrase(mix,dt,occupied);
}

#endif /* Atlas player implementation */

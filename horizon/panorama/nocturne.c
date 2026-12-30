// The reader selects the physical music bank before calling either entry.
// The code, waveform and note data stay together. Pulse 1 belongs to chirp().
#pragma bank 2
#include <gb/gb.h>
#include "room.h"
#include "second.h"

typedef struct { Word lead, bass; Byte envelope, ticks; } Row;
typedef struct { const Row *rows; Byte count, repeat; } Song;
#include "music_data.h"

extern volatile Byte __at(0xc51b) level;
extern volatile Byte __at(0xc551) ending;
extern volatile Word __at(0xc554) lamps;
Byte music_off;
static Byte part,step,wait_note,tail,muted,drums;
static Word old_lamps;
static Byte bell,ring;
#define BOARD 250
#define STOPPED 255

// Rounded bass with a soft second harmonic. Fade to quarter level before
// closing the wave channel. Fix its shape once with the DAC switched off.
static const Byte shape[]={
    0x88,0x9a,0xbc,0xcd,0xdd,0xdd,0xcb,0xa9,
    0x86,0x54,0x32,0x22,0x22,0x33,0x45,0x67
};
static void hush(void){
    NR22_REG=0;NR32_REG=0;NR42_REG=0;
    tail=drums=0;
}
void nocturne_start(void){
    music_off=muted=0;
    part=STOPPED;
    hush();
    NR30_REG=0;
    for(Byte i=0;i<16;++i)*((volatile Byte*)0xff30+i)=shape[i];
    NR30_REG=0x80;
    NR51_REG=0xff;
}
static void chime(Word pitch,Byte env,Byte duty){
    NR21_REG=duty;
    NR22_REG=env;
    NR23_REG=(Byte)pitch;
    NR24_REG=0x80|(Byte)(pitch>>8);
}
static void low(Word pitch){
    NR32_REG=0x40;
    NR33_REG=(Byte)pitch;
    NR34_REG=0x80|(Byte)(pitch>>8);
    tail=32;
}
static void tap(Byte tone,Byte env){
    NR42_REG=env;NR43_REG=tone;NR44_REG=0x80;
}
// Only sounding lamps alter the harmony. Moving the cursor, waiting and
// asking for a hint leave the puzzle quiet. Solving it gets a full cadence.
static void board(void){
    Word bits=lamps;
    if(old_lamps!=bits){
        old_lamps=bits;
        bell=0;
        while(bits){bell+=bits&1;bits>>=1;}
        if(quest.mode<SECOND){
            if(level==3 || level==4)bell+=bell;
        }
        low(ROOT_D);
        ring=1;
    }
    if(!ring)return;
    if(ring==1)chime(bells[bell],0x43,0x80);
    if(ring==5)chime(bells[bell+1],0x33,0x40);
    if(ring==9){chime(bells[bell+2],0x25,0x40);ring=0;}
    else ++ring;
}
static Byte track(Byte state){
    if(state==SEALS)return BOARD;
    if(state==ENDING)return SONG_SKY+ending;
    if(state==OPEN || state==CHOOSE){
        if(quest.mode>=SECOND && quest.finale)return quest.finale==9?SONG_WINGS:SONG_BEACONS;
        return SONG_GATE;
    }
    if(state==HOME)return SONG_CLEAR;
    if(quest.mode==TRIAL)return SONG_TRIAL;
    if(quest.mode==SECOND)return SONG_SECOND;
    return quest.mode?SONG_NIGHT:SONG_TRAIL;
}
// One call per two display frames. Chase rhythms share the melody clock,
// so a stun can drop the drums immediately without restarting the phrase.
void nocturne(Byte state,Byte danger){
    if(music_off || state==PAUSE){
        if(!muted){hush();muted=1;}
        return;
    }
    muted=0;
    Byte next=track(state);
    if(next!=part){
        hush();
        part=next;
        step=wait_note=ring=0;
        old_lamps=0xffff;
        // Come back from a gate at a new phrase, including stage select.
        if(state==PLAY && part<=SONG_TRAIL){
            Byte n=quest.mode>=SECOND?quest.stage:level;
            step=(n&(part==SONG_TRAIL?1:3))<<5;
        }
    }
    if(tail){
        if(--tail==16)NR32_REG=0x60;
        if(!tail)NR32_REG=0;
    }
    if(part==BOARD){board();return;}
    if(!danger && drums){NR42_REG=0;drums=0;}
    if(danger && !drums && wait_note>3){tap(0x65,0x32);drums=1;}
    if(wait_note){
        --wait_note;
        if(danger==2 && wait_note==3 && (step&1)){tap(0x39,0x21);drums=1;}
        return;
    }
    const Song *song=&songs[part];
    if(step==song->count){
        if(!song->repeat)return;
        step=0;
    }
    const Row *row=song->rows+step;
    if(row->bass)low(row->bass);
    if(row->lead){
        Byte duty=(part==SONG_SECOND || part==SONG_TRIAL || part==SONG_WARDEN)?0x80:0x40;
        chime(row->lead,row->envelope,row->envelope==0x15?0:duty);
    }
    if(danger){
        if(!(step&3) || !drums)tap(0x65,danger==2?0x43:0x33);
        else if((step&3)==2)tap(0x43,0x21);
        else if(danger==2)tap(0x23,0x11);
        drums=1;
    }
    wait_note=row->ticks-1;
    ++step;
}

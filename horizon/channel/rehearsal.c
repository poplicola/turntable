/* Audio test fixture. The Python recorder supplies a 128-byte track and a
 * short list of takes. It never writes to a player's ROM or battery RAM. */
#include <gb/gb.h>
#include <stdint.h>
#include "score.h"

const uint8_t __at(0x6000) session[256]={'T','T','S','T','U','D','I','O'};
volatile uint8_t __at(0xc560) take_number;

void main(void) {
    take_number=0;
    for (uint8_t n=0;n<24;n++) {
        const uint8_t *info=session+128+5*n;
        uint16_t frames=(uint16_t)info[0]|((uint16_t)info[1]<<8);
        if (!frames) break;
        for(uint16_t i=0;i<frames;i++){
            vsync();
            if(!i){
                section=info[4]?FIELD_MIX:TITLE_MIX;
                tune(session);
                beat=info[4];
                if(info[3]){
                    /* Isolate this cue without changing the project. */
                    score_flags&=2;
                    effect(info[3]);
                }
            }
            take_number=n+1;
            play_score(info[2]);
        }
    }
    vsync();
    quiet_all();
    vsync();  /* Finish the last output buffer before marking it complete. */
    take_number=255;
    while(1)vsync();
}

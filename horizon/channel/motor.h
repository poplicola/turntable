#define SCORE_RACE
#include "score.h"
static uint8_t was_state,was_score,was_missed,was_speed;
static void water_audio(void) {
    const uint8_t *track_data=(const uint8_t *)(0x7b00u+((uint16_t)course<<7));
    if(part!=track_data){
        tune(track_data);
        if(race_state==COVER)effect(CLICK);
    }
    uint8_t mix=TITLE_MIX;
    if(race_state==REST)mix=PAUSE_MIX;
    if(race_state==WIN)mix=course==2?FINISH_MIX:WIN_MIX;
    if(race_state==LOST)mix=LOSS_MIX;
    if(race_state==RUN) {
        mix=speed>=30?RUSH_MIX:FIELD_MIX;
        if(was_state!=RUN){
            if(was_state!=REST)beat=remaining=0;
            effect(START_CUE);
        }else if(score!=was_score)effect(score==must?PICKUP:PING);
        else if(missed!=was_missed)effect(BUZZ);
        else if(speed>=30 && was_speed<30)effect(BOOST);
        else if(speed==11 && was_speed>11)effect(DROP);
        else if((tick&31)==0 && steer)effect(FOAM);
    }
    /* The qualifying gate adds a two-part splash below the player's
     * own notes. The ordinary PING and the cue clock stay unchanged. */
    if(race_state==RUN && cue==PICKUP && call_age<=1){
        if(!call_step)rustle(0x56,0x72);
        else if(call_step==1)rustle(0x23,0x63);
    }
    was_state=race_state;was_score=score;was_missed=missed;was_speed=speed;
    play_score(mix);
}

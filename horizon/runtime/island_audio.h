/* Fifteen slots, in voyage order, compiled from editable map fields. */
#include "score.h"
static const uint8_t arrangements[8+15*128]={'T','T','S','O','N','I','C','1'};
static uint8_t warned,last_quest;
static uint8_t last_scene,last_pickup,last_flight,last_step,last_battle,last_ring,last_gust,last_angle;
/* Rising wind, on noise only. Let an active ring, launch or impact
 * finish. Don't restart the warning if the camera pauses on a turn. */
static uint8_t wind_voiced;
static void wind_warning(uint8_t silent) {
    if (!IS_STORM || gust>55) {wind_voiced=0;return;}
    if (silent || !(score_flags&2) || !gust || draft || ring_flash ||
            cell==ring_pos || gust<=24 || cue) return;
    if (!wind_voiced) {
        rustle(0x56,0x73);
        wind_voiced=1;++cue_count;last_cue=ALERT+1;
    } else if (wind_voiced==1 && gust<=41) {
        rustle(0x37,0x63);
        wind_voiced=2;
    }
}
void music(void) BANKED {
    if(turn && part){
        /* A sustained turn has no new item or landing. Keep the beat
         * without spending the map transfer window checking for either. */
        play_score(section);return;
    }
    uint8_t before=cue_count;
    uint8_t scene_id=*((volatile uint8_t *)0xc500);
    uint8_t looking=*((volatile uint8_t *)0xc53e);
    uint8_t flight=*((volatile uint8_t *)0xc510);
    uint8_t step_age=*((volatile uint8_t *)0xc50a);
    uint8_t found=*((volatile uint8_t *)0xc503);
    /* A lighting preview must respect this mission's mute setting. */
    uint8_t mode=night_run;
    const uint8_t *song=arrangements+8+((uint16_t)(chapter+mode*5)<<7);
    uint8_t stage=FIELD_MIX;
    if(part!=song){
        tune(song);last_scene=0;
    }
    if(looking)stage=VISTA_MIX;
    else if(!scene_id || scene_id==4)stage=TITLE_MIX;
    else if(scene_id==2)stage=chapter+1==itinerary[9]?FINISH_MIX:WIN_MIX;
    else if(scene_id==3)stage=PAUSE_MIX;
    else if(scene_id==5 || battle==LOST)stage=LOSS_MIX;
    else if(scene_id==1){
        if(battle || IN_FIGHT)stage=FINAL_MIX;
        else if(flight || riding)stage=RUSH_MIX;
        if(q_page && q_page!=last_quest){
            if(q_page==STRIKE)effect(ALERT);
            else if(q_page==COUNTER || q_page==DEFENDED)effect(PING);
            else if(q_page==HIT_FOE)effect(HIT);
            else if(q_page==LOST_FOE)effect(HURT);
            else if(q_page==READY_FOE)effect(BUZZ);
            else if(q_page!=WARN)effect(CLICK);
        }else if(battle && battle!=last_battle){
            warned=0;
            if(battle==HUNT && last_battle==LOST)effect(START_CUE);
            else if(battle==SHOT)effect(FIRE_CUE);
            else if(battle==RECOIL)effect(HIT);
            else if(battle==BURN)effect(HURT);
            else if(battle==FALL)effect(CLEAR_CUE);
            else if(battle==READY)effect(BUZZ);
            else if(battle==BREATH)effect(ALERT);
            else if(battle==PARRY)effect(PING);
        }else if(battle==HUNT && !warned && countdown_ticks<=76){
            /* A pair of high ticks while the player can still fire. */
            warned=1;effect(ALERT);
        }else if(last_scene!=1)effect(START_CUE);
        else if(found!=last_pickup || ring_flash>last_ring)effect(PICKUP);
        else if(flight!=last_flight){
            /* Launching from a key can be faster than its three notes.
             * Put the wind on noise and let the pickup finish on pulse. */
            if(flight && cue==PICKUP){
                rustle(0x37,0x43);++cue_count;last_cue=LIFT;
            }else effect(flight?LIFT:DROP);
        }
        else if(draft>last_gust)effect(braced?PING:FOAM);
        else if(!step_age && last_step && !flight)effect(TREAD);
        else if(!turn && bearing!=last_angle)effect(CLICK);
    }
    last_quest=q_page;
    last_scene=scene_id;last_pickup=found;last_step=step_age;
    last_flight=flight;last_battle=battle;last_angle=bearing;
    last_ring=ring_flash;last_gust=draft;
    play_score(stage);
    if (flight && stage==RUSH_MIX) wind_warning(before!=cue_count);
}

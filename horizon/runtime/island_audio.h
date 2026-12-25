/* Fifteen slots, in voyage order, compiled from editable map fields. */
#include "score.h"
static const uint8_t arrangements[8+15*128]={'T','T','S','O','N','I','C','1'};
static uint8_t warned;
static uint8_t last_scene,last_pickup,last_flight,last_step,last_battle,last_ring,last_gust,last_angle;
void music(void) BANKED {
    if(turn && part){
        /* A sustained turn has no new item or landing. Keep the beat
         * without spending the map transfer window checking for either. */
        play_score(section);return;
    }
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
    else if(scene_id==2)stage=WIN_MIX;
    else if(scene_id==3)stage=PAUSE_MIX;
    else if(scene_id==5 || battle==LOST)stage=LOSS_MIX;
    else if(scene_id==1){
        if(battle)stage=FINAL_MIX;
        else if(flight || riding)stage=RUSH_MIX;
        if(battle && battle!=last_battle){
            warned=0;
            if(battle==HUNT && last_battle==LOST)effect(START_CUE);
            else if(battle==SHOT)effect(FIRE_CUE);
            else if(battle==RECOIL)effect(HIT);
            else if(battle==BURN)effect(HURT);
            else if(battle==FALL)effect(CLEAR_CUE);
            else if(battle==READY)effect(BUZZ);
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
    last_scene=scene_id;last_pickup=found;last_step=step_age;
    last_flight=flight;last_battle=battle;last_angle=bearing;
    last_ring=ring_flash;last_gust=draft;
    play_score(stage);
}

/* A change of altitude alternates the same two video pages as a turn.
 * One intermediate projection is transferred per step. */
static void lens_step(void) {
    grade+=target_grade>grade?2:-2;
    upload(bearing);
    anchor();actors();vsync();present();
    if (grade==target_grade) {
        if (IS_STORM && airborne) flight_course();
        else if (!airborne && !dive_pending && !battle) route();
        if (dive_pending) {
            dive_pending=0;cell=config[1233];anchor();enter_duel();
        }
        dirty=1;
    }
}

static void next_shot(void) {
    uint8_t angle;
    read_shot(reel++);
    /* North zoom, extended circle, or dedicated dive view. */
    angle=0;
#ifdef TT_EXTENDED
    if (shot_lens>=200) {
        angle=shot_lens-72;
        shot_lens=0;
    } else if (shot_lens>8) {
        angle=shot_lens-8;
        shot_lens=shot_y&128?0:shot_x&128?4:8;
        shot_x&=127;
        shot_y&=127;
    }
#else
    if (shot_lens>8) {
        angle=shot_lens-8;
        shot_lens=8;
    }
    #endif
    if (shot_lens!=grade || film_angle!=angle) {
        grade=shot_lens;
        film_angle=angle;
        /* Two frames elapse during a terrain swap. Charge the second
         * one to the next hold, never to a distinct camera view. */
        if (repeat_view) ++reel;
        upload(angle);
        anchor();
    }
    actors();
    if (LCDC_REG&0x80) vsync();
    present();
    if (SKY_KEYS[0]==0x71) expose(reel>=256?16:(uint8_t)(reel>>4));
}

static uint8_t camera_buttons(uint8_t keys,uint8_t press) {
    if (IS_STORM && airborne && (keys&J_A)) {
        if (cell==EXIT_CELL && total==ITEM_COUNT && (press&J_A)) {
            award=!buffeted;
            airborne=0;victory();
        }
        return 1;
    }
    if (airborne && (press&J_A)) {
        hold_a=J_A;
        if (landing[cell]==2) {
            if (GOAL==1) award=1;
            motion_start=(uint8_t)sys_time;tick=0;
            airborne=target_grade=blocked=0;
            route();tone(1760,0x83);
        } else {
            blocked=38;tone(1030,0x83);
        }
        dirty=1;
        return 1;
    }
    if (!(keys&J_B)) return 0;
    if (keys&J_A) {
        hold_a=J_A;
        if (!airborne && (press&(J_A|J_B))) {
            if (total>=launch_at && landing[cell]) {
                airborne=1;
                if (grade==0) target_grade=4;
                blocked=0;
                chime(7,0xa5);
            } else {
                flight_hint=launch_at<255 && total<launch_at;
                blocked=28;tone(1090,0x82);
            }
            dirty=1;
        }
        return 1;
    }
    if (keys&(J_UP|J_DOWN)) {
        if ((press&(J_B|J_UP|J_DOWN)) && (airborne || (can_zoom && CAN_TURN))) {
            if ((keys&J_UP) && grade<8) target_grade=grade+4;
            if ((keys&J_DOWN) && grade>(airborne?4:0)) target_grade=grade-4;
            if (grade!=target_grade) tone(grade<target_grade?1820:1600,0x61);
        }
        return 1;
    }
    return 0;
}

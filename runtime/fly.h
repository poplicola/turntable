/* A change of altitude alternates the same two video pages as a turn.
 * One intermediate projection is transferred per step. */
static void lens_step(void) {
    grade+=target_grade>grade?1:-1;
    upload(bearing);
    anchor();actors();vsync();present();
    if (grade==target_grade) dirty=1;
}

static void next_shot(void) {
    uint8_t angle;
    read_shot(reel++);
    /* Codes 0..8 are north-facing zoom steps. Three 64-slot ranges
     * beginning at 8 carry Sky, Survey and Ground camera bearings. */
    angle=0;
    if (shot_lens>8) {
        uint8_t code=shot_lens-8;
        angle=code&63;
        shot_lens=8-((code>>6)<<2);
    }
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
    if (daylight<16) expose(reel<64 ? (uint8_t)(reel>>2) : 16);
}

static uint8_t camera_buttons(uint8_t keys,uint8_t press) {
    if (airborne && (press&J_A)) {
        hold_a=J_A;
        if (landing[cell]==2) {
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

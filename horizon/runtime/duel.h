/* Draw with the projection bank still mapped. Movement along the circle
 * uses the same world-space anchor table as the player and gates. */
static void duel_actors(void) {
    /* Tie the flash and the body to the action, including pauses.
     * A turn follows the camera instead of the time spent in the help screen. */
    uint8_t pulse=battle==READY || battle==LOST ? tick : turn ? bearing : countdown_ticks;
    const uint8_t *p=point(enemy_at);
    int16_t x=(int16_t)p[0]-cam_x;
    int16_t y=(int16_t)p[1]-cam_y-34+((pulse>>3)&3);
    int16_t u=(int16_t)px-cam_x,v=(int16_t)py-cam_y;
    uint8_t q=(battle==FLAME || battle==RECOIL || battle==FALL || (battle==HUNT && countdown_ticks<48))?15:12;
    if (battle==RECOIL) {
        const uint8_t *to=point(next_perch);
        x+=(((int16_t)to[0]-p[0])*blend)>>6;
        y+=(((int16_t)to[1]-p[1])*blend)>>6;
    }
    if (x<17)x=17;
    if (x>143)x=143;
    if (y<17)y=17;
    if (y>49)y=49;
    if (battle==FALL)y+=((64-countdown_ticks)*(64-countdown_ticks))>>5;
    if (battle==RECOIL) {
        if (!blend) x+=(countdown_ticks&2)?2:-2;
        else { y+=arc; q=12; }
    }
    if (battle==HUNT && !turn && !gap && countdown_ticks>=48) q=9;
    if (battle==BURN)u+=(countdown_ticks&2)?2:-2;
    if (battle==BREATH || battle==PARRY) {
        if (battle==PARRY) pair(u,v-10,66,9);
        else {
            obj(x-10,y+15+((pulse>>1)&7),62,15);
            obj(x+2,y+15+((pulse>>1)&7),62,15);
        }
    } else if (battle==SHOT || battle==FLAME) {
        uint8_t k=battle==SHOT?16-countdown_ticks:countdown_ticks*2/3;
        int16_t a=u+((x-u)*k>>4),b=v-12+((y-v+12)*k>>4);
        if (battle==SHOT) b-=((16-k)*k)>>3;
        obj(a-4,b-5,battle==SHOT?64:62,battle==SHOT?9:15);
    }
    if (battle!=LOST) pair(u,v,0,battle==BURN?7:0);
    if (battle!=FALL || countdown_ticks>22) {
        if (!(battle==RECOIL && countdown_ticks>22 && (pulse&2))) {
            pair(x-8,y,50,q);pair(x+8,y,50,q|S_FLIPX);
            pair(x-8,y+16,54,q);pair(x+8,y+16,54,q|S_FLIPX);
        }
        if ((pulse&8) || battle==HUNT) obj(x-4,y+16+((pulse>>2)&1),64,9);
    }
    while (nobj<OBJECTS) {move_sprite(nobj,0,0);++nobj;}
    drain();
}

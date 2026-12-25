/* The editor can replace the film data without recompiling the code.
 * Use the bank before the license. No view data shares this bank. */
#ifdef TT_CAMERA
#if (VIEWS == 128) || defined(TT_JOURNEY)
#ifdef TT_SMALL
#pragma bank 126
#else
#pragma bank 254
#endif
#else
#pragma bank 126
#endif
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "pixels.h"
#include "glyphs.h"
#define TT_TITLE_DRIVER
#include "cover.h"

#ifdef TT_JOURNEY
#include "journey.h"
#else
#define PATROL_AT 6141
const uint8_t film[6144]={
#ifdef TT_TEMPLATE
    'T','T','F','I','L','M','0','1'
#else
#include "sequence.h"
#endif
};
#endif

uint8_t danger, can_zoom, tunnels, postcard, launch_at, shot_x, shot_y, shot_lens, repeat_view;
uint16_t film_length;
uint8_t landing[225];
static uint8_t player, treasure, space_theme;
#define HERO player
#define ITEM treasure
#define SPACE_THEME space_theme
#define MARK 126
#define STAND 0
#define STRIDE 4
#define TOKEN 8
#define PORTAL 10

/* A small cloth glider, with two wings and a suspended pilot. */
static const char wing_art[] =
    "................"
    ".......oo......."
    ".....oo++oo....."
    "...oo+x++x+oo..."
    ".oo++x+xx+x++oo."
    "o+++x++xx++x+++o"
    "oo+xooxxxxoox+oo"
    "..oo..oxxo..oo.."
    "....o.oooo.o...."
    ".....o+xx+o....."
    "......oooo......"
    "......oxxo......"
    ".......oo......."
    "................"
    "................"
    "................";
/* Bright ring means the glider can land on this cell. Same 8x4
 * footprint as the shadow so neither symbol touches the HUD. */
static const char landing_ring[] =
    ".oooooo."
    "o++++++o"
    "+oooooo+"
    ".++++++."
    "................................";
static const char shadow_art[] =
    "........"
    "..oooo.."
    ".oooooo."
    "..oooo.."
    "........"
    "........"
    "........"
    "........";
static const palette_color_t wing_colors[]={
    RGB(0,0,0),RGB(4,3,9),RGB(31,30,23),RGB(31,12,3)
};
#ifndef TT_JOURNEY
extern const uint8_t custom_art[605];
#endif
/* Head, two tail poses. The lower four rows stay empty near the HUD. */
static const char specter[] =
    "..oooo.."
    ".oxxxxo."
    "oxxxxxxo"
    "ooxxxxoo"
    "o+oooo+o"
    "o++oo++o"
    "oxxxxxxo"
    "oxxooxxo";
static const char trails[] =
    "oxxxxxxo"
    "ooxxoxxo"
    ".ooxoooo"
    "...oo..."
    "................................"
    "oxxxxxxo"
    "oxxoxxoo"
    "ooooxoo."
    "....oo.."
    "................................";
static const palette_color_t ghost_colors[]={
    RGB(0,0,0), RGB(5,1,7), RGB(31,31,25), RGB(31,4,7)
};
#include "tiles.h"
extern volatile uint8_t __at(0xc516) ghost;
uint8_t source_cell, target_cell, phase;
static int8_t direction;

/* Sixteen parked frames, then sixteen frames in motion. Compare on both
 * sides of the midpoint so two pieces swapping cells count as contact. */
uint8_t haunt(uint8_t at) BANKED {
    uint8_t hit=at==ghost;
    if (++phase==24) ghost=target_cell;
    if (phase==32) {
        source_cell=target_cell;
        if (source_cell==((const uint8_t *)0xc700)[1240] || source_cell==((const uint8_t *)0xc700)[1240+1]) direction=-direction;
        target_cell=source_cell+direction;
        phase=0;
    }
    /* The guide already prefers a safe detour. Warn players who approach
     * the moving shortcut. Never encourage waiting on the patrol lane. */
    uint8_t close_to=phase>=14 ? target_cell:ghost;
    uint8_t distance=close_to>at?close_to-at:at-close_to;
    danger=landing[at]==2 && (distance==1 || distance==15);
    return hit || at==ghost;
}

void prepare_film(uint8_t who,uint8_t token,uint8_t space) BANKED {
    player=who;treasure=token;space_theme=space;
    danger=0;
    can_zoom=film[8]&1;
    postcard=film[8]&2;
    launch_at=film[9];
    film_length=film[10]|((uint16_t)film[11]<<8);
    memcpy(landing,film+12,225);
#ifndef TT_JOURNEY
    /* Same cartridge and art on replay. Only the movement state resets. */
    if (!(LCDC_REG&0x80))
#endif
    tiles();
    ghost=source_cell=((const uint8_t *)0xc700)[1240];
    if (ghost) {
        phase=0;
        direction=(int8_t)((const uint8_t *)0xc700)[1240+2];
        target_cell=ghost+direction;
    }
    if (!(LCDC_REG&0x80)) {
        VBK_REG=1;
        pattern(32,specter,0,8,0,6);
        pattern(34,specter,0,8,0,6);
        /* Reuse the lower sprite tiles as four-pixel tails. */
        pattern(36,trails,0,8,0,6);
#ifdef TT_JOURNEY
        uint8_t tail[16];
        get_data(tail,(uint8_t *)0x8240,16);
        set_data((uint8_t *)0x8210,tail,16);
#else
        memcpy((uint8_t *)0x8210,(uint8_t *)0x8240,16);
#endif
        pattern(36,trails+64,0,8,0,6);
#ifdef TT_JOURNEY
        get_data(tail,(uint8_t *)0x8240,16);
        set_data((uint8_t *)0x8230,tail,16);
#else
        memcpy((uint8_t *)0x8230,(uint8_t *)0x8240,16);
#endif
        VBK_REG=0;
        set_sprite_palette(7,1,ghost_colors);
    }
}
void read_shot(uint16_t frame) BANKED {
    const uint8_t *p=film+237+frame*3;
    repeat_view=frame+1<film_length && p[0]==p[3];
    shot_lens=*p++;
    shot_x=*p++;
    shot_y=*p;
}
#endif

#if defined(TT_CAMERA) && !defined(TT_JOURNEY) && VIEWS==128
extern void center(uint8_t row,const char *s);
void draw_receiver(const char *code,uint8_t dial,uint8_t blocked,uint8_t turn,char direction) BANKED {
#define TT_RADIO_CODE code
#define TT_DIRECTION direction
#define TT_PULSES (*code=='A' || *code=='B')
#include "receiver.h"
}
#endif

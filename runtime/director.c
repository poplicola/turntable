/* The editor can replace the film data without recompiling the code.
 * Use the bank before the license. No view data shares this bank. */
#ifdef TT_CAMERA
#if VIEWS == 64
#pragma bank 254
#else
#pragma bank 126
#endif
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "pixels.h"
#include "glyphs.h"

const uint8_t film[6144]={
#ifdef TT_TEMPLATE
    'T','T','F','I','L','M','0','1'
#else
#include "sequence.h"
#endif
};

uint8_t can_zoom, launch_at, shot_x, shot_y, shot_lens, repeat_view;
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
extern const uint8_t custom_art[605];
#include "tiles.h"

void prepare_film(uint8_t who,uint8_t token,uint8_t space) BANKED {
    player=who;treasure=token;space_theme=space;
    can_zoom=film[8];
    launch_at=film[9];
    film_length=film[10]|((uint16_t)film[11]<<8);
    memcpy(landing,film+12,225);
    tiles();
}
void read_shot(uint16_t frame) BANKED {
    const uint8_t *p=film+237+frame*3;
    repeat_view=frame+1<film_length && p[0]==p[3];
    shot_lens=*p++;
    shot_x=*p++;
    shot_y=*p;
}
#endif

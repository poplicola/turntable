#ifndef TT_ARC
#define TT_ARC
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#define TITLE 0
#define PLAY 1
#define WON 2
#define PAUSE 3
#define LOST 4
#define GUIDE 5
#define LESSON 6
#define PICK 7
#define CONFIRM 8
#define ASSISTED 254
#define VAULT 0
#define GOLF 1
#define FLIGHT 2
#define TACTICS 3
#define SLIDE 4
#define DATA ((uint8_t*)0xc600)
#define LINE ((uint8_t*)0xc700)
#define XY ((uint8_t*)0xc780)
#define FIELD(x) DATA[(x)]
#define START FIELD(5)
#define EXIT FIELD(6)
#define COUNT FIELD(7)
#define GUARDS FIELD(8)
#define TOKEN(n) FIELD(9+(n))
#define PATROL(i,t) FIELD(13+4*(i)+(t))
#define TERRAIN(p) FIELD(25+(p))
#define ICE 3
#define BLOCK 254
#define BAD 255
#define HEADER ((char*)(DATA+74))
#define LABEL ((char*)(DATA+91))
/* Copy a shortest path into WRAM. Byte zero holds its length. */
#define PATH ((uint8_t*)0xcc00)
#define PAR PATH[0]
#define HINT PATH[1+g.used]
#define SCORE (DATA+128)
#define GAME_END (FIELD(1)==FIELD(2))
#define VOICE_START 1
#define REWARD 2
#define OUCH 3
#define TINK 6
#define RISE 7
#define DIVE 8
#define BELL 9
#define SHOOT 10
#define STRIKE 11
#define SMASH 12
#define BUMP 14
#define WALK 15
#define ALERT_ID 16
typedef struct {
    uint8_t state,cell,angle,stage,used,limit,mode,phase,items,hp,potion;
    uint8_t actors[3],life[3],aim,force,notice,dirty,anim,frame,stage_count,number,cool,slide,turning,coach,detour,helped,best;
} Game;
#define g (*(volatile Game*)0xc500)
void hud(void) BANKED;
void audio(uint8_t fx) BANKED;
void select_track(void) BANKED;
#endif

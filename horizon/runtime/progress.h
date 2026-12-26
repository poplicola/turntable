#define GOAL config[1234]
#define PAR config[1235]
#define HAS_TIDES config[1244]
#define NEAR_STOP config[1274]
#define FAR_STOP config[1275]
#define NEAR_GAP config[1276]
#define FAR_GAP config[1277]
#define TRIP config[1278]
extern volatile uint8_t __at(0xc53b) riding;
extern volatile uint8_t __at(0xc53c) board_here;
extern uint8_t journal,at_tide;
extern volatile uint8_t __at(0xc538) strides;
extern uint8_t dive_pending;
void hud(void) BANKED;
extern volatile uint8_t __at(0xc539) night_run;
extern volatile uint8_t __at(0xc53a) unlocked;
void change_run(void) BANKED;
void load_progress(void) BANKED;
void cleared_island(void) BANKED;
uint8_t title_keys(uint8_t keys,uint8_t press) BANKED;
extern uint8_t menu,confirm_for;
extern volatile uint8_t __at(0xc520) cleared;
extern volatile uint8_t __at(0xc521) medals;
extern volatile uint8_t __at(0xc522) best;
extern volatile uint8_t __at(0xc523) award;
#ifdef TT_SOLO
uint8_t plain_ending(void) BANKED;
#endif
void chart_text(void) BANKED;
void embark(uint8_t sail) BANKED;
void chart_show(void) BANKED;

extern volatile uint8_t __at(0xc53d) sky_open;
void prepare_sky(void) BANKED;

#include "quest.h"

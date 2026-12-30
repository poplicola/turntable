#ifndef SECOND_H
#define SECOND_H
#include <stdint.h>
typedef uint8_t Byte;
typedef uint16_t Word;
typedef struct {
    Byte mode, stage, completed, trials;
    Word wings;
    Byte best, award, reserve, hinted, caught;
    Byte room, first, power, speed, order[4];
    Word seed, solution;
    Byte limit, rule, ticket, finale;
    Byte unlocked, hold;
} Quest;
#define quest (*(volatile Quest *)0xc560)
#define SECOND 2
#define TRIAL 3
#define TRIAL_GATE ((quest.stage-5u)*2u)
#define LOCKED_TRIAL (quest.mode==TRIAL && quest.completed<TRIAL_GATE)
#define HINT_TICKS 12
extern Byte music_off;
void nocturne_start(void);
void nocturne(Byte state,Byte danger);
// Bank 0 maps the first native graphics bank before each call. Nothing
// here switches ROM banks, including the unbanked text drawing helpers.
void quest_load(void);
void quest_save(void);
void quest_pick(Byte input);
void quest_menu(void);
void quest_start(void);
void quest_light(void);
void quest_clock(Byte wait);
void quest_plan(Byte focused);
void quest_goal(Byte need,Byte carried,Byte loss);
void quest_pause(Byte help);
void quest_finish(void);
void quest_result(void);
void quest_board(Byte moves,Byte hint);
void hint_controls(void);
Word quest_flip(Byte cursor);
void text(Byte row,const char *s);
void line(Byte row,const char *s);
void tally(Byte row,Byte x,Byte n);
Byte glyph(Byte c);
extern Byte __at(0xca00) panel[192];
#endif

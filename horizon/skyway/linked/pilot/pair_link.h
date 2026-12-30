#ifndef PAIR_LINK_H
#define PAIR_LINK_H
#include <gb/gb.h>
/* Call once after game interrupt setup; tick exactly once each game frame. */
#ifdef PAIR_BANK
#define PAIR_FIXED NONBANKED
#if PAIR_GAME_KIND == 4
extern uint16_t pair_source_bank;
#ifndef PAIR_HOST_BANK_TRACKED
/* Track 9-bit MBC5 writes; this does not rely on GBDK CURRENT_BANK. */
#undef SWITCH_ROM_MBC5_8M
#define SWITCH_ROM_MBC5_8M(b) (pair_source_bank=(b), rROMB1=(pair_source_bank>>8), rROMB0=(uint8_t)pair_source_bank)
#endif
#endif
#else
#define PAIR_FIXED
#endif
void pair_init(void) PAIR_FIXED;
void pair_tick(void);
uint8_t pair_buttons(void);
/* Call at the existing input sample; active must be false in every menu. */
uint8_t pair_input(uint8_t local, uint8_t active) PAIR_FIXED;
uint8_t pair_connected(void);
#endif

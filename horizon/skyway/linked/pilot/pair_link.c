#pragma bank 58
#include "pair_link.h"
#ifndef PAIR_GAME_KIND
#define PAIR_GAME_KIND 0
#endif
static volatile uint8_t rx[6], tx[6], pos, busy, ready;
volatile uint8_t pair_remote, pair_joined;
#define remote pair_remote
#define joined pair_joined
static uint8_t age, last_seq, streak, armed, game_armed, game_active;
static uint16_t last_tick;
static void clear_link(void) { remote = joined = streak = armed = game_armed = 0; }
static void pair_isr(void) NONBANKED {
#if PAIR_GAME_KIND != 4
    /* Let the higher-priority LCD raster interrupt preempt serial work.
     * The next byte starts only at the end, so serial cannot reenter here. */
    __asm ei __endasm;
#endif
    if (!busy) return;
    rx[pos++] = SB_REG;
    if (pos == 6) { busy = 0; ready = 1; }
    else {
        /* Fixed 132-cycle turnaround lets the external-clock receiver rearm.
         * This never waits for a cable or a response (five gaps = 79 us). */
        __asm
            ld a, #8
        00999$:
            dec a
            jr nz, 00999$
        __endasm;
        SB_REG = tx[pos]; SC_REG = 0x81;
    }
}
#ifdef PAIR_WIND_RASTER
static void pair_first_line(void) NONBANKED {
    /* Wind's last HBlank leaves entry 16 selected. Restore entry 0 even
     * if a long scene transition delays the next present() call. */
    const uint8_t *table=(const uint8_t *)((uint16_t)(*(volatile uint8_t *)0xC51B)<<8);
    SCX_REG=table[0]; SCY_REG=table[128];
}
#endif
/* Title and course issue one packet after each completed transfer.
 * The ordinary raster callback is registered only at campaign startup. */
void sky_connect(void) NONBANKED {
    SC_REG = 0; add_SIO(pair_isr); IE_REG |= SIO_IFLAG;
}
void pair_init(void) PAIR_FIXED {
    SC_REG=0; busy=ready=pos=game_active=0;
    remote=joined=streak=armed=game_armed=0;
    age=3; last_tick=sys_time-4;
    IF_REG&=(uint8_t)~SIO_IFLAG; IE_REG|=SIO_IFLAG;
#ifdef PAIR_WIND_RASTER
    add_VBL(pair_first_line);
#endif
}
#define MEM8(a) (*(volatile uint8_t *)(a))
/* The ID is a capability signal, never authorizes an input. All legal wire
 * payloads remain below 128 to preserve the F0 resynchronization marker. */
#define DECK12 ((rx[0]==0x63 || rx[0]==0x64) && joined)
void pair_tick(void) {
    uint8_t seq, buttons;
    uint16_t elapsed = sys_time - last_tick;
    if (!elapsed) return;
    last_tick = sys_time;
    if (elapsed >= 3) age = 3;
    else if (age < 3) age += (uint8_t)elapsed;
    if (elapsed > 3) { ready = 0; clear_link(); }
    if (ready) {
        ready = 0; seq = rx[2]; buttons = rx[3];
        if (rx[1] == 0xA7 && rx[4] == (uint8_t)~buttons &&
            rx[5] == (uint8_t)(0x5D ^ seq ^ buttons) && !(buttons & ~(J_A | J_B)) &&
            (!streak || seq != last_seq)) {
            last_seq = seq; age = 0;
            if (streak < 2) ++streak;
            if (streak == 2) {
                joined = 1; if (!buttons) armed = 1;
                remote = armed ? buttons : 0; age = 0;
            }
        } else clear_link();
    }
    if (age >= 3) clear_link();
    /* Reduce unplugged overhead; a new peer is discovered within four refreshes. */
    /* Skyway advances by two refreshes. Poll every view so an odd
     * launch phase cannot suppress discovery for the entire course. */
    if (!joined && !streak && !busy && (sys_time & 3) && MEM8(0xc302)==3) return;
    /* Never wait on the cable. An unfinished transaction is abandoned. */
    SC_REG = 0; busy = 0; ready = 0; pos = 0;
    IF_REG &= (uint8_t)~SIO_IFLAG;
    tx[1] = 0xC0 | PAIR_GAME_KIND | joined | (armed << 1) | game_active;
#ifdef PAIR_GAME_EMBEDDED
#if PAIR_GAME_KIND == 4
    tx[2] = *(volatile uint8_t *)0xC501 + 1;
    tx[3] = *(volatile uint8_t *)0xC506;
    tx[4] = (*(volatile uint8_t *)0xC904 & 15) | ((*(volatile uint8_t *)0xC534 & 1) << 4);
    if (DECK12 && game_active) {
        /* The glass wins over the ordinary light action. The next color
         * request is only sent if an actual moth / thorn is in view. */
        if (MEM8(0xc964) && MEM8(0xc502)+1==MEM8(0xc964) &&
          MEM8(0xc503)==MEM8(0xc965)) tx[3]|=0x60;
        else if (MEM8(0xc510)) {
            extern uint8_t call_problem(void);
            /* Ask the cartridge, so the Keeper shares the Walker's rules.
             * 8 means the other lens is needed. 16 is a blocked shutter. */
            uint8_t why=call_problem();
            if(!why || why==8)tx[3]|=(MEM8(0xc510)&MEM8(0xc903)) ? 0x20:0x40;
            else if(why==9)tx[3]|=0x10;
            else if(why==10)tx[3]|=0x30;
            else if(why==14)tx[3]|=0x50;
        } else {
            extern uint8_t memory_window(void);
            if(memory_window())tx[3]|=0x70;
        }
    }
#else
    if(MEM8(0xc302)!=3) {
        /* Flight 32 is unused. Existing Crew Deck 8 understands charts,
         * including WAIT and TAP A NOW, and can show all twelve rings. */
        /* New Crew Deck advertises 64h once it has heard Flight 32.
         * Report the next ring, even after misses or a reconnect.
         * 64..75 are headings, 76 is home, 77 is the briefing. */
        tx[2]=(rx[0]==0x64 && joined) ?
            (MEM8(0xc302)==0 ? 77 : 64+MEM8(0xc30d)) : 32;
        tx[3]=MEM8(0xc303) | ((game_active && MEM8(0xc30c))?0x20:0);
        if(tx[2]>=64 && game_active && MEM8(0xc30b))tx[3]|=0x30;
        tx[4]=0x60|12;
    } else {
    uint8_t prior=tx[3]&0x70;
    tx[2] = *(volatile uint8_t *)0xC507 + 1;
    tx[3] = *(volatile uint8_t *)0xC505;
    tx[4] = (*(volatile uint8_t *)0xC50E & 15) | (*(volatile uint8_t *)0xC573 ? 0 : 16);
    /* Two mission bits enrich labels without adding a serial byte. */
    if (*(volatile uint8_t *)0xC56E == 5) tx[4] |= 32;
    else if (*(volatile uint8_t *)0xC56E == 4) tx[4] |= 64;
    else if (*(volatile uint8_t *)0xC56E == 1 || *(volatile uint8_t *)0xC56E == 2) tx[4] |= 96;
    if (DECK12) {
        uint8_t task=MEM8(0xc5eb),what=MEM8(0xc56e),t=MEM8(0xc503);
        uint8_t drop=MEM8(0xc504)&1;
        if(task && task<=9)tx[2]=32+task;
        if(game_active) {
            uint8_t grip=MEM8(0xc567),speed=MEM8(0xc506),cool=MEM8(0xc573);
            uint8_t hold=MEM8(0xcc1f) && !MEM8(0xc574) && t<141;
            uint8_t mark=what==1 || what==2 || what==5;
            uint8_t force=task==5 || (task==9 && !MEM8(0xc5ed));
            uint8_t cue=0;
            /* Predict the crossing, not whether a rock overlaps right now.
             * Stick with a guard call as braking changes the horizon. */
            if(hold && !(task==4 && t>=88)) {
                if(task==6 && MEM8(0xc577)<MEM8(0xcc78))cue=0x70;
                else if(!MEM8(0xc572)) {
                    if(MEM8(0xc514)==2 && (!force || (what==4 && cool))) {
                        if(!mark || t<96)cue=0x10;
                    } else if(!cool) {
                        uint8_t at=what==4 ? (speed>=5 ? 2:54) : task==4 ? 42 :
                                   mark && (remote&J_B) ? 84 :
                                   speed>=5 ? 30 : speed==4 ? 48 : 84;
                        if((t>=at && t<=100) || prior==0x60)cue=0x60;
                    }
                }
                if(!cue && task==4)cue=0x10;
            }
            if(!cue) {
                /* A reactive rush must arrive inside the live window.
                 * The arrow is advisory; the game still scores the edge. */
                if(grip && MEM8(0xc51d) && !MEM8(0xc5e4) && MEM8(0xcc1d) &&
                   grip+9>=MEM8(0xcc19)/2 && grip<MEM8(0xcc19)/2+MEM8(0xcc7d)) {
                    cue=drop ? 0x50:0x30;
                } else if(what==4)cue=0x20;
                else if(mark) {
                    uint8_t scoop=what==5 && !drop;
                    uint8_t done=MEM8(0xc56d);
                    uint8_t entry=task==4 || speed>=5 || prior==0x20 || prior==0x40 ? 130 :
                                  speed==4 ? 148 : 156;
                    if(!done && MEM8(0xc51d) && t>=entry && t<244)cue=scoop?0x40:0x20;
                    else if(task!=4 && !(scoop && t>=112 && !done) &&
                            !(done && MEM8(0xc504)+1==MEM8(0xc50e)))cue=0x70;
                } else cue=drop ? 0x20:0x40;
            }
            tx[3]|=cue;
        }
    }
    }
#endif
#endif
    tx[5] = 0xA3 ^ tx[1] ^ tx[2] ^ tx[3] ^ tx[4];
    busy = 1; SB_REG = 0xF0; SC_REG = 0x81;
}
#ifndef PAIR_GAME_EMBEDDED
uint8_t pair_buttons(void) { return remote; }
uint8_t pair_connected(void) { return joined; }
#endif

#ifdef PAIR_BANK
static uint8_t pair_process(uint8_t local, uint8_t active) {
#else
uint8_t pair_input(uint8_t local, uint8_t active) {
#endif
    game_active = active ? 8 : 0;
    pair_tick();
    if (!active) { game_armed = 0; return local; }
    if (!remote) game_armed = joined;
    return game_armed ? local | remote : local;
}

#ifdef PAIR_BANK
#if PAIR_GAME_KIND == 4
uint16_t pair_source_bank;
#endif
/* All interrupts stay fixed-bank. Preserve the exact 9-bit data bank. */
uint8_t pair_input(uint8_t local, uint8_t active) NONBANKED {
    uint8_t result;
    rROMB1 = 0; rROMB0 = PAIR_BANK;
    result = pair_process(local,active);
#if PAIR_GAME_KIND == 4
    rROMB0 = (uint8_t)pair_source_bank; rROMB1 = pair_source_bank >> 8;
#else
    /* Called from bank 50 only after transfer() has released MBC5 bit 8.
     * The campaign calls from fixed ROM with the terrain bank set to 1. */
    rROMB0 = MEM8(0xc302)==3?1:50;
#endif
    return result;
}
#endif

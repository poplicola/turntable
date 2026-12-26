/* Flight course and finale data live after landing[] in the island record. */
#define EVENT config[1217]
#define IS_STORM (EVENT==1)
#define IS_WYRM (EVENT==2)
#define READY 1
#define HUNT 2
#define SHOT 3
#define RECOIL 4
#define FLAME 5
#define BURN 6
#define LOST 7
#define FALL 8
#define BREATH 9
#define PARRY 10
extern volatile uint8_t __at(0xc528) battle;
extern volatile uint8_t __at(0xc529) hp;
extern volatile uint8_t __at(0xc52a) hearts;
extern volatile uint8_t __at(0xc52b) aim;
extern volatile uint8_t __at(0xc52c) countdown_ticks;
extern volatile uint8_t __at(0xc52d) enemy_at;
extern volatile uint8_t __at(0xc52e) gap;
extern uint8_t flash_count, quarter_turns, next_perch, blend, arc;
void init_art(void) BANKED;
void enter_duel(void) BANKED;
uint8_t duel_step(uint8_t key) BANKED;
void duel_text(void) BANKED;
extern volatile uint8_t __at(0xc530) gust;
extern volatile uint8_t __at(0xc531) wind_side;
extern volatile uint8_t __at(0xc532) buffeted;
extern volatile uint8_t __at(0xc533) draft;
extern volatile uint8_t __at(0xc534) braced;
extern volatile uint8_t __at(0xc535) ring_flash;
extern volatile uint8_t __at(0xc536) ring_pos;
extern volatile uint8_t __at(0xc537) altitude;
void storm_text(void) BANKED;
void flight_course(void) BANKED;

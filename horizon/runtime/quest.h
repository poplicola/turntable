/* The optional day campaign. The compiler packs this one-byte layout into
 * the unused tail of the day bank. Load it once before the first save read.
 * All pointers stay in WRAM while the camera switches ROM banks. */
typedef struct {
    char npc[9], gift[10], place[17];
    uint8_t enemy, actor;
    char talk[2][2][21], thanks[2][2][21];
} QuestStop;
typedef struct {
    uint8_t enabled, order[2][5];
    char partner[2][9], hook[2][21];
    QuestStop stop[5];
} QuestBook;
typedef struct {
    uint8_t cell, found, cargo, steps, turns, medal, drift, blocked;
} Camp;
typedef struct {
    uint8_t path, gifts, stars, visited, traded, wards, pin;
    Camp camp[5];
} QuestLog;
#define BOOK ((const QuestBook *)0xd400)
#define LOG ((QuestLog *)0xc580)
#define STOP (BOOK->stop[chapter])
#define CAMP (LOG->camp[chapter])
#define ALLY (LOG->path==2)
#define ROUTE BOOK->order[ALLY]
#define Q_BIT(n) ((uint8_t)(1u<<(n)))
#define Q_DONE(n) (LOG->gifts&Q_BIT(n))
#define PIN_READY (!LOG->pin && (LOG->gifts&~LOG->traded&30))
#define Q_LOCK(n) ((n)!=best && !Q_DONE(n))

/* Independent of the normal radio and signal dial so a pickup can
 * still play its authored transmission after talking or defending. */
#define INTRODUCE 1
#define CHOOSE 2
#define REVIEW 3
#define TALK 4
#define TRADE 5
#define READY_FOE 6
#define WARN 7
#define STRIKE 8
#define COUNTER 9
#define HIT_FOE 10
#define LOST_FOE 11
#define DEFENDED 12
#define SPOILS 13
#define OFFER_PIN 14
#define GET_PIN 15
#define IN_FIGHT (q_page>=READY_FOE && q_page<=DEFENDED)

extern volatile uint8_t __at(0xc542) q_page;
extern volatile uint8_t __at(0xc543) q_time;
extern volatile uint8_t __at(0xc544) quest;
extern volatile uint8_t __at(0xc545) q_pick;
extern volatile uint8_t __at(0xc546) q_bag;
extern volatile uint8_t __at(0xc547) q_shield;
extern volatile uint8_t __at(0xc548) q_foe;
extern volatile uint8_t __at(0xc549) q_offer;
extern uint8_t q_pass,used_partner;
void prepare_island(void) BANKED;
void quest_land(void) BANKED;
void quest_save(void) BANKED;
uint8_t quest_visit(uint8_t i) BANKED;
uint8_t quest_key(uint8_t press) BANKED;
extern volatile uint8_t __at(0xc54a) detour;
extern uint8_t trail;
void plan_route(void) BANKED;
void walk(uint8_t key) BANKED;
void cross_water(void) BANKED;

extern int8_t q_dx,q_dy;
extern uint8_t q_ink;

/* In source builds the compiler emits world.h. Template builds expose
 * the same fields in a stable, byte-packed record in bank zero. The
 * editor fills this record before the cartridge is played. */
#ifdef TT_TEMPLATE
#if VIEWS != 128
#error TT_TEMPLATE needs -DVIEWS=128
#endif
#ifdef TT_JOURNEY
#include "journey.h"
#else
#ifdef TT_REMOTE
#define config ((const uint8_t *)0xc700)
extern const uint8_t custom_art[605],itinerary[10];
extern volatile uint8_t __at(0xc51b) chapter;
#else
const uint8_t score[105] = {'T','T','S','C','O','R','E','1'};
const uint8_t custom_art[605] = {'T','T','A','R','T','0','0','1'};
/* Mission data resides in WRAM while the camera switches ROM banks. */
#define config ((const uint8_t *)0xc700)
const uint8_t itinerary[10]={'T','T','R','U','N','1','2','8',VIEWS,0};
volatile uint8_t __at(0xc51b) chapter;
#endif
#endif
#define TIME_LIMIT config[605]
#define mission    (config+606)
#define RULE       config[9]
#define HERO       config[10]
#define ITEM       config[11]
#define AUTO_WALK  config[12]
#define START_CELL config[13]
#define EXIT_CELL  config[14]
#define ITEM_COUNT config[15]
#define title      ((const char *)(config+16))
#define items      (config+33)
#define heights    (config+38)
#define ROUTE_BYTE(goal,i) config[263u + (uint16_t)(goal)*57u + (i)]
#else
#include "world.h"
#define ROUTE_BYTE(goal,i) routes[(goal)][(i)]
#endif

#define ROUTE_AT(goal,cell) ((ROUTE_BYTE(goal,(cell)>>2) >> (((cell)&3)*2)) & 3)
#define SPACE_THEME 0
#define CODE ((const char *)(mission+1))
#define PAGE(n) ((const char *)(mission+7+(uint16_t)(n)*42))

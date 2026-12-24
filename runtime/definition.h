/* In source builds the compiler emits world.h. Template builds expose
 * the same fields in a stable, byte-packed record in bank zero. The
 * editor fills this record before the cartridge is played. */
#ifdef TT_TEMPLATE
#if VIEWS != 16 && VIEWS != 32 && VIEWS != 64
#error TT_TEMPLATE needs -DVIEWS=16, -DVIEWS=32 or -DVIEWS=64
#endif
#ifdef TT_JOURNEY
#include "journey.h"
#else
const uint8_t score[105] = {'T','T','S','C','O','R','E','1'};
const uint8_t custom_art[605] = {'T','T','A','R','T','0','0','1'};
const uint8_t config[991] = {'T','T','A','B','L','E','0','3',VIEWS};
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
#define SPACE_THEME mission[0]
#define CODE ((const char *)(mission+1))
#define PAGE(n) ((const char *)(mission+7+(uint16_t)(n)*42))

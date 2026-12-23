/* In source builds the compiler emits world.h. Template builds expose
 * the same fields in a stable, byte-packed record in bank zero. The
 * editor fills this record before the cartridge is played. */
#ifdef TT_TEMPLATE
#if VIEWS != 16 && VIEWS != 32 && VIEWS != 64
#error TT_TEMPLATE needs -DVIEWS=16, -DVIEWS=32 or -DVIEWS=64
#endif
const uint8_t config[1998] = {'T','T','A','B','L','E','0','2',VIEWS};
#define mission    (config+1613)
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
#define ROUTE_AT(goal,cell) config[263u + (uint16_t)(goal)*225u + (cell)]
#else
#include "world.h"
#define ROUTE_AT(goal,cell) routes[(goal)][(cell)]
#endif

#define SPACE_THEME mission[0]
#define CODE ((const char *)(mission+1))
#define PAGE(n) ((const char *)(mission+7+(uint16_t)(n)*42))

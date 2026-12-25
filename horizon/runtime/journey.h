/* Banks 250 through 253 carry chapter metadata. Copy the chapter while the LCD is off.
 * Keep C500 for probes, C600 for cover scratch and DB00-DFFF for stack. */
#define config ((const uint8_t *)0xc700)
#define custom_art ((const uint8_t *)0xcb00)
#define score ((const uint8_t *)0xce00)
#define film ((const uint8_t *)0xcf00)
#define PATROL_AT 3069

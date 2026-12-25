/* Director state is visible to the controller-only validation suite.
 * Grade 0/4/8 = walking, ridge and aerial lenses respectively. */
#define OPENING 4
volatile uint8_t __at(0xc50f) grade;
volatile uint8_t __at(0xc510) airborne;
volatile uint8_t __at(0xc511) target_grade;
volatile uint16_t __at(0xc512) reel;
uint8_t display_page;
volatile uint8_t __at(0xc514) film_angle;
uint8_t flight_hint, departure;
/* Read-only QA probes. The ghost occupies the nearest point on its lane. */
volatile uint8_t __at(0xc516) ghost;
volatile uint8_t __at(0xc517) caught;
volatile uint8_t __at(0xc518) refuge;
extern uint8_t source_cell, target_cell, phase;
uint8_t haunt(uint8_t at) BANKED;
extern uint8_t danger, can_zoom, tunnels, postcard, launch_at, shot_x, shot_y, shot_lens, repeat_view;
extern uint16_t film_length;
extern uint8_t landing[225];
void prepare_film(uint8_t who,uint8_t token,uint8_t space) BANKED;
void read_shot(uint16_t frame) BANKED;
void draw_receiver(const char *code,uint8_t dial,uint8_t blocked,uint8_t turn,char direction) BANKED;

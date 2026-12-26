/* The survey lens stores the whole 256 by 224 landscape. Look around
 * without advancing the player, clock, compass or medal counters. */
volatile uint8_t __at(0xc53e) lookout;
volatile uint8_t __at(0xc53f) look_x;
volatile uint8_t __at(0xc540) look_y;
volatile uint8_t __at(0xc541) look_light;
static void relight(void){
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM_MBC5(TAIL_BANK(253));
    if(++look_light>*(const uint8_t *)0x6c00)look_light=0;
    uint16_t source=0x4000u+((uint16_t)chapter<<11)+1506u;
    if(look_light==1){
        SWITCH_ROM_MBC5(TAIL_BANK(255));
        source+=2048u;
    }else if(look_light==2)source+=306u;
    vsync();
    set_bkg_palette(0,7,(const palette_color_t *)source);
    SWITCH_ROM_MBC5(saved);
}

static void panorama(void) {
    uint8_t save_grade=grade,angle=bearing,keys,spin=0,tap=0;
    look_light=night_run;
    grade=4;ready=0;
    look_x=48;look_y=32;
    /* Begin on the inactive page, then settle on the current compass. */
    if(!display_page) angle=(angle+UPPER_STEP)&127;
    for (;;) {
        upload(angle);drain();
        /* Do the banked work after the terrain copy. Read direction
         * buttons as soon as the new camera becomes visible. */
        music();
        vsync();
        lookout=angle+1;
        LCDC_REG=LCDCF_ON|LCDCF_BGON|(display_page?LCDCF_BG9C00:0);
        for (;;) {
            SCX_REG=look_x;SCY_REG=32+look_y;
            keys=joypad();
            if(keys&(J_START|J_B))goto resume;
            if((keys&~prev)&J_A)spin^=1;
            if(keys&J_SELECT){
                if(!(prev&J_SELECT))tap=1;
                if(keys&15)tap=0;
            }else if(tap){
                tap=0;
                relight();
            }
            prev=keys;
            if(keys&J_UP){if(look_y)--look_y;}
            else if((keys&J_DOWN)&&look_y<80)++look_y;
            if(keys&J_SELECT){
                if(keys&J_LEFT){if(look_x)--look_x;}
                else if((keys&J_RIGHT)&&look_x<96)++look_x;
            }else if(keys&(J_LEFT|J_RIGHT)){
                spin=0;
                angle=(angle+(keys&J_LEFT?128-UPPER_STEP:UPPER_STEP))&127;
                break;
            }else if(spin){
                angle=(angle+UPPER_STEP)&127;
                break;
            }
            music();vsync();
        }
    }
resume:
    prev=keys;
    if(!display_page){
        upload((angle+UPPER_STEP)&127);drain();
        vsync();
        LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG9C00;
    }
    grade=save_grade;
    upload(bearing);drain();
    if(look_light!=night_run){
        vsync();
        set_bkg_palette(0,7,INKS);
    }
    last_frame=sys_time;
    lookout=0;
    if(keys&J_START)scene=PLAY;
}

/* Shared sprite and font encoder, run once before the display turns on. */
static const palette_color_t objects[] = {
    RGB(0,0,0), RGB(3,3,6), RGB(31,31,25),
    RGB(30,9,7),
    RGB(0,0,0), RGB(5,3,5), RGB(31,31,26), RGB(31,22,0),
    RGB(0,0,0), RGB(3,2,6), RGB(25,23,25), RGB(16,15,19),
    RGB(0,0,0), RGB(3,2,6), RGB(31,31,22), RGB(12,27,31)
};
/* Generate three scales on boot. Each 16x16 pair stays centered at the
 * same foot position. 255 is transparent padding in the sample maps. */
static const uint8_t sample[][16]={
    {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},
    {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},
    {255,0,1,2,4,5,6,7,8,9,10,12,13,14,15,255},
    {255,255,0,1,2,4,5,6,7,8,9,10,12,13,14,15},
    {255,255,0,2,3,4,6,7,8,10,11,12,14,15,255,255},
    {255,255,255,255,0,2,3,4,6,7,8,10,11,12,14,15},
    {0,1,2,3,4,5,6,7},
    {0,1,2,3,4,5,6,7},
    {0,1,2,4,5,6,7,255},
    {255,0,1,2,4,5,6,7},
    {255,0,2,3,4,6,7,255},
    {255,255,0,2,3,4,6,7},
};
static void pattern(uint8_t id,const char *art,uint8_t offset,uint8_t stride,uint8_t walk,uint8_t map) {
    uint8_t x,y,lo,hi,c;
    uint8_t *out=(uint8_t *)0x8000 + (uint16_t)id*16;
    const uint8_t *xs=sample[map]+offset;
    const uint8_t *ys=sample[map+1];
    for (y=0;y<16;++y) {
        lo=hi=0;
        if (y<stride && ys[y]!=255) {
            const char *p=art+(uint16_t)ys[y]*stride;
            for (x=0;x<8;++x) {
                int8_t u=xs[x];
                if (walk && ys[y]>=14 && u>=0) u+=(offset? -1:1);
                c=(u<0 || (uint8_t)u>=stride) ? '.' : p[u];
                lo=(lo<<1) | (c=='o' || c=='x');
                hi=(hi<<1) | (c=='+' || c=='x');
            }
        }
        *out++=lo; *out++=hi;
    }
}

static void tiles(void) {
    uint8_t i,y,base,map;
    const char *hero_art=custom_art[29]?(const char *)custom_art+29:avatars[HERO];
    const char *token_art=custom_art[285]?(const char *)custom_art+285:tokens[ITEM];
    const char *gate=SPACE_THEME?lander_art:exit_art;
    static const palette_color_t accent[] = {RGB(30,9,7),RGB(13,9,25),RGB(5,19,24),RGB(31,20,4)};
    VBK_REG=0;
    for(base=0,map=0;base<42;base+=14,map+=2){
        pattern(base+STAND,hero_art,0,16,0,map);
        pattern(base+STAND+2,hero_art,8,16,0,map);
        pattern(base+STRIDE,hero_art,0,16,1,map);
        pattern(base+STRIDE+2,hero_art,8,16,1,map);
        pattern(base+TOKEN,token_art,0,8,0,map+6);
        pattern(base+PORTAL,gate,0,16,0,map);
        pattern(base+PORTAL+2,gate,8,16,0,map);
    }
    /* Truncate four or six rows when a landmark covers the feet.
     * The floating token is four pixels above the ground. */
    for(i=0;i<42;i+=2) {
        uint8_t *src=(uint8_t *)0x8000 + (uint16_t)i*16;
        uint8_t cut=(i%14==TOKEN) ? 16:24;
        memcpy(src+42*16,src,cut);
        memset(src+42*16+cut,0,32-cut);
        memcpy(src+84*16,src,cut-4);
        memset(src+84*16+cut-4,0,36-cut);
    }
    pattern(MARK,pointer_art,0,8,0,6);
    if (SPACE_THEME) {
        VBK_REG=1;
        pattern(0,capsule_art,0,16,0,0);
        pattern(2,capsule_art,8,16,0,0);
        pattern(4,pulse_art,0,8,0,6);
        VBK_REG=0;
    }
#ifdef TT_CAMERA
    VBK_REG=1;
    const char *flying=custom_art[349]?(const char *)custom_art+349:wing_art;
    pattern(6,flying,0,16,0,0);
    pattern(8,flying,8,16,0,0);
    pattern(10,shadow_art,0,8,0,6);
    VBK_REG=0;
    set_sprite_palette(5,1,wing_colors);
#endif
    /* The background font has only 32 slots. Keep ten countdown
     * digits in spare sprite tiles in VRAM bank 1. */
    VBK_REG=1;
    for(i=0;i<10;++i) {
        uint8_t *dst=(uint8_t *)0x80c0+(uint16_t)i*32;
        for(y=0;y<7;++y) {
            uint8_t mask=alphabet[i?26+i:36][y]<<2;
            *dst++=mask;
            *dst++=mask;
        }
        memset(dst,0,18);
    }
    VBK_REG=0;
    set_sprite_palette_entry(6,3,RGB(31,12,8));
    set_sprite_palette(0,4,objects);
    set_sprite_palette_entry(0,3,accent[HERO]);
    if (SPACE_THEME) {
        set_sprite_palette(4,1,objects);
        set_sprite_palette_entry(4,3,RGB(31,12,6));
    }
    for (i=0;i<32;++i) {
        /* Signed BG indices 112..127 map to 9700..97ff in each
         * VRAM bank. */
        uint8_t *dst=(uint8_t *)0x9700+(i&15)*16;
        VBK_REG=(i>=16);
        for (y=0;y<7;++y) {
            uint8_t mask=alphabet[i][y]<<2;
            *dst++=mask;
            *dst++=(y==6 || (i>=27 && y>=4))?mask:0;
        }
        *dst++=0; *dst=0;
    }
    VBK_REG=0;
}


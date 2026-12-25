/* On the title screen page 1 borrows the center of page 0's landscape.
 * Its own tiles can therefore hold an oversized custom masthead until
 * the first turn. Rendering one scanline at a time costs 160 bytes. */
static uint8_t glyph(char ch) {
    if (ch==' ') return 0;
    if (ch>='A') return ch-'A'+1;
    return ch=='0' ? 36 : ch-'1'+27;
}

/* A classic cartridge draws everything in cover(). On camera cartridges
 * the director draws the masthead using its own copy of the sprite font.
 * Return to the view bank before reading the landscape map below. */
#if defined(TT_CAMERA) && !defined(TT_TITLE_DRIVER)
void masthead(const char *text) BANKED;
static void cover(void) {
    uint8_t x,y,i;
    const uint8_t *map=(const uint8_t *)(0x4f00+view_offset);
    uint8_t *dst;
    uint8_t *row=(uint8_t *)0xdb00;
    masthead(title);
#else
static uint8_t __at(0xc600) strip[160];
#ifdef TT_TITLE_DRIVER
static const char *label;
#else
#define label title
#endif
static void letters(uint8_t y,uint8_t count,uint8_t width,uint8_t shade,uint8_t offset) {
    uint8_t i,j,x;
    if (y>=14) return;
    x=(160-count*width+2)/2 + offset;
    for (i=0;i<count;++i) {
        uint8_t row=alphabet[glyph(label[i])][y>>1];
        for (j=0;j<5;++j) {
            if (row&16) {
                uint8_t at=x+(width==12 ? j*2 : (j*3)>>1);
                strip[at]=shade;
                strip[at+1]=shade;
            }
            row<<=1;
        }
        x+=width;
    }
}
#ifdef TT_TITLE_DRIVER
void masthead(const char *text) BANKED {
    label=text;
#else
static void cover(void) {
#endif
    uint8_t x,y,i;
    uint8_t count=strlen(label);
#ifndef TT_TITLE_DRIVER
    const uint8_t *map=(const uint8_t *)(0x4f00+view_offset);
    uint8_t *dst;
#endif
    uint8_t *row=(uint8_t *)0xdb00;
    VBK_REG=1;
    for (y=0;y<32;++y) {
        uint8_t *tile=row+(y&7)*2;
        memset(strip,0,160);
        if (y==3 || y==26) {
            for (i=4;i<156;i+=8) strip[i]=strip[i+1]=3;
        }
        if (y>=29) memset(strip,y==29 ? 3:y==30 ? 1:2,160);
#ifdef TT_TITLE_DRIVER
        /* Skip blank rows to keep title swaps within their frame budget. */
        if (y>=7 && y<=21)
#endif
        {
            letters(y-8,count,count<=13?12:9,3,1);
            letters(y-7,count,count<=13?12:9,y<11?1:2,0);
        }
        for (x=0;x<160;x+=8) {
            uint8_t lo=0,hi=0;
            for (i=0;i<8;++i) {
                uint8_t c=strip[x+i];
                lo=(lo<<1)|(c&1);
                hi=(hi<<1)|(c>>1);
            }
            tile[0]=lo;tile[1]=hi;
            tile+=16;
        }
        if ((y&7)==7) set_data((uint8_t *)0x8800+(uint16_t)(y>>3)*320,row,320);
    }
#ifdef TT_TITLE_DRIVER
}
#else
#undef label
#endif
#endif
#ifndef TT_TITLE_DRIVER
    for (i=0;i<2;++i) {
        VBK_REG=i;
        dst=(uint8_t *)0x9c00;
        for (y=0;y<4;++y) {
            for (x=0;x<20;++x) row[x]=i ? 15:128+y*20+x;
            set_data(dst,row,20);
            dst+=32;
        }
        for (y=0;y<11;++y) {
#ifdef TT_CAMERA
            set_data(dst,map+32*(SPACE_THEME?3:(grade==8?6:8))+6+(uint16_t)y*32,20);
#else
            set_data(dst,map+32*(SPACE_THEME?3:8)+6+(uint16_t)y*32,20);
#endif
            dst+=32;
        }
        map+=896;
    }
    VBK_REG=0;
}
#endif

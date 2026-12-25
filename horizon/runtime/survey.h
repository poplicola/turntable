/* The first 20 patterns of the inactive page are overwritten in full on
 * any subsequent projection change. Leave the active landscape, shared
 * dictionary and both banks of HUD lettering intact. */
#include "mapicons.h"
static void map_text(uint8_t *row,uint8_t *attrs,const char *s) {
    uint8_t x=14;
    while (*s && x<20) {
        uint8_t n=*s==' '?0:*s-'A'+1;
        row[x]=112+(n&15);
        attrs[x++]=n>=16?15:7;
        ++s;
    }
}
static uint8_t marker;
static uint8_t map_icon(uint8_t n) {
    uint8_t h=heights[n];
    if (n==marker) return 13;
    if (n==EXIT_CELL) return 9;
    for (uint8_t k=0;k<ITEM_COUNT;k++) if (items[k]==n && !(collected&(1<<k))) {
        if (IS_STORM) return k==total?14:8;
        return k==next_goal?7:8;
    }
    if (config[1570+n]=='~' && h!=255) return 0;
    if (TRIP && (n==NEAR_STOP || n==FAR_STOP)) return 15;
    if (ghost==n) return 17;
    if (h==255) {
        switch(config[1570+n]) {
        case '^':return 4;
        case 'H':case 'T':return 5;
        case '#':return 6;
        default:return ((n*11u)&7)==1?1:0;
        }
    }
    if (!IS_STORM && h>=4 && h<8) return h-4==(bearing>>5)?19:12;
    if (h>=8) return 11;
    return config[1570+n]=='='?3:2;
}
static void local_map(uint8_t page) {
    static const int8_t dx[]={1,-15,-1,15},dy[]={15,1,-15,-1};
    static const uint8_t corner[]={16,196,208,28};
    uint8_t q=bearing>>5;
    uint8_t base=corner[q];
    uint8_t *dest=(uint8_t *)(page?0x9c00:0x9800);
    uint8_t buf[20],attrs[20],fill=page?15:7;
    marker=cell;
    if (marker<15) marker+=15;
    else if (marker>=210) marker-=15;
    if (marker%15==0) marker++;
    else if (marker%15==14) marker--;
    VBK_REG=page;
    set_data((uint8_t *)0x8800,pins,sizeof pins);
    for (uint8_t y=0;y<14;y++) {
        uint8_t at=base;
        memset(attrs,fill,20);
        memset(buf,128,20);
        if (y<13) for (uint8_t x=0;x<13;x++) {
            buf[x]=128+map_icon(at);
            at+=dx[q];
        }
        base+=dy[q];
        switch(y) {
        case 0:map_text(buf,attrs,"MAP");break;
        case 2:buf[13]=141;map_text(buf,attrs," YOU");break;
        case 4:buf[13]=128+(IS_STORM?14:7);map_text(buf,attrs," NEXT");break;
        case 6:buf[13]=137;map_text(buf,attrs," GATE");break;
        case 8:
            if (gates && !IS_STORM) {buf[13]=140;map_text(buf,attrs," SHUT");}
            else if (ghost) {buf[13]=145;map_text(buf,attrs," GHOST");}
            else {buf[13]=131;map_text(buf,attrs," PATH");}
            break;
        case 10:
            if (TRIP){buf[13]=143;map_text(buf,attrs," LIFT");}
            else if (IS_STORM){buf[13]=136;map_text(buf,attrs," LATER");}
            break;
        case 12:map_text(buf,attrs,q==0?"UP N":q==1?"UP W":q==2?"UP S":"UP E");break;
        }
        VBK_REG=1;set_tiles(0,4+y,20,1,dest,attrs);
        VBK_REG=0;set_tiles(0,4+y,20,1,dest,buf);
    }
}

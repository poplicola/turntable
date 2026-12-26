/* Pocket dioramas. No runtime arithmetic for the view transforms. */
#include "arc.h"
#define LCDMODE (LCDCF_ON|LCDCF_BGON|LCDCF_OBJ16|LCDCF_OBJON)
#define SLOT(p) ((p)<<1)
static uint8_t ns,oldns,keys,prev,cmd,fx,captive,queued,modifier;
static uint8_t panning,who,from,oldbox,newbox,power_dir,power_left;
static const int8_t dx[]={0,1,0,-1,1,1,-1,-1};
static const int8_t dz[]={-1,0,1,0,-1,1,1,-1};
static const uint8_t headings[]={0,4,1,5,2,6,3,7};
static void transfer(uint16_t src,uint16_t dst,uint8_t n,uint8_t hdma){
    HDMA1_REG=src>>8; HDMA2_REG=src;
    HDMA3_REG=(dst>>8)&31;HDMA4_REG=dst;
    if(hdma){
        while(LY_REG>=144 || !(STAT_REG&3)){}
        HDMA5_REG=0x80|(n-1);
        while(!(HDMA5_REG&128)){}
    }else HDMA5_REG=n-1;
}
static uint8_t near_cell(uint8_t p,uint8_t d){
    uint8_t x=p%7+dx[d],z=p/7+dz[d];
    if(x>6 || z>6)return BAD;
    return x+7*z;
}
static uint8_t height(uint8_t p){
    uint8_t v=TERRAIN(p);return v>2?0:v;
}
static uint8_t walk(uint8_t p,uint8_t d){
    uint8_t q=near_cell(p,d);
    if(q==BAD || TERRAIN(q)>=BLOCK)return BAD;
    uint8_t h=height(q),l=height(p);
    return h>l+1 || l>h+1 ? BAD:q;
}
static uint8_t diff(uint8_t a,uint8_t b){return a>b?a-b:b-a;}
static uint8_t distance(uint8_t a,uint8_t b){return diff(a%7,b%7)+diff(a/7,b/7);}
static uint8_t present(uint8_t p){
    for(uint8_t i=0;i<COUNT;i++)if(g.actors[i]==p && g.life[i])return i;
    return BAD;
}
static void signal(uint8_t message,uint8_t sound){
    g.notice=message;g.cool=50;g.dirty=1;fx=sound;
}
static void show(uint8_t screen){
    g.frame=0;g.state=screen;g.dirty=1;g.notice=0;g.cool=0;
}
static void reject(void){signal(1,BUMP);}
/* Two slots per stage. Match all the placement and terrain bytes.
 * A music or title edit is safe. Moving one piece retires that record. */
static uint8_t valid_mark(volatile uint8_t *slot,const uint8_t *spec){
    if(slot[0]!=0xb3 || slot[1]!=0x71 || (slot[2]^slot[3])!=255 ||
       !slot[2] || (slot[2]>spec[4] && slot[2]!=ASSISTED))return 0;
    for(uint8_t i=0;i<74;i++)if(slot[4+i]!=spec[i])return 0;
    return 1;
}
static uint8_t mark(uint8_t stage,const uint8_t *spec){
    volatile uint8_t *slot=(volatile uint8_t*)(0xa000+((uint16_t)stage<<8));
    if(!valid_mark(slot,spec))slot+=128;
    return valid_mark(slot,spec)?slot[2]:0;
}
static void record(uint8_t score){
    volatile uint8_t *slot=(volatile uint8_t*)(0xa000+((uint16_t)g.stage<<8));
    ENABLE_RAM_MBC5;
    SWITCH_RAM_MBC5(0);
    uint8_t first=valid_mark(slot,DATA)?128:0;
    for(uint8_t j=0;j<2;j++){
        volatile uint8_t *s=slot+(first^(j<<7));
        s[0]=0;
        if(!score)continue;
        s[1]=0x71;s[2]=score;s[3]=~score;
        for(uint8_t i=0;i<74;i++)s[4+i]=DATA[i];
        s[0]=0xb3;
    }
    DISABLE_RAM_MBC5;
    g.best=score;
}
static void finish_move(void){
    if(g.state!=PLAY)return;
    if((g.mode==SLIDE && g.items==COUNT) ||
       (g.mode!=SLIDE && g.cell==EXIT && (g.mode==GOLF || g.items==COUNT))){
        uint8_t score=g.helped?ASSISTED:g.used;
        if(!g.best || score<g.best)record(score);
        show(WON);
    }else if(g.used>=g.limit)show(LOST);
}
static void glide(uint8_t q,uint8_t ticks){
    from=g.cell;g.cell=q;g.anim=g.slide=ticks;
}
/* Preview and strike use the same rolling rules. */
static uint8_t travel(uint8_t p,uint8_t d,uint8_t *left){
    uint8_t q=near_cell(p,d);
    if(q==BAD || TERRAIN(q)>=BLOCK)return BAD;
    int8_t slope=height(q)-height(p);
    if(slope>1 || *left<1+slope)return BAD;
    *left-=1+slope;
    if(q==EXIT && *left<=1)*left=0;
    return q;
}
static void putt(void){
    uint8_t q=travel(g.cell,power_dir,&power_left);
    if(q==BAD){power_left=0;fx=BUMP;return;}
    glide(q,10);
}
static uint8_t guided(uint8_t action){
    if(!g.coach || action==HINT){g.notice=0;return 1;}
    signal(9,BUMP);
    return 0;
}
static void swing(uint8_t cmd){
    g.notice=0;
    if(cmd&J_A){
        power_dir=headings[(g.aim-(g.angle>>3))&7];power_left=g.force;
        if(!guided(power_dir|(g.force<<3)))return;
        putt();
        if(!g.anim){reject();return;}
        if((power_dir|(g.force<<3))!=HINT)g.detour=1;
        ++g.used;fx=SMASH;

    }else{
        fx=TINK;
        if(cmd&J_LEFT)g.aim=(g.aim-1)&7;
        if(cmd&J_RIGHT)g.aim=(g.aim+1)&7;
        if(cmd&J_UP && g.force<6)++g.force;
        if(cmd&J_DOWN && g.force>1)--g.force;
    }
    g.dirty=1;
}
static void fight(uint8_t p,uint8_t q,uint8_t action){
    uint8_t i;
    if(action==4){
        for(i=0;i<COUNT;i++)if(g.life[i] && distance(p,g.actors[i])==1){
            if(!--g.life[i])++g.items;
            signal(6,STRIKE);break;
        }
        if(i==COUNT){signal(5,BUMP);return;}
    }else if(action==5){
        if(!g.potion || g.hp==3){reject();return;}
        g.potion=0;g.hp=3;signal(4,REWARD);
    }else if(present(q)!=BAD){reject();return;}
    for(i=0;i<COUNT;i++)if(g.life[i]){
        uint8_t a=g.actors[i],dist=distance(a,q);
        if(g.phase){
            if(dist==1 && g.hp){--g.hp;signal(6,OUCH);}
        }else if(dist>1){
            for(uint8_t d=0;d!=4;d++){
                uint8_t b=walk(a,d);
                if(b!=BAD && distance(b,q)<dist && present(b)==BAD){g.actors[i]=b;break;}
            }
        }
    }
    g.phase^=1;
    ++g.used;
    if(!g.hp){show(LOST);return;}
    glide(q,8);
}
static uint8_t pad_at(uint8_t p){
    for(uint8_t i=0;i<COUNT;i++)if(TOKEN(3+i)==p)return 1;
    return 0;
}
static void act(uint8_t action){
    uint8_t p=g.cell,q=p;
    g.notice=0;g.dirty=1;fx=WALK;
    who=BAD;
    if(action<4){
        q=g.mode==FLIGHT?near_cell(p,action):walk(p,action);
        if(q==BAD){reject();return;}
    }
    if(g.mode==TACTICS){fight(p,q,action);return;}
    if(g.mode==FLIGHT){
        uint8_t high=g.phase^(action==4);
        if(!high && (TERRAIN(q)==2 || TERRAIN(q)==BLOCK)){signal(7,BUMP);return;}
        if(action==4)fx=high?RISE:DIVE;
        g.phase=high;
        if(g.items<COUNT && q==TOKEN(2*g.items) && high==TOKEN(2*g.items+1)){
            ++g.items;signal(3,REWARD);
        }
    }else if(g.mode==VAULT){
        uint8_t next=(g.phase+1)&3;
        for(uint8_t i=0;i<GUARDS;i++){
            uint8_t after=PATROL(i,next);
            if(q==after || (q==PATROL(i,g.phase) && p==after)){
                show(LOST);g.notice=8;return;
            }
        }
        g.phase=next;
        for(uint8_t i=0;i<COUNT;i++)if(TOKEN(i)==q && !(captive&(1<<i))){
            ++g.items;captive|=1<<i;signal(2,REWARD);
        }
    }else if(g.mode==SLIDE){
        uint8_t i=present(q);
        if(i!=BAD){
            uint8_t dest=walk(q,action);
            if(dest==BAD || present(dest)!=BAD){reject();return;}
            while(TERRAIN(dest)==ICE && !pad_at(dest)){
                uint8_t further=walk(dest,action);
                if(further==BAD || present(further)!=BAD)break;
                dest=further;
            }
            oldbox=q;newbox=dest;who=i;
            g.actors[i]=dest;
            if(pad_at(q))--g.items;
            if(pad_at(dest)){++g.items;fx=REWARD;}
            else fx=SMASH;
        }
    }
    ++g.used;
    glide(q,who==BAD?8:16);
}
static uint8_t interpolate(uint8_t a,uint8_t b){
    if(!g.anim)return b;
    return ((uint16_t)a*g.anim+(uint16_t)b*(g.slide-g.anim))/g.slide;
}
static void at(uint8_t x,uint8_t y,uint8_t tile,uint8_t attr){
    set_sprite_tile(ns,tile*2);
    set_sprite_prop(ns,attr);
    move_sprite(ns,x+4,y);++ns;
}
static void marker(uint8_t p,uint8_t tile,uint8_t pal,uint8_t lift){
    at(XY[SLOT(p)],XY[SLOT(p)+1]+3-lift,tile,pal);
}
static const int8_t pointer_x[]={0,8,11,8,0,-8,-11,-8};
static const int8_t pointer_y[]={-10,-7,0,7,10,7,0,-7};
static const uint8_t symbols[]={0,5,7,9,13};
static void actors(void){
    uint8_t p=g.cell,x=XY[SLOT(p)],y=XY[SLOT(p)+1]+3;
    uint8_t bob=g.state==PLAY?(g.frame>>4)&1:0;
    ns=0;
    if(g.anim){x=interpolate(XY[SLOT(from)],x);y=interpolate(XY[SLOT(from)+1]+3,y);}
    if(g.mode==GOLF){
        if(g.anim){
            at(x,y,16,7);
            y-=((10-g.anim)*g.anim)>>2;
        }else{
            uint8_t n=g.aim;
            uint8_t d=headings[(n-(g.angle>>3))&7],left=g.force,last=p;
            if(!panning && g.state==PLAY)while(left){
                uint8_t q=travel(last,d,&left);
                if(q==BAD)break;
                if(last!=p)marker(last,23,4,1);
                last=q;
            }
            if(last!=p)marker(last,12,6,1);
            uint8_t tile=n&1?15:n&2?21:14;
            at(x+pointer_x[n],y+pointer_y[n]+1+(n>=3 && n<=5?9:0),tile,1|(n>=5?S_FLIPX:0)|(n>=3 && n<=5?S_FLIPY:0));
        }
        at(x,y,5,4);
    }else{
        if(g.mode==FLIGHT){
            at(x,y,16,7);y-=g.phase?11:4;y-=bob;
        }
        at(x,y,symbols[g.mode]+(g.mode==VAULT && g.anim>3),g.mode==FLIGHT && g.phase?1:0);
    }
    if(g.mode!=SLIDE)marker(EXIT,g.mode==GOLF?6:3,g.mode==GOLF?0:g.items==COUNT?6:2,0);
    if(g.mode==VAULT){
        for(uint8_t i=0;i<COUNT;i++)if(!(captive&(1<<i)))marker(TOKEN(i),2,1,bob);
        for(uint8_t i=0;i<GUARDS;i++){
            marker(PATROL(i,g.phase),4,3,bob);
            if(g.state==PLAY)marker(PATROL(i,(g.phase+1)&3),17,3,0);
        }
    }else if(g.mode==TACTICS){
        for(uint8_t i=0;i<COUNT;i++)if(g.life[i]){
            uint8_t a=g.actors[i];marker(a,10,g.life[i]==2?3:1,0);
            if(g.phase && distance(a,p)==1)marker(a,17,1,12);
        }
    }else if(g.mode==SLIDE){
        for(uint8_t i=0;i<COUNT;i++){
            uint8_t a=g.actors[i];
            if(i==who && g.anim){
                at(interpolate(XY[oldbox*2],XY[newbox*2]),interpolate(XY[oldbox*2+1],XY[newbox*2+1])+3,11,5);
            }else marker(a,pad_at(a)?18:11,pad_at(a)?6:5,0);
            marker(TOKEN(i+3),12,1,0);
        }
    }else if(g.mode==FLIGHT && g.items<COUNT){
        uint8_t n=2*g.items;
        marker(TOKEN(n),8,TOKEN(n+1)==g.phase?6:1,TOKEN(n+1)?10:3);
        marker(TOKEN(n),12,4,0);
    }
    for(uint8_t j=ns;j<oldns;j++)hide_sprite(j);
    oldns=ns;
}
static uint16_t source(void){
    SWITCH_ROM_MBC5(4+16*g.stage+(g.angle>>2));
    return 0x4000+((uint16_t)(g.angle&3)<<12);
}
static void draw_map(void){
    uint16_t src=source();
    uint8_t page=g.angle&1;
    uint16_t map=page?0x9c00:0x9800;
    uint8_t blocks=*((const uint8_t*)(src+4094));
    /* Expand the two visible 20 x 14 maps into their 32-wide
     * hardware rows while the previous page remains visible. */
    uint8_t *target=(uint8_t*)0xc800;
    const uint8_t *packed=(const uint8_t*)(src+3424);
    for(uint8_t i=0;i<28;i++){
        memcpy(target,packed,20);target+=32;packed+=20;
    }
    memcpy(XY,packed,98);
    /* Stage both map planes before the transfer frame starts.
     * Moving 28 memcpy calls out of HBlank's tail keeps the OAM
     * and background swaps on the same VBlank at peak tile load. */
    if(panning)vsync();
    VBK_REG=page;
    transfer(src,0x8800,96,0);
    if(blocks>96)transfer(src+1536,0x8e00,blocks-96,panning);
    actors();
    if(panning)vsync();
    VBK_REG=0;transfer(0xc800,map,28,0);
    VBK_REG=1;transfer(0xc9c0,map,28,0);VBK_REG=0;
    if(panning)LCDC_REG=LCDMODE|(page?LCDCF_BG9C00:0);
}
static void labels(void){
    transfer(0xc700,0x99c0,8,0);transfer(0xc700,0x9dc0,8,0);
}
static void load(uint8_t screen){
    if(LCDC_REG&128)DISPLAY_OFF;
    SWITCH_ROM_MBC5(2);
    g.stage_count=*((uint8_t*)0x4000);
    memcpy(DATA,(void*)(0x4100+((uint16_t)g.stage<<8)),256);
    set_bkg_palette(0,8,(palette_color_t*)(0x5000+((uint16_t)g.stage<<6)));
    memcpy(PATH,(void*)(0x5c00+128u*g.stage),100);
    ENABLE_RAM_MBC5;SWITCH_RAM_MBC5(0);
    g.best=mark(g.stage,DATA);
    DISABLE_RAM_MBC5;
    g.detour=0;g.helped=g.coach=(screen==LESSON);if(g.coach)screen=PLAY;
    g.mode=FIELD(0);g.cell=START;g.limit=FIELD(4);g.hp=3;g.potion=1;
    queued=modifier=g.aim=g.anim=g.phase=g.used=g.angle=g.items=g.turning=panning=power_left=captive=0;
    who=BAD;g.force=2;
    for(uint8_t i=0;i<3;i++){g.actors[i]=TOKEN(i);g.life[i]=2;}
    SWITCH_ROM_MBC5(3);VBK_REG=1;transfer(0x4000+672u*g.stage,0x9560,42,0);VBK_REG=0;
    show(screen);select_track();draw_map();refresh_OAM();hud();labels();LCDC_REG=LCDMODE;
}
static void play(uint8_t edge){
    if(edge&J_START){show(PAUSE);return;}
    if(edge&J_SELECT){load(PLAY);return;}
    if((keys&J_B) && (edge&(J_LEFT|J_RIGHT))){
        panning=keys&J_RIGHT?1:255;g.turning=16;fx=TINK;return;
    }
    if(g.mode==GOLF){swing(edge);return;}
    uint8_t dir;
    if(edge&J_A && g.mode!=SLIDE)dir=(g.mode==TACTICS && (keys&J_B))?5:4;
    else if(edge&J_UP)dir=0;
    else if(edge&J_RIGHT)dir=1;
    else if(edge&J_DOWN)dir=2;
    else if(edge&J_LEFT)dir=3;
    else return;
    if(dir<4)dir=(dir-(g.angle>>4))&3;
    if(!guided(dir))return;
    uint8_t before=g.used,expected=HINT;
    act(dir);
    if(before!=g.used && dir!=expected)g.detour=1;
}
static void handle(uint8_t edge){
    g.frame=0;
    if(g.state==PICK){
        if(edge&(J_A|J_START)){show(PLAY);fx=VOICE_START;}
        else if(edge&J_B){g.stage=FIELD(3);load(TITLE);}
        else if((edge&J_SELECT) && g.best)show(CONFIRM);
        else if(edge&(J_LEFT|J_RIGHT)){
            if(edge&J_RIGHT)g.stage=GAME_END?FIELD(3):g.stage+1;
            else g.stage=FIELD(1)==1?FIELD(3)+FIELD(2)-1:g.stage-1;
            load(PICK);
        }
    }else if(g.state==CONFIRM){
        if(edge&J_B)show(PICK);
        else if(edge&J_START){record(0);show(PICK);}
    }else if(g.state==TITLE){
        if(edge&J_SELECT){
            SWITCH_ROM_MBC5(2);
            ENABLE_RAM_MBC5;SWITCH_RAM_MBC5(0);
            uint8_t end=g.stage+FIELD(2);
            while(g.stage<end && mark(g.stage,(const uint8_t*)(0x4100+((uint16_t)g.stage<<8))))++g.stage;
            DISABLE_RAM_MBC5;
            if(g.stage==end)g.stage=FIELD(3);
            load(PICK);return;
        }
        if(edge&J_B){panning=1;g.turning=16;fx=TINK;return;}
        if(edge&J_START){show(PLAY);fx=VOICE_START;}
        else if(edge&J_A)show(GUIDE);
        else if(edge&(J_LEFT|J_RIGHT)){
            g.stage=(edge&J_RIGHT)?g.stage+FIELD(2):g.stage?g.stage-1:g.stage_count-1;
            if(g.stage>=g.stage_count)g.stage=0;
            SWITCH_ROM_MBC5(2);
            g.stage=*((uint8_t*)(0x4103+((uint16_t)g.stage<<8)));
            load(TITLE);
        }
    }else if(g.state==GUIDE){
        if(edge&(J_START|J_A)){show(PLAY);fx=VOICE_START;}
        else if(edge&J_B)show(TITLE);
    }else if(g.state==PLAY)play(edge);
    else if(g.state==WON){
        if(edge&(J_A|J_START)){
            if(GAME_END){g.stage=FIELD(3);load(TITLE);}
            else{++g.stage;load(PLAY);}
        }
    }else if(g.state==LOST){
        if(edge&(J_START|J_A))load(PLAY);
        else if(edge&J_B){g.stage=FIELD(3);load(TITLE);}
    }else if(g.state==PAUSE){
        if(edge&J_START)show(PLAY);
        else if(edge&J_A){
            if(g.detour){load(LESSON);return;}
            g.coach^=1;g.helped=1;show(PLAY);
        }
        else if(edge&J_SELECT)load(PLAY);
        else if(edge&J_B){g.stage=FIELD(3);load(TITLE);}
    }
}
void main(void){
    cpu_fast();
    DISPLAY_OFF;
    SWITCH_ROM_MBC5(2);
    set_sprite_palette(0,8,(palette_color_t*)0x5400);
    VBK_REG=0;
    transfer(0x5500,0x8000,48,0);
    transfer(0x5900,0x9560,42,0);
    memset(LINE,7,128);
    VBK_REG=1;labels();VBK_REG=0;
    SCX_REG=SCY_REG=0;
    memset((void*)0xc500,0,48);
    load(TITLE);
    while(1){
        keys=joypad();cmd=keys&~prev;prev=keys;fx=0;++g.frame;
        /* A tap during motion belongs to the next settled position.
         * Remember the modifier that was down when it was pressed. */
        if((g.turning || g.anim) && (cmd&~J_B) && !(queued&(J_START|J_SELECT))){
            queued=cmd;modifier=keys&J_B;
        }
        if(g.turning){
            g.angle=(g.angle+panning)&63;
            audio(0);
            draw_map();
            if(!--g.turning){panning=0;if(g.coach)g.dirty=1;}
            continue;
        }
        if(g.cool && !--g.cool){g.notice=0;g.dirty=1;}
        if(g.anim){
            if(!--g.anim){
                if(power_left)putt();
                if(!g.anim)finish_move();
            }
        }else if(queued || cmd){
            if(queued && (g.state==PLAY || g.state==TITLE)){
                cmd=queued;keys=(keys&~J_B)|modifier;
            }
            queued=0;
            if(cmd)handle(cmd);
        }
        audio(fx);
        actors();
        if(g.dirty)hud();
        vsync();
        if(g.dirty){labels();g.dirty=0;}
    }
}

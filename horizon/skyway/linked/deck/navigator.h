static void button(U y, U a,U b,U n,const char *label);
/* The chart maps and markers occupy only BG rows 0..6 and OAM 0..15.
 * Changing a call never changes the serial IRQ or masks interrupts. */
volatile U chart_angle;
static U plot_last=255,plot_active,nav_turn,nav_step;
static const uint16_t now_color[]={5217,8429,9822,RGB(31,24,7)};
static const uint16_t next_color[]={5217,11524,24362,RGB(9,31,23)};
static void chart_mode(U enabled) {
    U i,map[140];
    plot_active=enabled;
    plot_last=255;
    if(enabled){
        set_bkg_palette(0,1,plot_pal+16);
        set_bkg_palette(1,1,next_color);
        set_bkg_palette(SUN,1,now_color);
        VBK_REG=1;fill_bkg_rect(0,0,20,7,0);VBK_REG=0;
        chart_angle=nav_turn=nav_step=0;
    }else{
        for(i=0;i<140;i++)map[i]=128+i;
        set_bkg_tiles(0,0,20,7,map);
        art();
        set_bkg_palette(SUN,1,sky_pal+4*SUN);
    }
}
/* Gold is the crossing to fly, green is the next one. The two extra
 * bends show the shape of the loop without adding imaginary gates. */
static void plot(U gate,U k) {
    U i,tile,pal,here,next,heading=k&(J_LEFT|J_RIGHT);
    U now=gate==13?0:gate;
    const U *p;
    if(heading!=nav_turn){nav_step=0;nav_turn=heading;}
    if(k&J_UP)chart_angle=0;
    else if(heading && !nav_step){
        chart_angle=(chart_angle+(heading&J_LEFT?63:1))&63;
        nav_step=4;
    }
    if(nav_step)--nav_step;
    if(plot_last!=chart_angle){
        plot_last=chart_angle;
        set_bkg_tiles(0,0,20,7,plot_maps+(uint16_t)plot_last*140u);
    }
    p=plot_xy+((uint16_t)plot_last<<5);
    here=plot_stops[now];next=plot_stops[now+1];
    for(i=0;i<16;i++){
        if(i==here){tile=3+((beat>>3)&1);pal=5;}
        else if(i==next){tile=5;pal=6;}
        else if(i==0){tile=6;pal=4;}
        else if(i==15){tile=7;pal=3;}
        else if(i==4 || i==6){tile=2;pal=4;}
        else if(i<here){tile=1;pal=4;}
        else{tile=0;pal=3;}
        set_sprite_tile(i,52+tile);
        set_sprite_prop(i,pal);
        move_sprite(i,p[0],p[1]);p+=2;
    }
}
static void callout(U y,U n,U color,const char *tag){
    row(color);
    line(1,tag);
    if(n<12){
        number(6,n+1);line(9,(const char *)plot_labels+11*n);

    }else if(n==12)line(9,"HOME");
    if(memcmp(prevB[y-7],paint,20))finish(y);
    else if(memcmp(prevA[y-7],readout,20)){
        memcpy(prevA[y-7],readout,20);
        call_dirty=1;
    }
}
static void navigate(U gate,U k,U flying){
    U n=gate==13?0:gate;
    if(gate==12){
        center(12,SUN,over>=8?"LIGHTS RESTORED":"TRY AGAIN");
        center(13,NAVY,"PILOT CHOOSES");
        center(14,NAVY,"");
        center(16,NAVY,"A   FLY AGAIN");
        center(17,DEEP,"B   CAMPAIGN");
        return;
    }else{
        callout(12,n,SUN,"NOW");
        callout(13,n+1,1,"NEXT");
    }
    center(14,NAVY,"CALL FROM CENTER");
    if(gate==13)center(16,NAVY,"LEFT / RIGHT TO TURN");
    else button(16,1,0,k,"LET GO AFTER TAP");
    center(17,DEEP,gate==13?"UP TO RESET MAP":flying?"HOLD START TO REST":"WAIT FOR PILOT");
}

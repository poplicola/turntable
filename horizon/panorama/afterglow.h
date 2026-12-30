/* The board tracks the switches still needed in addition to the visible
 * lamps. For each of these grids the cross masks form a basis, so the
 * remaining set is unique, even after a mistake or a reset. */
volatile U __at(0xc551) ending;
volatile U __at(0xc552) cursor;
volatile U __at(0xc553) moves;
volatile W __at(0xc554) lamps;
static W remaining;
static const W crosses[]={3,7,6, 7,11,13,14, 11,23,38,89,186,308,200,464,416};
static const W solutions[]={5,14,477};
static const W initial[]={2,7,393};
static const U starts[]={0,3,7}, counts[]={3,4,9};
static U grid,columns,count,hint,choice_delay;

static void art(U id){
    DISPLAY_OFF;LCDC_REG=0;
    memset(shadow_OAM,0,160);memset((void*)0xfe00,0,160);
    W offset=id>=6?0x1300:0;
    bank(levels[id>=6?id-5:id].native);
    VBK_REG=0;
    send((0x5100+offset),0x8800,120,0);send((0x5880+offset),0x8f80,120,0);
    memset((void*)0x9980,0,192);
    VBK_REG=1;
    send((0x6000+offset),0x9800,24,0);send((0x6200+offset),0x8000,32,0);
    memset((void*)0x9980,7,192);
    memset((void*)0x9980,6,32);
    memset((void*)0x99e0,6,32);
    VBK_REG=0;
    set_bkg_palette(0,8,(const uint16_t*)(0x6180+offset));
    set_sprite_palette(0,8,(const uint16_t*)(0x61c0+offset));
    scroll=SCX_REG=0;display=UPPER;LCDC_REG=UPPER;
    vsync();
}
static void reset_lights(void){
    if(EXTRA){lamps=quest.seed;remaining=quest.solution;moves=quest.limit;}
    else{lamps=initial[grid];remaining=solutions[grid];moves=7;}
    cursor=count>>1;hint=quest.hold=0;
}
static void begin_board(void){
    quest.hinted=0;grid=EXTRA?2:level-3;columns=grid==1?2:3;count=counts[grid];
    reset_lights();g.state=SEALS;art(EXTRA?5+quest.rule:level);
}
static U dawn(void){return choice && w.score>=30 && !help_used;}
static void story(void){
    if(g.state==OPEN){
        if(EXTRA){
            if((press&J_B) || (quest.stage>=5 && (press&(J_A|J_START)))){
                if(quest.stage<5)quest.stage++;
                enter(0,TITLE);
            }
            else if(press&(J_A|J_START)){quest.stage++;MAP_QUEST;quest_start();enter(quest.room,PLAY);}
            return;
        }
        if(press&(J_A|J_START)){w.prior=w.score;enter(level+1,PLAY);}
    }else if(g.state==CHOOSE){
        // Fifteen two-frame updates. Discard early taps and held inputs.
        if(choice_delay){--choice_delay;return;}
        if(press&(J_A|J_B)){
            ending=(press&J_B)?1:dawn()?2:0;
            if(w.score>w.best){w.best=quest.best=w.score;MAP_QUEST;quest_save();}
            g.state=ENDING;art(ending);chirp(0x94,0xd9);
        }
    }else if(g.state==ENDING){
        if(press&J_A)enter(0,TITLE);
    }else if(press&J_START)reset_lights();
    else if(moves){
        // A new, uninterrupted hold on this board. B carried in from a
        // stun, a reset, or moving the cursor must never spend the reward.
        if(keys!=J_B)quest.hold=0;
        else if(press&J_B)quest.hold=1;
        else if(quest.hold && quest.hold<=HINT_TICKS)++quest.hold;
        if(quest.hold==HINT_TICKS){
            // Once a repeated or stray move has spent the margin, a hint
            // starts a clean attempt instead of pointing into a dead end.
            if(grid==2){
                W mask=remaining;U needed=0;
                while(mask){needed+=mask&1;mask>>=1;}
                if(needed>moves)reset_lights();
            }
            quest.hinted=help_used=hint=1;
            cursor=0;
            while(!(remaining&(1u<<cursor)))cursor++;
        }else if(press&J_A){
            if(EXTRA){MAP_QUEST;lamps^=quest_flip(cursor);}
            else lamps^=crosses[starts[grid]+cursor];
            remaining^=1u<<cursor;
            hint=0;
            if(grid==2)--moves;
            if(!remaining){
                quest.award=choice && !quest.hinted && (EXTRA?quest.stage<5:grid!=2);
                if(EXTRA){MAP_QUEST;quest_finish();if(quest.finale)art(quest.finale);}
                choice_delay=15;g.state=!EXTRA && grid==2?CHOOSE:OPEN;chirp(0xa4,0xdf);
            }
            else chirp(0x73,(lamps&(1u<<cursor))?0xb0:0x40);
        }else if(press&15){
            hint=0;
            if((press&J_LEFT) && cursor%columns)cursor--;
            else if((press&J_RIGHT) && (cursor+1)%columns)cursor++;
            else if((press&J_UP) && cursor>=columns)cursor-=columns;
            else if((press&J_DOWN) && cursor+columns<count)cursor+=columns;
        }
    }
}
void line(U row,const char *s){
    U *p=panel+32*row+((20-strlen(s))>>1);
    while(*s)*p++=glyph(*s++);
}
static void show_panel(void){
    if(EXTRA){
        MAP_QUEST;
        if(g.state==SEALS)quest_board(moves,hint);
        else quest_result();
        return;
    }
    if(g.state==SEALS){
        if(grid==2){line(0,"LIGHT ALL  0 MOVES");panel[12]=glyph('0'+moves);}
        else line(0,"LIGHT EVERY LAMP");
        if(!moves){line(2,"The gate went dark");line(4,"Start  Retry");return;}
        line(1,hint?"@ Flip this lamp":"@ Flip lamp + sides");
        MAP_QUEST;hint_controls();
        if(choice){
            if(help_used)line(4,"First Sun locked");
            else if(grid==2 && w.score<30)line(4,"First Sun needs 30");
            else line(4,"Hint locks First Sun");
            if(grid<2)line(5,quest.hinted?"No bonus flash":"No hint: +1 flash");
            else if(help_used)line(5,"Hint used this run");
            else if(w.score>=30)line(5,"30+ and free moths");
        }else line(5,quest.hinted?"Hint used":"D-pad moves cursor");
    }else if(g.state==OPEN){
        line(0,"GATE OPEN");
        line(1,grid?"A pair of wings":"The shade stirs");
        line(2,grid?"inside the shade":"behind the glass");
        if(quest.award)line(3,"Next: 2 flashes");
        line(4,levels[level+1].name);line(5,"@ Enter");
    }else if(g.state==CHOOSE){
        line(0,"THE LAST GATE");line(1,"The shade waits");line(2,"among the moths");
        if(dawn())line(3,"Dawn is breaking");
        line(4,"@ Free the moths");line(5,"# Seal the gate");
    }else{
        if(ending==2){
            line(0,"FIRST SUN");line(1,"One last moth rises");line(2,"The shade has wings");
        }else if(ending==1){
            line(0,"MOON WARDEN");line(1,"The shade sleeps");line(2,"You keep the watch");
        }else{
            line(0,"OPEN SKY");line(1,"The moths fly free");line(2,"One shadow remains");
        }
        if(choice){line(3,"Pts 00/36  Best 00");tally(3,5,w.score);tally(3,17,w.best);}
        else line(3,"Quiet Trail");
        if(ending!=2)line(4,!choice?"Try Night Watch":dawn()?"Try freeing them":"Dawn 30 pt no hints");
        else if(w.score==36)line(4,"Perfect watch!");
        line(5,"@ Title");
    }
}
static void pair(U x,U y,U t,U p){
    icon(0,x,y,t,p);icon(0,x+8,y,t+2,p);
}
static void show_story(void){
    memset(panel,0,192);show_panel();
    memset(shadow_OAM,0,160);slot=0;
    if((EXTRA && g.state==OPEN && quest.finale) || g.state==ENDING){
        U y=28+((beat>>2)&3);
        if(!EXTRA || quest.finale!=9)pair(80,y+8,(beat&4)?8:12,2);
        if(EXTRA || ending!=1){
            pair(36,68-y,(beat&4)?12:8,2);
            pair(124,y+16,(beat&8)?8:12,2);
        }
    }else{
        U left=grid==1?60:40,x=left,y=grid==0?56:grid==1?40:28;
        W mask=1;
        for(U i=0;i<count;i++){
            U on=(lamps&mask)!=0;
            pair(x,y,on?4:0,on);
            if(g.state==SEALS && i==cursor){
                icon(0,x-10,y,66,3);icon(0,x+18,y,66,3|32);
            }
            mask<<=1;x+=40;
            if(x>120){x=left;y+=grid==1?32:28;}
        }
    }
    vsync();send((W)panel,0x9980,12,0);pending=joypad()&~keys;vsync();
}

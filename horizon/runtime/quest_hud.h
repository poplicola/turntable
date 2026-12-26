/* Message cards live in the normal four-row speech window. A choice
 * names its consequence and a second press confirms or goes back. */
static void say(uint8_t row, const char *s) {
    write_at(row,0,"                    ");
    center(row,s);
}
static void quest_card(void) {
    switch(q_page) {
    case OFFER_PIN:
        center(0,STOP.npc);
        write_at(1,1,"BRING");write_at(1,7,BOOK->stop[q_offer].gift);
        center(2,"FOR PERMANENT FLIGHT");
        center(3,"A GIVE    B KEEP");
        break;
    case GET_PIN:
        center(0,"WIND PIN FOUND");
        center(1,"B AND A TO FLY");
        center(2,"ON ALL DAY ISLANDS");
        center(3,"A TO PACK IT");
        break;
    case INTRODUCE:
        center(0,STOP.npc);
        center(1,BOOK->hook[0]);center(2,BOOK->hook[1]);
        center(3,"A TO MEET THE GUIDES");
        break;
    case CHOOSE:
        center(0,"PICK A GUIDE");
        write_at(1,2,"A");write_at(1,5,BOOK->partner[0]);
        write_at(2,2,"B");write_at(2,5,BOOK->partner[1]);
        center(3,"CHOOSE TO PREVIEW");
        break;
    case REVIEW: {
        char port[20]="TO ";
        strcpy(port+3,BOOK->stop[BOOK->order[q_pick-1][1]].place);
        center(0,BOOK->partner[q_pick-1]);
        center(1,q_pick==1?"MORE TIME TO REACT":"ONE BLOCK EACH ISLE");
        center(2,port);
        center(3,"A CHOOSE   B BACK");
        break;
    }
    case TALK:
        center(0,STOP.npc);
        center(1,STOP.talk[ALLY][0]);center(2,STOP.talk[ALLY][1]);
        center(3,"A TO CONTINUE");
        break;
    case TRADE:
        write_at(0,1,"TRADE");write_at(0,7,BOOK->stop[q_offer].gift);
        center(1,"FOR A WARD");
        center(2,"STOPS ONE HIT");
        center(3,"A TRADE     B KEEP");
        break;
    case SPOILS:
        write_at(0,1,"FOUND");write_at(0,7,STOP.gift);
        center(1,STOP.thanks[ALLY][0]);center(2,STOP.thanks[ALLY][1]);
        center(3,"A TO CONTINUE");
        break;
    case READY_FOE:
    case LOST_FOE:
        center(0,q_page==READY_FOE?(q_foe==1?"SAND CLAW":"DUSK MOTH"):"KNOCKED BACK");
        center(1,q_foe==1?"B BLOCK   A STRIKE":"UP DODGE    A STRIKE");
        if (q_shield) center(2,"GUIDE BLOCK READY");
        else if (LOG->wards) center(2,"WARD READY");
        else center(2,"WAIT FOR THE DIVE");
        center(3,q_page==READY_FOE?"A READY   B RETREAT":"A RETRY   B RETREAT");
        break;
    case WARN:
        center(0,q_foe==1?"CLAWS UP":"WINGS OPEN");
        center(2,"WAIT FOR THE DIVE");
        break;
    case STRIKE:
        center(0,q_foe==1?"CLAW DIVES":"MOTH DIVES");
        center(2,q_foe==1?"TAP B TO BLOCK":"TAP UP TO DODGE");
        break;
    case COUNTER:
        center(0,q_foe==1?"BLOCKED":"DODGED");
        center(2,"TAP A TO STRIKE");
        break;
    case DEFENDED:
        center(0,used_partner?"YOUR GUIDE BLOCKED":"WARD USED");
        center(1,"YOUR TURN");
        center(2,"TAP A TO STRIKE");
        center(3,"B TO RETREAT");
        break;
    case HIT_FOE:
        center(1,"DIRECT HIT");
        break;
    }
    if(q_page==STRIKE || q_page==COUNTER) {
        char time[]="OOOOOOO";
        time[1+(q_time>>4)]=0;
        center(3,time);
    }
}
/* The bag reuses the inactive map and existing 5x7 font. The tally and
 * destination stay in the window while you compare the two guides. */
static void bag_row(uint8_t page, uint8_t y, uint8_t tile) {
    uint8_t *dest=(uint8_t *)(page?0x9c00:0x9800);
    if(tile) {line[0][0]=line[0][19]=tile;attr[0][0]=attr[0][19]=page?15:7;}
    VBK_REG=1;set_tiles(0,y+4,20,1,dest,attr[0]);
    VBK_REG=0;set_tiles(0,y+4,20,1,dest,line[0]);
    write_at(0,0,"                    ");
}
static void quest_bag(uint8_t page) {
    char ward[]="WARDS 0";
    ward[6]='0'+LOG->wards;
    VBK_REG=page;set_data((uint8_t *)0x8800,pins,sizeof pins);VBK_REG=0;
    center(0,"TRAVEL BAG");bag_row(page,0,138);
    bag_row(page,1,0);
    if (LOG->path) {
        write_at(0,1,BOOK->partner[ALLY]);
        write_at(0,12,ward);
        bag_row(page,2,0);
        center(0,ALLY?(q_shield?"FREE BLOCK READY":"FREE BLOCK USED"):"LONGER TO BLOCK");
    } else {
        center(0,"MEET YOUR GUIDE");bag_row(page,2,0);
        center(0,BOOK->stop[0].npc);
    }
    bag_row(page,3,0);
    if (LOG->pin) center(0,"WIND PIN  B A FLY");
    else if (PIN_READY) {
        write_at(0,0,"RETURN TO");write_at(0,10,BOOK->stop[0].npc);
    }
    bag_row(page,4,0);
    center(0,"KEEPSAKES");bag_row(page,5,135);
    for(uint8_t i=0;i<5;i++) {
        uint8_t at=ROUTE[i];
        if (i<itinerary[9]) {
            char number[]="1";
            number[0]+=at;write_at(0,1,number);
            write_at(0,3,BOOK->stop[at].gift);
            if (LOG->traded&Q_BIT(at)) write_at(0,13,"TRADED");
            else if (Q_DONE(at)) write_at(0,13,"PACKED");
            else if (best==at) write_at(0,13,"NEXT");
            else write_at(0,13,"LOCKED");
        }
        bag_row(page,i+6,0);
    }
    bag_row(page,11,0);
    center(0,"DESTINATION");bag_row(page,12,137);
    center(0,BOOK->stop[best].place);bag_row(page,13,0);
    center(0,"LEFT OR RIGHT  MAP");
    center(1,"START OR B  RETURN");
    center(3,"SELECT  LEAVE ISLAND");
}
static void quest_cover(void) {
    if (Q_LOCK(chapter)) {
        center(0,"ROUTE LOCKED");
        center(1,BOOK->stop[best].place);
        center(2,"START TO GO THERE");
        center(3,"SELECT FOR MAP");
    } else if (collected) {
        center(0,"CHECKPOINT SAVED");
        if (IS_STORM) center(1,"B AND A TO LAUNCH");
        else center(1,"RESUME AT CAMP");
        center(2,"SELECT FOR MAP");
        start_prompt(3);
    } else {
        if (*PAGE(0)) speech(0,0);
        else {
            goal(0);
            center(1,IS_STORM?"B AND A TO LAUNCH":"FIND THE GUIDE");
        }
        if (PIN_READY && !chapter) center(2,"TRADE FOR A WIND PIN");
        else center(2,unlocked?"B NIGHT  SELECT MAP":"SELECT FOR MAP");
        start_prompt(3);
    }
}

/* Included by encounter.c. All interactions run before collecting an
 * item, and never steal A from a held guide or an authored radio prompt.
 * Return 1 to finish the stopped step, 2 to retreat to the last pickup. */
extern uint8_t hold_a,prev,pending;
int8_t q_dx,q_dy;
uint8_t q_ink;
static void pose_foe(void) {
    q_dx=16;q_dy=-10;q_ink=15;
    if(q_page==WARN) {
        q_dy=-18+(q_time>>2);
        q_dx=16+((q_time&2)?2:-2);
    } else if(q_page==STRIKE) {
        q_dx=6+q_time/8;
        q_dy=-6-q_time/8;
        q_ink=(q_time&4)?9:15;
    } else if(q_page==COUNTER || q_page==DEFENDED) {
        q_dx=13+((q_time>>3)&1);q_dy=-6;q_ink=9;
    } else if(q_page==HIT_FOE) {
        q_dx=40-q_time;q_dy=q_time-38;q_ink=(q_time&2)?15:9;
    }
    if(q_foe==2 && q_page>=WARN && (q_page<=COUNTER || q_page==DEFENDED)) q_dx=-q_dx;
}
static void page(uint8_t kind, uint8_t frames) {
    q_page=kind;q_time=frames;dirty=1;
}
static uint8_t can_offer(void) {
    for(uint8_t i=1;i<itinerary[9];i++) {
        if (ROUTE[i]!=chapter) continue;
        q_offer=ROUTE[i-1];
        return (Q_DONE(q_offer) && !(LOG->traded&Q_BIT(q_offer)));
    }
    return 0;
}
uint8_t quest_visit(uint8_t i) BANKED {
    if (q_pass) {q_pass=0;return 0;}
    if (!i) {
        if (!chapter && PIN_READY) {
            for(q_offer=1;q_offer<itinerary[9];q_offer++)
                if(Q_DONE(q_offer) && !(LOG->traded&Q_BIT(q_offer))) break;
            page(OFFER_PIN,0);
        } else if (!chapter) page(INTRODUCE,0);
        else page(TALK,0);
    } else if (i==1 && STOP.enemy) {
        q_foe=STOP.enemy;page(READY_FOE,0);pose_foe();
    } else return 0;
    pending=0;
    return 1;
}
static uint8_t take_hit(void) {
    used_partner=q_shield;
    if (q_shield) {q_shield=0;return 1;}
    if (!LOG->wards) return 0;
    --LOG->wards;
    return 1;
}
static void guard_failed(void) {
    if (take_hit()) {
        /* The shield buys an untimed counter. The enemy still occupies
         * the pickup until the player strikes it. A spent ward survives
         * retreat or power loss without saving on the enemy's tile. */
        page(DEFENDED,0);
        quest_save();
    } else page(LOST_FOE,0);
}
uint8_t quest_key(uint8_t press) BANKED {
    uint8_t done=0;
    if (q_time) --q_time;
    switch (q_page) {
    case OFFER_PIN:
        if (press&J_A) {
            LOG->traded|=Q_BIT(q_offer);
            LOG->pin=1;
            page(GET_PIN,0);
        } else if (press&J_B) page(INTRODUCE,0);
        break;
    case GET_PIN:
        if (press&(J_A|J_START)) done=1;
        break;
    case INTRODUCE:
        if (press&(J_A|J_START)) page(CHOOSE,0);
        break;
    case CHOOSE:
        if (press&(J_A|J_B)) {
            q_pick=press&J_A?1:2;
            page(REVIEW,0);
        }
        break;
    case REVIEW:
        if (press&J_B) page(CHOOSE,0);
        else if (press&J_A) {
            LOG->path=q_pick;
            q_shield=ALLY;
            page(TALK,0);
        }
        break;
    case TALK:
        if (press&(J_A|J_START)) {
            if (!(LOG->visited&Q_BIT(chapter)) && can_offer()) page(TRADE,0);
            else done=1;
        }
        break;
    case TRADE:
        if (press&(J_A|J_B)) {
            if (press&J_A) {
                LOG->traded|=Q_BIT(q_offer);
                ++LOG->wards;
            }
            done=1;
        }
        break;
    case DEFENDED:
        if (press&J_A) page(HIT_FOE,24);
        if (!(press&J_B)) break;
        /* Fall through for the same safe retreat as a missed dive. */
    case LOST_FOE:
    case READY_FOE:
        if (press&J_B) {
            page(0,0);q_foe=0;return 2;
        }
        if (press&(J_A|J_START)) page(WARN,40);
        break;
    case WARN:
        /* The tell cannot cost a hit. Wait for the lunge to defend.
         * Moths dive low. The claw changes sides before it strikes. */
        if (!q_time) page(STRIKE,ALLY?68:110);
        break;
    case STRIKE:
        if (!(q_time&15)) dirty=1;
        if (press&(q_foe==1?J_B:J_UP)) page(COUNTER,ALLY?64:100);
        else if (!q_time) guard_failed();
        break;
    case COUNTER:
        if (!(q_time&15)) dirty=1;
        if (press&J_A) page(HIT_FOE,24);
        else if (!q_time) guard_failed();
        break;
    case HIT_FOE:
        if (!q_time) done=1;
        break;
    case SPOILS:
        if(press&(J_A|J_START)) page(0,0);
        break;
    }
    if (q_foe) pose_foe();
    if (!done) return 0;
    if (!q_foe) LOG->visited|=Q_BIT(chapter);
    q_pass=1;q_foe=0;
    page(0,0);hold_a=prev&J_A;
    return 1;
}

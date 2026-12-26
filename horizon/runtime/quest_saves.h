/* Included by progress.c in the atlas bank. Two independently checked
 * records sit below the ordinary voyage slots. Treat an interrupted
 * update as the last complete checkpoint. The tag is always written last. */
#define SAVES ((volatile uint8_t *)0xbf00)
#define Q_TAG 0x9d
#define Q_BYTES (9+sizeof(QuestLog))
volatile uint8_t __at(0xc542) q_page;
volatile uint8_t __at(0xc543) q_time;
volatile uint8_t __at(0xc544) quest;
volatile uint8_t __at(0xc545) q_pick;
volatile uint8_t __at(0xc546) q_bag;
volatile uint8_t __at(0xc547) q_shield;
volatile uint8_t __at(0xc548) q_foe;
volatile uint8_t __at(0xc549) q_offer;
uint8_t q_pass,used_partner;
extern uint8_t launch_at,landing[225];
static void choose(void);
extern volatile uint8_t __at(0xc501) cell;
extern volatile uint8_t __at(0xc503) collected;
extern volatile uint8_t __at(0xc50c) carrying;
extern volatile uint8_t __at(0xc518) refuge;
extern uint8_t total;

static uint16_t check_log(const volatile uint8_t *p) {
    uint8_t a=0,b=0;
    for(uint8_t i=1;i<Q_BYTES;i++) {a+=p[i];b+=a;}
    return ((uint16_t)a<<8)|b;
}
static uint8_t valid_log(const volatile uint8_t *p) {
    if (p[0]!=Q_TAG || p[9]>2 || p[10]>=(1<<itinerary[9]) || (p[11]&~p[10])) return 0;
    for (uint8_t j=0;j<8;j++) if(p[j+1]!=version[j])return 0;
    return check_log(p)==(((uint16_t)p[Q_BYTES]<<8)|p[Q_BYTES+1]);
}
static void read_log(void) {
    const volatile uint8_t *p=SAVES;
    if (!valid_log(p)) p+=64;
    memset(LOG,0,sizeof(QuestLog));
    if (valid_log(p)) {
        for(uint8_t j=0;j<sizeof(QuestLog);j++) ((uint8_t *)LOG)[j]=p[j+9];
    }
    cleared=LOG->gifts;medals=LOG->stars;
}
static void write_log(void) {
    uint8_t first=valid_log(SAVES)?64:0;
    for(uint8_t i=0;i<128;i+=64) {
        volatile uint8_t *p=SAVES+(i^first);
        p[0]=0;
        for(uint8_t j=0;j<8;j++) p[j+1]=version[j];
        for(uint8_t j=0;j<sizeof(QuestLog);j++) p[j+9]=((uint8_t *)LOG)[j];
        uint16_t check=check_log(p);
        p[Q_BYTES]=check>>8;p[Q_BYTES+1]=check;
        p[0]=Q_TAG;
    }
}
void quest_save(void) BANKED {
    /* A boss perch can be water. Keep the last legal walking camp
     * when a ward is spent during a fight. Replays only change the bag. */
    if (!Q_DONE(chapter)) {
        Camp *c=&CAMP;
        if (!battle && !q_foe) {
            c->cell=cell;c->found=collected;c->cargo=carrying;
            c->steps=strides;c->turns=quarter_turns;c->medal=award;c->drift=buffeted;
        }
        c->blocked=ALLY && !q_shield;
    } else choose();
    ENABLE_RAM_MBC5; SWITCH_RAM_MBC5(0);
    write_log();
    DISABLE_RAM_MBC5;
}
void quest_land(void) BANKED {
    q_page=q_time=q_bag=q_pass=q_pick=q_foe=q_offer=0;
    if (!quest) return;
    q_shield=ALLY;
    if (LOG->pin && !IS_STORM) {
        launch_at=0;
        /* The ropeway crosses cells that are paths in the source map
         * but aren't legal landing places once the lift is installed. */
        if (TRIP) for (uint8_t i=0;i<225;i++) if(config[1570+i]=='~') landing[i]=0;
    }
    if (Q_DONE(chapter) || Q_LOCK(chapter)) return;
    Camp *c=&CAMP;
    if (!c->found || c->found>=(1<<ITEM_COUNT) || c->cell>=225) return;
    collected=c->found;carrying=c->cargo;
    if(c->blocked) q_shield=0;
    award=c->medal;quarter_turns=c->turns;strides=c->steps;buffeted=c->drift;
    for (uint8_t i=0;i<ITEM_COUNT;i++) if(collected&Q_BIT(i)) ++total;
    if (IS_STORM) {
        /* Start on the dock with the next hoop selected. A ring itself
         * may be over open water and isn't a legal on-foot checkpoint. */
        ring_pos=total==ITEM_COUNT?EXIT_CELL:items[total];
        altitude=total==ITEM_COUNT?0:config[1219+total];
    } else {
        cell=refuge=c->cell;
    }
    film_length=0;
}

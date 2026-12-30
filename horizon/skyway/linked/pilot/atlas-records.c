/* Optional Wind Atlas route records. Independent of the v2 campaign save.
 * Both records are committed last and boot never writes SRAM. */
#pragma bank 59
#include <gb/gb.h>
#include <stdint.h>

#define RECORD_SIZE 104u
#define RECORD_MAGIC 0x57u
#define RECORD_PRIMARY ((volatile uint8_t *)0xa100)
#define RECORD_BACKUP ((volatile uint8_t *)0xa200)
uint16_t __at(0xc580) atlas_best[32];
uint8_t __at(0xc5c0) atlas_flags[32];
uint8_t atlas_home,atlas_clears,atlas_clean;
static const uint8_t people[32]={2,0,0,3,0,0,4,0,0,3,3,0,0,0,0,4,0,4,0,0,4,0,0,4,4,0,0,5,0,2,0,0};
/* flags: bit0 cleared, bit1 clean flight, bit2 cache discovered. */

static uint8_t valid_record(volatile uint8_t *s){
    uint8_t a=0,b=0;
    if(s[0]!=RECORD_MAGIC || s[1]!=0x52 || s[2]!=1 || s[3]!=32 || s[6] || s[7])return 0;
    for(uint8_t i=1;i<RECORD_SIZE;i++){
        if(i==4 || i==5)continue;
        a+=s[i];b+=a;
    }
    if(a!=s[4] || b!=s[5])return 0;
    for(uint8_t i=72;i<RECORD_SIZE;i++)if(s[i]&0xf8)return 0;
    return 1;
}

void atlas_record_clear(uint8_t route,uint16_t score,uint8_t clean,uint8_t cache) __banked {
    if(route>=32)return;
    if(!(atlas_flags[route]&1)){++atlas_clears;atlas_home+=people[route];}
    if(clean && !(atlas_flags[route]&2))++atlas_clean;
    if(score>atlas_best[route])atlas_best[route]=score;
    atlas_flags[route]|=1u|(clean?2u:0u)|(cache?4u:0u);
}

uint8_t atlas_records_read(void) __banked {
    volatile uint8_t *s=RECORD_PRIMARY;
    uint8_t result=0;
    atlas_home=atlas_clears=atlas_clean=0;
    for(uint8_t i=0;i<32;i++){atlas_best[i]=0;atlas_flags[i]=0;}
    *(volatile uint8_t *)0x0000=0x0a;
    *(volatile uint8_t *)0x4000=0;
    if(valid_record(s))result=1;
    else {s=RECORD_BACKUP;if(valid_record(s))result=2;}
    if(result){
        for(uint8_t i=0;i<32;i++){
            atlas_best[i]=(uint16_t)s[8+2*i]|((uint16_t)s[9+2*i]<<8);
            atlas_flags[i]=s[72+i];
            if(atlas_flags[i]&1){++atlas_clears;atlas_home+=people[i];}
            if(atlas_flags[i]&2)++atlas_clean;
        }
    }
    *(volatile uint8_t *)0x0000=0;
    return result;
}

#ifndef ATLAS
/* Synchronous entry point used by the small standalone SRAM tester.
 * The flight cartridge exclusively uses bounded asynchronous writes. */
void atlas_records_save(void) __banked {
    volatile uint8_t *s=RECORD_PRIMARY,*backup=RECORD_BACKUP;
    uint8_t a=0,b=0;
    *(volatile uint8_t *)0x0000=0x0a;
    *(volatile uint8_t *)0x4000=0;
    /* Preserve a valid live record before invalidating it. A broken primary
     * must never displace a valid backup. */
    if(valid_record(s)){
        backup[0]=0;
        for(uint8_t i=1;i<RECORD_SIZE;i++)backup[i]=s[i];
        backup[0]=RECORD_MAGIC;
    }
    s[0]=0;s[1]=0x52;s[2]=1;s[3]=32;s[6]=0;s[7]=0;
    for(uint8_t i=0;i<32;i++){
        s[8+2*i]=(uint8_t)atlas_best[i];s[9+2*i]=(uint8_t)(atlas_best[i]>>8);
        s[72+i]=atlas_flags[i]&7u;
    }
    for(uint8_t i=1;i<RECORD_SIZE;i++){
        if(i==4 || i==5)continue;
        a+=s[i];b+=a;
    }
    s[4]=a;s[5]=b;
    s[0]=RECORD_MAGIC;
    *(volatile uint8_t *)0x0000=0;
}

#endif

/* Spread optional record writes across result frames. The campaign header
 * remains independent; the pilot sees SAVING until both record commits land. */
volatile uint8_t __at(0xc57a) atlas_record_busy;
static uint8_t write_phase,write_index,write_a,write_b;
void atlas_records_begin(void) __banked {
    atlas_record_busy=1;write_phase=0;write_index=1;write_a=write_b=0;
}
void atlas_records_step(void) __banked {
    if(!atlas_record_busy)return;
    volatile uint8_t *s=RECORD_PRIMARY,*backup=RECORD_BACKUP;
    *(volatile uint8_t *)0x0000=0x0a;
    *(volatile uint8_t *)0x4000=0;
    if(write_phase==0){
        if(valid_record(s)){backup[0]=0;write_phase=1;}
        else write_phase=2;
    }else if(write_phase==1){
        /* The backup remains invalid until the last old byte lands. */
        for(uint8_t n=0;n<16 && write_index<RECORD_SIZE;n++,write_index++)backup[write_index]=s[write_index];
        if(write_index==RECORD_SIZE){backup[0]=RECORD_MAGIC;write_phase=2;}
    }else if(write_phase==2){
        s[0]=0;s[1]=0x52;s[2]=1;s[3]=32;s[6]=0;s[7]=0;
        for(uint8_t i=1;i<8;i++){
            if(i==4 || i==5)continue;
            write_a+=s[i];write_b+=write_a;
        }
        write_phase=3;write_index=8;
    }else if(write_phase==3){
        /* Score and flags are contiguous WRAM. Fold each byte into the
         * checksum as it lands. This removes a full read pass and keeps
         * both checksum bytes before the commit marker. */
        const uint8_t *data=(const uint8_t *)atlas_best;
        for(uint8_t n=0;n<12 && write_index<RECORD_SIZE;n++,write_index++){
            uint8_t value=data[write_index-8];
            s[write_index]=value;write_a+=value;write_b+=write_a;
        }
        if(write_index==RECORD_SIZE){s[4]=write_a;s[5]=write_b;s[0]=RECORD_MAGIC;atlas_record_busy=0;}
    }
    *(volatile uint8_t *)0x0000=0;
}

/* Shared radio display body. The 64-view camera keeps this in the
 * director bank so that both terrain transfer paths fit in fixed ROM. */
    uint8_t i;
    char key[]="CODE       ";
    char tuning[]="NEED N   NOW N";
    strcpy(key+5,TT_RADIO_CODE);
    for(i=1;i<dial;++i)key[4+i]=' ';
    if (TT_PULSES) {
        center(0,blocked?"STATIC   TRY AGAIN":"SEND THE SIGNAL");
        center(1,key);
        center(2,TT_RADIO_CODE[dial-1]=='A'?"NEXT   A":"NEXT   B");
        center(3,"A SHORT   B LONG");
        return;
    }
    if (turn) center(0,"TUNING");
    else if (blocked) center(0,"STATIC   TRY AGAIN");
    else center(0,"TUNE RECEIVER");
    center(1,key);
    tuning[5]=TT_RADIO_CODE[dial-1]; tuning[13]=TT_DIRECTION;
    center(2,tuning);
    center(3,"B TURN   A LOCK");
#undef TT_RADIO_CODE
#undef TT_DIRECTION
#undef TT_PULSES

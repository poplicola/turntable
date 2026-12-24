/* Raw sprites. Dot = transparent, o = outline, + = highlight, x = accent.
 * The packer runs once on boot. Keep sprites as text for easy edits.
 * Facing right. The feet are on the last row, centered on the cell. */
/* Two bits per pixel. Plain cartridges share the fixed bank with this
 * art. Keep the readable source beside each encoded row. */
static const uint8_t avatars[][64] = {
    {
        0x00,0x50,0x15,0x00,  /* ......ooooo..... */
        0x00,0xf5,0x7f,0x01,  /* ....ooxxxxxoo... */
        0x40,0xaf,0xfa,0x07,  /* ...oxx++++xxxo.. */
        0x40,0xff,0x65,0x05,  /* ...oxxxxoo+ooo.. */
        0xd0,0x7f,0xaa,0x1a,  /* ..oxxxxo++++++o. */
        0xd0,0x9f,0xa9,0x19,  /* ..oxxxo+o+++o+o. */
        0x40,0x9f,0xa9,0x19,  /* ...oxxo+o+++o+o. */
        0x50,0x95,0xaa,0x06,  /* ..ooooo++++++o.. */
        0xf4,0x77,0x55,0x01,  /* .oxxxoxoooooo... */
        0xf4,0xfd,0xbf,0x07,  /* .oxxoxxxxxx+xo.. */
        0xf4,0x69,0x6b,0x07,  /* .oxxo++ox++oxo.. */
        0x50,0xbe,0xfd,0x01,  /* ..oo+xx+oxxxo... */
        0x40,0x69,0xaa,0x01,  /* ...oo++o++++o... */
        0x00,0x55,0x5d,0x01,  /* ....oooooxooo... */
        0x00,0x7d,0xe5,0x01,  /* ....oxxooo+xo... */
        0x00,0x55,0x54,0x01,  /* ....oooo.oooo... */
    },
    {
        0x00,0x00,0x05,0x00,  /* ........oo...... */
        0x00,0x40,0x1f,0x00,  /* .......oxxo..... */
        0x00,0xd0,0x1d,0x00,  /* ......oxoxo..... */
        0x00,0xf4,0x7b,0x00,  /* .....oxxx+xo.... */
        0x00,0xfd,0xff,0x01,  /* ....oxxxxxxxo... */
        0x40,0xe9,0xaa,0x05,  /* ...oo++x++++oo.. */
        0xd0,0xff,0xff,0x1f,  /* ..oxxxxxxxxxxxo. */
        0x50,0x95,0x65,0x05,  /* ..ooooo+oo+ooo.. */
        0x00,0x9d,0xe5,0x01,  /* ....oxo+oo+xo... */
        0x40,0x5d,0xd5,0x05,  /* ...ooxoooooxoo.. */
        0x40,0xf6,0x6b,0x06,  /* ...o+oxxx++o+o.. */
        0x40,0xb5,0xfb,0x05,  /* ...ooox+x+xxoo.. */
        0x40,0xff,0xff,0x01,  /* ...oxxxxxxxxo... */
        0xd0,0xaf,0xfa,0x07,  /* ..oxxx++++xxxo.. */
        0x50,0x55,0x57,0x05,  /* ..ooooooxooooo.. */
        0x00,0x55,0x54,0x01,  /* ....oooo.oooo... */
    },
    {
        0x00,0x40,0x01,0x00,  /* .......oo....... */
        0x00,0x90,0x06,0x00,  /* ......o++o...... */
        0x00,0x40,0x01,0x00,  /* .......oo....... */
        0x40,0x55,0x55,0x01,  /* ...oooooooooo... */
        0xd0,0xaf,0xfa,0x07,  /* ..oxxx++++xxxo.. */
        0xd0,0x55,0x55,0x05,  /* ..oxoooooooooo.. */
        0xf4,0x59,0x65,0x1d,  /* .oxxo+oooo+ooxo. */
        0xf4,0x59,0x65,0x1d,  /* .oxxo+oooo+ooxo. */
        0xd0,0x55,0x55,0x05,  /* ..oxoooooooooo.. */
        0x50,0xff,0xff,0x01,  /* ..ooxxxxxxxxo... */
        0xf4,0xd5,0x5e,0x07,  /* .oxxooox+xooxo.. */
        0xa4,0x7d,0x75,0x06,  /* .o++oxxoooxo+o.. */
        0x50,0xbd,0x7e,0x01,  /* ..oooxx++xxoo... */
        0x00,0x55,0x5d,0x00,  /* ....oooooxoo.... */
        0x40,0x7f,0xf9,0x01,  /* ...oxxxoo+xxo... */
        0x40,0x15,0x54,0x01,  /* ...oooo..oooo... */
    },
    {
        0x00,0x54,0x15,0x00,  /* .....oooooo..... */
        0x00,0xa9,0x6a,0x01,  /* ....o++++++oo... */
        0x40,0x5a,0x55,0x06,  /* ...o++oooooo+o.. */
        0x40,0xf6,0xfe,0x19,  /* ...o+oxx+xxxo+o. */
        0x50,0xb6,0x5f,0x19,  /* ..oo+ox+xxooo+o. */
        0xd0,0xf6,0x55,0x19,  /* ..ox+oxxooooo+o. */
        0x50,0x56,0x55,0x06,  /* ..oo+ooooooo+o.. */
        0x14,0xa9,0xaa,0x01,  /* .oo.o+++++++o... */
        0x64,0xf5,0x5f,0x01,  /* .o+oooxxxxooo... */
        0x74,0x69,0x6a,0x06,  /* .oxoo++o+++o+o.. */
        0x74,0x59,0x7e,0x06,  /* .oxoo+oo+xxo+o.. */
        0x74,0x9f,0x6a,0x07,  /* .oxoxxo++++oxo.. */
        0x50,0x55,0x55,0x01,  /* ..ooooooooooo... */
        0x00,0x69,0xa4,0x01,  /* ....o++o.o++o... */
        0x40,0x6a,0xa4,0x06,  /* ...o+++o.o+++o.. */
        0x40,0x55,0x54,0x05,  /* ...ooooo.ooooo.. */
    },
};
static const char tokens[][65] = {
    "...oo..."
    "..o++o.."
    ".o++xxo."
    "o++xxxxo"
    "oxxxx+xo"
    ".oxx+xo."
    "..oxxo.."
    "...oo...",
    "...oo..."
    "...o+o.."
    "..o++o.."
    "oo++++oo"
    ".o++xxo."
    "..oxxo.."
    ".oxxxxo."
    ".oo..oo.",
    "....ooo."
    "...o++xo"
    "...o+o+o"
    "..o+x+xo"
    ".o+xooo."
    "o+xxo..."
    "oxoxo..."
    ".oo.o..."
};

static const char exit_art[] =
    ".....oooooo....."
    "...ooxx++xxoo..."
    "..oxxoo++ooxxo.."
    ".ox+o..oo..o+xo."
    ".o+o........o+o."
    ".oxo........oxo."
    ".ooo........ooo."
    ".o+o........o+o."
    ".oxo........oxo."
    ".oxo........oxo."
    ".ooo........ooo."
    ".o+o........o+o."
    ".oxo........oxo."
    "o+++oooooooo+++o"
    "oxxxxxxxxxxxxxxo"
    "oooooooooooooooo";

static const char lander_art[]=
    ".......oo......."
    "......o++o......"
    ".....o++++o....."
    ".....oxxxxo....."
    "....o++++++o...."
    "....o+oooo+o...."
    "....o+ox+o+o...."
    "....o+oxxo+o...."
    "....o+oooo+o...."
    "...oo++++++oo..."
    "..oxo+xxxx+oxo.."
    "..oxo++++++oxo.."
    ".oxoooxxxxoooxo."
    ".oo..o++++o..oo."
    ".o...oooooo...o."
    "ooo..........ooo";

static const char pointer_art[] =
    "........"
    "........"
    "oooooooo"
    "o++++++o"
    ".o+xx+o."
    "..oxxo.."
    "...oo..."
    "........";

/* Rescue capsule, a chipped heat shield and an offset canopy. */
static const char capsule_art[] =
    "................"
    ".......ooo......"
    ".....oo+++oo...."
    "....o+++++++o..."
    "...o++ooooo++o.."
    "...o+oxx++xo+o.."
    "..o++oxxxxxo++o."
    "..o++ooooooo++o."
    "..ooxx+++xxxooo."
    ".o++oooooooo++o."
    ".oxxxxxxxxxxoxo."
    ".ooo+++++++oooo."
    "..oooooooooooo.."
    "................"
    "................"
    "................";
static const char pulse_art[] =
    "........"
    "...+...."
    "...+...."
    "..+x+..."
    ".++x++.."
    "..+x+..."
    "...+...."
    "........";

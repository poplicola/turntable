/* Optional test transport for mGBA 0.10.5. No state writes or patches.
 * Read one mGBA key mask per frame, emit the CGB speed flag and the
 * thirteen public probe bytes written by the game at C500..C50C. */
#include <mgba/core/core.h>
#include <mgba/core/log.h>
#include <stdint.h>
#include <stdio.h>

static void mute(struct mLogger *logger, int category, enum mLogLevel level,
                 const char *message, va_list args) {}
static struct mLogger quiet = {mute, 0};
static color_t pixels[256*256];

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    mLogSetDefaultLogger(&quiet);
    struct mCore *gb = mCoreFind(argv[1]);
    if (!gb || !gb->init(gb)) return 2;
    mCoreInitConfig(gb, "turntable-probe");
    gb->setVideoBuffer(gb, pixels, 256);
    if (!mCoreLoadFile(gb, argv[1])) return 3;
    gb->reset(gb);

    int keys;
    while ((keys = getchar()) != EOF) {
        gb->setKeys(gb, keys);
        gb->runFrame(gb);
        uint8_t packet[14];
        packet[0] = gb->busRead8(gb, 0xff4d);
        for (int i = 0; i < 13; ++i)
            packet[1+i] = gb->busRead8(gb, 0xc500+i);
        if (fwrite(packet, 1, sizeof(packet), stdout) != sizeof(packet)) return 4;
    }
    mCoreConfigDeinit(&gb->config);
    gb->deinit(gb);
    return ferror(stdin) || fflush(stdout);
}

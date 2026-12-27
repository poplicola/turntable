"""The rescue targets occupy Flightway's ring slots without more sprites."""

import numpy as np
from PIL import Image, ImageDraw


def target(side, hospital):
    """Five distance silhouettes, all centered on the pilot's aim point."""
    width, height = (side + 7) & ~7, (side + 15) & ~15
    img = Image.new("L", (width, height))
    d = ImageDraw.Draw(img)
    ox, oy = width // 2, height // 2
    x0, y0 = ox - side // 2, oy - side // 2
    x1, y1 = x0 + side - 1, y0 + side - 1
    if hospital:
        # A foreshortened rooftop, supported by a lit front and dark side.
        # Keep the H centered at the projected aim point at every scale.
        if side < 16:
            # At the two distant sizes, reserve a clean five-pixel H.
            # Its crossbar has bright stems above AND below it.
            d.rectangle((x0, y0+1, x1, y1), 1)
            d.rectangle((x0+1, y0+1, x1-1, y1-2), 2)
            r=1 if side==8 else 2
            top=oy-3
            bottom=oy+1
            d.line((ox-r,top,ox-r,bottom),3)
            d.line((ox+r,top,ox+r,bottom),3)
            d.line((ox-r,oy-1,ox+r,oy-1),3)
            d.line((x0+1,y1-1,x1-2,y1-1),2)
        else:
            inset=max(2,side//6)
            back=y0+max(1,side//8)
            front=oy+max(2,side//4)
            base=y1-1
            # The footprint stays inside the previous marker's cell bounds.
            d.polygon([(x0+inset,back),(x1-inset,back),(x1,front),
                       (x1-inset,base),(x0+inset,base),(x0,front)],1)
            d.polygon([(x0+1,front),(x1-1,front),(x1-inset-1,base-1),
                       (x0+inset+1,base-1)],1)
            d.polygon([(x0+inset,back),(x1-inset,back),(x1,front),
                       (x0,front)],2,outline=1)
            d.line((x0+1,front-1,x0+inset,back+1,x1-inset,back+1),3)
            d.line((x0+1,front,x1-1,front),3)
            r=max(2,side//5)
            top=oy-max(2,side//4)
            bottom=front-3
            # Two bright stems and crossbar retain the tiny-screen cue.
            t=1 if side<24 else 2
            d.line((ox-r,top,ox-r,bottom),1,t+2)
            d.line((ox+r,top,ox+r,bottom),1,t+2)
            d.line((ox-r,oy-1,ox+r,oy-1),1,t+2)
            d.line((ox-r,top,ox-r,bottom),3,t)
            d.line((ox+r,top,ox+r,bottom),3,t)
            d.line((ox-r,oy-1,ox+r,oy-1),3,t)
            if side>=16:
                # Vertical dark bays and warm windows anchor the upper deck.
                for x in (ox-side//4,ox+side//4):
                    d.line((x,front+2,x,base-1),2,max(1,side//12))
                    d.point((x,front+2),3)
            d.line((x0+inset,base,x1-inset,base),1)
    else:
        # Orange life raft, pilot helmet, raised hand, white wake.
        if side < 12:
            d.rectangle((x0,oy,x1,y1), 2, outline=1)
            d.rectangle((ox-2,y0,ox+1,oy), 3, outline=1)
        else:
            # The pilot sits low in the boat, with the winch flag to starboard.
            r = max(1, side // 11)
            keel = oy + side // 4
            d.ellipse((x0,oy-2,x1,keel+1), 1)
            d.ellipse((x0+1,oy-1,x1-1,keel), 2)
            d.ellipse((x0+3,oy,x1-3,keel-2), 1)
            for x in (x0+side//4, x1-side//4):
                d.line((x,keel-2,x,keel), 3, max(1, r))
            d.line((ox-r-1,keel+1,ox+r,keel+1), 3)
            d.line((x0+2,keel+2,x0+side//4,keel+2), 3)
            d.line((x1-2,keel+2,x1-side//4,keel+2), 3)
            if side < 24:
                d.rectangle((ox-r-1,oy-r-2,ox+r,oy+2), 2, outline=1)
                d.ellipse((ox-r-1,oy-3*r-2,ox+r,oy-r), 3, outline=1)
            # Near rafts leave the passenger to a separate animated sprite.
            # The same person moves from this seat into the winch.
            if side >= 16:
                mast = x1 - side // 3
                d.line((mast,oy,mast,y0+2), 1)
                d.polygon([(mast,y0+1), (x1-1,y0+side//7),
                           (mast,y0+side//4+1)], 2, outline=1)
                d.line((mast+1,y0+2,mast+1,y0+side//4), 3)
    return np.asarray(img)


def passenger(phase):
    """A helmeted pilot hangs in the harness and swings their boots."""
    rows = (
        ("  XXXX  ", " X....X ", " X.XX.X ", "  XXXX  ", "   oo   ",
         " .XooX. ", "X XooX X", "  XooX  ", "  XooX  ", "   XX   ",
         "  X  X  ", " X    X ", " XX  XX ", "        ", "        ", "        "),
        ("  XXXX  ", " X....X ", " X.XX.X ", ". XXXX  ", " X oo   ",
         "  XooX. ", "  XooX X", "  XooX  ", "  XooX  ", "   XX   ",
         "  X  X  ", "  X  X  ", " XX  XX ", "        ", "        ", "        "),
    )[phase]
    return np.asarray([[" Xo.".index(c) for c in row] for row in rows], np.uint8)


def equip(poses):
    """Hold two independent markers and retain the distant lookout towers."""
    for j, side in enumerate((8, 12, 16, 24, 32)):
        for hospital in (False, True):
            grid = target(side, hospital)
            poses[20 + j + 5 * hospital] = (grid, [4 if hospital else 3] * (grid.size // 128))
    for j in (30, 31, 32):
        poses[j] = poses[20]
    # Rescue guidance emits only poses12–15; alias the unreachable aligned glyph
    # to recover one pattern cell without moving any pose IDs.
    poses[16] = poses[12]
    # Pose30 is an unused Rescue alias. Add only the intermediate delivery pad.
    grid = target(20, True)
    poses[30] = (grid, [4] * (grid.size // 128))
    # Rescue never emits the expanding-ring aliases31/32. Reuse their IDs
    # for two harness poses, at the same one-object cost as the old sparkle.
    for j in range(2):
        poses[31+j] = (passenger(j), [3])
    # Low stone footings replace hanging rock below the watchtowers.
    for j in range(33, 41):
        grid, inks = poses[j]
        grid = grid.copy()
        top = np.flatnonzero(grid.any(axis=1))[0]
        bottom = np.flatnonzero(grid.any(axis=1))[-1]
        y = top + (bottom - top) * 2 // 3
        grid[y + 1:] = 0
        half = max(2, (bottom - top) // 5)
        mid = grid.shape[1] // 2
        grid[y+1:y+1+max(1,half//3), mid-half:mid+half] = 1
        grid[y+1, mid-half:mid] = 3
        poses[j] = grid, inks
    # Limit the largest lookout sprite to leave room for both markers.
    poses[41] = poses[40]

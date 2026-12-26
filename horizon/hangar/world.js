// The integer projection and tile selection mirror firmament/world.py. Each
// route produces real ROM banks. Playing and testing use the same cartridge.
const landscape = ((rules) => {
  const {floor, min, max, abs} = Math;
  const {slots, wave, shapes, towers, landmarks, sizes, colors, bounds, drawings,
    presets, defaults, paints, haze, cost, index} = rules;
  const allowed = new Set(['shape', 'landmarks', ...Object.keys(bounds), ...colors, ...Object.keys(drawings)]);
  const bankSize = 16384;
  const cache = new Map();

  function validate(w) {
    if (!w || typeof w !== 'object' || Array.isArray(w) || !('seed' in w) ||
      Object.keys(w).some(k => !allowed.has(k))) throw Error('Check the landscape seed and field names.');
    if ('shape' in w && !shapes.includes(w.shape)) throw Error('Unknown landscape shape.');
    if ('landmarks' in w && !landmarks.includes(w.landmarks)) throw Error('Choose towers or a stamp.');
    for (const [k, [lo, hi]] of Object.entries(bounds)) {
      if (k in w && (!Number.isInteger(w[k]) || w[k] < lo || w[k] > hi))
        throw Error('Landscape ' + k + ' must be a whole number from ' + lo + ' to ' + hi + '.');
    }
    for (const k of colors) {
      if (k in w && (typeof w[k] !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(w[k])))
        throw Error('Choose a landscape color such as #2176b8.');
    }
    for (const [k, [length, limit]] of Object.entries(drawings)) {
      if (k in w && (!Array.isArray(w[k]) || w[k].length !== length ||
          w[k].some(v => !Number.isInteger(v) || v < (k === 'path' ? -limit : 0) || v > limit)))
        throw Error('The ' + k + ' needs ' + length + ' numbers from ' + (k === 'path' ? -limit : 0) + ' to ' + limit + '.');
    }
  }
  function noise(seed, i) {
    let n = ((seed ^ (i * 40503)) * 25173 + 13849) & 65535;
    return (((n ^ (n >> 7)) * 17187) & 65535) >> 8;
  }
  function skyline(seed) {
    return Array.from({length:32}, (_, i) =>
      4 + noise(seed, i) % 7 + ((32 + wave[(i * 3 + seed) & 15]) >> 4));
  }
  function profile(w, light) {
    const style = {...presets[defaults[light]], ...w};
    style.ridge = w.ridge ? w.ridge.slice() : skyline(style.seed);
    style.stamp = style.stamp.slice();
    style.path = w.path ? w.path.slice() : Array.from({length:16}, (_, i) => {
      const value = 3 * wave[(2 * i + style.seed) & 15] + wave[(3 * i + (style.seed >> 4)) & 15];
      return floor(style.turn * value / 128);
    });
    return style;
  }
  function ridge(s) {
    const {seed, ridge: heights, stamp} = s;
    const out = new Uint8Array(4096).fill(3);
    const fill = (x, start, stop, value) => {
      for (let y = start; y < stop; y++) out[y * 256 + x] = value;
    };
    for (let x = 0; x < 256; x++) {
      const i = x >> 3, f = x & 7, a = heights[i], b = heights[(i + 1) & 31];
      const h = (a * (8-f) + b * f + 4) >> 3;
      const far = 6 + ((wave[((x >> 1) + seed) & 15] + 32) >> 3) + noise(seed, 112 + i) % 3;
      fill(x, 16 - far, 16, 2);
      fill(x, 16 - h, 16, 1);
      if (a > b) fill(x, 16 - h, 16 - h + floor(h / 3), 2);
      fill(x, 16 - max(1, h >> 1), 16, 0);
    }
    const count = s.copies * 4;
    for (let i = 0; i < count; i++) {
      const x = (floor(i * 256 / count) + noise(seed, 216 + i) % 9) & 255;
      const y = 9 - max(1, heights[((x + 4) & 255) >> 3] >> 1);
      for (let j = 0; j < 8; j++) {
        for (let k = 0; k < 8; k++) {
          if (stamp[j] & (128 >> k)) out[(y + j) * 256 + ((x + k) & 255)] = 0;
        }
      }
    }
    return out;
  }
  function rgb(hex) {
    return [1, 3, 5].map(at => parseInt(hex.slice(at, at + 2), 16));
  }
  function inks(s, light) {
    const mix = (a, b, f) => a.map((x, i) => (x * (16 - f) + b[i] * f) >> 4);
    const safe = c => c[0] > 216 && c[1] > 160 ? [207, min(c[1], 208), c[2]] : c;
    const base = paints[light], night = light === 'moon';
    const [sky, water, grass, rock, tower] = colors.map(k => rgb(s[k]));
    const dark = [12,19,62], white = [210,255,251], warm = [250,246,126];
    const swatches = base.slice(0, 12).map((c,j) => mix(c, sky, [6,7,4,0,5,4,2,0,1,2,2,0][j]));
    swatches[8] = mix(swatches[8], rock, 5);
    swatches[9] = mix(swatches[9], grass, 5);
    const ramp = (c, tint) => {
      const v = mix(c, dark, night ? 3 : 0);
      const bright = v.map(x => min(246, floor(x * 19 / 16) + 8));
      return [safe(mix(v,dark,9)), safe(mix(v,dark,2)), safe(bright), safe(mix(bright,tint,11))];
    };
    const sea = ramp(water, white), earth = ramp(grass, night ? white : warm), wall = ramp(rock, white);
    if (s.shape === 'hills') sea[3] = mix(sea[2], [246,250,222], 13);
    const beacon = ramp(tower, white), shadow = mix(dark, rock, 1);
    return [
      ...swatches, ...sea, ...earth, wall[0], wall[1], wall[2], earth[3],
      wall[0], sea[2], earth[2], sea[3], ...base.slice(28),
      dark, dark, beacon[2], mix(beacon[3], white, 5),
      dark, dark, wall[1], earth[3], dark, shadow, mix(shadow, water, 5), [181,255,234]
    ];
  }
  function cell(out, pos, src, at, stride, height) {
    for (let y = 0; y < height; y++, at += stride) {
      let lo = 0, hi = 0;
      for (let x = 0; x < 8; x++) {
        const v = src[at + x];
        lo |= (v & 1) << (7 - x);
        hi |= (v >> 1) << (7 - x);
      }
      out[pos++] = lo;
      out[pos++] = hi;
    }
    return pos;
  }
  function sprite(stamp, side) {
    const w = (side + 7) & ~7, h = (side + 15) & ~15;
    const x0 = (w - side) / 2, y0 = (h - side) / 2;
    const m = new Uint8Array(w * h);
    for (let y = 0; y < side; y++) {
      for (let x = 0; x < side; x++) {
        const row = floor((y * 8 + 4) / side), col = floor((x * 8 + 4) / side);
        if (stamp[row] & (128 >> col)) m[(y0 + y) * w + x0 + x] = 2;
      }
    }
    const field = m.slice();
    for (let j = 0; j < m.length; j++) {
      if (!m[j]) continue;
      if (!m[j + w] || (j % w) === w - 1 || !m[j + 1]) field[j] = 1;
      else if (!m[j - w] || !(j % w) || !m[j - 1]) field[j] = 3;
    }
    return {w, h, field};
  }
  function decoration(rom, p, s, light) {
    const art = ridge(s);
    let dest = p;
    for (let col = 0; col < 4; col++)
      for (let row = 0; row < 2; row++)
        for (let k = 0; k < 8; k++)
          dest = cell(rom, dest, art, row * 2048 + col * 64 + k * 8, 256, 8);
    for (const [r,g,b] of inks(s, light)) {
      const word = (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10);
      rom[dest++] = word;
      rom[dest++] = word >> 8;
    }
    dest = p + 1120;
    for (const side of sizes) {
      const {w,h,field} = sprite(s.stamp, side);
      for (let y = 0; y < h; y += 16)
        for (let x = 0; x < w; x += 8) dest = cell(rom, dest, field, y * w + x, w, 16);
    }
  }

  const project = (x, h, z) => [
    128 + floor((84 * x + (z >> 1)) / z),
    floor((84 * (64 - h) + (z >> 1)) / z)
  ];
  // Clip the final section to a plane below every visible terrain row.
  const NEAR = 12;
  function clipFront(a, b, z0, z1) {
    if (z0 >= NEAR) return project(...a, z0);
    const span = z1 - z0, scale = span * NEAR;
    const x = a[0] * (z1 - NEAR) + b[0] * (NEAR - z0);
    const h = a[1] * (z1 - NEAR) + b[1] * (NEAR - z0);
    return [128 + floor((84 * x + (scale >> 1)) / scale),
            floor((84 * (64 * span - h) + (scale >> 1)) / scale)];
  }
  const along = (a, b, n, d) => [
    a[0] + floor((b[0] - a[0]) * n / d), a[1] + floor((b[1] - a[1]) * n / d)
  ];
  function triangle(m, a, b, c, ink) {
    if (b[1] < a[1]) [a,b] = [b,a];
    if (c[1] < b[1]) [b,c] = [c,b];
    if (b[1] < a[1]) [a,b] = [b,a];
    const [x0,y0] = a, [x1,y1] = b, [x2,y2] = c;
    const lo = max(0, y0), hi = min(79, y2);
    if (lo > hi || max(x0,x1,x2) < 0 || min(x0,x1,x2) > 255) return;
    if (y0 === y2) {
      m.fill(ink, y0 * 256 + max(0, min(x0,x1,x2)), y0 * 256 + min(256,max(x0,x1,x2) + 1));
      return;
    }
    for (let y = lo; y <= hi; y++) {
      const x = x0 + floor((x2 - x0) * (y - y0) / (y2 - y0));
      const end = y < y1 ? x0 + floor((x1 - x0) * (y - y0) / (y1 - y0)) :
        y1 === y2 ? x1 : x1 + floor((x2 - x1) * (y - y1) / (y2 - y1));
      const start = max(0, min(x,end)), stop = min(256, max(x,end) + 1);
      if (start < stop) m.fill(ink, y * 256 + start, y * 256 + stop);
    }
  }
  function quad(m, a, b, c, d, ink) {
    triangle(m,a,b,c,ink);
    triangle(m,a,c,d,ink);
  }
  function line(m, a, b, ink) {
    let [x0,y0] = a, [x1,y1] = b;
    if (max(y0,y1) < 0 || min(y0,y1) >= 80 || max(x0,x1) < 0 || min(x0,x1) >= 256) return;
    if (abs(y1 - y0) > abs(x1 - x0)) {
      if (y1 < y0) [x0,y0,x1,y1] = [x1,y1,x0,y0];
      for (let y = max(0,y0); y <= min(79,y1); y++) {
        const x = x0 + floor(((x1 - x0) * (y - y0) + ((y1 - y0) >> 1)) / (y1 - y0));
        if (x >= 0 && x < 256) m[y * 256 + x] = ink;
      }
    } else {
      if (x1 < x0) [x0,y0,x1,y1] = [x1,y1,x0,y0];
      for (let x = max(0,x0); x <= min(255,x1); x++) {
        const y = y0 + floor(((y1 - y0) * (x - x0) + ((x1 - x0) >> 1)) / max(1,x1 - x0));
        if (y >= 0 && y < 80) m[y * 256 + x] = ink;
      }
    }
  }
  function shore(s, i, side) {
    const k = 2 * i + (side === 1);
    return side * max(9, s.width + s.path[i] * side + noise(s.seed,k) % 15 - 7);
  }
  function fitRings(route) {
    const s = profile(route.world, route.light), step = route.speed * 10;
    const sums = s.path.map((_, i) => shore(s,i,-1) + shore(s,i,1));
    const sample = z => {
      const i = floor(z / step), f = z % step;
      return floor((sums[i % 16] * (step - f) + sums[(i+1) % 16] * f + step) / (2 * step));
    };
    route.gates.forEach((gate, j) => {
      const z = 340 + j * 256;
      gate.x = sample(z);
      gate.bend = min(16, max(-16, floor((sample(z + 80) - gate.x) / 2)));
    });
  }
  function terrain(speed, s) {
    const {seed,shape,relief,glints} = s;
    const step = speed * 10, center = s.path, cuts = [], props = [];
    for (let i = 0; i < 16; i++) {
      for (const side of [-1,1]) {
        const k = 2 * i + (side === 1);
        const edge = abs(shore(s, i, side));
        cuts[k] = [];
        for (let j = 0; j < 10; j++) {
          const wiggle = noise(seed, 40 + k * 10 + j);
          const rise = wave[(3 * i + j * 2 + (seed >> 5) + side) & 15];
          let h;
          if (shape === 'hills') {
            const peak = 16 + (rise >> 2) + wiggle % 13 + min(4,j) * 3;
            h = floor(relief * peak / 36);
          } else {
            const peak = 23 + (rise >> 2) + (j ? wiggle % 7 : 0);
            h = floor(relief * peak / 112) * 4 + min(j,2) * 4;
          }
          cuts[k].push([side * (edge + j * 32), max(4, min(48,h))]);
        }
        props[k] = [];
        for (let j = 0; j < 4; j++) {
          const u = noise(seed, 400 + k * 4 + j), v = noise(seed, 600 + k * 4 + j);
          const x = side * (edge + 20 + j * 64 + u % 12);
          const h = max(5, floor(relief * (11 + v % 23) / 30));
          props[k].push([x, 13 + u % 12, min(49, h), (u + v) & 3]);
        }
      }
    }
    function sea(m, distance) {
      for (let y = 0; y < 80; y++) {
        const z = floor(10752 / (2 * y + 1)), t = z + distance;
        const i = floor(t / step) & 15, shade = 1 + (i & 1);
        const at = y * 256;
        m.fill(shade, at, at + 256);
        if (y < 9 || !glints) continue;
        const n = center[i] + floor((center[(i + 1) & 15] - center[i]) * (t % step) / step);
        let x = 128 + floor((n + noise(seed,800+i) % 23 - 11) * 84 / z);
        const w = 1 + floor(y / (shape === "hills" ? 9 : 14));
        if ((t % step) < glints * 3) m.fill(3, at+x-w, at+x+w+1);
        if (glints >= 2 && floor((t % step) / 3) === 5) {
          x += i & 2 ? 14 : -14;
          m.fill(shade ^ 3, at+x-w, at+x+w+1);
        }
        if (glints === 3 && floor((t % step) / 3) === 8) {
          x -= i & 1 ? 22 : -22;
          m.fill(3, at+x-w, at+x+w+1);
        }
      }
    }
    function quay(m, distance) {
      for (let y = 8; y < 80; y++) {
        const z = floor(10752 / (2 * y + 1)), time = z + distance;
        const i = floor(time / step) & 15, t = time % step, width = 1 + (y >> 4);
        const scale = step * z, row = y * 256;
        for (const side of [-1,1]) {
          const k = 2 * i + (side === 1);
          const near = cuts[k][0][0], far = cuts[(k + 2) & 31][0][0];
          const x = 128 + floor(((near * (step - t) + far * t) * 84 + (scale >> 1)) / scale);
          if (side < 0) {
            m.fill(4, row, row + max(0,x));
            m.fill(8, row + max(0,x - width), row + max(0,x));
          } else {
            m.fill(4, row + min(256,x), row + 256);
            m.fill(8, row + min(256,x), row + min(256,x + width));
          }
        }
      }
    }
    function bank(m, i, side, z) {
      const k = 2 * i + (side === 1);
      const near = cuts[k], far = cuts[(k + 2) & 31], end = z + step;
      const a = clipFront([near[0][0],0], [far[0][0],0], z, end), b = project(far[0][0], 0, end);
      let p = clipFront(near[0], far[0], z, end), q = project(...far[0], end);
      if (shape === 'hills' && side < 0) {
        const backX = far[0][0] + 4 + (far[0][1] >> 1);
        const c = clipFront([near[0][0] + 4 + (near[0][1] >> 1),0], [backX,0], z, end);
        const d = project(backX, 0, end);
        quad(m,a,b,d,c,0);
      }
      quad(m, a,p,q,b, 8 + (i & 1));
      if (shape === 'canyon' && z < 235) {
        for (const [n,ink] of [[2,8],[5,9],[6,8]])
          line(m, along(a,p,n,8), along(b,q,n,8), ink);
        line(m,a,p,8);
      }
      if (z < 210) line(m,a,b,3);
      for (let j = 1; j < 10; j++) {
        const r = clipFront(near[j], far[j], z, end), t = project(...far[j], end);
        const ink = 5 + ((i + j) & 1), slope = far[j][1] - near[j][1];
        const shade = ink + (slope > 13 ? 1 : slope < -8 ? -1 : 0);
        if (z < NEAR) {
          const cross = clipFront(near[j-1], far[j], z, end);
          triangle(m,cross,r,t,ink);
          quad(m,p,q,t,cross,shade);
        } else {
          triangle(m,p,r,t,ink);
          triangle(m,p,q,t,shade);
        }
        if (j === 1) line(m,p,q,7);
        p = r; q = t;
        if (side * (p[0] - 128) >= 128 && side * (q[0] - 128) >= 128) break;
      }
    }
    function island(m, x, r, h, kind, z) {
      if (kind === 0) return;
      const a = project(x-r,0,z), b = project(x+r,0,z);
      const near = project(x,0,z - (r >> 1)), far = project(x+3,0,z+r);
      const apex = project(x + (kind - 2) * 3,h,z);
      const left = project(x - (r >> 1), (h * 3) >> 2, z), right = project(x + (r >> 1), h >> 1, z);
      quad(m,a,far,b,near,0);
      quad(m,a,left,apex,near,6);
      quad(m,b,right,apex,near,4);
      triangle(m,a,project(x - floor(r/3), h >> 1, z),near,5);
      triangle(m,left,apex,along(apex,near,1,3),7);
      if (z < 206) {
        line(m,a,near,3);
        line(m,near,b,3);
      }
    }
    function harbor(m, x, radius, h, kind, z) {
      const sign = x > 0 ? 1 : -1;
      const front = max(NEAR, z - floor(step / 3)), back = z + floor(step / 3);
      const inside = x - sign * radius, outside = x + sign * radius;
      const a = project(inside,0,front), b = project(inside,0,back);
      const c = project(outside,0,front);
      const p = project(inside,h,front), q = project(inside,h,back);
      const r = project(outside,h,front), t = project(outside,h,back);
      quad(m,a,b,q,p,8 + (kind & 1));
      quad(m,c,a,p,r,4 + (kind >> 1));
      quad(m,p,q,t,r,6);
      if (z < 230) {
        line(m,q,p,7);
        line(m,p,r,7);
        line(m,a,c,3);
        if (h > 20) {
          for (let n = 2; n < 8; n += 2) {
            const u = along(a,p,n,8), v = along(c,r,n,8);
            line(m,u,v,(n + kind) & 2 ? 5 : 4);
            for (let w = 1; w < 6; w += 2)
              if ((w + n + kind) % 4) line(m,along(u,v,w,7),along(u,v,w+1,7),7);
          }
          line(m,p,a,8);
        }
      }
    }
    return frame => {
      const m = new Uint8Array(80 * 256);
      const distance = frame * speed;
      sea(m, distance);
      if (shape === 'harbor') quay(m, distance);
      const objects = shape === 'harbor' || shape === 'isles';
      const now = floor(distance / step);
      const reach = shape === 'hills' ? floor(900 / step) : 17;
      for (let k = now + reach; k >= now; k--) {
        const z = step * k - distance;
        if (z + step <= NEAR || (objects && z < 0)) break;
        for (const side of [-1,1]) {
          if (!objects) {
            bank(m,k & 15,side,z);
            continue;
          }
          const row = props[2 * (k & 15) + (side === 1)];
          for (let i = row.length - 1; i >= 0; i--) {
            const item = row[i];
            const [x,radius,height] = item, isIsland = shape === 'isles';
            const end = z + (isIsland ? radius : floor(step / 3));
            if ((abs(x) - radius) * 84 > 128 * end || (64 - height) * 84 > 80 * end) continue;
            if (isIsland) {
              if (z >= 16) island(m,...item,z);
            } else harbor(m,...item,z);
          }
        }
      }
      return m;
    };
  }

  // A table gives the squared error between two groups of four pixels.
  // Early exit is exact, including ties between flipped dictionary entries.
  const error4 = new Uint8Array(65536);
  for (let i = 0; i < 65536; i++) {
    for (let j = 0; j < 8; j += 2) {
      const d = ((i >> j) & 3) - ((i >> (j + 8)) & 3);
      error4[i] += d * d;
    }
  }
  function dictionary(rom) {
    const out = new Uint8Array(960 * 16);
    for (let i = 0; i < 960; i++) {
      const tile = 0x8000 + (i % 240) * 16;
      const flip = floor(i / 240);
      for (let y = 0; y < 8; y++) {
        const pos = tile + 2 * (flip & 2 ? 7 - y : y);
        for (let x = 0; x < 8; x++) {
          const k = flip & 1 ? x : 7 - x;
          const v = ((rom[pos] >> k) & 1) + 2 * ((rom[pos + 1] >> k) & 1);
          out[i * 16 + 2 * y + (x >> 2)] |= v << (2 * (x & 3));
        }
      }
    }
    return out;
  }
  function nearest(samples, book, memo) {
    const key = String.fromCharCode(...samples), match = memo.get(key);
    if (match !== undefined) return match;
    let result = 0, best = 577;
    for (let j = 0; j < 15360; j += 16) {
      let err = 0;
      for (let x = 0; x < 16; x++) {
        err += error4[(samples[x] << 8) | book[j + x]];
        if (err >= best) break;
      }
      if (err < best) {
        best = err;
        result = j >> 4;
        if (!best) break;
      }
    }
    const packed = (best << 10) | result;
    memo.set(key, packed);
    return packed;
  }
  function* projectStrips(rom, s, speed) {
    const {seed, shape, width, path, relief, glints} = s;
    const key = [speed, seed, shape, width, path, relief, glints].join(',');
    if (cache.has(key)) return cache.get(key);
    const work = new Uint8Array(160 * 896);
    const view = terrain(speed, s), book = dictionary(rom), memo = new Map();
    const freq = new Uint8Array(12), raw = new Uint8Array(64), samples = new Uint8Array(16);
    const tiles = new Uint8Array(320 * 64), scores = new Uint16Array(320);
    const order = Array.from({length:320}, (_, i) => i);
    for (let frame = 0; frame < 160; frame++) {
      const m = view(frame);
      const start = 896 * frame;
      for (let i = 0; i < 320; i++) {
        const at = (i >> 5) * 2048 + (i & 31) * 8;
        freq.fill(0);
        for (let j = 0; j < 64; j++) {
          const v = m[at + ((j >> 3) << 8) + (j & 7)];
          raw[j] = v;
          freq[v]++;
        }
        let ink = 2, mapping = haze;
        if (i >= 32) {
          let best = Infinity;
          for (let p = 0; p < 4; p++) {
            let sum = 0;
            const diff = cost[p];
            for (let j = 0; j < 12; j++) sum += diff[j] * freq[j];
            if (sum < best) {
              best = sum;
              ink = p + 3;
              mapping = index[p];
            }
          }
        }
        for (let j = 0; j < 64; j += 4) {
          const p = i * 64 + j;
          const a = tiles[p] = mapping[raw[j]], b = tiles[p+1] = mapping[raw[j+1]];
          const c = tiles[p+2] = mapping[raw[j+2]], d = tiles[p+3] = mapping[raw[j+3]];
          samples[j >> 2] = a + 4 * b + 16 * c + 64 * d;
        }
        const packed = nearest(samples, book, memo);
        const id = packed & 1023;
        scores[i] = packed >> 10;
        work[start + i] = (id % 240) + 128;
        work[start + 320 + i] = ink | 8 | (floor(id / 240) << 5);
      }
      order.sort((a,b) => scores[b] - scores[a] || a - b);
      for (let j = 0; j < 16; j++) {
        const k = order[j];
        work[start + k] = 112 + j;
        work[start + 320 + k] &= 15;
        cell(work, start + 640 + 16 * j, tiles, 64 * k, 8, 8);
      }
      if ((frame & 3) === 3) yield;
    }
    if (cache.size >= 12) cache.delete(cache.keys().next().value);
    cache.set(key, work);
    return work;
  }
  // Give the editor time to paint while the first 160 views are drawn.
  // Export can also finish this loop synchronously in a download gesture.
  async function prepare(rom, routes, active) {
    let start = performance.now();
    for (const route of routes) {
      if (!route.world) continue;
      const work = projectStrips(rom, profile(route.world, route.light), route.speed);
      for (const _ of work) {
        if (performance.now() - start >= 12) {
          await new Promise(r => setTimeout(r, 0));
          if (!active()) return;
          start = performance.now();
        }
      }
    }
  }
  function pack(rom, routes) {
    const used = new Map(), taken = new Set();
    for (const route of routes) {
      if (!route.world) taken.add(slots[config.lights.indexOf(route.light)]);
    }
    const free = slots.filter(slot => !taken.has(slot));
    routes.forEach((route, i) => {
      if (!route.world) return;
      const style = profile(route.world, route.light);
      const key = JSON.stringify([route.speed, route.light, ...Array.from(allowed, k => style[k])]);
      let bank = used.get(key);
      if (bank === undefined) {
        bank = free.shift();
        used.set(key, bank);
        if (bank >= 32 && rom.length === 32 * bankSize) {
          const expanded = new Uint8Array(64 * bankSize).fill(255);
          expanded.set(rom);
          rom = expanded;
          rom[0x148] = 5;
        }
        const work = projectStrips(rom, style, route.speed);
        let result = work.next();
        while (!result.done) result = work.next();
        const content = result.value;
        for (let j = 0; j < 160; j++) {
          const pos = bankSize * (bank + floor(j / 18)) + 896 * (j % 18);
          rom.set(content.subarray(j * 896, (j + 1) * 896), pos);
        }
        decoration(rom, (bank + 8) * bankSize + 0x3800, style, route.light);
      }
      const drawn = style.stamp.some(Boolean);
      const distance = !drawn && style.landmarks === 'stamp' ? 0 : towers[style.towers];
      const kind = drawn ? landmarks.indexOf(style.landmarks) : 0;
      rom.set([bank, distance, kind], 0x4115 + i * 256);
    });
    return rom;
  }
  function thumbnail(style) {
    const strip = terrain(4, style)(21), sky = ridge(style);
    const field = new Uint8Array(160 * 88);
    for (let y = 0; y < 88; y++) {
      for (let x = 0; x < 160; x++) {
        field[160*y+x] = y < 8 ? 2 : y < 24 ? 8 + sky[(y-8)*256+x+48] :
          12 + strip[(y-16)*256+x+48];
      }
    }
    return field;
  }
  return {validate, profile, skyline, ridge, inks, sprite, thumbnail, prepare, pack, shore, fitRings};
})(config.landscape);

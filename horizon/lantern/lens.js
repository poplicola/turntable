// Rebuild the chart, 3D views and projected sprite slots from the editable
// floor. Preview and export share exactly the same 4 KiB camera pages.
const {loadLens, planFloor, setFloor, lensView, drawFloor, packTiles} = (() => {
  const {walls, vectors, eye, roof, focus, headings, rise} = kit.lens;
  const f = Math.fround;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
  const elevation = Float32Array.from({length:96}, (_, y) => (47.5 - y) / focus);
  const lateral = Float32Array.from({length:160}, (_, x) => (x - 79.5) / focus);
  const rays = headings.map(([fx, fy]) => ({
    fx, fy,
    sx:lateral.map(v => f(fx) - f(f(fy) * v)),
    sy:lateral.map(v => f(fy) + f(f(fx) * v)),
  }));
  const scale = f(96 / roof);
  const prices = new Float32Array(kit.lens.cost);
  // The low and high bytes accumulate the two tile bitplanes together.
  const ink = Uint16Array.from(kit.lens.ink, c => (c & 1) | ((c & 2) << 7));
  const wallSize = 96 * 144, planeSize = 128 * 128;
  let masonry, pavement, ceiling, arch, active;

  async function loadLens(){
    const data = await unzip(kit.lens.textures);
    const end = walls.length * wallSize;
    masonry = data.subarray(0, end);
    pavement = data.subarray(end, end + planeSize);
    ceiling = data.subarray(end + planeSize, end + 2 * planeSize);
    arch = data.subarray(end + 2 * planeSize);
    if(arch.length !== wallSize)throw Error('Could not read the dungeon artwork.');
  }

  function planFloor(project){
    const levels = project.nights;
    if(!Array.isArray(levels) || levels.length < 1 || levels.length > 5)
      throw Error('Use one to five nights.');
    let background;
    const perches = new Uint8Array(81);
    for(const level of levels){
      const rows = level?.rows;
      if(!Array.isArray(rows) || rows.length !== 9 ||
          rows.some(row => typeof row !== 'string' || row.length !== 9))
        throw Error('Each map needs nine rows of nine characters.');
      const plan = rows.map((row, y) => {
        let line = '';
        for(let x = 0; x < 9; x++){
          const c = row[x];
          if(walls.includes(c)){
            line += c;
          }else{
            if(!'.M!O^>v<'.includes(c))throw Error('Use # W L V R for walls and . M ! O ^ > v < for paths.');
            if(!x || x === 8 || !y || y === 8)throw Error('Keep a solid wall around the outside.');
            if(c === 'M')perches[9 * y + x] = 1;
            line += '.';
          }
        }
        return line;
      });
      if(background && plan.some((row, i) => row !== background[i]))
        throw Error('Keep the same walls on every night.');
      background = plan;
    }

    const cells = [], ids = new Uint8Array(81).fill(255);
    for(let y = 1; y < 8; y++)for(let x = 1; x < 8; x++){
      if(background[y][x] !== '.')continue;
      ids[9 * y + x] = cells.length;
      cells.push([x, y]);
    }
    if(!cells.length || cells.length > 35)throw Error('Keep 1 to 35 open squares on the map.');
    const adj = cells.map(([x, y]) => vectors.map(([dx, dy]) => ids[9 * (y + dy) + x + dx]));
    const reached = new Set([0]);
    for(const p of reached)for(const q of adj[p])if(q !== 255)reached.add(q);
    if(reached.size !== cells.length)throw Error('Connect all the paths. A diagonal alone leaves a gap.');

    const strides = [], finishes = [];
    for(let p = 0; p < cells.length; p++)for(let d = 0; d < 4; d++){
      if(adj[p][d] !== 255){
        strides.push([p, d]);
        continue;
      }
      const [x, y] = cells[p], [dx, dy] = vectors[d];
      let wall = background[y + dy][x + dx];
      if(wall === '#'){
        wall = 'WVLWR#LVL#W'[(13*x + 5*y + 7*d + 3*x*y) % 11];
        if(perches[9*y + x] && adj[p][d ^ 2] !== 255)wall = '#';
        else if(wall === 'L' && (x + 2*y + d) % 3 === 0)wall = 'V';
      }
      finishes.push([p, d, walls.indexOf(wall)]);
    }
    const turns = cells.length * 4 * kit.turn;
    const walk = Math.min(10, 1 + Math.floor((kit.special - turns) / Math.max(1, strides.length)));
    const frames = turns + strides.length * (walk - 1);
    // A moved moth can change an automatic wall behind it. Cosmetic changes
    // and moving pieces on explicitly painted maps keep all the cached pages.
    const key = background.join('') + finishes.map(s => s[2]).join('');
    return {cells, adj, background, strides, finishes, turns, walk, frames, key};
  }

  function writeChart(rom, floor){
    const {cells, adj, strides, walk, turns} = floor;
    rom.set([walk, cells.length], 0x4011);
    rom.fill(255, 0x4040, 0x4300);
    cells.forEach(([x, y], p) => {
      rom.set(adj[p], 0x4040 + 4*p);
      rom.set([5*x + 3, 5*y + 3], 0x4100 + 2*p);
    });
    strides.forEach(([p, d], i) => {
      const at = 0x4180 + 8*p + 2*d, first = turns + i*(walk - 1);
      rom[at] = first; rom[at + 1] = first >> 8;
    });
    // The blank chart in bank one already has its border. Repaint only
    // the 7 × 7 interior, preserving all glyphs, corner stars and trim.
    for(let y = 6; y <= 40; y++)for(let x = 6; x <= 40; x++){
      const tile = 6 * (y >> 3) + (x >> 3);
      const at = 0x4c00 + tile*16 + 2*(y & 7), bit = 128 >> (x & 7);
      const path = floor.background[Math.floor((y - 1) / 5)][Math.floor((x - 1) / 5)] === '.';
      if(path && (x % 5 !== 3 || y % 5 !== 3))rom[at] |= bit;
      else rom[at] &= ~bit;
    }
  }

  function surfaces(floor){
    // Match the segment order in depths/lens.py. When a ray hits two edges
    // at a corner, the first surface owns that pixel.
    const local = [0, 6, 17, 24, 120, 127, 138, 144];
    const relief = [0, .048, .048, 0, 0, .048, .048, 0];
    const segments = [], spans = [];
    for(const [p, d, wall] of floor.finishes){
      const [x, y] = floor.cells[p], [dx, dy] = vectors[d];
      const corner = k => {
        const w = local[k] / 144 - .5, depth = .5 - relief[k];
        return [x + depth*dx - w*dy, y + depth*dy + w*dx];
      };
      for(let k = 0; k < 7; k++){
        const [ax, ay] = corner(k), [bx, by] = corner(k + 1);
        const light = (dx ? .84 : 1) * (relief[k] > relief[k+1] ? .78 : 1);
        segments.push(ax, ay, bx - ax, by - ay, local[k], local[k+1] - local[k], wall, light);
      }
    }
    for(const [p, d] of floor.strides){
      const [x, y] = floor.cells[p], [dx, dy] = vectors[d];
      if((d === 1 || d === 2) && (x + y) % 2 === 0)
        spans.push(x + dx*.5, y + dy*.5, dx);
    }
    return {segments:new Float32Array(segments), spans:new Float32Array(spans)};
  }

  // Sum in row-major order at float32 precision just like the eight
  // exposure prices in the Python renderer. Palette ties go to the first.
  function packTiles(surface, page, count = 240){
    const price = new Float32Array(8);
    for(let tile = 0; tile < count; tile++){
      const start = Math.floor(tile / 20) * 1280 + (tile % 20) * 8;
      // Independent accumulators keep the innermost loop off the heap.
      let p0=0, p1=0, p2=0, p3=0, p4=0, p5=0, p6=0, p7=0;
      for(let y = start; y < start + 1280; y += 160)for(let x = y; x < y + 8; x++){
        const i = surface[x] * 8;
        p0=f(p0+prices[i]);   p1=f(p1+prices[i+1]); p2=f(p2+prices[i+2]); p3=f(p3+prices[i+3]);
        p4=f(p4+prices[i+4]); p5=f(p5+prices[i+5]); p6=f(p6+prices[i+6]); p7=f(p7+prices[i+7]);
      }
      price[0]=p0;price[1]=p1;price[2]=p2;price[3]=p3;
      price[4]=p4;price[5]=p5;price[6]=p6;price[7]=p7;
      let palette = 0;
      for(let q = 1; q < 8; q++)if(price[q] < price[palette])palette = q;
      page[3840 + tile] = palette;
      let at = tile * 16;
      for(let y = start; y < start + 1280; y += 160){
        let pair = 0;
        for(let x = y; x < y + 8; x++)pair = (pair << 1) | ink[surface[x] * 8 + palette];
        page[at++] = pair; page[at++] = pair >> 8;
      }
    }
  }

  function shade(exposure){
    return clamp(Math.trunc(f(f(f(exposure) - f(.05)) * 7)), 0, 7) * 32;
  }
  function height(distance, level, top){
    return Math.trunc(f(f(top - f(distance * elevation[level])) * scale));
  }

  // A camera owns the immutable floor plan and a lazily rasterized page
  // for each pose. Per-ray and per-pixel workspaces are reused between pages.
  function camera(floor){
    const {segments, spans} = surfaces(floor);
    const {cells, turns, strides, walk, frames} = floor;
    const pages = Array(frames);
    const pixels = new Uint8Array(160 * 96);
    const depth = new Float32Array(160), u = new Uint8Array(160);
    const material = new Int32Array(160), exposure = new Uint8Array(160);
    const arches = new Float32Array(4), columns = new Uint8Array(4);

    function cast(x, y, ray){
      const {sx, sy} = ray;
      const fx = f(ray.fx), fy = f(ray.fy);
      const epsilon = f(.000001);
      depth.fill(100);
      for(let i = 0; i < segments.length; i += 8){
        const ax = f(segments[i] - x), ay = f(segments[i+1] - y);
        const ex = segments[i+2], ey = segments[i+3];
        const moment = f(f(ax * ey) - f(ay * ex));
        if(moment <= 0 || f(f(ax * fx) + f(ay * fy)) <= -1)continue;
        // Project both ends and keep a column of slack for single-precision
        // edge rounding. Skip the bound if a segment crosses the eye plane.
        const bx = ax+ex, by = ay+ey;
        const za = ax*fx + ay*fy, zb = bx*fx + by*fy;
        const first = za > .01 ? Math.max(0, Math.floor(79.5+focus*(ay*fx-ax*fy)/za)-1) : 0;
        const last = zb > .01 ? Math.min(160, Math.ceil(79.5+focus*(by*fx-bx*fy)/zb)+2) : 160;
        for(let col = first; col < last; col++){
          const rel = f(f(ax * sy[col]) - f(ay * sx[col]));
          if(rel < -epsilon)continue;
          const cross = f(f(sx[col] * ey) - f(sy[col] * ex));
          if(cross <= 0 || rel > f(cross + epsilon))continue;
          const z = f(moment / cross);
          if(z >= depth[col])continue;
          depth[col] = z;
          u[col] = clamp(f(segments[i+4] + f(segments[i+5] * f(rel / cross))), 0, 143);
          material[col] = i;
        }
      }
      for(let col = 0; col < 160; col++){
        const z = depth[col], i = material[col];
        if(z >= 100)throw Error('A ray escaped the walls.');
        const fog = f(f(1.03) - f(Math.max(0, f(z - f(.4))) * f(.204)));
        exposure[col] = shade(f(segments[i+7] * clamp(fog, f(.21), f(1.04))));
        material[col] = segments[i+6] * wallSize;
      }
    }

    function shell(x, y, ray, level){
      const {sx, sy} = ray;
      const top = f(roof - level), bottom = f(roof + level);
      for(let row = 0; row < 96; row++){
        // The floor intersection is a double precision plane. Heights on
        // walls, pillars, reflected glass and arches use single precision.
        const above = row < 48;
        const distance = (above ? roof - level : -level) / elevation[row];
        const light = shade(clamp(1.05 - distance * .255, .21, 1));
        const surface = above ? ceiling : pavement;
        let pos = row * 160;
        for(let col = 0; col < 160; col++, pos++){
          const z = depth[col], wall = material[col];
          if(distance >= z){
            const line = clamp(height(z, row, top), 0, 95);
            pixels[pos] = masonry[wall + line * 144 + u[col]] + exposure[col];
            continue;
          }
          const px = ((x + .5 + distance * sx[col]) * 128) & 127;
          const py = ((y + .5 + distance * sy[col]) * 128) & 127;
          const tone = surface[py * 128 + px];
          pixels[pos] = tone + light;
          if(above || tone <= 1)continue;
          const mirror = Math.trunc(f(f(bottom + f(z * elevation[row])) * scale));
          if(mirror < 0 || mirror >= 96)continue;
          const stripe = (py * 5 + (px >> 4)) % 7 - 3;
          const hue = masonry[wall + mirror * 144 + clamp(u[col] + stripe, 0, 143)];
          if(hue === 14 || hue === 15 || hue === 22 || hue === 23 || hue === 26 || hue === 27)
            pixels[pos] = hue - 1 + shade(.60);
        }
      }
    }

    function ribs(x, y, ray, level){
      const top = f(roof - level);
      for(let col = 0; col < 160; col++){
        const sx = ray.sx[col], sy = ray.sy[col];
        // A vault spans two adjacent cells. Keep the nearest four that lie
        // in front of the opaque wall. Draw back to front through the gaps.
        let n = 0;
        for(let i = 0; i < spans.length; i += 3){
          const cx = spans[i], cy = spans[i+1], alongX = spans[i+2];
          const t = alongX ? f(f(cx - x) / sx) : f(f(cy - y) / sy);
          if(!(t > f(.004) && t < depth[col]))continue;
          const where = alongX ? f(f(y + f(sy*t)) - cy) : -f(f(x + f(sx*t)) - cx);
          if(Math.abs(where) >= .5)continue;
          let slot = n;
          while(slot && arches[slot - 1] > t)slot--;
          if(slot === 4)continue;
          for(let j = Math.min(3, n); j > slot; j--){
            arches[j] = arches[j-1]; columns[j] = columns[j-1];
          }
          arches[slot] = t;
          columns[slot] = clamp(f(f(where + .5) * 144), 0, 143);
          if(n < 4)n++;
        }
        while(n){
          const t = arches[--n], column = columns[n];
          const light = shade(clamp(f(f(1.08) - f(t * f(.15))), f(.23), f(1.1)));
          for(let row = 0; row < 48; row++){
            const line = height(t, row, top);
            if(line < 0)continue;
            const pigment = arch[144 * Math.min(line, 95) + column];
            if(pigment !== 255)pixels[row*160 + col] = pigment + light;
          }
        }
      }
    }

    function project(page, x, y, {fx, fy}){
      // Reserve the central beam even in a room with many side branches.
      // The cartridge decides which of these eight positions contain an actor.
      const slots = [];
      for(let i = 0; i < cells.length; i++){
        const dx = cells[i][0] - x, dy = cells[i][1] - y;
        const z = dx*fx + dy*fy, across = dy*fx - dx*fy;
        if(z < .06)continue;
        const col = Math.trunc(80.5 + across * focus / z);
        if(col < -15 || col >= 176 || f(depth[clamp(col, 0, 159)] + f(.01)) < z)continue;
        const size = z < 1.25 ? 3 : z < 1.9 ? 2 : z < 3.3 ? 1 : 0;
        slots.push({side:Math.abs(across) > .001, z, x:col + 16, item:i + size * 64});
      }
      slots.sort((a, b) => a.side - b.side || a.z - b.z);
      if(slots.length > 8)slots.length = 8;
      slots.sort((a, b) => a.z - b.z);
      let j = 4080;
      for(const slot of slots){page[j++] = slot.x; page[j++] = slot.item}
    }

    function view(id){
      if(!Number.isInteger(id) || id < 0 || id >= frames)throw Error('Unknown camera position.');
      if(pages[id])return pages[id];
      let x, y, ray, level = eye;
      if(id < turns){
        [x, y] = cells[Math.floor(id / rays.length)];
        ray = rays[id % rays.length];
      }else{
        const offset = id - turns, step = offset % (walk - 1) + 1;
        const [p, d] = strides[Math.floor(offset / (walk - 1))];
        const [dx, dy] = vectors[d], amount = step / walk;
        x = cells[p][0] + dx * amount;
        y = cells[p][1] + dy * amount;
        level += rise[walk][step];
        ray = rays[d * kit.turn];
      }
      const page = new Uint8Array(4096);
      cast(f(x), f(y), ray);
      shell(x, y, ray, level);
      ribs(f(x), f(y), ray, level);
      packTiles(pixels, page);
      project(page, x, y, ray);
      return pages[id] = page;
    }
    return {key:floor.key, view};
  }

  function setFloor(project){
    const floor = planFloor(project);
    if(!active || floor.key !== active.key)active = camera(floor);
    const {cells, adj, background, walk, frames} = floor;
    Object.assign(kit, {cells, adj, background, walk, frames});
    writeChart(original, floor);
    return floor;
  }
  function lensView(id){return active.view(id)}

  async function drawFloor(rom, floor, progress){
    // This snapshot stays valid even if the editor moves to another map
    // while an export yields to the browser to update its progress bar.
    const source = active?.key === floor.key ? active : camera(floor);
    writeChart(rom, floor);
    const total = floor.frames;
    progress?.(0, total);
    let next = performance.now() + 16;
    for(let i = 0; i < total; i++){
      rom.set(source.view(i), kit.first + 4096*i);
      if((i & 7) === 7 && i+1 < total && performance.now() >= next){
        progress?.(i+1, total);
        await new Promise(resolve => setTimeout(resolve, 0));
        next = performance.now() + 16;
      }
    }
    progress?.(total, total);
  }
  return {loadLens, planFloor, setFloor, lensView, drawFloor, packTiles};
})();

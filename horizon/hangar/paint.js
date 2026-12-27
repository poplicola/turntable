// Landscape controls are part of the route. The same undo history covers
// drawing a whole stroke, changing a color and changing a ring.
let terrainTab = false;
const rules = config.landscape;
const terrainFields = {width:'River width', turn:'Bends', relief:'Cliff height', glints:'Glints', arcades:'Stone galleries', falls:'Waterfalls', mist:'Distance haze', occlusion:'Landmark occlusion'};
const materialNames = {sky:'Sky', water:'Water', land:'Land', rock:'Cliff', tower:'Tower'};
const seeded = () => Math.floor(Math.random() * 65536);
const currentStyle = () => landscape.profile(route().world, route().light);
const cssColor = triplet => 'rgb(' + triplet.join(',') + ')';
const cursors = {ridge:[0,8], stamp:[0,0], path:[0,0]};

function paintCanvas(canvas, values, palette) {
  const g = canvas.getContext('2d'), image = g.createImageData(canvas.width, canvas.height);
  for (let i = 0; i < values.length; i++) {
    const rgb = palette[values[i]];
    image.data[4*i] = rgb[0]; image.data[4*i+1] = rgb[1];
    image.data[4*i+2] = rgb[2]; image.data[4*i+3] = 255;
  }
  g.putImageData(image,0,0);
}

function freshCards() {
  const parent = $('landGallery'), light = route().light;
  for (const button of parent.children) {
    const w = rules.presets[button.dataset.name];
    const chosen = route().world && currentStyle().shape === w.shape;
    button.setAttribute('aria-pressed',Boolean(chosen));
    if (parent.dataset.light === light) continue;
    const s = landscape.profile(w, light);
    paintCanvas(button.querySelector('canvas'), landscape.thumbnail(s), landscape.inks(s, light));
  }
  parent.dataset.light = light;
}

function riverMap(s, palette) {
  const canvas = $('pathWorld'), ctx = canvas.getContext('2d');
  const shore = (i,side) => landscape.shore(s,i & 15,side);
  ctx.fillStyle = palette[17]; ctx.fillRect(0,0,512,152);
  for (let x = 0; x < 512; x++) {
    const u = (x + 496) & 511, i = u >> 5, f = u & 31;
    const bank = side => 76 + (shore(i,side) * (32-f) + shore(i+1,side) * f) / 32;
    const left = bank(-1), right = bank(1);
    ctx.fillStyle = palette[20]; ctx.fillRect(x,left-4,1,right-left+8);
    ctx.fillStyle = palette[13 + (i & 1)]; ctx.fillRect(x,left,1,right-left);
  }
  ctx.beginPath();
  for (let i = -1; i <= 16; i++) ctx.lineTo(16 + 32 * i, 76 + s.path[i & 15]);
  ctx.lineWidth = 2;
  ctx.setLineDash([5,5]); ctx.strokeStyle = '#fffce4'; ctx.stroke(); ctx.setLineDash([]);
  for (let i = 0; i < 16; i++) {
    ctx.fillStyle = '#163238'; ctx.fillRect(12 + 32*i, 72 + s.path[i], 8, 8);
    ctx.fillStyle = '#fffce4'; ctx.fillRect(14 + 32*i, 74 + s.path[i], 4, 4);
  }
  const r = route(), period = r.speed * 160;
  for (let i = 0; i < targets(r).length; i++) {
    const x = (16 + (340 + i*256) % period * 512 / period) % 512;
    const y = 76 + targets(r)[i].x;
    for (const p of [x, x - 512, x + 512]) {
      ctx.beginPath(); ctx.arc(p,y,i === selected ? 8 : 5,0,2*Math.PI);
      ctx.lineWidth = 6; ctx.strokeStyle = '#481334'; ctx.stroke();
      ctx.lineWidth = 3; ctx.strokeStyle = i === selected ? '#fff6bc' : '#ffb233'; ctx.stroke();
    }
  }
  if (canvas.matches(':focus-visible')) {
    ctx.strokeStyle = '#ffea73'; ctx.lineWidth = 3;
    ctx.strokeRect(cursors.path[0]*32+2, 2, 28, 148);
  }
  $('autoPath').disabled = !route().world.path;
  $('turnWorld').disabled = Boolean(route().world.path);
  if (route().world.path) $('turnReadout').textContent = 'Bends · drawn';
}

function inkDrawing() {
  const s = currentStyle(), palette = landscape.inks(s,route().light).map(cssColor);
  riverMap(s, palette);
  for (const [i,k] of rules.colors.entries()) {
    const at = [0,12,16,20,32][i];
    const strip = palette.slice(at,at+4).map((c,j) => c+' '+(25*j)+'% '+(25*j+25)+'%');
    $(k+'World').parentElement.style.setProperty('--ramp', 'linear-gradient(to right,' + strip.join(',') + ')');
  }
  const stamp = $('stampWorld'), ridge = $('ridgeWorld');
  const g = ridge.getContext('2d'), art = landscape.ridge(s);
  for (let y = 0; y < 16; y++) {
    for (let x = 0; x < 256; x++) {
      g.fillStyle = palette[8 + art[y * 256 + x]];
      g.fillRect(x*2, y*6, 2, 6);
    }
  }
  for (let i = 0; i < 32; i++) {
    g.fillStyle = '#fffce4';
    g.fillRect(i*16, Math.max(0, Math.min(93, 95 - s.ridge[i]*6)), 3, 3);
  }
  if (ridge.matches(':focus-visible')) {
    g.strokeStyle = '#ffea73'; g.lineWidth = 3;
    g.strokeRect(cursors.ridge[0] * 16 + 1.5, 1.5, 13, 93);
  }
  const ctx = stamp.getContext('2d');
  for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
      ctx.fillStyle = (x + y) & 1 ? '#9eb8b9' : '#bed0cc';
      ctx.fillRect(x*24, y*24, 24, 24);
    }
  }
  const sprite = landscape.sprite(s.stamp, 24);
  for (let y = 0; y < 24; y++) {
    for (let x = 0; x < 24; x++) {
      const pen = sprite.field[(y+4) * 24 + x];
      if (!pen) continue;
      ctx.fillStyle = palette[32 + pen];
      ctx.fillRect(x*8, y*8, 8, 8);
    }
  }
  ctx.fillStyle = '#45696055';
  for (let i = 1; i < 8; i++) {
    ctx.fillRect(i*24, 0, 1, 192); ctx.fillRect(0, i*24, 192, 1);
  }
  if (stamp.matches(':focus-visible')) {
    ctx.strokeStyle = '#ef5820'; ctx.lineWidth = 3;
    ctx.strokeRect(cursors.stamp[0]*24 + 1.5, cursors.stamp[1]*24 + 1.5, 21, 21);
  }
  $('stampBrush').value = Object.keys(rules.stamps).find(name =>
    rules.stamps[name].every((v,i) => v === s.stamp[i])) || '';
}

function drawLandscape() {
  if (!terrainTab) return;
  $('peekGate').textContent = targetLabel() + ' of ' + (isRescue(project)?route().rescues.length:targets().length);
  const custom = Boolean(route().world);
  $('landTools').classList.toggle('editing', custom);
  $('worldEditors').hidden = !custom;
  $('resetWorld').hidden = !custom;
  $('worldHeading').textContent = custom ? 'Your landscape' : 'Start a landscape';
  $('worldTip').textContent = custom ? 'Pick a new starting point or change the details below.' :
    'Choose a starting point to draw your own skyline and river. Your targets stay put.';
  $('anotherView').hidden = !custom;
  freshCards();
  if (!custom) return;
  const s = currentStyle();
  $('smoothWorld').checked = Boolean(s.smooth);
  $('treeLightWorld').checked = Boolean(s.tree_light);
  $('treeLightWorld').disabled = s.shape !== 'hills';
  for (const k of ['shape','seed','towers','copies','landmarks',...rules.colors]) $(k+'World').value = s[k];
  for (const [key,label] of Object.entries(terrainFields)) {
    $(key+'World').value = s[key];
    $(key+'Readout').textContent = label + ' · ' + s[key];
  }
  inkDrawing();
}

function paintingSurface(id, tool) {
  const canvas = $(id), hill = tool === 'ridge', river = tool === 'path';
  const width = hill ? 32 : river ? 16 : 8;
  const clamp = (n,hi) => Math.max(0,Math.min(hi,n));
  let prev = null, input = null, erase = false;
  function locate(e) {
    const r = canvas.getBoundingClientRect();
    const x = clamp(Math.floor((e.clientX - r.left) * width / r.width), width - 1);
    const f = (e.clientY - r.top) / r.height;
    if (river) return [x, clamp(Math.round(f * 152) - 44, 64) - 32];
    return [x, hill ? clamp(Math.round((1-f) * 16),16) : clamp(Math.floor(f * 8),7)];
  }
  function place(x,y) {
    if (hill || river) route().world[tool][x] = y;
    else if (erase) route().world.stamp[y] &= ~(128 >> x);
    else route().world.stamp[y] |= 128 >> x;
  }
  function begin(x,y) {
    stopFlight();
    remember();
    const s = currentStyle();
    route().world[tool] = s[tool].slice();
    erase = !hill && !river && Boolean(s.stamp[y] & (128 >> x));
    prev = [x, y];
    place(x,y);
  }
  function draw(e) {
    const [x,y] = locate(e), [x0,y0] = prev;
    const n = Math.max(1, Math.abs(x-x0), Math.abs(y-y0));
    for (let i = 1; i <= n; i++) {
      place(Math.round(x0 + (x-x0) * i / n), Math.round(y0 + (y-y0) * i / n));
    }
    prev = cursors[tool] = [x,y];
    inkDrawing();
  }
  canvas.onpointerdown = e => {
    if (e.button !== 0 || input !== null) return;
    input = e.pointerId;
    canvas.setPointerCapture(input);
    begin(...locate(e)); draw(e);
  };
  canvas.onpointermove = e => { if (e.pointerId === input) draw(e); };
  canvas.onpointerup = e => {
    if (e.pointerId !== input) return;
    draw(e); input = null; refresh(true);
  };
  canvas.onlostpointercapture = canvas.onpointercancel = e => {
    if (e.pointerId !== input) return;
    input = null; refresh(true);
  };
  canvas.onfocus = canvas.onblur = () => { if (route().world) inkDrawing(); };
  canvas.onkeydown = e => {
    const k = e.key;
    if (!['ArrowRight','ArrowLeft','ArrowUp','ArrowDown',' ','Enter'].includes(k)) return;
    e.preventDefault();
    const cell = cursors[tool];
    if (k === 'ArrowRight' || k === 'ArrowLeft') {
      cell[0] = clamp(cell[0] + (k === 'ArrowRight' ? 1 : -1),width-1);
    } else if (river && (k === 'ArrowUp' || k === 'ArrowDown')) {
      cell[1] = clamp(currentStyle().path[cell[0]] + (k === 'ArrowUp' ? -1 : 1) + 32,64) - 32;
      begin(...cell); refresh(true);
    } else if (hill && (k === 'ArrowUp' || k === 'ArrowDown')) {
      cell[1] = clamp(currentStyle().ridge[cell[0]] + (k === 'ArrowUp' ? 1 : -1),16);
      begin(...cell); refresh(true);
    } else if (!hill && (k === 'ArrowUp' || k === 'ArrowDown')) {
      cell[1] = clamp(cell[1] + (k === 'ArrowDown' ? 1 : -1),7);
    } else if (!hill && !river) {
      begin(...cell); refresh(true);
    }
    inkDrawing();
    const s = currentStyle(), x = cell[0], y = cell[1];
    status(river ? 'Bend '+(x+1)+' · position '+s.path[x] :
      hill ? 'Peak '+(x+1)+' · height '+s.ridge[x] :
      'Column '+(x+1)+' · row '+(y+1)+' · '+(s.stamp[y] & (128 >> x) ? 'painted' : 'empty'));
  };
}

function setupLandscapes() {
  const switchTab = terrain => {
    terrainTab = terrain;
    $('ringTools').hidden = terrain; $('landTools').hidden = !terrain;
    $('ringTab').setAttribute('aria-pressed', !terrain);
    $('worldTab').setAttribute('aria-pressed', terrain);
    if (terrain) $('landTools').before($('sharedFields'));
    else $('landTools').after($('sharedFields'));
    $('anotherView').hidden = !terrain;
    refresh();
  };
  $('ringTab').onclick = () => switchTab(false);
  $('worldTab').onclick = () => switchTab(true);
  $('nextSample').onclick = $('anotherView').onclick = () => {
    selected = (selected + 1) % targets().length;
    refresh();
  };
  for (const name of Object.keys(rules.presets)) {
    const b = document.createElement('button'), canvas = document.createElement('canvas');
    b.dataset.name = name;
    canvas.width = 160; canvas.height = 88;
    canvas.setAttribute('aria-hidden', 'true');
    b.append(canvas, name === 'Moon harbor' ? 'Harbor' : name);
    b.onclick = () => edit(() => { route().world = copy(rules.presets[name]); });
    $('landGallery').append(b);
  }
  $('smoothWorld').onchange = () => edit(() => { route().world.smooth = $('smoothWorld').checked ? 1 : 0; });
  $('treeLightWorld').onchange = () => edit(() => { route().world.tree_light = $('treeLightWorld').checked ? 1 : 0; });
  $('resetWorld').onclick = () => edit(() => { delete route().world; });
  $('shuffleWorld').onclick = () => edit(() => { route().world.seed = seeded(); });
  $('autoPath').onclick = () => edit(() => { delete route().world.path; });
  $('fitRiver').onclick = () => {
    edit(() => landscape.fitRings({...route(),gates:targets()}));
    status('Moved the targets over the channel. Their heights stayed the same.');
  };
  $('resetRidge').onclick = () => edit(() => { route().world.ridge = landscape.skyline(seeded()); });
  $('flipStamp').onclick = () => edit(() => {
    route().world.stamp = currentStyle().stamp.map(n => {
      let out = 0;
      for (let i = 0; i < 8; i++) out |= ((n >> i) & 1) << (7-i);
      return out;
    });
  });
  $('wipeStamp').onclick = () => edit(() => { route().world.stamp = Array(8).fill(0); });
  for (const shape of rules.shapes) $('shapeWorld').add(new Option(shape[0].toUpperCase()+shape.slice(1),shape));
  $('stampBrush').add(new Option('My drawing',''));
  $('stampBrush').options[0].disabled = true;
  for (const k of Object.keys(rules.stamps)) $('stampBrush').add(new Option(k,k));
  $('stampBrush').onchange = e => edit(() => { route().world.stamp = rules.stamps[e.target.value].slice(); });
  for (const k of ['shape','seed','towers','copies','landmarks']) {
    $(k+'World').onchange = e => edit(() => {
      const val = e.target.value;
      route().world[k] = k === 'shape' || k === 'landmarks' ? val : val === '' ? NaN : Number(val);
    });
  }
  for (const [k,name] of Object.entries(terrainFields)) {
    const label = document.createElement('label'), input = document.createElement('input');
    const caption = document.createElement('span');
    caption.id = k + 'Readout'; input.id = k + 'World';
    input.type = 'range'; [input.min,input.max] = rules.bounds[k];
    label.append(caption,input);
    if (k === 'occlusion') label.style.gridColumn = '1 / -1';
    $('worldSliders').append(label);
    let changed = false;
    input.oninput = () => {
      if (!changed) remember();
      changed = true; route().world[k] = Number(input.value);
      caption.textContent = name + ' · ' + input.value;
      inkDrawing(); reshoot(true);
    };
    input.onchange = input.onblur = () => { changed = false; };
  }
  for (const k of rules.colors) {
    const label = document.createElement('label'), input = document.createElement('input');
    input.type = 'color'; input.id = k + 'World';
    label.append(materialNames[k], input);
    $('worldColors').append(label);
    input.onchange = () => edit(() => { route().world[k] = input.value; });
  }
  paintingSurface('pathWorld','path');
  paintingSurface('ridgeWorld','ridge');
  paintingSurface('stampWorld','stamp');
}

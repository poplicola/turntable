// Compare standard Skyway pages with a temporally stable candidate.
// Both share the same render and the cartridge uses the same page layout.
#define SKYWAY_RENDER_ONLY
#include "coast.cpp"
#include <cstring>

using Picture = array<U, W * H>;
using Pixels = array<U, 64>;
int cc[32][32], weight[33][32];
// Fixed parameters from the 176-tile comparison. Cost units are squared RGB555
// distance.
constexpr int penalty = 16, penaltyQ = 10, exact = 48, center = 3;
Picture prior{}, priorIdeal{};
bool has_prior = false;
int dist(int x, int v, int z) {
  return cc[x][v] + weight[z][v] + (cc[x][v] ? exact : 0);
}
struct Choice {
  int id, p, e;
  int flag = 0;
};
struct Cell {
  Pixels ids{}, ideal{}, reference{};

  int p = 0, weight = 2, lower = 0;
  int near[8][64] = {}, lo[8] = {};
};
int hi(int x, int i) { return (x >> (i * 8)) & 248; }
void prepare() {
  init();
  for (int i = 0; i < 32; i++)
    for (int j = 0; j < 32; j++) {
      int dr = hi(pal[i], 2) - hi(pal[j], 2),
          dg = hi(pal[i], 1) - hi(pal[j], 1),
          db = hi(pal[i], 0) - hi(pal[j], 0);
      cc[i][j] = (2 * dr * dr + 3 * dg * dg + db * db) / 64;
    }
}
int address(int c, int j) {
  return (c / 20 * 8 + j / 8) * W + (c % 20 * 8 + j % 8);
}
Tile encode(const Pixels &px) {
  Tile a{};
  for (int i = 0; i < 64; i++)
    for (int z = 0; z <= 1; z++)
      a[(i / 8) * 2 + z] |= ((px[i] >> z) & 1) << (7 - (i & 7));
  return a;
}
void make(Cell &c, const Picture &art, int k) {

  int prices[8] = {};
  for (int j = 0; j < 64; j++) {
    int at = address(k, j);
    int a = art[at];
    c.ids[j] = a;
    int z = c.reference[j] =
        (has_prior && !cc[priorIdeal[at]][a]) ? prior[at] : 32;

    for (int p = 0; p < 8; p++) {
      int best = 65535;
      for (int s = 0; s < 4; s++)
        best = min(best, dist(a, p * 4 + s, z));
      c.near[p][j] = best;
      c.lo[p] += best;
      prices[p] += best;
    }
  }

  c.weight =
      (k % 20 >= 4 && k % 20 <= 15 && k / 20 >= 4 && k / 20 <= 14) ? center : 2;
  c.p = min_element(prices, prices + 8) - prices;
  c.lower = *min_element(c.lo, c.lo + 8);
  for (int j = 0; j < 64; j++) {
    int id = 0;
    while (dist(c.ids[j], c.p * 4 + id, c.reference[j]) != c.near[c.p][j])
      id++;
    c.ideal[j] = id;
  }
}
int error(const Cell &c, const Pixels &t, int p, int limit) {
  int e = c.lo[p];
  if (e >= limit)
    return e;
  for (int j = 0; j < 64; j++) {
    e += dist(c.ids[j], p * 4 + t[j], c.reference[j]) - c.near[p][j];
    if ((j & 7) == 7 && e >= limit)
      return e;
  }
  return e;
}
void choose(const Picture &art, U *page, int parity) {
  vector<Cell> cells(360);
  for (int k = 0; k < 360; k++)
    make(cells[k], art, k);
  vector<Choice> choices(360, {-1, 0, 10000000});
  vector<Pixels> pool;
  auto add = [&](const Pixels &px) {
    Tile tile = encode(px);
    int id = pool.size();
    copy(tile.begin(), tile.end(), page + id * 16);
    pool.push_back(px);
    for (int flag = 0; flag < 4; flag++) {
      int mask = ((flag & 1) ? 7 : 0) ^ ((flag & 2) ? 56 : 0);
      Pixels trial{};
      for (int j = 0; j < 64; j++)
        trial[j] = px[j ^ mask];
      if (flag && px == trial)
        continue;
      for (int k = 0; k < 360; k++) {
        auto &c = cells[k];
        auto &best = choices[k];
        if (best.e == 0)
          continue;
        int v = error(c, trial, c.p, best.e + c.lower) - c.lower;
        if (v < best.e)
          best = {id, c.p, v, flag};
        if (best.e) {
          for (int p = 0; p < 8; p++)
            if (p != c.p && c.lo[p] - c.lower < best.e) {
              int q = error(c, trial, p, best.e + c.lower) - c.lower;
              if (q < best.e)
                best = {id, p, q, flag};
            }
        }
      }
    }
  };
  for (U p = 0; p < 4; p++) {
    Pixels px;
    px.fill(p);
    add(px);
  }
  while (int(pool.size()) < 176) {
    int pick = -1;
    long long highest = 0;
    for (int k = 0; k < 360; k++) {
      auto &c = cells[k];
      long long s = 1LL * choices[k].e * c.weight;
      if (s > highest) {
        highest = s;
        pick = k;
      }
    }
    if (pick < 0)
      break;
    add(cells[pick].ideal);
  }
  for (int k = 0; k < 360; k++) {
    auto best = choices[k];
    if (best.id < 0 || best.id >= 176)
      abort();
    for (int j = 0; j < 64; j++)
      prior[address(k, j)] =
          best.p * 4 + pool[best.id][j ^ ((best.flag & 1) ? 7 : 0) ^
                                     ((best.flag & 2) ? 56 : 0)];
    int at = k / 20 * 32 + k % 20;
    page[2816 + at] = best.id ^ 128;
    page[3392 + at] = best.p + parity * 8 + 32 * best.flag;
  }
}

// Draw each pose once. Save the uncompressed target and both candidate pages.
// The 128 object bytes are intentionally outside this comparison.
int main(int argc, char **argv) {
  if (argc != 5)
    return 1;
  FILE *in = fopen(argv[1], "rb");
  if (!in)
    return 2;
  vector<Pose> poses;
  Pose pose;
  while (poses.size() <= 1537 && fread(&pose, sizeof pose, 1, in) == 1)
    poses.push_back(pose);
  fclose(in);
  if (poses.size() < 121 || poses.size() > 1537)
    return 3;
  rng.seed(static_cast<uint32_t>(strtoul(argv[4], nullptr, 10)));
  prepare();
  scene(poses);
  for (int u = 0; u < 32; u++)
    for (int w = 0; w < 32; w++)
      weight[u][w] =
          (cc[u][w] > 0 ? penalty : 0) + (cc[u][w] * penaltyQ + 50) / 100;
  FILE *out = fopen(argv[2], "wbx");
  if (!out)
    return 4;
  for (int c : pal) {
    int value = ((c & 248) << 7) | ((c >> 6) & 992) | (c >> 19);
    fputc(value & 255, out);
    fputc(value >> 8, out);
  }
  for (size_t i = 0; i + 1 < poses.size(); i++) {
    Canvas buf;
    buf.cam = poses[i];
    buf.f = atof(argv[3]);
    buf.draw();
    Picture target{};
    memcpy(target.data(), buf.pix, target.size());
    U base[4096] = {}, dest[3968] = {};
    pack(buf, base, i & 1);
    choose(target, dest, i & 1);
    has_prior = true;
    priorIdeal = target;
    if (fwrite(target.data(), 1, target.size(), out) != target.size() ||
        fwrite(base, 1, 3968, out) != 3968 ||
        fwrite(dest, 1, 3968, out) != 3968)
      return 5;
  }
  return fclose(out) != 0;
}

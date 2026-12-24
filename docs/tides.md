# Bring a sandbar out of the water

Hold **B** and tap **Right** to turn the island a quarter turn. The sandbar comes up. Walk across, then turn the island back to open the bridge.

Here’s a tiny puzzle you can paste into the editor or save as `shoal.json`.

```json
{
  "title": "SHOAL RUN",
  "camera": "perspective",
  "map": [
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~@.===.*.+.>~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~"
  ],
  "tides": [
    {"x": 4, "z": 7, "bearing": 1},
    {"x": 5, "z": 7, "bearing": 1},
    {"x": 6, "z": 7, "bearing": 1}
  ],
  "bridges": [{"x": 10, "z": 7, "bearing": 0}]
}
```

Count from zero in the top left. Paint up to 16 trail tiles (`=`) at height 0. Give them all the same bearing, even on separate sandbars.

| Bearing | How to reach low tide from the starting view |
|---|---|
| 0 | Start here |
| 1 | Turn right once |
| 2 | Turn twice |
| 3 | Turn left once |

You can put tidal tiles next to one another. Leave a dry tile before a turning bridge or an overpass, so the player has somewhere to stand. Keep patrols on shore. You can turn, take off and land on solid ground.

With the connector, pass the list as `settings.tides` in `edit_world`. Send an empty list to clear it.

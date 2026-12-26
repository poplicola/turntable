# Kitefall and connected islands

Kitefall opens at dawn. The village has lost its kites and Nell needs a pilot. Your guide changes the trip, right down to which island you visit next.

From the toolkit folder, run

```sh
python start.py quest Kitefall
```

Use a fresh folder. You'll find the playable cartridge in `Kitefall/builds/run-001/`. The default seed is 707. A full build plays through the day, night and sky missions, then starts over with the second guide. Open `Logbook.html` and switch between Lark and Rook to see what happens on the same island with each guide. The pictures come from both playthroughs.

## Take the first trip

Press Start to land. You can skip the approach with Start. Hold A to follow the path or use the D-pad. Look for the arrow over Nell. When you reach her, release A and tap it again.

| Guide | Preview | What changes |
| --- | --- | --- |
| Lark | A | You get more time to react. The Wind Mill comes before Frost Line. |
| Rook | B | He takes the first hit on each island. You'll go to Frost Line first. |

Press A to confirm the preview or B to go back. To change guides later, revisit Nell after clearing the first island.

- When the claw raises its arms, wait for the dive. Tap B to block a claw or Up to dodge a moth. Then tap A to counter. If your guide or a ward takes the hit, you've got as long as you need to strike back. B takes you back to safety.
- Each cleared island gives you a keepsake. At a later stop you can trade the last one for a ward, which absorbs a hit. To see what you're carrying and where to go, press Start, then Right.
- Bring Nell a spare keepsake from a later island. The Wind Pin lets you launch with B+A anywhere on the day route without waiting for the usual flight unlock. You'll still need a safe place to land.
- On the storm course, listen for the wind to rise. Hold A to brace. If the gate looks close but you can't reach it on foot, follow the pulsing arrow around the ledge. Select toggles the guide.
- Against the Wyrm, hold B and tap Left or Right to aim. Tap A when you're lined up. If you miss a wave of fire, a ward can save you once. Tap B during the next wave to block it and rearm your next ward.
- At the start of a duel or after a defeat, B returns you to your last pickup. Use A to fight or retry.

The cartridge saves pickups and gifts automatically. On a storm island, you'll restart on the dock with your remaining rings. If you lose a shield in the arena, the last safe walking checkpoint stays put.

## Write your own trip

To start with your own title and the standard island art, use

```sh
python start.py new Moonpost --title MOONPOST --quest --count 4 --seed 35 --maps-only
```

If you already have a folder of compatible maps, you can add the story separately. This writes a new `maps/quest/story.json` and leaves your terrain files alone. It stops if the story already exists.

```python
from pathlib import Path
import quest

quest.attach(Path("Existing/maps"))
```

Edit the story in a text editor. Each page is a pair of lines up to 20 characters each. Use uppercase letters, spaces and digits 1 through 5. Names can be up to eight characters and gifts up to nine.

| Field | What to put there |
| --- | --- |
| `partners` | Two different names. The first guide gives extra time. The second takes a hit. |
| `hook` | A page to introduce your trip. |
| `routes` | Two lists of island numbers. Start at 1, finish at the last island and visit each once. With four or five islands you can change the order in the middle. |
| `stops` | One entry per day map in filename order. Keep this order even when the routes differ. |
| `npc`, `actor` | Name the island's contact and choose `skipper`, `hare` or `gull`. On foot, the first pickup leads to this meeting. |
| `gift`, `enemy` | Give every island a unique keepsake. Choose `claw`, `moth` or `none`. A fight needs a second walking pickup. |
| `talk`, `thanks` | Two pages per field, one for each guide in order. The first field covers the meeting and the second covers the gift. |

Use two to five untimed day islands and start on foot. A storm island skips the meeting, so give it `"enemy": "none"`. Night and sky keep their own challenges. If you rename a contact, check the title text in the corresponding day map too.

```sh
python start.py check Moonpost/maps
python start.py build Moonpost/maps
python start.py expand Moonpost/maps MoonpostPlus --count 5 --seed 35
```

Expansion keeps your stops and inserts new ones before the finale. A change to the story or the route can give the cartridge a new save ID. Keep the previous ROM and save together if you're in the middle of a game.

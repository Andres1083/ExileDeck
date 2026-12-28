<p align="center">
  <img src="docs/banner.jpg" alt="ExileDeck — Path of Exile 2 Price Checker & Overlay for Steam Deck" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/skonuksal/ExileDeck/releases/latest"><img src="https://img.shields.io/github/v/release/skonuksal/ExileDeck?style=for-the-badge&color=64d5bd&labelColor=0c1720" alt="Latest Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/skonuksal/ExileDeck?style=for-the-badge&color=ffce6b&labelColor=0c1720" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Steam%20Deck-Decky%20Loader-1a9fff?style=for-the-badge&labelColor=0c1720" alt="Steam Deck Decky Loader" />
  <img src="https://img.shields.io/badge/Path%20of%20Exile%202-Trade%20%2B%20poe.ninja-c89b3c?style=for-the-badge&labelColor=0c1720" alt="Path of Exile 2" />
</p>

**ExileDeck** is a controller-native **Path of Exile 2** price checker and **PoE Overlay**-style Decky Loader plugin built for **Steam Deck** Gaming Mode. Price-check rare gear, uniques, gems, currency, and Expedition Runeshape rewards—and inspect live market listings side-by-side—without ever leaving the game.

> *This product isn't affiliated with or endorsed by Grinding Gear Games in any way.*

---

## Live on Steam Deck (Gaming Mode)

<p align="center">
  <img src="docs/screenshot.png" alt="ExileDeck running live on Steam Deck over Path of Exile 2" width="96%" />
</p>

### Highlights
- **Compact, controller-native PoE Overlay**: Press **`F9`** (configurable) on any item to open an interactive overlay directly over Path of Exile 2. Navigate with **D-Pad / Stick**, jump seamlessly between **Lowest Listings** and **Modifiers** with **D-Pad Left / Right**, toggle mods with **A**, nudge minimum rolls with **`−` / `+`**, and press **B** to return straight to the game.
- **Live Competitor Item Inspector**: Press **A** on any listing under *Lowest Listings* to inspect that listed item's actual PoE 2 modifiers, tiers (`[P1]`, `[S2]`), implicits, enchants, runes, item level, and corruption state—so you can see *why* another player priced it at 2 Divine.
- **Smart PoE 2 Mod Parsing & Ranking**: Recognizes `explicit`, `implicit`, `enchant`, `rune`, `fractured`, and `desecrated` modifiers, two-value flat damage rolls (`Adds # to # ... Damage`), mod tiers, `Item Level`, `Corrupted` state, and item classes (`Any Gauntlets` vs `Exact Base`). Auto-search ranks high-value PoE 2 stats (`+Level of Skills`, `Movement Speed`, `Spirit`, `Rarity`, flat damage, crit, life/ES, resistances) first.
- **Real PoE 2 Currency Icons**: Displays official PoE 2 currency orb icons (Chaos, Exalted, Divine, Vaal, Regal, etc.) alongside median asks, ranges, match counts, and listing ages (`4m`, `18m`, `1h`) to spot price-fixers instantly.
- **GGG Rate-Limit Guard & Smart Caching**: Reads live `X-Rate-Limit-Ip` headers from `pathofexile.com`, persists cooldown state safely, caches search/fetch results and static currency metadata locally, and caps auto-search queries to protect you from long HTTP 429 penalties.
- **Gem Lookup & 1-Button Expedition Runeshape OCR (`F10`)**: Look up any cut/uncut gem by level, quality, support sockets, and corruption—or press **`F10`** on Expedition Runeshape screens for instant in-memory local OCR stack totals with zero saved screenshots.

---

## Install & Update (Gaming Mode)

1. Open **DeckyHub → Search & Install** and search for `skonuksal/ExileDeck`.
2. Install the latest release ZIP and confirm in Decky Loader.
3. Track `skonuksal/ExileDeck` in DeckyHub to receive updates automatically under **Updates**.
4. Open **… → Decky → ExileDeck**, verify your **League**, and map a rear grip button (e.g. `L4` or `R4`) in Steam Input to **`F9`** (default hotkey—avoids PoE 2's `F8` conflicts).

*Alternative*: download `ExileDeck-x.y.z.zip` from [Releases](https://github.com/skonuksal/ExileDeck/releases/latest) and install via Decky Loader's Developer menu.

---

## Controls & Usage

### Gear, Uniques, Gems & Currency (`F9`)
- Map a Steam Deck rear button (e.g. `L4`) in Steam Input to **`F9`** (configurable to `F9`, `F10`, `F11`, `F7`, `F6`, or `F8` in ExileDeck settings).
- Hover/select an English item in Path of Exile 2 and press **`F9`**.
- ExileDeck sends one clean `Ctrl+Alt+C` chord to the focused PoE 2 window via XTest and reads the X11 clipboard once.
- Inside the **Interactive Overlay**:
  - **D-Pad Left / Right**: Switch between **Lowest Listings** and **Modifiers**.
  - **A on a Listing**: Open the **Competitor Item Inspector** to view that listing's full mods and tiers.
  - **A on a Modifier**: Toggle the modifier ON/OFF.
  - **`−` / `+`**: Fine-tune each active modifier's minimum roll threshold.
  - **Action & Filter Chips**: Quick-apply `Auto`, `All Mods`, `Clear`, cycle `Min %` (`100% / 90% / 80% / 70% / 60% / Any`), toggle `Any Class` vs `Exact Base`, `iLvl`, `Corrupted`, `Online / All`, and hit **Search** to re-query live.
  - **B**: Close the overlay and return controller focus immediately to PoE 2.
- **Currency items** show instant per-unit `poe.ninja` exchange quotes directly on the HUD.

### Gem Lookup
- Enable **Gem lookup** in ExileDeck's Decky panel to search any cut or uncut gem by name, level, quality, support sockets, and corruption without owning the gem.

### Expedition · Runeshape Combinations (`F10`)
- Map a second rear button (e.g. `R4`) to **`F10`**.
- With the left-hand Runeshape reward list visible, press **`F10`**.
- ExileDeck captures a single frame directly in memory via Gamescope PipeWire (with X11 fallback)—**no Steam screenshots saved**—runs bundled local Tesseract OCR, and draws 15-second per-stack totals right next to each reward (**gold** = highest priced row, **N/A** = unlisted/unreadable).

---

## Privacy & Limits

- Runeshape frames are processed **locally in memory**; no images are saved or uploaded.
- Only league, market category, and applicable item search filters are sent to `pathofexile.com` or `poe.ninja`. No login cookies or account credentials are requested.
- Gear and gem queries use the trade website's undocumented endpoints, which can change or rate-limit. Review [GGG's third-party policy](https://www.pathofexile.com/developer/docs#policy) before use. No game memory reads, file edits, or automated NPC browsing.

---

## Development

```bash
npm ci --ignore-scripts
python3 -m unittest
node_modules/.bin/tsc --noEmit
npm run pack
```

Requires Node 22, Python 3.11+, and a recent Decky Loader. Runtime uses X11, XFixes, XTest, Xext, and Cairo on SteamOS. Pushing a `vX.Y.Z` tag triggers `.github/workflows/release.yml` to test, typecheck, pack, and publish the installable ZIP release.

---

## Credits

- Build setup adapted from [poe2-price-checker](https://github.com/IKrasnodymov/poe2-price-checker) (MIT).
- Gamescope overlay approach informed by [poe-deck](https://github.com/Stonkszilla/poe-deck).
- Runeshape row detection, crops, and stack parser adapted from [scalpel-expedition](https://github.com/portlek/scalpel-expedition/tree/799b0d733e335aa164439d16408e40e367c43e45) (MIT).
- Local OCR powered by `tesseract.js-core` (Apache-2.0) and `@tesseract.js-data/eng`. See `licenses/`.

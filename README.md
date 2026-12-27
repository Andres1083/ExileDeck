<p align="center">
  <img src="docs/banner.jpg" alt="ExileDeck — Path of Exile 2 Price Checker & Overlay for Steam Deck" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/skonuksal/ExileDeck/releases/latest"><img src="https://img.shields.io/github/v/release/skonuksal/ExileDeck?style=for-the-badge&color=64d5bd&labelColor=0c1720" alt="Latest Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/skonuksal/ExileDeck?style=for-the-badge&color=ffce6b&labelColor=0c1720" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Steam%20Deck-Decky%20Loader-1a9fff?style=for-the-badge&labelColor=0c1720" alt="Steam Deck Decky Loader" />
  <img src="https://img.shields.io/badge/Path%20of%20Exile%202-Trade%20%2B%20poe.ninja-c89b3c?style=for-the-badge&labelColor=0c1720" alt="Path of Exile 2" />
</p>

**ExileDeck** is an interactive, controller-native **Path of Exile 2** price checker and **PoE Overlay**-style Decky Loader plugin for **Steam Deck** (Gaming Mode). Price-check gear, uniques, gems, currency, and Expedition Runeshape rewards without leaving the game.

> *This product isn't affiliated with or endorsed by Grinding Gear Games in any way.*

---

## Interactive PoE Overlay on Steam Deck

<p align="center">
  <img src="docs/overlay-preview.jpg" alt="ExileDeck Interactive PoE Overlay Preview" width="92%" />
</p>

### Highlights
- **Controller-native PoE Overlay popup**: Tap **F9** (configurable) on any item to open a full interactive overlay right over Path of Exile 2. Navigate with **D-Pad / Stick**, toggle mods with **A**, adjust each mod's minimum roll with **`−` / `+`**, and press **B** to return straight to the game.
- **Smart PoE 2 mod parsing & priority**: Recognizes `explicit`, `implicit`, `enchant`, `rune`, `fractured`, and `desecrated` modifiers, two-value flat damage mods (`Adds # to # ... Damage`), mod tiers (`[T1]`, `[T2]`), `Item Level`, `Corrupted` state, and item classes (`Any Boots` vs `Exact Base`). Auto-search ranks high-value PoE 2 stats (`+Level of Skills`, `Movement Speed`, `Spirit`, `Rarity`, flat damage, crit, life/ES, resistances) first.
- **Real PoE 2 currency icons & lowest listings**: Displays official PoE 2 currency orb icons (Exalted, Divine, Chaos, Vaal, Regal, etc.) alongside median asks, ranges, and the lowest individual listings with listing age (`4m`, `18m`, `1h`) to spot price-fixers immediately.
- **Optional click-through Gamescope HUD**: Turn off *Interactive overlay* in ExileDeck settings if you prefer a non-blocking click-through HUD showing active/inactive mods without taking controller focus.
- **Gem Lookup & Expedition Runeshape OCR**: Search cut/uncut gems by level, quality, support sockets, and corruption—or snap a screenshot (`Steam + R1`) in Expedition Runeshape screens for instant local OCR stack totals.

---

## Install & Update (Gaming Mode)

1. Open **DeckyHub → Search & Install** and search for `skonuksal/ExileDeck`.
2. Install the latest release ZIP and confirm in Decky Loader.
3. Track `skonuksal/ExileDeck` in DeckyHub to receive updates automatically under **Updates**.
4. Open **… → Decky → ExileDeck**, verify your **League**, and map a rear grip button (e.g. `L4` or `R4`) in Steam Input to **`F9`** (default hotkey—avoids PoE 2's `F8` conflicts).

*Alternative*: download the installable `ExileDeck-x.y.z.zip` from [Releases](https://github.com/skonuksal/ExileDeck/releases/latest) and install via Decky Loader's Developer menu.

---

## Usage

### Gear, Uniques, Gems & Currency (`F9`)
- Map a rear button in Steam Input to **`F9`** (you can change the hotkey between `F9`, `F10`, `F11`, `F7`, `F6`, or `F8` inside ExileDeck).
- Hover/select an English item in Path of Exile 2 and press **`F9`**.
- ExileDeck sends one clean `Ctrl+Alt+C` chord to the focused PoE 2 window via XTest and reads the X11 clipboard once.
- **Interactive Overlay (default)**: Opens with full Steam Deck controller focus.
  - **D-Pad + A**: Toggle individual modifiers ON/OFF.
  - **`−` / `+`**: Fine-tune each active modifier's minimum roll threshold.
  - **Filter chips**: Cycle `Min Roll %` (`100% / 90% / 80% / 70% / 60% / Any`), toggle `Class vs Exact Base`, `iLvl`, `Corrupted`, and `Online / Offline`.
  - **Search**: Re-query PoE 2 Trade live.
  - **B**: Close overlay and immediately return controller focus to PoE 2.
- **Currency items** use per-unit `poe.ninja` exchange quotes.

### Gem Lookup
- Enable **Gem lookup** in ExileDeck to search any cut or uncut gem by name, level, quality, support sockets, and corruption without owning the gem.

### Expedition · Runeshape Combinations (`F10`, no Steam screenshots!)
- Map a second rear button (e.g. `R4`) to **`F10`** (configurable in ExileDeck).
- With the left-hand Runeshape reward list visible, press **`F10`**.
- ExileDeck captures a single frame directly in memory via Gamescope PipeWire (with X11 fallback)—**zero Steam screenshots saved**—runs bundled local Tesseract OCR, and draws 15-second per-stack totals right next to each reward (**gold** = highest priced row, **N/A** = unlisted/unreadable).
- An optional **Steam + R1 fallback** toggle is also available in ExileDeck if direct capture is unavailable on your setup.

---

## Privacy & Limits

- Screenshots are processed **locally in memory**; no images are uploaded.
- Only league, market category, and applicable item search filters are sent to `pathofexile.com` or `poe.ninja`. No login cookies are requested.
- Gear and gem queries use the trade website's undocumented endpoints, which can change or rate-limit. Review [GGG's third-party policy](https://www.pathofexile.com/developer/docs#policy) before use. No game memory reads, file edits, or automated NPC browsing.

---

## Development

```bash
npm ci --ignore-scripts
python3 -m unittest
node_modules/.bin/tsc --noEmit
npm run pack
```

Requires Node 22, Python 3.11+, and a recent Decky Loader. Runtime uses X11, XFixes, XTest, Xext, and Cairo on SteamOS. Pushing a `vX.Y.Z` tag triggers `.github/workflows/release.yml` to build and attach the installable ZIP.

---

## Credits

- Build setup adapted from [poe2-price-checker](https://github.com/IKrasnodymov/poe2-price-checker) (MIT).
- Gamescope overlay approach informed by [poe-deck](https://github.com/Stonkszilla/poe-deck).
- Runeshape row detection, crops, and stack parser adapted from [scalpel-expedition](https://github.com/portlek/scalpel-expedition/tree/799b0d733e335aa164439d16408e40e367c43e45) (MIT).
- Local OCR powered by `tesseract.js-core` (Apache-2.0) and `@tesseract.js-data/eng`. See `licenses/`.

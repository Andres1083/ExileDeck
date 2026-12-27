# DeckQuote

An experimental English-language Decky Loader plugin for Path of Exile 2 on Steam Deck. It draws prices over Gaming Mode using Gamescope. This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

## Install and update in Gaming Mode

1. In DeckyHub open **Search & Install** and search for `skonuksal/DeckQuote`. Install the latest ZIP and confirm in Decky Loader. If you installed 0.2.x manually, install the GitHub version once to establish the repository association.
2. Track this repository in DeckyHub. It checks releases automatically. Confirm updates from **Updates**. No custom updater or root flag is used.
3. Open **… → Decky → DeckQuote**, verify the league and enable **Runeshape scan**.

Alternative installation: use the single plugin ZIP from [Releases](https://github.com/skonuksal/DeckQuote/releases/latest) in Decky Loader's Developer menu. GitHub's source archives are for developers.

## Expedition · Runeshape Combinations

With the left-hand reward list visible, press **Steam + R1** once and keep the page still. Alternatively map a rear button to Steam's **Take Screenshot** action. Don't use the item-copy shortcut in a vendor menu. Steam may show its own screenshot notification. DeckQuote uses no Steam notification for prices.

* While enabled, the plugin looks for new English PoE 2 Steam screenshots in the standard Steam userdata folder for app 2694490. It processes each new capture locally and leaves the file in Steam. It does not analyze your previous screenshots. Disable the toggle to stop.
* Each readable row gets a 15-second label next to the reward. Counts are multiplied by unit prices. **Gold** marks the highest known total among the detected rows. **N/A** means a missing quote or unreadable reward, never zero. Scroll and take another shot to price additional rows. The latest results are also listed in DeckQuote.
* Prices come from the selected league's poe.ninja exchange data, cached for five minutes. Coverage includes currency, runes, alloys, flux and uncut gems where quoted. Expect gaps for Boons, random rewards and unlisted items. A Divine Orb is one divine by definition. No profitability or crafting-cost calculation is implied.
* Experimental. Tested on example images and a Linux virtual display. Actual SteamOS capture paths, the controller layout, custom UI scales, OCR and Gamescope rendering can vary. Check names, counts and league before acting. The Steam FPS display may disappear temporarily while the overlay is active.

## Individual items

For gear, gems and currency, map a different button to F8. Select an item and tap F8. The plugin sends one advanced copy chord (Ctrl+Alt+C) to a focused Path of Exile 2 window through XTest and reads the updated X11 clipboard once. This replaces the clipboard and may open the NPC search field. Never bind both actions to one button.

The 13-second card shows the league, item, total Trade matches and how many prices were used. A plus sign marks an approximate total reported by Trade. Each currency has a badge such as **ex (Exalted)**, a median, a range and a listing count. Currency items use per-unit poe.ninja quotes instead. Open **DeckQuote** to review the last scan and its time. Use **Auto price last scan** to check again. Trade results can be cached for one minute.

Rare item search starts at 80% of two recognized explicit rolls, tries 60%, then one prioritized modifier, then the same rare base. **Base only** ignores modifiers. Unique items keep their name. Estimates use up to ten low asking prices grouped by currency. No sales are verified. **Test connection** checks services and sample listings.

## Gems

* Select a gem and press **F8**. For cut gems the search uses the exact name, level, quality and support socket count when present in the copied text. It also matches corruption status. Uncut gems use the full trade name, including any level. If no priced listings are available the second search includes offline sellers and keeps the same gem filters.
* To price a gem you do not have, enable **Gem lookup** in DeckQuote. Type part of its English name, select the gem and choose **Find gem prices**. Level, quality and sockets default to **Any**. Turn on **Corrupted** for corrupted gems. For uncut gems select the level in the name. Name filtering runs locally on the Trade catalogue. Turn off **Gem lookup** to see your last item scan.

## Privacy and limits

Screenshots are read locally, in memory. Only market category, league and applicable item search fields go to poe.ninja or pathofexile.com. No login cookies are requested. Gear and gem searches use the trade website's undocumented endpoints, which can change or be rate limited. Review [GGG's third-party policy](https://www.pathofexile.com/developer/docs#policy) before use. No assurance of official approval. No automated browsing of NPC slots, game memory reads, or game file changes.

## Development

Run `npm ci --ignore-scripts`, `python3 -m unittest`, `node_modules/.bin/tsc --noEmit` and `npm run pack`. Node 22, Python 3.11+ and a recent Decky Loader are recommended. Runtime uses X11, XFixes, XTest, Xext and Cairo on SteamOS. A matching vX.Y.Z tag triggers the release workflow. Only the installable ZIP is attached.

## Credits

Developed with assistance from OpenAI Codex. Build setup adapted from [poe2-price-checker](https://github.com/IKrasnodymov/poe2-price-checker) (MIT). Gamescope approach informed by [poe-deck](https://github.com/Stonkszilla/poe-deck). Row detection, crops and stack parser adapted from [scalpel-expedition](https://github.com/portlek/scalpel-expedition/tree/799b0d733e335aa164439d16408e40e367c43e45) (MIT), including a narrower plate threshold for smaller captures. OCR uses tesseract.js-core (Apache-2.0) and English data from @tesseract.js-data/eng. Model and engine are bundled locally at build time. See licenses/.

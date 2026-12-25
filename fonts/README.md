# Font assets

Put the licensed font files in this directory before running the dataset workflow.

| Family | Accepted filename(s) |
|---|---|
| Anime Ace 2.0 BB | `AnimeAce2.0BB.ttf`, `animeace2_reg.ttf`, `animeace2_bld.ttf` |
| Komika Text | `KOMTXT__.ttf`, `KOMTXTB_.ttf`, `KOMTXTK_.ttf` |
| CC Wild Words | `CCWildWords.ttf`, `CC Wild Words.ttf`, `WildWords.ttf` |

Do not commit font binaries unless their license explicitly permits redistribution. For a public repository, keep proprietary or restricted font files out of Git and use an approved private asset-delivery method. The manual workflow checks that all three families are present and stops with a clear error if any are missing.

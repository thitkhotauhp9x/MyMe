# Font assets

## Current workflow

The GitHub Actions workflow downloads Komika Text from DaFont into the ephemeral runner at job runtime. The binary files are not committed to this public repository.

Expected files in the downloaded archive:
- `KOMTXT__.ttf` — Regular
- `KOMTXTB_.ttf` — Bold
- `KOMTXTI_.ttf` — Italic
- `KOMTXTBI.ttf` — Bold Italic

## Planned font families

| Family | Accepted filename(s) |
|---|---|
| Anime Ace 2.0 BB | `AnimeAce2.0BB.ttf`, `animeace2_reg.ttf`, `animeace2_bld.ttf` |
| CC Wild Words | `CCWildWords.ttf`, `CC Wild Words.ttf`, `WildWords.ttf` |

Do not commit font binaries unless the exact font license explicitly permits redistribution. Keep proprietary or restricted font files out of Git and use an approved private asset-delivery method.

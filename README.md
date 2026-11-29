# Sunday 29 November 2026: 48 stories, 25 regions, 17 fields, 13 drawn scenes, map, UTC timeline and a date check

[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/Nugroho281/news-image-20261129/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/Nugroho281/news-image-20261129/reward.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

One image summing up Sunday 29 November 2026 in a single front page:
48 dated stories from 25 regions across 17 fields, 13 drawn scenes, a
world map with 14 places marked, a UTC timeline of the day, and a date
check. Entry for the
[news-image-20261129 bounty](https://make.fun/competitions/news-image-20261129)
($100, Top 50 payout) on [make.fun](https://make.fun).

## What is on the page

- **Top story:** Spain votes in a snap general election — 350 seats,
  176 for a majority, polls open 09:00–20:00 CET.
- **13 drawn scenes:** the Spain vote, the 5.0 Los Angeles quake, the
  Italy v Spain Davis Cup final, Russell on pole in Qatar, unrest in
  France, Brazilians duped into fighting for Russia, migrants reaching
  the Greek isles, Brentford 4–0 at Old Trafford, All Blacks at
  Twickenham, the AI encryption warning, Gukesh–Sindarov 2–2, Pant's
  sixes record, and Macy's 100th parade.
- **The Day in Brief:** 35 more stories, every one dated 29 November 2026.
- **World map:** 14 places marked, from Madrid to Tokyo.
- **UTC timeline:** Spain polls open 08:00, Everton v Liverpool 12:00,
  Davis Cup final 14:00, five Premier League fixtures 14:05,
  Arsenal v Man City 16:30, Spain first results 20:00.
- **Date check:** all 48 stories dated 29 November 2026.

## How it renders

`main.py` is pure Python 3 standard library — no third-party packages,
no network at render time. It decodes the 13 scenes in `art/`, draws
the front page with a built-in 5×7 bitmap font and a stylised world
map, and writes a deterministic 1024×1024 PNG:

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
# writes /tmp/out/entry.png — 886,519 bytes, byte-identical across runs
```

## Coverage (printed by the program on every run)

- **48 dated stories** (13 drawn + 35 in brief)
- **25 regions:** Brazil, Bulgaria, California, Costa Rica, England,
  France, Global, Greece, India, Israel, Italy, Japan, New York,
  Northern Ireland, Qatar, South Africa, South Korea, Spain, Syria,
  Ukraine, United Kingdom, United States, Venezuela, West Bank, Yemen
- **17 fields:** Conflict, Crime, Culture, Defence, Diplomacy,
  Disaster, Economy, Elections, Health, Justice, Migration, Politics,
  Science, Society, Space, Sport, Technology
- **13 drawn scenes**, **14 map places**, **6 UTC timeline events**

Every headline is an event that happened or was first reported on
29 November 2026 in at least one time zone. Fixtures are reported as
fixtures, polls as polls — no hype, no speculation.

## Licence

MIT — see [LICENSE](LICENSE).

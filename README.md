[![make.fun · news-image-20261127](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/mohamad824/news-image-20261127-v2/rank.svg)](https://make.fun/bounty/news-image-20261127/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/mohamad824/news-image-20261127-v2/reward.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
# news-image-20261127-v2 — The World in One Day (full-day edition)

One 1024×1024 page summing up Friday 27 November 2026 world news at a
~09:00 UTC full-day cut-off: the EU summit ends early with no deal, Brent
at $96.61 for its first weekly gain in a month, trading partners hitting
back at Trump's new tariffs, de Cos chosen as the next ECB president, UK
net migration at 77,000 and 100,000 veterans contacted — plus 30 more
stories, a 6-number stats strip, an 8-beat UTC timeline, a dotted world
map with 13 numbered pins at true lat/lon, and an honest DATE CHECK box
saying what was left out and what is still to come. Copper & Ink theme:
warm ivory paper, deep ink-blue masthead and footer, terracotta/copper
accents, ochre stat numbers.

Built for the [make.fun bounty](https://make.fun/bounty/news-image-20261127).

## Run it

```sh
python3 main.py
```

It writes `entry.png` to `$MAKEFUN_OUTPUT_DIR` (or `/output` when unset).
Python 3.13 stdlib only, no network, deterministic output — two runs are
byte-identical. Text is rendered from a real-TTF glyph atlas (`atlas.png` +
`metrics.json`, Liberation Sans Bold + Regular, OFL — see `OFL.txt`).

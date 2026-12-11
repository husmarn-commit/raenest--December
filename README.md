# December in Nigeria

Raenest's calendar of confirmed December 2026 events in Nigeria, with ticket links.

Static site for Cloudflare Pages: no build step, output directory `/`.

- `index.html`: the page. It loads its events from `events.json`.
- `events.json`: the event data, updated each morning by a scheduled task.
- `card.webp`: the Raenest card image.
- `_headers`: tells Cloudflare not to cache `events.json`.
- `tools/update_site.py`: run after any change to `events.json`. It checks the data (valid JSON, required fields, https links, no big drop in event count) and rebuilds the event list, stats and backup copy inside `index.html`. If the check fails it changes nothing. Use `--check` to only check.

Never paste or retype `events.json` by hand. Change it with a small script (load the JSON, edit, save), then run `python3 tools/update_site.py`.

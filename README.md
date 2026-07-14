# Tri Log

A 12-week triathlon + strength plan you can check off from your phone. Static site, no backend, works offline.

## The spreadsheet is the source of truth

`workoutschedule.xlsx` is the plan. `gen_plan.py` reads it and emits `plan.json`, which the app renders.

```bash
pip install openpyxl
python3 gen_plan.py          # xlsx → plan.json
```

Edit weights in the **Progression Matrix** tab, rerun, commit both files. Session write-ups live in the **Interval Workouts** tab and get embedded into `plan.json` automatically — no duplicate copies to keep in sync.

**After any change to `plan.json` or `index.html`, bump `CACHE` in `sw.js`** (`trilog-v2` → `trilog-v3`), or phones will keep serving the cached old version.

## Run it

```bash
python3 -m http.server 8000     # → http://localhost:8000
```

Must be served over HTTP — `fetch()` and the service worker both refuse `file://`.

## Deploy

Push to GitHub, then **Settings → Pages → deploy from `main`, root**. Or drag the folder onto Netlify. No build step.

On your phone: open the URL → Share → **Add to Home Screen**. Icon, full-screen, offline.

## Using it

- **Lifts** are all 3×8. The chip shows your target working weight; the box beside it logs what you *actually* lifted. That gap is the useful data.
- **Cardio** shows the shorthand code (`4×5′ thr`). Tap it to expand the full session — warm-up, main set, cool-down, and what the effort should feel like.
- **The ribbon** at the top is the whole block: bar height is target intensity, the sawtooth is the deload every 4th week, and a bar turns green when you finish that week. Tap to jump.
- **Glossary** in the footer covers every abbreviation.

## Data

Logs live in `localStorage` — one device, one browser. **Export log** writes a JSON backup.

To sync across devices, replace the `store` object in `index.html` (it's the only thing touching persistence) with a Supabase client. Schema worth using:

```sql
create table log (
  user_id   uuid references auth.users not null,
  item_key  text not null,          -- "9|upper|db-bench-press"
  done      boolean default false,
  actual    numeric,                -- what you really lifted
  done_at   timestamptz,
  primary key (user_id, item_key)
);
alter table log enable row level security;
create policy own_rows on log for all using (auth.uid() = user_id);
```

## Files

| | |
|---|---|
| `workoutschedule.xlsx` | the plan (edit this) |
| `gen_plan.py` | xlsx → plan.json |
| `plan.json` | generated; what the app reads |
| `index.html` | the entire app |
| `sw.js` | offline cache |

## License

MIT — see `LICENSE`.

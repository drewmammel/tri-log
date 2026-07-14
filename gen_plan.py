#!/usr/bin/env python3
"""
Reads workoutschedule.xlsx (the source of truth) and emits plan.json for the app.
Edit the spreadsheet, rerun this, commit both. Bump CACHE in sw.js after.

  pip install openpyxl
  python3 gen_plan.py
"""
import json, re
from openpyxl import load_workbook

XLSX = "workoutschedule.xlsx"
OUT  = "plan.json"
NWK  = 12
DELOADS = {4, 8, 12}

wb = load_workbook(XLSX, data_only=True)
pm = wb["Progression Matrix"]

# week w -> prescription column (B,D,F,... = 2,4,6,...)
def col(w): return 2 + (w - 1) * 2

def read_row(r):
    """Return {week: value} for one exercise row."""
    out = {}
    for w in range(1, NWK + 1):
        v = pm.cell(row=r, column=col(w)).value
        out[w] = v
    return out

# ---- find the exercise rows by their section headers ----
rows = {}
for r in range(1, 60):
    a = pm.cell(row=r, column=1).value
    if a: rows[r] = str(a).strip()

HEADERS = ("UPPER", "LOWER", "INTERVALS", "ENDURANCE")

def is_header(v):
    return any(v.upper().startswith(h) for h in HEADERS)

def section_rows(header_frag):
    start = next(r for r, v in rows.items() if v.upper().startswith(header_frag))
    out = []
    for r in range(start + 1, 60):
        v = rows.get(r)
        if not v: continue
        if is_header(v) or v.startswith("How to read") or v.startswith("\u2022"): break
        out.append((r, v))
    return out

UPPER = section_rows("UPPER")
LOWER = section_rows("LOWER")
INTER = section_rows("INTERVALS")
ENDUR = section_rows("ENDURANCE")

# ---- interval session detail (from the Interval Workouts tab) ----
iw = wb["Interval Workouts"]
DETAIL = {}
for r in range(1, 80):
    code = iw.cell(row=r, column=1).value
    main = iw.cell(row=r, column=4).value
    if not code or not main: continue
    code = str(code).strip()
    if code in ("Code", "Code\n(in matrix)"): continue
    if str(main).strip().upper().startswith("MAIN SET"): continue
    DETAIL[code] = {
        "what":     str(iw.cell(row=r, column=2).value or "").strip(),
        "warmup":   str(iw.cell(row=r, column=3).value or "").strip(),
        "main":     str(main).strip(),
        "cooldown": str(iw.cell(row=r, column=5).value or "").strip(),
        "effort":   str(iw.cell(row=r, column=6).value or "").strip(),
    }

# ---- glossary ----
GLOSSARY = []
seen_gloss = False
for r in range(1, 80):
    a = iw.cell(row=r, column=1).value
    if a and "GLOSSARY" in str(a).upper(): seen_gloss = True; continue
    if not seen_gloss: continue
    if not a or str(a).strip() in ("Code",): continue
    if str(a).startswith("•") or "rules" in str(a).lower(): break
    GLOSSARY.append({
        "code": str(a).strip(),
        "name": str(iw.cell(row=r, column=2).value or "").strip(),
        "desc": str(iw.cell(row=r, column=4).value or "").strip(),
    })

def phase(w):
    if w <= 4:  return "Base — adaptation"
    if w <= 8:  return "Build — strength-endurance"
    return "Peak — max strength / VO2"

def rpe(w):
    return {1:4.0,2:5.0,3:5.5,4:3.0,5:5.5,6:6.0,7:6.5,8:4.0,9:6.5,10:7.0,11:7.5,12:4.5}[w]

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

DAY = {"upper":"Mon & Fri","lower":"Thu",
       "run-interval":"Tue","bike-interval":"Wed","swim-interval":"Mon PM",
       "run-long":"Sun","bike-long":"Sat","swim-long":"Wed PM"}
TONE = {"upper":"moderate","lower":"moderate",
        "run-interval":"key","bike-interval":"key","swim-interval":"moderate",
        "run-long":"key","bike-long":"key","swim-long":"easy"}

weeks = []
for w in range(1, NWK + 1):
    sessions = []

    # ---- strength: always 3×8, the cell value is the working weight ----
    for sid, name, exs in (("upper","Upper", UPPER), ("lower","Lower", LOWER)):
        items = []
        for r, ex in exs:
            v = read_row(r)[w]
            if isinstance(v, (int, float)):
                presc, unit = f"3×8 · {int(v)} lb", int(v)
            elif str(v).strip().lower() == "x":
                presc, unit = "3×8 · bodyweight / band", None
            else:
                presc, unit = f"3×8 · {v}", None
            items.append({"id": slug(ex), "name": ex, "presc": presc,
                          "type": "lift", "target": unit})
        sessions.append({"id": sid, "name": name, "day": DAY[sid], "kind": "strength",
                         "intensity": TONE[sid], "items": items})

    # ---- intervals + endurance: cell value is the code; attach the full session ----
    for r, label in INTER + ENDUR:
        v = read_row(r)[w]
        if v is None: continue
        code = str(v).strip()
        key = slug(label)                       # e.g. "run-interval"
        detail = DETAIL.get(code)
        if detail is None and re.fullmatch(r"\d+ min", code):
            sport = label.split()[0].lower()
            detail = {
                "what": f"Long steady {sport}. The aerobic engine of the whole plan.",
                "warmup": "First 10 min easy — ease into it, don't start at pace.",
                "main": f"{code} continuous at an easy, conversational effort.",
                "cooldown": "Last 5 min easy.",
                "effort": "RPE 4\u20136. You should be able to hold a conversation the whole way. "
                          "If you can't, you're going too hard \u2014 this session only works if it stays easy.",
            }
        sessions.append({
            "id": key, "name": label, "day": DAY.get(key, ""),
            "kind": "interval" if "Interval" in label else "endurance",
            "intensity": TONE.get(key, "moderate"),
            "items": [{"id": "main", "name": "Session", "presc": code,
                       "type": "cardio", "detail": detail}]
        })

    weeks.append({"week": w, "phase": phase(w), "deload": w in DELOADS,
                  "rpe": rpe(w), "sessions": sessions})

plan = {
    "title": "Olympic Triathlon Build",
    "durationWeeks": NWK,
    "notes": "Lifts are 3×8 at the listed weight. Cardio codes expand to the full session. Every 4th week is a deload.",
    "glossary": GLOSSARY,
    "weeks": weeks,
}
json.dump(plan, open(OUT, "w"), indent=1, ensure_ascii=False)

print(f"{OUT}: {len(weeks)} weeks")
print(f"  upper: {len(UPPER)} lifts · lower: {len(LOWER)} lifts")
print(f"  cardio rows: {len(INTER)+len(ENDUR)} · interval details: {len(DETAIL)} · glossary: {len(GLOSSARY)}")
missing = {s['items'][0]['presc'] for wk in weeks for s in wk['sessions']
           if s['items'][0].get('type')=='cardio' and not s['items'][0].get('detail')}
print("  codes missing detail:", missing or "none")

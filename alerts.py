"""Pushmeldingen via ntfy.sh (stap 4). Draait elk kwartier in de GitHub-taak, na fetch_data.py.

Twee soorten meldingen, alleen voor "Mijn spots":
  - avond: om 18:00 de verwachting voor morgen (mediaan van de zes modellen, net als "Midden" in de app).
    Alleen als er morgen bij daglicht minstens 2 uur achter elkaar top of oké is.
  - live: als het nu goed is. Pier IJmuiden: de laatste drie metingen (30 minuten) top of oké.
    Andere spots: twee metingen achter elkaar van het KNMI-station dat de app ook toont.
    Alleen bij daglicht en per spot hooguit één keer per dag.
"Goed" betekent top, of onshore oké (boven 18 kn). Niet bij "richting niet ideaal", offshore of pro's only.

Gebruik: python3 alerts.py <map met live.json en alerts.json> [--test] [--dry]
  --test  stuurt alleen een testmelding
  --dry   verstuurt niets en bewaart niets, laat alleen zien wat er verstuurd zou worden
alerts.json onthoudt wat al verstuurd is. Het ntfy-onderwerp staat in melding.json; een
GitHub-secret NTFY_TOPIC gaat daarvoor.
"""
import json, math, os, sys, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Amsterdam")
UTC = dt.timezone.utc
APP = "https://bennyjansen72.github.io/Wingfoil-Alert/"
KN = 1.943844
UA = {"User-Agent": "wingfoil-alert/1.0 (GitHub Actions)"}  # zonder "/1.0" weigert Buienradar (403)
MODELS = ["knmi_harmonie_arome_netherlands", "icon_d2", "meteofrance_arome_france_hd", "ecmwf_ifs025", "gfs_seamless", "ukmo_seamless"]
EVENING_HOUR = 18      # avondmelding om 18:00
LEAD = 1.5             # uren vooraf inplannen (ntfy "delay"), want GitHub draait niet op de minuut
LATE = 3               # tot 21:00 alsnog versturen als er eerder geen run was

DIRS = ["N", "NNO", "NO", "ONO", "O", "OZO", "ZO", "ZZO", "Z", "ZZW", "ZW", "WZW", "W", "WNW", "NW", "NNW"]
DAYS = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
MON = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]


def in_arc(d, a, b):
    d = d % 360
    return a <= d < b if a <= b else d >= a or d < b


def any_arc(arcs, d):
    return any(in_arc(d, a, b) for a, b in arcs)


# Alertregels: kopie van SPOTS in index.html (alleen "Mijn spots"). Pas ze altijd samen aan.
def launch_ijm(d):
    if in_arc(d, 315, 22.5):
        return "opstappen in IJmuiden"
    if in_arc(d, 180, 247.5):
        return "opstappen bij de Noordpier Wijk aan Zee"
    return "onshore: IJmuiden of Wijk aan Zee"


def launch_mn(d):
    return "opstappen bij Dynamique of de jachthaven" if in_arc(d, 0, 180) else "opstappen bij Dynamique"


SPOTS = [
    dict(id="ijmuiden", name="IJmuiden Havenhoofd Zuid", short="IJmuiden", lat=52.468, lon=4.545, min=16, max=28,
         top=[(315, 22.5), (180, 247.5)], ok=[(247.5, 315)], off=[(30, 165)], side=True, live="pier", launch=launch_ijm),
    dict(id="mooienel", name="Mooie Nel", short="Mooie Nel", lat=52.4045, lon=4.674, min=17, max=30,
         top=[(0, 225)], ok=[], off=[], live="Schiphol", launch=launch_mn,
         use=["knmi_harmonie_arome_netherlands", "meteofrance_arome_france_hd"]),
    dict(id="uitgeestermeer", name="Uitgeestermeer", short="Uitgeestermeer", lat=52.52, lon=4.715, min=16, max=28,
         top=[(247.5, 112.5)], ok=[], off=[], live="Berkhout"),
    dict(id="amstelmeer", name="Amstelmeer, Lutjestrand", short="Amstelmeer", lat=52.885, lon=4.915, min=16, max=28,
         top=[(236, 326)], ok=[], off=[]),
]


def status(sp, kn, d):
    """Zelfde volgorde als status() in de app."""
    if kn is None:
        return "low"
    if d is not None and any_arc(sp["off"], d):
        return "no"
    if kn < sp["min"]:
        return "low"
    if kn > sp["max"]:
        return "pro"
    if d is not None and any_arc(sp["top"], d):
        return "top"
    return "ok"


def good(sp, kn, d):
    """Melding waard: top, of onshore oké (bij de pier boven 18 kn)."""
    s = status(sp, kn, d)
    if s == "top":
        return True
    return s == "ok" and d is not None and any_arc(sp["ok"], d) and not (sp.get("side") and kn <= 18)


def label(sp, top, d):
    t = "Top" if top else "Onshore, oké" if sp.get("side") else "Oké"
    if sp.get("side") and (in_arc(d, 15, 30) or in_arc(d, 165, 195)):
        t += ", side-off: blijf dicht bij de kust"
    return t


def dname(d):
    return DIRS[round((d % 360) / 22.5) % 16]


def circ_mean(ds):
    ds = [x for x in ds if x is not None]
    if not ds:
        return None
    x = sum(math.cos(math.radians(a)) for a in ds)
    y = sum(math.sin(math.radians(a)) for a in ds)
    return math.degrees(math.atan2(y, x)) % 360


def median(a):
    a = sorted(x for x in a if x is not None)
    if not a:
        return None
    m = len(a) // 2
    return a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2


def sun_times(day, lat, lon):
    """Zonsopkomst en -ondergang (NOAA-benadering, op een paar minuten nauwkeurig)."""
    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 0.5)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)))
    noon = 720 - 4 * lon - eqt
    base = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)
    return base + dt.timedelta(minutes=noon - 4 * ha), base + dt.timedelta(minutes=noon + 4 * ha)


def hhmm(t):
    return t.astimezone(TZ).strftime("%H:%M")


def day_txt(day):
    return f"{DAYS[day.weekday()]} {day.day} {MON[day.month - 1]}"


def get(url, tries=3):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))
        except Exception as e:
            print("fout", url.split("?")[0], e)
            time.sleep(5 * (i + 1))
    return None


def read(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


# ---------- avond: verwachting voor morgen ----------
def evening_messages(now, S):
    today = now.astimezone(TZ).date()
    day = today + dt.timedelta(days=1)
    at = dt.datetime(today.year, today.month, today.day, EVENING_HOUR, tzinfo=TZ)
    key = "avond:" + day.isoformat()
    if key in S["sent"] or not (at - dt.timedelta(hours=LEAD) <= now <= at + dt.timedelta(hours=LATE)):
        return []
    om = []
    # de pier (eerste spot) apart met het dichtstbijzijnde rasterpunt, net als in index.html
    for part, cell in ((SPOTS[:1], "nearest"), (SPOTS[1:], "land")):
        r = get("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(s["lat"]) for s in part)
                + "&longitude=" + ",".join(str(s["lon"]) for s in part)
                + "&timezone=Europe%2FAmsterdam&forecast_days=3&wind_speed_unit=kn&cell_selection=" + cell
                + "&hourly=wind_speed_10m,wind_gusts_10m,wind_direction_10m&models=" + ",".join(MODELS))
        if not r:
            print("Geen verwachting van Open-Meteo, volgende run opnieuw.")
            return []
        om += r if isinstance(r, list) else [r]
    lines, names = [], []
    for sp, loc in zip(SPOTS, om):
        w = best_window(sp, loc["hourly"], day)
        if w:
            lines.append(w)
            names.append(sp["short"])
    if not lines:
        print("Morgen", day, "geen goede wind bij jouw spots: geen avondmelding.")
        return []
    return [dict(key=key, at=at, title="Morgen " + day_txt(day) + ": " + ", ".join(names),
                 message="\n\n".join(lines), tags=["dash", "calendar"])]


def best_window(sp, h, day):
    rise, sset = sun_times(day, sp["lat"], sp["lon"])
    hrs = []
    # "use": bij deze spot alleen deze modellen (zelfde als in index.html), tenzij ze voor morgen ontbreken
    models = sp.get("use") or MODELS
    if not any(v is not None for m in models for t, v in zip(h["time"], h.get("wind_speed_10m_" + m) or []) if t[:10] == day.isoformat()):
        models = MODELS
    for i, ts in enumerate(h["time"]):
        t = dt.datetime.fromisoformat(ts).replace(tzinfo=TZ)
        if t.date() != day or t < rise - dt.timedelta(minutes=30) or t > sset - dt.timedelta(minutes=30):
            continue
        ks = [h.get("wind_speed_10m_" + m, [None] * (i + 1))[i] for m in models]
        gs = [h.get("wind_gusts_10m_" + m, [None] * (i + 1))[i] for m in models]
        # een stoot is nooit zwakker dan de gemiddelde wind (GFS geeft bij weinig wind soms een lagere)
        gs = [k if g is not None and k is not None and g < k else g for g, k in zip(gs, ks)]
        ds = [h.get("wind_direction_10m_" + m, [None] * (i + 1))[i] for m in models]
        if sum(k is not None for k in ks) < (3 if models is MODELS else 1):
            continue
        k, d = median(ks), circ_mean(ds)
        hrs.append(dict(t=t, ks=ks, k=k, g=median(gs), d=d, ok=good(sp, k, d)))
    # langste aaneengesloten blok goede uren (minstens 2), bij gelijke lengte het blok met de meeste wind
    best, run = None, []
    for x in hrs + [None]:
        if x and x["ok"] and (not run or x["t"] - run[-1]["t"] == dt.timedelta(hours=1)):
            run.append(x)
            continue
        if len(run) >= 2 and (not best or len(run) > len(best) or (len(run) == len(best) and sum(r["k"] for r in run) > sum(r["k"] for r in best))):
            best = run
        run = [x] if x and x["ok"] else []
    if not best:
        return None
    kn = [round(r["k"]) for r in best]
    gu = max(round(r["g"]) for r in best if r["g"] is not None) if any(r["g"] is not None for r in best) else None
    d = circ_mean([r["d"] for r in best])
    # hoeveel modellen het eens zijn: hun gemiddelde over het blok ligt binnen jouw grenzen
    agree, nm = 0, 0
    for j in range(len(models)):
        v = [r["ks"][j] for r in best if r["ks"][j] is not None]
        if v:
            nm += 1
            agree += sp["min"] <= sum(v) / len(v) <= sp["max"]
    lab = label(sp, any(status(sp, r["k"], r["d"]) == "top" for r in best), d)
    end = best[-1]["t"] + dt.timedelta(hours=1)
    kt = f"{min(kn)}" + (f"–{max(kn)}" if max(kn) != min(kn) else "")
    txt = (f"{sp['short']}: {best[0]['t'].strftime('%H')}–{end.strftime('%H')} uur, {kt} kn"
           + (f" (stoten tot {gu})" if gu else "") + f", {dname(d)}. {lab}")
    if sp.get("launch"):
        txt += ", " + sp["launch"](d)
    return txt + f". {agree} van {nm} modellen eens."


# ---------- live: het waait nu ----------
def live_messages(now, S, live, br):
    msgs = []
    stations = []
    for s in (br or {}).get("actual", {}).get("stationmeasurements", []):
        if s.get("windspeed") is None:
            continue
        stations.append(dict(name=str(s["stationname"]).replace("Meetstation ", ""), lat=s["lat"], lon=s["lon"],
                             kn=s["windspeed"] * KN, gu=None if s.get("windgusts") is None else s["windgusts"] * KN,
                             d=s.get("winddirectiondegrees"), t=dt.datetime.fromisoformat(s["timestamp"]).replace(tzinfo=TZ)))
    for sp in SPOTS:
        today = now.astimezone(TZ).date()
        key = "live:" + sp["id"] + ":" + today.isoformat()
        rise, sset = sun_times(today, sp["lat"], sp["lon"])
        if key in S["sent"] or not (rise <= now <= sset - dt.timedelta(hours=1)):
            continue
        m = check_pier(sp, now, live) if sp.get("live") == "pier" else None
        if m is None:  # andere spots, of de pier geeft geen verse metingen: KNMI-station
            m = check_station(sp, now, S, stations)
        if m:
            m["key"] = key
            msgs.append(m)
    return msgs


def check_pier(sp, now, live):
    rows = [r for r in (live or {}).get("pier", []) if r[1] is not None and r[3] is not None][-3:]
    if len(rows) < 3:
        return None
    ts = [dt.datetime.fromisoformat(r[0]) for r in rows]
    if now - ts[-1] > dt.timedelta(minutes=40):
        return None  # verouderd: dan het KNMI-station IJmuiden
    if not all(good(sp, r[1] * KN, r[3]) for r in rows):
        return False
    kn, gu, d = rows[-1][1] * KN, rows[-1][2], rows[-1][3]
    gu = None if gu is None else gu * KN
    return msg_now(sp, kn, gu, d, "Pier " + hhmm(ts[-1]), "al 30 minuten goed")


def check_station(sp, now, S, stations):
    if not stations:
        return False
    if sp.get("live") == "pier":
        name = "IJmuiden"
    elif sp.get("live"):  # vast station, net als in de app
        name = sp["live"]
    else:  # dichtstbijzijnde station, zelfde formule als de app
        name = min(stations, key=lambda s: math.hypot(s["lat"] - sp["lat"], (s["lon"] - sp["lon"]) * 0.61))["name"]
    s = next((x for x in stations if x["name"] == name), None)
    if not s or now - s["t"] > dt.timedelta(minutes=45):
        return False
    L = S["live"].setdefault(sp["id"], {})
    if L.get("t") != s["t"].isoformat():  # nieuwe meting
        prev = dt.datetime.fromisoformat(L["t"]) if L.get("t") else None
        ok = good(sp, s["kn"], s["d"]) if s["d"] is not None else False
        L["n"] = (L.get("n", 0) + 1 if prev and s["t"] - prev <= dt.timedelta(minutes=40) else 1) if ok else 0
        L["t"] = s["t"].isoformat()
    if L.get("n", 0) < 2:
        return False
    return msg_now(sp, s["kn"], s["gu"], s["d"], "KNMI " + s["name"] + " " + hhmm(s["t"]), "twee metingen achter elkaar goed")


def msg_now(sp, kn, gu, d, src, why):
    txt = f"{src}: {round(kn)} kn" + (f", stoten {round(gu)}" if gu is not None else "") + f", {dname(d)} {round(d)}°."
    txt += "\n" + label(sp, status(sp, kn, d) == "top", d) + (", " + sp["launch"](d) if sp.get("launch") else "") + f". {why[0].upper() + why[1:]}."
    return dict(title="Nu wingfoilen: " + sp["name"], message=txt, tags=["dash", "ocean"])


# ---------- versturen ----------
def send(topic, m, dry):
    body = dict(topic=topic, click=APP, title=m["title"], message=m["message"], tags=m["tags"], priority=4)
    wait = (m["at"] - dt.datetime.now(UTC)).total_seconds() if m.get("at") else 0
    if wait > 15:
        body["delay"] = str(int(m["at"].timestamp()))  # ntfy bezorgt op dat tijdstip
    when = "ingepland " + hhmm(m["at"]) if "delay" in body else "nu"
    print(("[proef] " if dry else "Melding: ") + m["title"], f"({when})\n  " + m["message"].replace("\n", "\n  "))
    if dry:
        return True
    try:
        r = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode(), headers={**UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=30) as resp:
            print("  ntfy", resp.status)
            return 200 <= resp.status < 300
    except Exception as e:
        print("  Melding mislukt:", e)
        return False


def main():
    out = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "."
    test, dry = "--test" in sys.argv, "--dry" in sys.argv
    cfg = read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "melding.json"), {})
    topic = os.environ.get("NTFY_TOPIC") or cfg.get("topic")
    if not topic:
        print("Geen ntfy-onderwerp, geen meldingen.")
        return
    now = dt.datetime.now(UTC)
    if test:
        send(topic, dict(title="Test: Wingfoil Alert", message="De meldingen werken. Je krijgt om 18:00 de verwachting voor morgen als het goed wordt, en een melding als het nu waait bij jouw spots.", tags=["dash", "white_check_mark"]), dry)
        return
    sp = os.path.join(out, "alerts.json")
    S = read(sp, {})
    S.setdefault("sent", {})
    S.setdefault("live", {})
    msgs = evening_messages(now, S)
    msgs += live_messages(now, S, read(os.path.join(out, "live.json"), {}), get("https://data.buienradar.nl/2.0/feed/json"))
    for m in msgs:
        if send(topic, m, dry):
            S["sent"][m["key"]] = now.isoformat(timespec="seconds")
    if not msgs:
        print("Geen meldingen deze run.")
    # oude sleutels opruimen
    keep = (now.astimezone(TZ).date() - dt.timedelta(days=2)).isoformat()
    S["sent"] = {k: v for k, v in S["sent"].items() if k.rsplit(":", 1)[1] >= keep}
    if not dry:
        with open(sp, "w") as f:
            json.dump(S, f)


if __name__ == "__main__":
    main()

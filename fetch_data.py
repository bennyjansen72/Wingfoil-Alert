"""Haalt de metingen van Rijkswaterstaat op (pier IJmuiden en golfboeien) en, hoogstens elke
3 uur, het windraster van KNMI HARMONIE voor de windkaart. Rijkswaterstaat staat geen
rechtstreekse aanroep vanuit de app toe (geen CORS), daarom draait dit in GitHub Actions.

Gebruik: python3 fetch_data.py <map met vorige bestanden en uitvoer>
Schrijft live.json (altijd) en map.json (als het vorige ouder is dan 3 uur).
"""
import json, os, sys, time, urllib.request, datetime as dt

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
RWS = "https://ddapi20-waterwebservices.rijkswaterstaat.nl/ONLINEWAARNEMINGENSERVICES/OphalenWaarnemingen"
LAATSTE = "https://ddapi20-waterwebservices.rijkswaterstaat.nl/ONLINEWAARNEMINGENSERVICES/OphalenLaatsteWaarnemingen"
# Watertemperatuur: het dichtstbijzijnde meetpunt van Rijkswaterstaat bij een spot (zie WT in index.html)
WATER = ["ijmuiden.buitenhaven", "spaarndam.zijkanaalc", "amsterdam.schellingwouderbrug",
         "diemen.muidenbrug", "markermeer.midden"]
UA = {"User-Agent": "wingfoil-alert (GitHub Actions)", "Content-Type": "application/json"}


def post(url, body, tries=3):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, data=json.dumps(body).encode(), headers=UA)
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception as e:  # RWS is soms traag vanaf GitHub
            print("RWS fout", url, e)
            time.sleep(5 * (i + 1))
    return None


def get(url, tries=3):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90))
        except Exception as e:
            print("fout", url, e)
            time.sleep(10 * (i + 1))
    return None


def series(loc, grootheid, hours=24):
    """Alle reeksen van een grootheid op een locatie, per WaardeBepalingsMethode-code."""
    now = dt.datetime.now(dt.timezone.utc)
    per = {"Begindatumtijd": (now - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S.000+00:00"),
           "Einddatumtijd": now.strftime("%Y-%m-%dT%H:%M:%S.000+00:00")}
    d = post(RWS, {"Locatie": {"Code": loc}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Grootheid": {"Code": grootheid}}}, "Periode": per})
    res = {}
    for w in (d or {}).get("WaarnemingenLijst", []):
        code = w["AquoMetadata"]["WaardeBepalingsMethode"]["Code"]
        vals = [(m["Tijdstip"], m["Meetwaarde"].get("Waarde_Numeriek")) for m in w["MetingenLijst"]]
        vals = [(t, v) for t, v in vals if v is not None and v < 9000]
        if vals:
            res.setdefault(code, []).extend(vals)
    for k in res:
        res[k].sort()
    return res


def pick(res, *codes):
    for c in codes:
        for k, v in res.items():
            if k.endswith(c):
                return v
    return next(iter(res.values()), [])


def live():
    ws = series("ijmuiden.havenhoofd.zuid", "WINDSHD")
    wd = series("ijmuiden.havenhoofd.zuid", "WINDRTG")
    print("windreeksen", list(ws.keys()), list(wd.keys()))
    avg = dict(pick(ws, "F018"))      # 10-minutengemiddelde (zoals in de Golfsup-app)
    gust = dict(pick(ws, "F137"))     # hoogste 3-secondenstoot in die 10 minuten
    dirs = dict(pick(wd))
    pier = [[t, avg[t], gust.get(t), dirs.get(t)] for t in sorted(avg)]
    hm0 = pick(series("ijmuiden.munitiestort.2", "Hm0"))
    tm = pick(series("ijmuiden.munitiestort.2", "Tm02"))
    th0 = pick(series("ijmuiden.munitiestort.1", "Th0", hours=6))
    return {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "pier": pier, "waves": hm0, "tm": tm[-1] if tm else None, "wdir": th0[-1] if th0 else None}


def water():
    """Laatste watertemperatuur (graden C) per meetpunt: {code: [tijdstip, waarde]}."""
    d = post(LAATSTE, {"LocatieLijst": [{"Code": c} for c in WATER],
                       "AquoPlusWaarnemingMetadataLijst": [{"AquoMetadata": {"Compartiment": {"Code": "OW"},
                                                                             "Grootheid": {"Code": "T"}}}]})
    res = {}
    for w in (d or {}).get("WaarnemingenLijst", []):
        code = w["Locatie"]["Code"]
        for m in w.get("MetingenLijst", []):
            v = m["Meetwaarde"].get("Waarde_Numeriek")
            if v is None or v > 900:
                continue
            if code not in res or m["Tijdstip"] > res[code][0]:
                res[code] = [m["Tijdstip"], round(v, 1)]
    return res


def grid():
    la0, la1, lo0, lo1, st = 50.7, 53.7, 3.2, 7.25, 0.15
    lats = [round(la0 + i * st, 3) for i in range(int(round((la1 - la0) / st)) + 1)]
    lons = [round(lo0 + j * st, 3) for j in range(int(round((lo1 - lo0) / st)) + 1)]
    pts = [(a, b) for a in lats for b in lons]
    S, D, times = [], [], None
    for i in range(0, len(pts), 100):  # Open-Meteo: hoogstens 600 punten per minuut
        ch = pts[i:i + 100]
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=wind_speed_10m,wind_direction_10m"
               "&models=knmi_seamless&wind_speed_unit=kn&timezone=Europe%%2FAmsterdam&forecast_days=3"
               % (",".join(str(p[0]) for p in ch), ",".join(str(p[1]) for p in ch)))
        r = get(url)
        if not r:
            return None
        for x in (r if isinstance(r, list) else [r]):
            times = x["hourly"]["time"]
            S.append(x["hourly"]["wind_speed_10m"])
            D.append(x["hourly"]["wind_direction_10m"])
        if i + 100 < len(pts):
            time.sleep(12)
    idx = list(range(0, len(times), 2))  # elke 2 uur
    return {"made": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "lats": lats, "lons": lons,
            "time": [times[i] for i in idx],
            "s": [[None if S[p][i] is None else round(S[p][i]) for p in range(len(S))] for i in idx],
            "d": [[None if D[p][i] is None else round(D[p][i] / 5) for p in range(len(D))] for i in idx]}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    L = live()
    try:
        L["water"] = water()
        print("water", L["water"])
    except Exception as e:  # watertemperatuur mag live.json nooit tegenhouden
        print("water fout", e)
    if L["pier"]:
        json.dump(L, open(os.path.join(OUT, "live.json"), "w"), separators=(",", ":"))
        print("pier", len(L["pier"]), L["pier"][-1], "golven", L["waves"][-1:] if L["waves"] else None)
    mp = os.path.join(OUT, "map.json")
    old = None
    try:
        old = json.load(open(mp))
        age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(old["made"])
    except Exception:
        age = dt.timedelta(days=9)
    if age > dt.timedelta(hours=3):
        g = grid()
        if g:
            json.dump(g, open(mp, "w"), separators=(",", ":"))
            print("kaart nieuw", len(g["time"]), "tijdstappen")
    else:
        print("kaart nog vers", age)

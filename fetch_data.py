"""Haalt de metingen van Rijkswaterstaat op (pier IJmuiden en golfboeien) en, hoogstens elke
3 uur, het windraster van KNMI HARMONIE voor de windkaart. Rijkswaterstaat staat geen
rechtstreekse aanroep vanuit de app toe (geen CORS), daarom draait dit in GitHub Actions.

Gebruik: python3 fetch_data.py <map met vorige bestanden en uitvoer>
Schrijft live.json (altijd) en map.json (als het vorige ouder is dan 3 uur): elk uur wind,
stoten, richting, regen en onweer op twee rasters (heel Nederland en fijn rond de spots).
"""
import json, os, re, statistics, sys, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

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


# KNMI-stations die de app bij Mijn spots toont (dichtstbijzijnde met wind): Mooie Nel, Uitgeestermeer, Amstelmeer.
# De twee laatste zijn reserve als het vaste station even geen wind meet.
STATIONS = ["Schiphol", "IJmuiden", "Den Helder", "Berkhout", "Texelhors"]


# Vliegvelden waar zo'n KNMI-station staat: hun halfuurlijkse weermelding (METAR) gaat 24 uur terug en vult de gaten.
METAR = {"EHAM": "Schiphol", "EHKD": "Den Helder"}


def metar_rows(reports):
    """Meldingen omzetten naar {station: [[tijdstip, wind m/s, stoten m/s, richting]]}.
    Een METAR noemt stoten alleen als ze flink harder zijn dan de wind, anders blijven ze leeg."""
    res = {}
    for x in reports:
        m = re.search(r"\b(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?KT\b", x.get("rawOb") or "")
        if not m or x.get("icaoId") not in METAR or not x.get("obsTime"):
            continue
        t = dt.datetime.fromtimestamp(x["obsTime"], ZoneInfo("Europe/Amsterdam")).isoformat()
        ms = lambda kn: None if kn is None else round(int(kn) / 1.943844, 2)
        res.setdefault(METAR[x["icaoId"]], []).append(
            [t, ms(m[2]), ms(m[3]), None if m[1] == "VRB" else int(m[1]) % 360])
    return res


def fill(hist):
    """Vult de gaten in de reeksen: een melding telt alleen in een gat van meer dan 40 minuten (dan
    breekt de lijn in de app) en niet binnen 10 minuten van een meting. Zo blijft de stotenlijn van het KNMI heel."""
    r = urllib.request.Request("https://aviationweather.gov/api/data/metar?ids=%s&format=json&hours=24" % ",".join(METAR),
                               headers={"User-Agent": "wingfoil-alert/1.0"})
    secs = lambda row: dt.datetime.fromisoformat(row[0]).timestamp()
    for n, rows in metar_rows(json.load(urllib.request.urlopen(r, timeout=20))).items():
        have = [secs(x) for x in hist.get(n, [])]
        now = time.time()
        gap = lambda t: min([h for h in have if h > t], default=now) - max([h for h in have if h <= t], default=0)
        new = [x for x in rows if now - secs(x) < 24 * 3600 and gap(secs(x)) > 2400 and all(abs(secs(x) - h) > 600 for h in have)]
        hist[n] = sorted(hist.get(n, []) + new, key=secs)
        print("METAR", n, "aangevuld met", len(new))


def stations(prev):
    """Wind van de KNMI-stations (Buienradar) van de laatste 24 uur, voor de grafiek van de spots.
    Buienradar geeft alleen de laatste meting, dus die komt elke ronde achter de vorige reeks.
    Per station rijen [tijdstip, wind m/s, stoten m/s, richting], net als de pier."""
    now = dt.datetime.now(dt.timezone.utc)
    # Buienradar weigert een User-Agent zonder versienummer
    r = urllib.request.Request("https://data.buienradar.nl/2.0/feed/json", headers={"User-Agent": "wingfoil-alert/1.0"})
    d = json.load(urllib.request.urlopen(r, timeout=30))
    res = {n: {x[0]: x for x in prev.get(n, [])} for n in STATIONS}
    for s in d["actual"]["stationmeasurements"]:
        n = s["stationname"].replace("Meetstation ", "")
        if n in res and s.get("windspeed") is not None:
            t = dt.datetime.fromisoformat(s["timestamp"]).replace(tzinfo=ZoneInfo("Europe/Amsterdam")).isoformat()
            res[n][t] = [t, s["windspeed"], s.get("windgusts"), s.get("winddirectiondegrees")]
    return {n: sorted((x for x in rows.values() if now - dt.datetime.fromisoformat(x[0]) < dt.timedelta(hours=24)),
                      key=lambda x: dt.datetime.fromisoformat(x[0])) for n, rows in res.items()}


# Nauwkeurigheid van de zes modellen: de verwachting van een dag eerder naast de echte meting, laatste 60 dagen.
# Per meetpunt: naam, KNMI-nummer (None = pier, Rijkswaterstaat), plek van de verwachting en de spots die het gebruiken.
MODELS = ["knmi_harmonie_arome_netherlands", "icon_d2", "meteofrance_arome_france_hd", "ecmwf_ifs025", "gfs_seamless", "ukmo_seamless"]
ACC = [("de pier van IJmuiden", None, 52.468, 4.545, ["ijmuiden"]),
       ("KNMI Schiphol", 240, 52.318, 4.790, ["mooienel", "ijburg", "muiderzand"]),
       ("KNMI Berkhout", 249, 52.644, 4.979, ["uitgeestermeer"]),
       ("KNMI Den Helder", 235, 52.928, 4.781, ["amstelmeer"]),
       ("KNMI Lelystad", 269, 52.458, 5.520, ["lelystad"])]
# Spots waar de app alleen met deze modellen rekent ("use" in SPOTS van index.html en alerts.py)
USE = {"mooienel": ["knmi_harmonie_arome_netherlands", "meteofrance_arome_france_hd"]}
ACC_DAYS, ACC_KN, ACC_MIN = 60, 3, 10  # goed = hoogstens 3 kn ernaast; alleen uren met minstens 10 kn
MS_KN = 1.943844


def knmi_hours(stns, start, end):
    """Uurmetingen van het KNMI: {station: {uur in UTC: wind in knopen}}. FF = gemiddelde van de laatste 10 minuten
    van het uur, dus uur 13 is de wind om 13:00 UTC."""
    body = "stns=%s&vars=FF&start=%s01&end=%s24&fmt=json" % (":".join(map(str, stns)), start.strftime("%Y%m%d"), end.strftime("%Y%m%d"))
    r = urllib.request.Request("https://www.daggegevens.knmi.nl/klimatologie/uurgegevens", data=body.encode(),
                               headers={"User-Agent": "wingfoil-alert/1.0"})
    res = {n: {} for n in stns}
    for x in json.load(urllib.request.urlopen(r, timeout=90)):
        if x.get("FF") is None:
            continue
        t = dt.datetime.fromisoformat(x["date"][:10]) + dt.timedelta(hours=int(x["hour"]))
        res[int(x["station_code"])][t.strftime("%Y-%m-%dT%H:00")] = x["FF"] / 10 * MS_KN
    return res


def pier_hours():
    res = {}
    for t, v in pick(series("ijmuiden.havenhoofd.zuid", "WINDSHD", hours=ACC_DAYS * 24), "F018"):
        u = dt.datetime.fromisoformat(t).astimezone(dt.timezone.utc)
        if u.minute == 0 and 0 <= v < 60:  # de reeks bevat soms onmogelijke waarden
            res[u.strftime("%Y-%m-%dT%H:00")] = v * MS_KN
    return res


def rate(e):
    """[% hoogstens 3 kn ernaast, gemiddelde afwijking, gemiddeld te hoog of te laag] van een lijst afwijkingen in kn."""
    return [round(100 * sum(abs(x) <= ACC_KN for x in e) / len(e)), round(sum(map(abs, e)) / len(e), 1), round(sum(e) / len(e), 1)]


def score(obs, hourly, own=None):
    """Per model [% van de uren hoogstens 3 kn ernaast, gemiddelde afwijking in kn, gemiddeld te hoog (+) of te laag (-)].
    Alle modellen worden op precies dezelfde uren beoordeeld. Een uur telt als het gemeten óf verwacht (midden van de
    modellen) minstens 10 kn was: alleen op de meting kiezen zou modellen bevoordelen die altijd te veel wind geven."""
    H = {m: hourly.get("wind_speed_10m_previous_day1_" + m) or [] for m in MODELS}
    idx = [i for i, t in enumerate(hourly["time"]) if t in obs]
    ms = [m for m in MODELS if H[m] and sum(H[m][i] is not None for i in idx) >= 0.8 * len(idx)]
    use = []
    for i in idx:
        v = [H[m][i] for m in ms]
        if v and None not in v and max(obs[hourly["time"][i]], statistics.median(v)) >= ACC_MIN:
            use.append(i)
    if len(use) < 100:  # te weinig uren voor een eerlijk percentage
        return None
    res = {}
    for m in ms:
        e = [H[m][i] - obs[hourly["time"][i]] for i in use]
        res[m] = rate(e)
    # het midden van de modellen: daarmee rekenen het label, de vijf dagen en de meldingen
    # (own: alleen die modellen, zie USE)
    mm = [m for m in ms if m in (own or ms)] or ms
    mid = rate([statistics.median(H[m][i] for m in mm) - obs[hourly["time"][i]] for i in use])
    return {"n": len(use), "m": res, "mid": mid}


def accuracy(old):
    """Eén keer per dag opnieuw; lukt een bron niet, dan blijft de vorige uitslag staan en volgt na een uur een nieuwe poging."""
    now = dt.datetime.now(dt.timezone.utc)
    age = lambda k: (now - dt.datetime.fromisoformat(old[k])).total_seconds() / 3600 if old.get(k) else 1e9
    if old.get("use") == USE and (age("made") < 24 or age("tried") < 1):  # andere modelkeuze: meteen opnieuw
        return old
    out = {"made": old.get("made"), "tried": now.isoformat(timespec="seconds"), "days": ACC_DAYS, "use": USE, "spots": dict(old.get("spots") or {})}
    f = []
    # de pier apart met het dichtstbijzijnde rasterpunt, net als de app (zie "Rasterpunt van de pier" in CLAUDE.md)
    for part, cell in ((ACC[:1], "nearest"), (ACC[1:], "land")):
        r = get("https://previous-runs-api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=wind_speed_10m_previous_day1"
                "&models=%s&wind_speed_unit=kn&timezone=UTC&past_days=%d&forecast_days=1&cell_selection=%s"
                % (",".join(str(a[2]) for a in part), ",".join(str(a[3]) for a in part), ",".join(MODELS), ACC_DAYS, cell))
        if not r:
            return out
        f += r if isinstance(r, list) else [r]
    try:
        knmi = knmi_hours([a[1] for a in ACC if a[1]], now - dt.timedelta(days=ACC_DAYS), now)
    except Exception as e:
        print("KNMI-uurgegevens fout", e)
        knmi = {}
    good = 0
    for (name, nr, _, _, spots), x in zip(ACC, f):
        obs = knmi.get(nr, {}) if nr else pier_hours()
        r = score(obs, x["hourly"])
        print("nauwkeurigheid", name, r)
        if r:
            good += 1
            for s in spots:
                out["spots"][s] = {"st": name, **(score(obs, x["hourly"], USE[s]) if s in USE else r)}
    if good == len(ACC):
        out["made"] = out["tried"]
    return out


# Windkaart: een grof raster over heel Nederland en een fijn raster rond de spots in Noord-Holland,
# IJmeer en Markermeer (HARMONIE rekent op 2 km, het fijne raster volgt dat zo goed als het kan).
RASTERS = [(50.7, 53.7, 3.2, 7.25, 0.15), (52.2, 53.0, 4.3, 5.55, 0.05)]
# Compact opslaan: elke waarde is één teken (code 40 tot 126, zonder backslash); "!" = geen waarde.
ABC = "".join(chr(c) for c in range(40, 127) if c != 92)


def enc(v, top=len(ABC) - 1):
    return "!" if v is None else ABC[max(0, min(top, int(round(v))))]


def fetch_points(pts):
    out, times = [], None
    for i in range(0, len(pts), 100):  # Open-Meteo: hoogstens 600 punten per minuut
        ch = pts[i:i + 100]
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
               "&hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation,weather_code"
               "&models=knmi_seamless&wind_speed_unit=kn&timezone=Europe%%2FAmsterdam&forecast_days=3"
               % (",".join(str(p[0]) for p in ch), ",".join(str(p[1]) for p in ch)))
        r = get(url)
        if not r:
            return None, None
        for x in (r if isinstance(r, list) else [r]):
            times = x["hourly"]["time"]
            out.append(x["hourly"])
        if i + 100 < len(pts):
            time.sleep(12)
    return out, times


def mapmade(p):
    try:
        return json.load(open(p)).get("made")
    except Exception:
        return None


def grid():
    now = dt.datetime.now(dt.timezone.utc)
    res, times = [], None
    for la0, la1, lo0, lo1, st in RASTERS:
        lats = [round(la0 + i * st, 3) for i in range(int(round((la1 - la0) / st)) + 1)]
        lons = [round(lo0 + j * st, 3) for j in range(int(round((lo1 - lo0) / st)) + 1)]
        H, times = fetch_points([(a, b) for a in lats for b in lons])
        if not H:
            return None
        res.append((lats, lons, H))
        time.sleep(12)
    # vanaf twee uur geleden (lokale tijd), elk uur
    loc = (now - dt.timedelta(hours=2)).astimezone(ZoneInfo("Europe/Amsterdam"))
    start = loc.strftime("%Y-%m-%dT%H:00")
    idx = [i for i, t in enumerate(times) if t >= start]
    out = {"v": 2, "made": now.isoformat(timespec="seconds"), "time": [times[i] for i in idx], "grids": []}
    for lats, lons, H in res:
        g = {"lats": lats, "lons": lons, "s": [], "g": [], "d": [], "r": []}
        for i in idx:
            s = [h["wind_speed_10m"][i] for h in H]
            g["s"].append("".join(enc(v) for v in s))
            # een stoot is nooit zwakker dan de gemiddelde wind
            g["g"].append("".join(enc(None if v is None else max(v, w or 0)) for v, w in zip((h["wind_gusts_10m"][i] for h in H), s)))
            g["d"].append("".join(enc(None if h["wind_direction_10m"][i] is None else h["wind_direction_10m"][i] / 5 % 72) for h in H))
            # regen in stappen van 0,2 mm per uur (tot 8 mm), plus 43 bij onweer (weercode 95 en hoger)
            rr = []
            for h in H:
                p, c = h["precipitation"][i], h["weather_code"][i]
                rr.append("!" if p is None else enc(min(42, round(p / 0.2)) + (43 if (c or 0) >= 95 else 0)))
            g["r"].append("".join(rr))
        out["grids"].append(g)
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    L = live()
    try:
        L["water"] = water()
        print("water", L["water"])
    except Exception as e:  # watertemperatuur mag live.json nooit tegenhouden
        print("water fout", e)
    try:
        old = json.load(open(os.path.join(OUT, "live.json")))
        prev = old.get("hist") or {"Schiphol": old.get("sch") or []}  # "sch": naam tot 26 dec
    except Exception:
        prev = {}
    try:
        L["hist"] = stations(prev)
        print("stations", {n: len(x) for n, x in L["hist"].items()})
    except Exception as e:  # de stations mogen live.json nooit tegenhouden; de reeksen blijven bewaard
        L["hist"] = prev
        print("stations fout", e)
    try:
        fill(L["hist"])
    except Exception as e:  # aanvullen is extra
        print("METAR fout", e)
    try:
        acc = json.load(open(os.path.join(OUT, "live.json"))).get("acc") or {}
    except Exception:
        acc = {}
    try:
        L["acc"] = accuracy(acc)
    except Exception as e:  # de ranglijst mag live.json nooit tegenhouden; de vorige blijft staan
        L["acc"] = acc
        print("nauwkeurigheid fout", e)
    mp = os.path.join(OUT, "map.json")
    try:
        old = json.load(open(mp))
        age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(old["made"])
        if old.get("v") != 2:  # oude opmaak: meteen vervangen
            age = dt.timedelta(days=9)
    except Exception:
        age = dt.timedelta(days=9)
    if age > dt.timedelta(hours=3):
        g = grid()
        if g:
            json.dump(g, open(mp, "w"), separators=(",", ":"))
            print("kaart nieuw", len(g["time"]), "tijdstappen", os.path.getsize(mp), "bytes")
    else:
        print("kaart nog vers", age)
    if L["pier"]:
        L["map"] = mapmade(mp)  # de app haalt map.json alleen opnieuw op als dit verandert
        json.dump(L, open(os.path.join(OUT, "live.json"), "w"), separators=(",", ":"))
        print("pier", len(L["pier"]), L["pier"][-1], "golven", L["waves"][-1:] if L["waves"] else None)

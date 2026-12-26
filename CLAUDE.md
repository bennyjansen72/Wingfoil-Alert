# Wingfoil Alert: projectnotities voor Claude

Lees dit eerst. Antwoord in het Nederlands. De gebruiker programmeert niet zelf: Claude bouwt, legt uit in gewone taal.

## Wat de app moet doen

- Opent met de live wind van de pier van IJmuiden: gemiddelde wind, stoten en richting zijn het belangrijkst, heel duidelijk en gedetailleerd. Daarnaast golfboei Munitiestort 2 en het actuele weer (regen, zon, onweer).
- Alerts (stap 4, 19 dec): pushmeldingen via ntfy.sh, zie "Meldingen" hieronder.
- Voorbeeld voor stijl en opbouw: https://github.com/bennyjansen72/Golfsup-Zandvoort (modeltabel, windkaart, PWA, GitHub Actions, data-branch).

## Alertregels (in `SPOTS` in index.html)

- IJmuiden Havenhoofd Zuid (één spot, sinds 19 dec: de gebruiker vond IJmuiden en Noordpier Wijk aan Zee apart onzinnig; naam = officiële naam van het meetpunt, Rijkswaterstaat "IJmuiden, havenhoofd, zuid"): top bij NW tot N/NO (315°–22,5°, opstappen in IJmuiden) en bij Z tot W/ZW (180°–247,5°, opstappen bij de Noordpier Wijk aan Zee), 16 tot 28 kn; boven 28 kn pro's only. W/ZW tot NW (247,5°–315°) is onshore: bij 16–18 kn "niet top", daarboven gewoon "oké".
- Offshore (door Claude bepaald op verzoek van de gebruiker, uitleg staat in de app): 30° tot 165° = no go. Side-off 15°–30° en 165°–195°: waarschuwing. Kust loopt ongeveer NNO–ZZW.
- Mooie Nel (Haarlem): 17 tot 30 kn gemiddeld; boven 30 pro's only. N tot ZW: opstappen bij Dynamique; N tot Z: bij de jachthaven.
- Uitgeestermeer en Amstelmeer staan sinds 19 dec bij "Mijn spots" (wens gebruiker; Westeinderplassen kort geprobeerd en op zijn verzoek weer weggehaald): standaard 16 tot 28 kn, richtingen uit de spotgidsen.
- Lagere spots (IJburg, Muiderzand, Lelystad Rotonde-spot): standaard 16 tot 28 kn, richtingen uit de genoemde spotgidsen. Geen alerts. Almere Haven is op 20 dec weggehaald (wens gebruiker).
- Richtingen buiten de regels: "richting niet ideaal".

## Meldingen (`alerts.py`)

- Draait elke ronde (ongeveer elke 10 minuten, zie "Verse metingen") in `.github/workflows/data.yml`, na `fetch_data.py`. Het onderwerp staat sinds 26 dec alleen in het GitHub-secret `NTFY_TOPIC` (wens gebruiker: de app is openbaar en wordt met vrienden gedeeld). Zet het nooit in de repo, de app, een PR of een log: wie het kent, kan meelezen en berichten sturen. `alerts.json` op de branch `data` onthoudt wat verstuurd is.
- Alleen "Mijn spots". De alertregels staan als kopie in `SPOTS` in `alerts.py`: pas ze altijd samen met `SPOTS` in index.html aan.
- Melding waard: top, of onshore oké (pier, boven 18 kn). Niet bij onshore 16–18 kn, richting niet ideaal, offshore of pro's only.
- Avond: om 18:00 (ntfy `delay`, tot 1,5 uur vooraf ingepland, tot 21:00 alsnog) de verwachting voor morgen: mediaan van de zes modellen, langste blok van minstens 2 goede uren bij daglicht, met "x van 6 modellen eens".
- Live: overdag tot een uur voor zonsondergang, per spot hooguit één keer per dag. Pier: laatste drie metingen (30 min) goed. Andere spots: twee metingen achter elkaar van het KNMI-station dat de app toont (Schiphol voor Mooie Nel). Pier verouderd: KNMI IJmuiden.
- Testmelding: Actions, "Metingen en windkaart", Run workflow met "Alleen een testmelding sturen".
- Buienradar weigert (403) een User-Agent zonder versienummer zoals "wingfoil-alert (GitHub Actions)".

## Vijf dagen (sinds 19 dec, wens gebruiker)

- Open-Meteo `forecast_days=7`, de app gebruikt 160 uur vanaf nu. Bij elke spot de kaart "Vijf dagen": per dag de hardste wind (midden van de modellen), stoten, richting, weer rond 13 uur, label volgens de alertregels en de goede uren. Tik op een dag: de uurtabel springt naar die dag.
- Na ongeveer twee dagen rekenen alleen ECMWF, GFS en UKMO mee; die dagen zijn omrand en de uitleg zegt "minder zeker".
- Sinds 20 dec (wens gebruiker: "ziet er heel mooi uit") staan dezelfde vijf dagvakken ook op de kaarten van Mijn spots (Nu en Spots), in plaats van de uurstrook. Tik op een dag: de spot opent bij de uren van die dag.
- Sinds 24 dec (wens gebruiker: "ook heel belangrijk") staat in elk dagvak de temperatuur: hoogste bij daglicht groot, laagste klein erachter (`temperature_2m`, `knmi_seamless`). Vandaag telt alleen de rest van de dag.

## Gemeten luchttemperatuur (sinds 24 dec, wens gebruiker: "meteen zichtbaar" op de hoofdpagina)

- Openingsscherm (wens gebruiker: "alle relevante info meteen zien"): groot windgetal met rechts ernaast het label en opstapadvies, daaronder stoten, richting en temperatuur, dan een balk met golfboei en zeewater. Compact houden: de rider moet zichtbaar blijven. Geen losse golfboeikaart meer.
- Temperatuurvak: `airTemp()` neemt het dichtstbijzijnde KNMI-station (Buienradar) dat temperatuur meet, zonder het woord "lucht" (wens gebruiker); station en tijd staan bij "Weer aan de kust". KNMI IJmuiden meet geen temperatuur, dus meestal Wijk aan Zee. "Weer aan de kust" gebruikt dezelfde meting (was Schiphol).

## Verse metingen (sinds 21 dec, klacht gebruiker: meting 7 uur oud)

- Het GitHub-schema sloeg uren over. Daarom start elke ronde van `data.yml` na 10 minuten zelf de volgende (taak `volgende`); het schema is alleen reserve.
- Is de piermeting in de app ouder dan 60 minuten, dan toont de app de wind van KNMI IJmuiden (Buienradar, rechtstreeks), met die naam erbij. Rijkswaterstaat loopt zelf 20 tot 30 minuten achter.

## Watertemperatuur (sinds 19 dec, wens gebruiker)

- `fetch_data.py` haalt elk kwartier de laatste watertemperatuur (Rijkswaterstaat `OphalenLaatsteWaarnemingen`, grootheid T, compartiment OW) op en zet die als `water` in live.json: `{code: [tijdstip, graden]}`.
- Per spot het dichtstbijzijnde meetpunt (`WT` in index.html, codes ook in `WATER` in fetch_data.py): pier en IJmuiden `ijmuiden.buitenhaven` (1 km), Mooie Nel `spaarndam.zijkanaalc` (2 km), IJburg `amsterdam.schellingwouderbrug` (3 km), Muiderzand `diemen.muidenbrug` (8 km, Amsterdam-Rijnkanaal), Lelystad `markermeer.midden` (13 km). Uitgeestermeer en Amstelmeer: geen meetpunt in de buurt, dat staat er ook.
- Nu-pagina: "zeewater" in de golfboeibalk op het openingsscherm. Spotpagina: regel onder het opstapadvies met meetpunt, afstand en tijd. Metingen ouder dan 48 uur worden niet getoond.

## Spotpagina's: vegen van spot naar spot (sinds 26 dec, wens gebruiker)

- Wens: "zo'n pagina" (openingsscherm met eigen foto) voor elke spot, alle informatie van een spot op één pagina, "niet meer alles op het begin", en "swipe-able". Daarom heeft Nu geen kaarten van andere spots meer.
- `#pager` in `v-nu` heeft een `.page` per spot met `own:1`, in de volgorde van `SPOTS` (pier, Mooie Nel, Uitgeestermeer, Amstelmeer/Lutjestrand). Vegen = CSS scroll-snap; elke pagina scrolt zelf (`.pscroll`). Op de computer pijlen en pijltjestoetsen. Adres: `#nu` (pier) en `#spot-<id>`.
- `pageHTML()` is het sjabloon, `renderPage()` vult het, `q(root,'naam')` zoekt een onderdeel (`data-k`). `detailHTML()`/`renderDetail()` (vijf dagen, modellen, uurtabel, spotinfo) delen de veegpagina's met de lagere spots (`v-spot`). Tabblad Spots is het overzicht met de vijf dagen van alle spots.
- Foto's: `.ph-<id>` in de CSS, `bg-<id>.jpg` (staand) en `bg-<id>-wide.jpg`. Allemaal foto's van de gebruiker; lucht en water zijn waar nodig doorgetrokken. Nieuwe foto ook in `sw.js`. Script: project-files `wingfoil-app/spotpaginas/`.
- Wind: Mooie Nel van KNMI Schiphol, Uitgeestermeer van KNMI Berkhout (keuze gebruiker 26 dec: IJmuiden ligt aan zee en meet te veel; `knmi` in `SPOTS` in index.html, `live` in alerts.py), Amstelmeer van het dichtstbijzijnde station (Den Helder); de naam staat rechtsboven. De balk toont bij de pier de golfboei, anders de verwachting van vandaag (na zonsondergang: morgen).
- Mooie Nel heeft onder stoten, richting en temperatuur een link naar Windguru-station 1264, de metingen bij de jachthaven (wens gebruiker 26 dec; `link` in `SPOTS`).
- Grafiek: `pierChart(o)` werkt voor elke spot. `fetch_data.py` verzamelt de metingen van de stations (`STATIONS`) in `live.json` als `hist` (24 uur; Buienradar geeft alleen de laatste meting). Gaten bij Schiphol (EHAM) en Den Helder (EHKD) vult `fill()` met de halfuurlijkse vliegveldmeldingen (METAR, aviationweather.gov, 24 uur terug; wens gebruiker 26 dec). Die noemen stoten alleen als ze fors zijn, dus de stotenlijn kan daar ontbreken. Berkhout heeft geen vliegveld.

## Nauwkeurigheid van de modellen (sinds 26 dec, wens gebruiker: beste model bovenaan met percentage)

- `accuracy()` in fetch_data.py, één keer per dag, resultaat als `acc` in live.json. Vergelijkt de verwachting van een dag eerder (Open-Meteo previous-runs, `_previous_day1`) met de meting op het hele uur: pier van Rijkswaterstaat, andere spots KNMI-uurgegevens (`FF`, hele m/s) van Schiphol, Berkhout, Den Helder en Lelystad. De verwachting is die voor de plek van het station.
- Percentage = aandeel uren waarin het model hooguit 3 kn ernaast zat, laatste 60 dagen, alleen uren met minstens 10 kn (gemeten of midden van de modellen). Alle modellen op dezelfde uren. `mid` = zelfde cijfer voor het midden van de modellen.
- `rankModels()` in index.html sorteert de ranglijst bij "Modellen vergelijken" en de rijen van de uurtabel; de grafiek tekent het beste model dik. Zonder cijfers: oude volgorde.

## Mooie Nel rekent met HARMONIE en AROME (26 dec, akkoord gebruiker)

- `use` in `SPOTS` (index.html en alerts.py) en `USE` in fetch_data.py: altijd samen aanpassen. Daar geldt het gemiddelde van die twee in plaats van het midden van alle zes, ook op de kaart, in de vijf dagen, de piergrafiek-variant en de avondmelding ("x van 2 modellen eens").
- Reden: vergeleken met Schiphol 85% goed tegen 46%. Van 61 uren met minstens 17 kn zag het midden van alle zes er geen, deze twee 29 (4 keer vals).
- Na ongeveer twee dagen bestaan die modellen niet: dan tellen ECMWF, GFS en UKMO, die daar te weinig wind geven. Dat staat onder "Vijf dagen".

## Rasterpunt van de pier (26 dec)

- Open-Meteo kiest standaard een rasterpunt op land. Voor de pier gaf dat te weinig wind (midden van de modellen 3,5 kn te laag, 43% goed); met `cell_selection=nearest` 0,3 kn te laag en 67% goed. Daarom haalt de app, `alerts.py` en `accuracy()` de pier apart op. Bij Den Helder was "nearest" juist slechter, dus de andere spots houden de standaard.

## Uurtabel

- De eerste kolom (modelnamen) is smal en doorzichtig (wens gebruiker 20 dec): korte namen (`MSHORT`: HARM, ICON, AROME, ECMWF, GFS, UKMO), half doorzichtige achtergrond met vervaging. De volledige namen staan in de legenda erboven.

## Stoten in de modellen

- GFS geeft bij weinig wind soms een stoot die lager is dan de gemiddelde wind (de gebruiker zag dat, 19 dec). De app en `alerts.py` tonen en rekenen de stoot dan gelijk aan de wind.

## Spotkaart (sinds 19 dec, wens gebruiker: "kaartje van de spot met de windrichting" op de plek van de windroos)

- Op de Nu-pagina (pier) en bij elke spot: luchtfoto `spots/<id>.jpg` met daarover een SVG (`spotMap()` in index.html): kompasring met top/oké/offshore, pijl en bewegende strepen voor de wind nu, opstapplekken (groen als het nu goed is) en het meetpunt van de pier.
- Luchtfoto's: PDOK Luchtfoto RGB (Beeldmateriaal Nederland, CC BY 4.0, bronvermelding staat op de kaart). Open zee zonder foto wordt vloeiend opgevuld. Gemaakt met `scripts/spotmaps.py` in project-files (`wingfoil-app/scripts/`); de beeldgegevens (midden, zoom, punten) staan als `SMAP` in index.html. Nieuwe spot: kader toevoegen, script draaien, `SMAP` bijwerken.
- Uitzoomen (wens gebruiker): knoppen + en − op de kaart, drie niveaus: `spots/<id>.jpg` (dichtbij), `<id>-1.jpg` (2x zo breed), `<id>-2.jpg` (4x zo breed). Op het verste niveau geen namen bij de punten.
- Opstapplekken: IJmuiden (strand ten zuiden van de Zuidpier), Wijk aan Zee (strand ten noorden van de Noordpier), meetpunt = kop Zuidpier (RWS 52,4637 N 4,5323 O). Mooie Nel: Dynamique (De Laars 14, oostoever) en Jachthaven (Haarlemsche Jachtclub, westoever). Uitgeestermeer: recreatieterrein Zwaansmeer. Amstelmeer: Lutjestrand. Lagere spots: geen punten (plek niet precies bekend).

## Windkaart (sinds 20 dec, wens gebruiker: "veel rijker, elke wingfoiler moet er blij van worden")

- Leaflet 1.9.4 staat zelf in `lib/` (geen CDN). Ondergrond PDOK BRT-Achtergrondkaart "grijs" (EPSG:3857), met `mix-blend-mode: multiply` boven het windveld, zodat plaatsnamen en kustlijn zichtbaar blijven. `geo.json` is weg.
- `map.json` v2 (`grid()` in fetch_data.py, elke 3 uur): elk uur, vanaf 2 uur geleden tot ongeveer 2,5 dag vooruit, op twee rasters: heel NL 0,15° en fijn 0,05° rond de spots (52,2–53,0 N, 4,3–5,55 O). Per uur wind, stoten, richting (5°), regen (0,2 mm) met onweer (+43). Eén teken per waarde (`ABC`), ongeveer 90 kB gezipt. `live.json` krijgt `map` (tijdstip van de kaart): de app haalt map.json alleen opnieuw op als dat verandert. De app leest ook nog het oude formaat.
- Kaart: lagen Wind, Stoten, Wingbaar (16–28 groen, 28–35 pro's, daarboven te hard), Regen (met onweer); bewegende windstrepen (knop Stroming); spots als bolletjes met verwachting (midden van de zes modellen), stoten, richting en een rand in de statuskleur; bij Nu de KNMI-stations en de pier; knoppen Mijn spots, NL en Waar ben ik.
- 26 dec (wens gebruiker: "beweegt mee met mijn vingers", letters te dik, kleuren te pastel, spots aanklikbaar): op een telefoon schuift de kaart alleen met twee vingers (één vinger scrolt de pagina, met een hint); eigen fellere kleurschaal `KSC` voor kaart en bolletjes; dunnere letters; uitgezoomd (zoom < 8,5) alleen Mijn spots zonder namen, stations vanaf zoom 8; tik op een spotbolletje opent de spotpagina.
- 26 dec (wens gebruiker: kust en meren beter zichtbaar, geen namen bij mijn spots): SVG-filter `#kwater` (feColorMatrix 4R−3B) maakt het water in de PDOK-ondergrond donkerder, land blijft wit; de spotbolletjes hebben geen naam en status meer (rand toont de status, tikken opent de spot). De kaart opent ingezoomd op IJmuiden en Mooie Nel (`kFit("top")`, wens gebruiker); de ster toont alle Mijn spots.
- Onder de kaart: tijdlijn met per uur de beste status van Mijn spots (nacht donker), "Beste kans op de kaart", een kaart met de wind op de getikte plek en een uurgrafiek, en de ranglijst "Spots nu/om ...".
- Open-Meteo geeft vanuit de Claude-omgeving vaak 429: test met nepdata (scripts in project-files `wingfoil-app/windkaart/`).

## Grafiek "Pier vandaag" (sinds 24 dec, wens gebruiker: links gemeten, vanaf de helft verwacht)

- `pierChart()` in index.html: "nu" staat precies in het midden. Links de metingen van de pier (doorgetrokken), rechts de verwachting voor de rest van vandaag (gestippeld, midden van de zes modellen voor IJmuiden) tot middernacht.
- Beide helften hebben dezelfde tijdschaal: zoveel uur als er nog in de dag zit, minstens 6 en hooguit 18. Na 18:00 loopt de verwachting dus door in de nacht. Tikken toont wind, stoten en richting op dat moment.
- Loopt de pier achter, dan staat de meting van KNMI IJmuiden als losse stip in de grafiek.

## Kleuren (wens gebruiker: duidelijk en fel)

Top groen #22e07a, oké geel #ffd23f, pro's only paars #b44dff, no go/offshore rood #ff3b4e, te weinig wind zwart met witte tekst (keuze gebruiker). Windschaal lichtblauw (0) via groen (16) en geel naar oranje, rood en paars. Thema "Noordzee" (19 dec, vervangt "Texel" waar de gebruiker niet tevreden over was; vrije hand, rider moet goed zichtbaar zijn): foto van een rider met witte wing en rood board op blauwgroen water met duinen. Lichte lucht bovenin (donkere tekst in de bovenbalk), donkerblauw water onderin met donkere glazen kaarten rgba(9,27,48,.62), tekst #f3f7fc, grijs #b4c4d8, accent ijsblauw #6cc5ff. Geen rood als accent: rood betekent no go. `bg.jpg` = staande uitsnede (rider groot op de telefoon), `bg-wide.jpg` = foto rechts met links aangevulde lucht en water, zodat de data links vrij staat. Statusbalk iOS "default". Eerdere thema's: zie git-geschiedenis en scripts in project-files. Bij elk getal staat wat het is (uur, kn, stoten): de gebruiker vond dat eerst onduidelijk.

## Bronnen

- Rijkswaterstaat DDL v2 (`ddapi20-waterwebservices.rijkswaterstaat.nl`, geen CORS, dus via GitHub Actions): pier `ijmuiden.havenhoofd.zuid` WINDSHD F018 (10-minutengemiddelde) en F137 (hoogste 3-secondenstoot), WINDRTG; watertemperatuur (zie hierboven); golven `ijmuiden.munitiestort.2` Hm0 en Tm02, richting Th0 van `ijmuiden.munitiestort.1`.
- Buienradar-feed (CORS toegestaan, rechtstreeks vanuit de app): KNMI-stations, wind in m/s, weer, temperatuur, regen. Bronvermelding met link verplicht.
- Open-Meteo (rechtstreeks): zes modellen per spot, hoogstens elke 30 minuten opnieuw opgehaald. Windraster HARMONIE (`knmi_seamless`, 588 + 442 punten) via de GitHub-taak, elke 3 uur (zie Windkaart).
- Mooie Nel: de gebruiker wilde snelheid en stoten van Windguru-station 1264 (Haarlemsche Jachtclub). Windguru weigert aanroepen vanaf andere sites ("Domain not authorized"), dus niet gebruikt. Nu KNMI Schiphol, met een link naar het Windguru-station. Toestemming vragen aan de club of Windguru is een optie.

## Icoon

Keuze gebruiker (19 dec): versie D "Zonnecirkel", een gestileerd silhouet van zijn eigen foto (rijder, board, turquoise wing, zonder logo's) in een oranje zonnecirkel op donker. Bron: `ontwerp/icoon.svg`; de png's zijn daaruit gemaakt. Na een nieuw icoon moet de gebruiker de app opnieuw op het beginscherm zetten.

## Werkafspraken

- Na elke wijziging het versienummer in `sw.js` ophogen.
- Pas pushen naar GitHub als de gebruiker akkoord geeft: de site wordt dan meteen bijgewerkt.
- Achtergrondfoto als jpg (`bg.jpg`), zon moet zichtbaar blijven (geen donkere waas bovenin).

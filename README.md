# Wingfoil Alert

Web-app voor wingfoilen in Noord-Holland en rond het IJmeer: https://bennyjansen72.github.io/Wingfoil-Alert/

- Opent met de live wind van de pier van IJmuiden (gemiddeld, stoten, richting) en de golfboei Munitiestort 2.
- Per spot een kleurstatus volgens eigen alertregels en het beste moment van de komende dagen.
- Zes weermodellen naast elkaar: KNMI HARMONIE, DWD ICON-D2, Météo-France AROME, ECMWF, GFS en UKMO.
- Windkaart van Nederland: verwachting KNMI HARMONIE met tijdbalk, plus de gemeten wind op de KNMI-stations.
- Pushmeldingen via de app ntfy: om 18:00 de verwachting voor morgen, en live als het nu goed is bij jouw spots.

## Bestanden

- `index.html`: de hele app (opmaak, regels en weergave in één bestand)
- `manifest.webmanifest`, `sw.js`, iconen: maken er een installeerbare app van
- `bg.jpg`: achtergrondfoto
- `spots/`: luchtfoto's voor de spotkaartjes (PDOK, Beeldmateriaal Nederland, CC BY 4.0)
- `geo.json`: kustlijn en IJsselmeer voor de kaart (Natural Earth, publiek domein)
- `fetch_data.py` + `.github/workflows/data.yml`: haalt elk kwartier de metingen van Rijkswaterstaat op en elke 3 uur het windraster, en zet `live.json` en `map.json` op de branch `data`
- `alerts.py`: pushmeldingen via ntfy.sh (draait in dezelfde taak; de naam van het kanaal staat alleen in het GitHub-secret `NTFY_TOPIC`), `alerts.json` op de branch `data` onthoudt wat verstuurd is
- `CLAUDE.md`: alle keuzes op een rij, zodat een nieuw gesprek met Claude meteen verder kan

## Waarom een automatische taak?

Open-Meteo en Buienradar mag de app rechtstreeks aanroepen. Rijkswaterstaat staat dat vanaf een andere website niet toe, daarom haalt GitHub elk kwartier de metingen op en zet ze naast de app.

## Na een wijziging

Verhoog het versienummer in `sw.js` (`wingfoil-vN`), anders blijft een geïnstalleerde app de oude versie tonen.

## Bronnen

- Rijkswaterstaat Waterwebservices (open data)
- Buienradar (KNMI-stations), vrij te gebruiken met bronvermelding: https://www.buienradar.nl
- Open-Meteo, gratis voor niet-commercieel gebruik: https://open-meteo.com/

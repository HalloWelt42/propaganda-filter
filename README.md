# Propaganda-Filter

Kleiner Dienst am Mac, der Werbung in Ton findet, für eigene Apps (zuerst RadioHub). Die Apps liefern nur Daten, der
Mac rechnet. Gefundene Stellen hebt der Filter als Signaturen auf: kurze Ausschnitte, die ein Mensch anhören,
bestätigen oder verwerfen kann. Die Signaturen liegen im Datenordner, nie im Repository.

Erste Funktion: **Fassungen derselben Folge vergleichen.** Viele Anbieter setzen Werbung erst beim Abruf ein, je
Abruf andere. Die App reicht ihre gespeicherte Datei ein (Fassung A), der Filter holt dieselbe Folge selbst mehrmals
(je Kennung eine weitere Fassung), richtet jede am Klang an A aus und nennt auf 10 ms genau, was in A vorkommt, in einer
anderen aber fehlt. An einem Werbeplatz laufen oft mehrere Spots; einer davon kann in einer weiteren Fassung zufällig
gleich sein und fällt erst gegen eine andere auf. Darum zählen alle Vergleiche zusammen, und Spots mit höchstens
`klang.luecke_hoechstens_s` Abstand bilden einen Werbeplatz.

Weitere Funktionen: **Bekannte Werbung im laufenden Ton wiedererkennen** (die App schickt den Strom eines Senders in
Stücken, der Filter nennt jeden bekannten Spot wenige Sekunden nach seinem Beginn samt Ende), **Lernlauf** (der Filter hört
im Zeitfenster selbst Sender aus der Liste der App, sucht über Tage und Sender hinweg, was sich in der Länge eines Spots
wiederholt, und legt es als Vorschlag ab; der Ton wird danach verworfen), **Mitlernen beim Hören** (was die App beim Hören als Strom schickt, wertet der Filter
danach genauso aus, je `lernlauf.sitzung_min` ein Stück, und verwirft den Ton; abschaltbar mit `lernlauf.beim_hoeren`, RAD-165) und **Abschrift** (neue Stücke hört die Leitstelle
mit und ordnet sie ein, das sortiert die Durchsicht). Ein Vorschlag aus dem Lernlauf wirkt, sobald ein Mensch ihn
bestätigt oder die Einordnung sicher ist: Werbung mit erkanntem Werbenden gibt der Filter selbst frei (`[freigabe]`), unsichere
bleiben zur Durchsicht, und ein Mensch kann jede Signatur jederzeit verwerfen. Angekündigte Spots und solche aus Schnitt und
Vergleich wirken an ihrem Sender sofort. Bestätigte wirken bei jedem Sender (`wiedererkennen.ueberall`).

## Vertrag

Schema unter `https://<mac>:<vorne>/openapi.json` (über den Vorbau des Macs). Jede Anfrage trägt
`Authorization: Bearer <App-Schlüssel der Kellerwolke>`; der Filter fragt die Kellerwolke selbst
(`GET /api/v1/ablage/ich`, gemerkt 5 Minuten) und lässt nur Apps der Erlaubnisliste zu. Ohne gültigen Schlüssel kommt
401, eine App außerhalb der Liste bekommt 403, eine nicht erreichbare Kellerwolke 503.

| Aufruf | Körper | Antwort |
|---|---|---|
| `GET /api/v1/stand` | | `{dienst, fassung, app, einstellungen_fehler, auftraege, signaturen}` |
| `POST /api/v1/vergleiche?zweite=<Adresse>&quelle=<Text>` | Fassung A als Bytes (`application/octet-stream`) | 202, Auftrag |
| `GET /api/v1/vergleiche/{id}` | | Auftrag (nur für die App, die ihn bestellt hat) |
| `GET /api/v1/signaturen?urteil=offen\|bestaetigt\|verworfen&grenze=200` | | `{signaturen: [...]}`, neueste zuerst |
| `GET /api/v1/signaturen/{id}/ton` | | Ausschnitt als `audio/mp4` |
| `PUT /api/v1/signaturen/{id}` | `{urteil}` | Signatur mit Urteil |
| `POST /api/v1/signaturen?quelle=&name=&von=&bis=&herkunft=angabe\|schnitt&werbender=` | Ton als Bytes | 201, Signatur; 200, wenn es den Klang schon gab |
| `PUT /api/v1/signaturen/{id}/quellen/{quelle}` | `{stand: wirkt\|vorschlag}` | Signatur |
| `POST /api/v1/stroeme` | `{quelle, name, art: mp3\|aac}` | 201, Strom |
| `POST /api/v1/stroeme/{id}/ton?ab=<Sekunde>` | das nächste Stück, lückenlos | `{geprueft_bis, stellen: [{signatur, von, bis, wirkt, werbender, ...}]}` |
| `GET`, `DELETE /api/v1/stroeme/{id}` | | Stand; beenden (ein stiller Strom endet nach `wiedererkennen.stille_s`) |
| `GET`, `PUT /api/v1/lernlauf` | `{an, von, bis, gleichzeitig, beim_hoeren}` | Stand: laufende Sender, nächste, letzte Läufe |
| `POST /api/v1/lernlauf/jetzt` | `{minuten}` | auch außerhalb des Zeitfensters hören, 0 beendet |
| `GET /api/v1/signaturen/fach/{pruefen\|wirkt\|verworfen}?ab=0&anzahl=25` | | `{faecher, signaturen}` für die Durchsicht, stückweise |
| `GET /api/v1/lernlauf/sender?ab=0&anzahl=25` | | `{gesamt, sender}`, stückweise |
| `PUT /api/v1/lernlauf/sender` | Liste `{quelle, name, adresse, grund, gewicht}` | Stand |
| `PUT /api/v1/lernlauf/sender/{quelle}` | `{aus}` | einen Sender ausnehmen |

**Auftrag:** `id, app, quelle, zustand` (`wartet`, `laeuft`, `fertig`, `fehler`), `schritt` (was gerade geschieht),
`fortschritt` (0 bis 1), `angelegt, beendet, fehler, ergebnis`. Es rechnen höchstens `grenzen.gleichzeitig` Aufträge
zugleich; fertige bleiben `grenzen.auftraege_behalten_s` abrufbar und überleben keinen Neustart.

**Ergebnis:** `gleich` (alle Fassungen Byte für Byte gleich mit A, dann ist nichts eingesetzt), `verwertbar` (mindestens
eine Fassung hat genug gemeinsamen Klang, sonst sind es verschiedene Folgen und es werden keine Stellen genannt),
`dauer_a`, `anteil_gemeinsam` (der kleinste), `nur_in_a` als `{von, bis, signatur}`: die Werbeplätze in A, vereinigt
über alle Vergleiche; `abgleiche` je weitere Fassung `{kennung, gleich, verwertbar, dauer, anteil_gemeinsam, nur_in_a,
nur_in_b}` (Sekunden der jeweiligen Fassung), `hinweis`. Die Zeiten von `nur_in_a` gelten genau für die eingereichte
Datei.

**Signatur:** `id, quelle, app, herkunft` (`vergleich`, `angabe`, `schnitt`, `lernlauf`), `werbender, text, einschaetzung`
(`werbung`, `sender`, `anderes`, `ohne_sprache`, `unklar`), `quellen` (wo sie vorkam, je mit `stand` und Zahl der Treffer), `fassung` (`a` oder `b`), `von_s, bis_s, dauer_s, auftrag,
angelegt, urteil, beurteilt, beurteilt_von` (`mensch`, `selbst` nach der Regel der Freigabe, leer solange offen). Verworfene bleiben mit ihrem Urteil stehen; gelöscht wird nichts.

## Verfahren

Dekodieren (mono, 8 kHz), je 10 ms die Energie in 24 Bändern (log), Fassung A in Stücke von 5 s teilen und jedes Stück
in B per Korrelation suchen (über FFT, erst am erwarteten Versatz, sonst über die ganze Fassung). Die gemeinsamen Läufe
werden danach auf die Zeile genau begrenzt; dazwischen liegt, was nur in A vorkommt. Beide Richtungen werden gerechnet.
Das Verfahren steht in `propagandafilter/klang.py`, die Schwellen in den Einstellungen (`[klang]`).

Wiedererkennen: Spitzen im Spektrum, je zwei zu einem Abdruck verbunden, Treffer sammeln sich am selben Versatz
(`fingerabdruck.py`, `strom.py`, Schwellen in `[wiedererkennen]`). Lernlauf: dieselben Abdrücke, ausgedünnt, über alle
Aufnahmen der letzten `lernlauf.archiv_h` Stunden (`wiederholung.py`); Lieder fallen an ihrer Länge, an wiederholten Takten
und am stehenden Titel auf. Die Abschrift braucht in `[leitstelle]` Schlüssel und Modell, ohne ruht sie.

## Einrichten am Mac

```bash
tools/einrichten.sh
```

Legt das venv an (Python 3.13), installiert die Pakete, setzt die Git-Hooks und trägt den Dienst im Stellwerk ein
(lokal `127.0.0.1:8572`). Von außen nur über den Vorbau des Macs (HTTPS, Port 8573). Braucht FFmpeg im Suchpfad.

Datenordner: `~/Library/Application Support/Propaganda-Filter` (oder `PROPAGANDAFILTER_DATEN`) mit
`einstellungen.toml` (Vorgaben beim ersten Start; Erlaubnisliste, Kellerwolke, Abruf mit den Kennungen je weiterer
Fassung, Grenzen, Schwellen, Signaturen), `signaturen/` (Datenbank und Ausschnitte), `lernlauf/` (Sender, Läufe, Abdrücke) und `arbeit/` (Dateien laufender Vergleiche, danach entfernt).
Geänderte Einstellungen gelten ab dem nächsten Auftrag; eine ungültige Fassung wird übergangen, `GET /api/v1/stand`
nennt den Fehler.

Offene Signaturen von vor der Regel der Freigabe einmalig nachbewerten (erst Vorschau, dann mit `--anwenden`):

```bash
.venv/bin/python -m propagandafilter.nachbewerten
.venv/bin/python -m propagandafilter.nachbewerten --anwenden
```

Prüfen:

```bash
.venv/bin/python -m pytest
```

## Lizenz

**Nicht-kommerzielle Nutzung** - Siehe [LICENSE](LICENSE)

Erlaubt: Private Nutzung, Installation, persönliche Anpassungen, Teilen mit Quellenangabe

Verboten: Kommerzielle Nutzung, Verkauf, Einbindung in kommerzielle Produkte

---

## Unterstützen

Propaganda-Filter ist ein privates Hobby-Projekt. Kein Tracking, keine Werbung, keine Kompromisse.

Wenn dir das Projekt gefällt, kannst du es weiterempfehlen und Werbung gemeinsam leiser machen - oder direkt hier:

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/HalloWelt42)

**Crypto:**

| Coin | Adresse |
|------|---------|
| BTC | `bc1qnd599khdkv3v3npmj9ufxzf6h4fzanny2acwqr` |
| DOGE | `DL7tuiYCqm3xQjMDXChdxeQxqUGMACn1ZV` |
| ETH | `0x8A28fc47bFFFA03C8f685fa0836E2dBe1CA14F27` |

Copyright (c) 2025-2026 HalloWelt42

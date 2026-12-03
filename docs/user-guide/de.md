# Circadian Layers: Benutzerhandbuch

> **Stand:** in Entwicklung. Räume und Lampen lassen sich jetzt einrichten;
> die Entitäten und die Lichtsteuerung folgen in der nächsten Version. Dieses
> Handbuch wird mit jeder Version aktualisiert.

## Was die Integration macht

Circadian Layers beleuchtet jeden Raum **so hell wie nötig, im passenden Weiß,
zur richtigen Zeit**. Für jeden Raum berechnet sie ein Lichtziel, das der Sonne
und den Empfehlungen zu Licht und Schlaf folgt (Brown et al., *PLOS Biology*,
2022), und verteilt es auf die Lampen des Raums nach ihrer tatsächlichen
Lichtleistung in Lumen und ihrer Ebene.

## Grundprinzipien

### Ebenen

Jede Lampe gehört zu einer Ebene:

| Ebene | Beispiele | Wann sie überwiegt |
|---|---|---|
| Decke | Deckenleuchten, Einbaustrahler | Sonne hoch |
| Ambiente | Steh- und Tischlampen, Wandleuchten | Sonne tief und abends |
| Arbeitslicht | Schreibtischlampe, Unterbauleuchte | je nach Raum |
| Nacht | Nachtlichter, niedrige bernsteinfarbene Streifen | nachts |

Tagsüber kommt das Licht von oben, abends wandert es nach unten, mit fließenden
Übergängen. Hat ein Raum keine Lampe in einer Ebene, übernimmt eine andere
Ebene deren Anteil.

### Lichtziele pro Raum

Jeder Raum hat ein Ziel in Lux, abhängig von seiner Nutzung (Flur, Wohnzimmer,
Küche, Schlafzimmer, Büro, Bad, Treppe) und seiner Fläche. Die Integration rechnet
es in Lumen um und verteilt diese proportional zur Leistung der Lampen, damit das
Licht gleichmäßig bleibt. Eine Lampe kann als *Hauptlampe* ihrer Ebene markiert
werden: Sie wird zuerst genutzt, die anderen ergänzen. Lampen werden nie unter
ihren minimalen Dimmwert gesetzt, bei dem viele flackern.

Die Option **Bewohner mit höherem Lichtbedarf** erhöht die Ziele eines Raums um
50 %, zum Beispiel für eine sehbehinderte Person.

### Zirkadiane Profile

Am Abend begrenzt die Integration das Licht, das die Augen erreicht, gemessen als
*melanopische EDI* (der Lichtanteil, der den Schlaf beeinflusst):

| Profil | 3 h vor dem Schlafengehen | 1 h vor dem Schlafengehen | Nacht |
|---|---|---|---|
| Streng | 10 lx | 10 lx | 1 lx in Schlafzimmern, sonst 10 lx |
| Moderat (Standard) | 30 lx | 10 lx | 3 lx in Schlafzimmern, sonst 10 lx |

Im moderaten Profil ist das Arbeitslicht nicht begrenzt, damit die Arbeitsfläche
sichtbar bleibt. Auch die Farbtemperatur sinkt: 2700 K am Abend, 2200 K in der
letzten Stunde.

### Tagesphasen

- **Nacht**: von der Schlafenszeit bis zur ersten erkannten Anwesenheit nach der
  Weckzeit (standardmäßig 7:00). Ohne Anwesenheit endet die Nacht 3 Stunden nach
  der Weckzeit.
- **Morgen**: nach dem Aufwachen, solange die Sonne tief steht und steigt.
- **Tag**: der Rest des Tages.
- **Abend**: die 3 Stunden vor der Schlafenszeit.

## Installation

1. In HACS das Menü (⋮) > **Benutzerdefinierte Repositories** öffnen.
2. `https://github.com/lunarok/ha-circadian-layers` mit dem Typ **Integration**
   hinzufügen.
3. Nach **Circadian Layers** suchen, herunterladen und Home Assistant neu starten.

## Konfiguration

Alles geschieht in der Benutzeroberfläche, ohne YAML.

1. **Einstellungen > Geräte & Dienste > Integration hinzufügen > Circadian
   Layers.** Haushaltseinstellungen eingeben: Schlafenszeit, Weckzeit (die Nacht
   endet mit der ersten erkannten Anwesenheit danach) und zirkadianes Profil.
   Später über **Konfigurieren** änderbar.
2. **Raum hinzufügen** auf der Seite der Integration. Einen Home-Assistant-Bereich
   wählen, dann Nutzung, Fläche und Ausschaltverzögerung. Die im Bereich
   gefundenen Anwesenheitssensoren (Bewegung, Belegung, Anwesenheit) und der
   Lichtsensor sind bereits ausgewählt. Zwei Optionen: **Bewohner mit höherem
   Lichtbedarf** und das Verhalten **nachts ohne Nachtlicht** (gedimmtes
   Ambientelicht oder kein Licht).
3. **Lampe hinzufügen** für jedes Licht. Das Licht wählen, dann Raum, Ebene und
   Lichtstrom in Lumen. Ist nur die Leistung bekannt, Watt und Lampentyp
   eingeben: Die Lumen werden geschätzt. Im Gerät gefundene Werte (zum Beispiel
   „806 lumen“ in einem Zigbee2MQTT-Modell oder „Decke“ im Namen) sind
   vorausgefüllt. Außerdem festlegen, ob es die **Hauptlampe** ihrer Ebene ist,
   den **minimalen Dimmwert** und die **Dimmkurve**.

Entweder eine Lichtgruppe oder ihre Mitglieder angeben, nie beides: Die
Integration lehnt das Zweite ab, da jede Lampe sonst zwei Befehle erhielte.

## Entitäten

Geplant pro Raum: ein Schalter **Automatik**, ein Sensor **Anwesenheit**, die
Sensoren **Ziel-Beleuchtungsstärke**, **Ziel-Farbtemperatur**, **melanopische
EDI**, **angeforderte Lumen** und **fehlende Lumen**, ein Sensor **Entscheidung**,
der erklärt, warum das Licht an oder aus ist, und eine Auswahl **Szene** (normal,
putzen, Kino, schlafen, arbeiten). Globale Entitäten: **Schlafmodus**, **Pause bei
Abwesenheit** und die **zirkadiane Phase**.

## Standardwerte

Mittlere horizontale Beleuchtungsstärke in Lux. Diese Werte sind vorläufig.

| Raum | Tag | Abend | Nacht |
|---|---|---|---|
| Flur oder Diele | 100 | 50 | 3 |
| Treppe | 100 | 75 | 5 |
| Wohnzimmer | 150 | 75 | 3 |
| Küche | 300 | 150 | 5 |
| Schlafzimmer | 100 | 50 | 1 |
| Büro | 300 | 150 | aus |
| Badezimmer | 200 | 100 | 3 |

## Fehlerbehebung

Der Sensor **Entscheidung** nennt den Grund der letzten Entscheidung: Automatik
aus, derzeit nicht erlaubt, pausiert bei Abwesenheit, niemand anwesend, kein Licht
vorgesehen, hell genug, Sonne hoch genug oder Licht benötigt. Der Sensor **fehlende
Lumen** zeigt, wenn die Lampen eines Raums für sein Ziel nicht stark genug sind.

## Quellen

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 und CIE TN 015:2023 (melanopische EDI).
- IES Lighting Handbook, 10. Auflage, und EN 12464-1:2021 (Beleuchtungsstärken).

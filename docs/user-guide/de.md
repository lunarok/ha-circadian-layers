# Circadian Layers: Benutzerhandbuch

> **Stand:** Version 1.0. Die Standardwerte folgen den unten genannten Quellen
> und dem Alltag; passen Sie sie mit den Intensitäten des Haushalts, der
> Farbverschiebung am Abend und den Einstellungen jedes Raums an Ihr Zuhause an.
> Dieses Handbuch wird mit jeder Version aktualisiert.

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
| Arbeitslicht | Schreibtischlampe, Unterbauleuchte | wenn eingeschaltet, oder in der Szene Arbeiten |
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

Drei Intensitäten, in % der Standardziele, bestimmen die Lichtmenge:
**Morgenintensität** (nach dem Aufwachen, solange die Sonne tief steht; sie geht
vor Ende des Morgens in die des Tages über), **Tagesintensität** und
**Abendintensität**. Es sind Haushaltseinstellungen (Integrationsoptionen,
standardmäßig 100 %), die für mehr Licht über 100 % gehen können. Jeder Raum
kann jede davon in seinen Einstellungen durch einen eigenen Wert ersetzen; das
Feld des Raums leer lassen, um den Wert des Haushalts zu verwenden. Abends gilt
weiterhin die zirkadiane Obergrenze, eine hohe Abendintensität kann also
gekappt werden.

Die Integrationsoptionen haben außerdem eine **Farbverschiebung am Abend** in
Kelvin: Sie verschiebt die abendlichen Farbobergrenzen und die Nachtfarbe aller
Räume, −300 K macht also alle Abende und Nächte wärmer.

**Kältestes Weiß** (optional, in den Optionen der Integration) begrenzt die
Farbtemperatur aller Räume, zum Beispiel auf 4000 K, wenn Ihnen 5000 K am
Mittag zu kalt ist; ein Raum kann in seinen Einstellungen ein eigenes haben.
Leer: keine Obergrenze.

Ein Raum kann auch eine eigene **Schlafenszeit** haben (optional, zum Beispiel
ein Kinderzimmer). Ist sie gesetzt, folgen Abend, Farbe und Nacht des Raums ihr;
sonst folgt der Raum der Schlafenszeit des Haushalts. Schlafmodus, Phase des
Haushalts und der Schlafenszeit-Dienst gelten weiter für den ganzen Haushalt.

Das Ziel folgt dem Tag. Es sinkt ab Sonnenuntergang (am Ende der Dämmerung
zu 70 % beim Abendwert) und erreicht den Abendwert 1 Stunde vor der
Schlafenszeit. Abends wandert das Licht nach unten: Laufen die Umgebungslampen
mit voller Leistung, gleicht die Deckenleuchte immer weniger aus, in der letzten
Stunde vor der Schlafenszeit gar nicht mehr; der Raum wird dann dunkler statt
von oben beleuchtet.

### Zirkadiane Profile

Am Abend begrenzt die Integration das Licht, das die Augen erreicht, gemessen als
*melanopische EDI* (der Lichtanteil, der den Schlaf beeinflusst):

| Profil | 3 h vor dem Schlafengehen | 1 h vor dem Schlafengehen | Nacht |
|---|---|---|---|
| Streng | 10 lx | 10 lx | 1 lx in Schlafzimmern, sonst 10 lx |
| Moderat (Standard) | 30 lx | 10 lx | 3 lx in Schlafzimmern, sonst 10 lx |

Im moderaten Profil ist das Arbeitslicht nicht begrenzt, damit die Arbeitsfläche
sichtbar bleibt. Auch die Farbtemperatur sinkt: höchstens 2400 K 3 Stunden vor
dem Schlafengehen und 2200 K ab einer Stunde davor. Sobald der Himmel dunkel
ist, folgt sie bereits der Sonne bis auf 2200 K.

Anwesenheit schaltet Arbeitslicht-Lampen nie ein: Eine Schreibtischlampe
leuchtet nur, wenn jemand sie einschaltet (sie folgt dann Helligkeit und Farbe
des Raums und geht mit ihm aus), oder in den Szenen Arbeiten und Putzen.

Eine Ausnahme: In einem Raum mit Decken- und Arbeitslicht-Lampen, aber ohne
Ambiente-Lampe, vertreten die Arbeitslicht-Lampen abends die fehlenden
Ambiente-Lampen. Anwesenheit schaltet sie dann ebenfalls ein, sanft: vor dem
Abend gar nicht, dann mit einem immer größeren Teil des Lichts, je näher die
Schlafenszeit rückt, während die Decke ausblendet (zum Beispiel
Unterbauleuchten, die die Einbaustrahler einer Küche ablösen). Dasselbe gilt
für das gedämpfte Licht eines verbundenen Raums und nachts ohne Nachtlicht.
Dieses Licht bleibt unter der Abendgrenze, auch im moderaten Profil. Im
Entscheidungssensor des Raums zeigt `share_from` für jede Lampe den Anteil des
Lichts, den sie für eine im Raum fehlende Ebene trägt (zum Beispiel
`ambient: 0.4`).

Ein drittes Profil, **Benutzerdefiniert**, verwendet Ihre eigenen Werte: die
Lichtgrenze 3 Stunden und 1 Stunde vor Schlafenszeit, das kälteste Weiß zu diesen
beiden Zeitpunkten, die Nachtgrenzen (Schlafzimmer und andere Räume), die
Nachtfarbe und ob Arbeitslampen ausgenommen sind. Wählen Sie es in den
Haushaltseinstellungen; seine Werte werden auf der nächsten Seite abgefragt und
starten bei denen des moderaten Profils. Ein Raum kann in seinen Einstellungen
ein anderes Profil als der Haushalt verwenden (leer: das des Haushalts).

### Tagesphasen

- **Nacht**: von der Schlafenszeit bis zur ersten erkannten Anwesenheit nach der
  Weckzeit (standardmäßig 7:00). Ohne Anwesenheit endet die Nacht 3 Stunden nach
  der Weckzeit.
- **Morgen**: nach dem Aufwachen, solange die Sonne tief steht und steigt.
- **Tag**: der Rest des Tages.
- **Abend**: die 3 Stunden vor der Schlafenszeit.

### Nacht und Aufwachen

Der Haushalt hat eine Schlafenszeit und eine Weckzeit. Ein Raum kann eigene haben
(**Schlafenszeit des Raums**, **Weckzeit des Raums**), fest oder aus einer Entität;
ein leeres Feld folgt dem Haushalt. Das Licht des Raums, seine
Sensoreinstellungen nach Tageszeit und die Option unten nutzen alle die Zeiten
des Raums.

**Aufwachen bei der ersten Bewegung** (Raumoption, standardmäßig aus) passt zu
Schlafzimmern. Ohne sie wechselt ein Präsenzradar am Ende der Nacht sofort in den
Tagbetrieb, erkennt die noch schlafende Person und schaltet das Licht ein. Mit
ihr gilt ab der Weckzeit:

- der Raum verlässt für seine Lichtziele wie gewohnt die Nacht, aber seine Melder
  behalten ihren Nachtwert, und Anwesenheit schaltet ihn nicht ein
  (**Entscheidung** zeigt *Wartet auf die erste Bewegung*);
- die erste **neue** Erkennung weckt den Raum: Die Tagwerte werden gesendet, und
  Anwesenheit schaltet wieder ein. Eine zur Weckzeit bereits laufende Erkennung
  zählt nicht. Wer sich im Schlaf umdreht, zählt: Geben Sie dem Radar nachts
  einen Modus oder eine Empfindlichkeit, die kleine Bewegungen ignoriert;
- ohne jede Bewegung wacht der Raum nach der **maximalen Wartezeit ohne
  Bewegung** trotzdem auf (standardmäßig 3 Stunden);
- ein zur Weckzeit bereits beleuchteter Raum behält bis dahin sein Nachtlicht.

Die Option funktioniert auch ohne Sensoreinstellungen nach Tageszeit: Der Raum
wartet dann nur auf eine neue Erkennung. Von Hand eingeschaltete Lampen
funktionieren wie gewohnt. Ein Neustart während des Wartens weckt den Raum nicht.

**Zeiten aus einem Zeitplan.** Jede Schlafens- und Weckzeit nimmt ein
`input_datetime` oder einen Zeitsensor an, zum Beispiel einen Zeitplan für den
Haushalt und einen je Raum, mit Arbeitstagen und Ferien. Solange er eine Uhrzeit
liefert, hat er Vorrang vor der festen; sonst gilt die feste Zeit des Raums, dann
die des Haushalts. Eine seit mehr als einer Stunde nicht verfügbare Entität wird
in den Reparaturen gemeldet. Bei einem Sensor mit Datum und Uhrzeit (nächster
Wecker) gilt ein Wert für den nächsten Tag erst ab der Schlafenszeit davor.

Wacht ein Raum mit dieser Option auf, löst Home Assistant das Ereignis
`circadian_layers_room_awake` aus, mit `room`, `area_id`, `at` (Uhrzeit) und
`cause` (motion oder max_delay).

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
   wählen, dann Nutzung und Fläche sowie optional eine eigene Ausschaltverzögerung (leer: die
   des Haushalts, standardmäßig 2 Min.). Die im Bereich
   gefundenen Anwesenheitssensoren (Bewegung, Belegung, Anwesenheit) und der
   Lichtsensor sind bereits ausgewählt. Zwei Optionen: **Bewohner mit höherem
   Lichtbedarf** und das Verhalten **nachts ohne Nachtlicht** (gedimmtes
   Ambientelicht oder kein Licht).
3. **Lampen** werden automatisch zugeordnet: Alle Lichter des Bereichs gehören
   zum Raum. Ein Licht, dessen Lichtstrom im Gerät gefunden wird (zum Beispiel
   „806 lumen“ in einem Zigbee2MQTT-Modell oder „ceiling“ im Namen), wird
   sofort von den Automatisierungen genutzt; ein ausgeblendetes Licht
   (Status-LED) oder eines mit unbekanntem Lichtstrom wird zugeordnet, aber
   ausgeschaltet gelassen. Prüfen Sie sie unter **Raum ändern > Lampen**: ✓ =
   von den Automatisierungen genutzt, ✗ = in Ruhe gelassen. Für jede Lampe:
   **Von den Automatisierungen genutzt**, Ebene, Lichtstrom in Lumen (oder Watt
   und Lampentyp zur Schätzung), **Hauptlampe** ihrer Ebene, **Mindeststufe**
   und **Dimmkurve**. Auch ein Licht außerhalb des Bereichs kann zugeordnet
   werden. Eine ausgeschaltete Lampe wird nie geschaltet, nie mit Adaptive
   Lighting verglichen und nie wieder vorgeschlagen.

Entweder eine Lichtgruppe oder ihre Mitglieder angeben, nie beides: Die
Integration lehnt das Zweite ab, da jede Lampe sonst zwei Befehle erhielte.

Optionale Raumeinstellungen: **Automatisches Licht ab / bis** (ein
Tagesfenster, das über Mitternacht gehen darf) und **Nur wenn dies an ist** (ein
Binärsensor, Helfer, Schalter oder Zeitplan, etwa „Morgenroutine erledigt“).
Außerhalb davon schaltet Anwesenheit den Raum nicht ein; ein bereits
beleuchteter Raum bleibt an, bis er leer ist. Lampenoption: **Nachts Rot statt
Warmweiß**, für Farblampen.

**Nicht dimmbare Lampen** (Relais oder Schaltermodul, Farbmodus `onoff`)
erhalten nur Ein und Aus, nie eine Helligkeit oder Farbe. Die dimmbaren Lampen
ihrer Ebene werden zuerst genutzt; eine Ein/Aus-Lampe geht nur dann mit voller
Leistung an, wenn der verbleibende Bedarf ihren **Mindestbedarf** erreicht
(standardmäßig ihr ganzer Lichtstrom), sie gibt also nie mehr als nötig; senken
Sie ihn, um etwas mehr Licht zuzulassen. Sonst bleibt sie aus und ihr Anteil geht an die anderen Ebenen: Ein großer
Spiegel bleibt an einem gedämpften Abend aus. Dimmbare Lampen ohne Farbtemperatur
erhalten nie eine Farbe. **Anzahl der Lampen**: Für eine Gruppe gleicher Lampen
den Lichtstrom einer Lampe und die Anzahl eingeben (bei einer
Home-Assistant-Lichtgruppe automatisch gezählt). Eine Lampe, die nicht
antwortet (nicht verfügbar), bleibt bis zu ihrer Rückkehr außerhalb der
Planung: die anderen Lampen gleichen aus.

**Außenbereiche** (Nutzung **Außen**: Garten, Terrasse, Fassade, Parkplatz)
folgen nicht der zirkadianen Kurve. Ein zweites Formular fragt: wodurch sie
angehen (**Erkennung**, **Zeitplan** oder **Zeitplan und Erkennung**: reduziert
im Zeitfenster, volle Helligkeit bei Erkennung), die **Helligkeit** (standardmäßig
60 % des Lichtstroms jeder Lampe, die ganze Nacht gleich), eine **reduzierte
Helligkeit** nach einer optionalen Uhrzeit (etwa 23:00) und im Zeitfenster ohne
Erkennung, eine feste **Farbtemperatur** (standardmäßig 2700 K, 2200 bis 3000 K)
und die Dunkelheitsschwelle. Sie gehen nur an, wenn es dunkel ist: Lichtsensor
unter 20 lx (wieder hell über 50 lx) oder, ohne Sensor, Sonne unter −2°. Der
Zeitplan läuft von **Zeitplan ab** (leer: sobald es dunkel ist) bis **Zeitplan
bis** (leer: bis es hell wird), unabhängig von Anwesenheit oder Pause bei
Abwesenheit; an seinem Ende gehen die Lampen aus. Fläche und
Nachteinstellung gelten draußen nicht, und es gibt keine melanopische EDI.

**Ersatz-Lichtsensoren.** Ein Raum liest in dieser Reihenfolge: seinen eigenen
Lichtsensor; seinen **Ersatz-Lichtsensor** (etwa den Küchensensor für den
Flur); dann die Kette des Haushalts unter **Konfigurieren > Ersatz-Lichtsensoren**
(etwa die Wetterstation, die Bewölkung, dann `sun.sun`), außer der Raum schaltet
**Ersatz-Sensoren des Haushalts nutzen** ab. Der erste, der antwortet, wird
genutzt; ein Sensor, der nicht verfügbar, unbekannt oder seit 30 Minuten still
ist (Haushaltseinstellung), wird übersprungen, bis er wieder meldet. Jeder
Sensor der Kette gibt an, wie sein Wert zu Lux wird: Lux (mit Faktor und
Versatz), Bestrahlungsstärke in W/m² (etwa 120 lx pro W/m²), Pegel 0-100 % (zwei
Punkte), Bewölkung kombiniert mit der Sonne oder nur Sonne. Die Sensoren der
Kette messen Außenlicht: Ein Innenraum erhält nur seinen **Anteil des
Außenlichts** (standardmäßig 2 %). Ein Sensor, der auch die Lampen eines anderen
Raums sieht (geliehen oder von mehreren Räumen geteilt), entscheidet nur über
das Einschalten: Solange die Lampen dieses Raums an sind, bleibt der vorher
gelesene Wert, höchstens 30 Minuten, dann wird die nächste Quelle genutzt. Die
Lampenwerte werden nie am Sensor überprüft. Der Sensor **Entscheidung** zeigt
die genutzte Quelle (`measured_lux_source`: Entität, Rang 0 für den Raumsensor,
1 für seinen Ersatz, 2 und mehr für die Kette, und ob der Wert gehalten wird),
`measured_lux_raw`, `measured_lux` und `fallback_since`. Mit leerer Kette
ändert sich für bestehende Räume nichts.

**Offene Räume.** Räume, die einen Raum bilden (Wohnzimmer, Esstisch, Veranda),
werden mit **Gleicher offener Raum wie** in den Einstellungen eines der beiden
verbunden. Die Lampen eines verbundenen Raums zählen am Sensor dieses Raums
nicht als Tageslicht: Solange sie an sind, bleibt der vorher gelesene Wert, wie
bei einem geteilten Sensor. Und solange ein verbundener Raum belegt und
beleuchtet ist, erhält ein leerer, dunkler Raum desselben Bereichs das **Licht
neben einem belegten verbundenen Raum** (standardmäßig 20 % seines Ziels über
seine Umgebungslampen; 0 schaltet es ab) und geht mit diesem Raum aus. Der
Sensor **Entscheidung** zeigt dann „Verbundener Raum beleuchtet“.

**Mehrere Ecken in einem Raum.** Ein Raum kann mehrere Zonen haben, zum Beispiel
ein Wohnzimmer mit Essecke und Leseecke, jede mit eigenen Lampen, Sensoren und
Einstellungen, ohne einen Home-Assistant-Bereich pro Ecke. Wählen Sie **Raum
hinzufügen**, denselben Bereich, benennen Sie die Zone und wählen Sie die
**Lampen der Zone**; geben Sie die Fläche der Ecke an, nicht die des ganzen
Raums. Der Raum ohne Zonennamen ist die Hauptzone: Er behält seine Entitäten und
alle Lampen, die die Zonen nicht übernommen haben. Eine Lampe gehört nur zu
einer Zone und behält beim Wechsel ihre Einstellungen; eine später zum Bereich
hinzugefügte Lampe oder ein Sensor wird für die Hauptzone vorgeschlagen. Beim
Entfernen einer Zone gehen ihre Lampen an die Hauptzone zurück.

Jede Zone hat ein eigenes Gerät mit ihrem Namen im Bereich des Raums
(`switch.living_room_dining_corner_automation`), und die Dashboard-Karte zeigt
sie als „Wohnzimmer · Essecke“. Anwesenheit wirkt nur auf die eigene Zone. Da
sich die Zonen einen Raum teilen, zählen die Lampen der anderen nicht als
Tageslicht am Lichtsensor einer Zone: Solange sie leuchten, bleibt der vorher
gelesene Wert erhalten, wie bei verbundenen Räumen. Für ein sanftes Licht in den
leeren Ecken neben einer belegten verbinden Sie sie zusätzlich mit **Gleicher
offener Raum wie**. Name oder Lampen ändern: **Raum ändern > Lampen der Zone**.

Die Aktionen **Szene wählen**, **Lampen an die Automatik zurückgeben** und
**Lampen neu kalibrieren** gelten für alle Zonen der angegebenen Bereiche; ihr
Feld `zone` beschränkt sie auf einzelne Zonen, nach Namen (`main` für die
Hauptzone). Die Ereignisse `circadian_layers_manual_control` und
`circadian_layers_room_awake` haben einen Schlüssel `zone`, leer für die
Hauptzone. Die Reparaturen melden eine Lampe, die den Bereich verlassen hat (sie
wird aus der Zone entfernt) oder die gelöscht, deaktiviert oder umbenannt wurde.

So werden getrennte Home-Assistant-Bereiche zu Zonen eines Raums:

1. Notieren Sie die Einstellungen des Raums, der aufgehen soll (Sensoren,
   Stufen, Sensoreinstellungen nach Tageszeit).
2. Verschieben Sie seine Geräte in den Home-Assistant-Bereich des Hauptraums.
3. Fügen Sie einen Raum in diesem Bereich hinzu: Benennen Sie die Zone, wählen
   Sie die Lampen und aktivieren Sie **Lampen aus ihrer anderen Zone
   verschieben**, damit sie ihre Einstellungen behalten. Übertragen Sie dann die
   notierten Einstellungen.
4. Löschen Sie den alten Raum, den die Reparaturen nun ohne aktive Lampe melden.

**Lampengruppen** (Zigbee2MQTT-, deCONZ- oder Home-Assistant-Gruppen): siehe
*Zigbee-Netze und Gruppen* unter *Lichtsteuerung*.

**Lampen mit Akzentlicht** (ein RGB-Ring um ein weißes Deckenpanel, zum Beispiel
AwoX): Eine Farbe schaltet den Ring statt des Panels. Die Lampenoption **Nur
Weiß** sendet ihnen nur eine Farbtemperatur, begrenzt auf ihre wärmste, nie eine
Farbe (auch kein Rot in der Nacht). Für bekannte Hersteller ist sie
standardmäßig aktiv.

**LED-Streifen, die beim Einschalten dunkel bleiben.** Manche
LED-Streifen-Controller leuchten nicht, wenn sie aus dem ausgeschalteten Zustand
mit Übergang auf eine niedrige Stufe eingeschaltet werden: Home Assistant zeigt
sie eingeschaltet, mit der richtigen Helligkeit, aber sie bleiben dunkel. Die
Lampenoption **Ohne Übergang einschalten** sendet den Einschaltbefehl ohne
jeden Übergang, auch beim Einschalten über eine App, einen Taster oder einen
Sprachassistenten; die schrittweise Anpassung und das Ausschalten behalten
ihren. Für eine Lampe, die selbst ohne Übergang nicht direkt auf niedriger
Stufe angeht, schaltet die **Startstufe** (standardmäßig leer) sie zuerst auf
diese Stufe und senkt sie 1,5 s später auf ihr Ziel. Einmal an, sinkt sie wie
gewohnt bis zu ihrer Mindeststufe.

**Sensoren, die nur Änderungen melden.** Viele Präsenzsensoren senden ihre
Helligkeit nur, wenn sie sich ändert: In einem dunklen, leeren Raum können sie
stundenlang schweigen und trotzdem funktionieren. Ein Lichtsensor gilt nur als
eingefroren, wenn weder er noch ein anderer Sensor desselben Geräts (Belegung,
zuletzt gesehen…) innerhalb der Frist etwas gemeldet hat. Jeder Raum kann eine
eigene Frist setzen (**Lichtsensor eingefroren nach**, leer: die des Haushalts);
0 heißt nie eingefroren: Nur ein nicht verfügbarer Sensor schaltet den Raum auf
seine Ersatzsensoren.

**Sensoreinstellungen nach Tageszeit.** Viele Präsenzradare haben einen
Modus, eine Empfindlichkeit oder eine Verzögerung, die tagsüber passt, nachts
aber nicht: Ein „Präsenz“-Modus erkennt jemanden, der still auf dem Sofa sitzt,
hält nachts aber den Raum stundenlang belegt, wegen eines Schlafenden oder
eines schlafenden Haustiers. **Raum ändern > Sensoreinstellungen nach
Tageszeit** gibt einer `select`- oder `number`-Entität (keine, eine oder
mehrere Zeilen) einen **Tagwert** und einen **Nachtwert**, zum Beispiel
`general_model` tagsüber und `basic_detection` nachts. Der Nachtwert wird
gesendet, wenn der Raum in seine Nacht wechselt (seine Schlafenszeit oder der
Schlafmodus), der Tagwert, wenn die Nacht endet (erste Präsenz nach der
Aufwachzeit); jeder wird 30 s später einmal erneut gesendet, weil viele dieser
Einstellungen nur schreibbar sind und die Entität den zuletzt gesendeten Wert
zeigt, nicht den des Geräts. Das Formular akzeptiert nur Optionen des `select`
oder Zahlen innerhalb der Grenzen des `number`. Eine von Hand geänderte
Einstellung bleibt bis zum nächsten Wechsel. Beim Start und nach einem Neustart der
Integration wird der Wert des aktuellen Zeitraums nur gesendet, wenn er vom
zuletzt gesendeten abweicht. Eine nicht verfügbare Entität erhält ihren Wert,
sobald sie zurück ist (Warnung im Protokoll). Der Sensor **Entscheidung** zeigt
`sensor_settings`: aktueller Zeitraum und letzter Wechsel (Zeit und je Entität
`ok`, `failed` oder `waiting`). Die Präsenz wird weiter aus denselben Meldern
berechnet. Achtung, die Nacht beginnt zur Schlafenszeit: Im Wohnzimmer wird
jemand, der nach dieser Zeit still fernsieht, in einem reinen Bewegungsmodus
nicht mehr erkannt; geben Sie diesem Raum bei Bedarf eine spätere
Schlafenszeit.
Mit **Aufwachen bei der ersten Bewegung** wartet der Tagwert auf diese Bewegung (siehe *Nacht und Aufwachen*).

Änderungen an Einstellungen, Räumen oder Lampen gelten 2 Sekunden nach der
letzten gespeicherten: Die Integration startet dann einmal neu, und ihre
Entitäten sind kurz nicht verfügbar. Mehrere Änderungen hintereinander lösen
nur einen Neustart aus.

## Entitäten

Jeder Raum erhält ein Gerät **Circadian Layers** in seinem Bereich, daher
beginnen die Entitätsnamen mit dem Raumnamen.

Die Raumschalter sind Konfigurationsentitäten: Wird der ganze Bereich
ausgeschaltet („Schlafzimmer aus“ per Sprachassistent, App oder Taster), gehen
seine Lichter aus, diese Schalter bleiben aber, wie sie sind.

- **Automatik**: ob die Integration den Raum überhaupt steuert. Aus lässt sie
  alle Lampen in Ruhe, auch eine von Hand eingeschaltete. Um nur das Licht bei
  Anwesenheit abzuschalten, stattdessen **Licht bei Bewegung** ausschalten.
- **Externes Schalten übernehmen**, **Licht bei Bewegung** und **Zirkadiane
  Steuerung**: drei Schalter, standardmäßig an, die Szenarien ändern können.
  Siehe Lichtsteuerung.
- **Melder: …**: ein Schalter pro Präsenzsensor, im Konfigurationsbereich.
  Ausschalten, um diesen Sensor zu ignorieren, etwa einen Sensor, der auch den
  Flur sieht.
- **Anwesenheit**: an, solange ein Sensor jemanden erkennt, und danach für die
  Ausschaltverzögerung. Ein Sensor, der beim Start von Home Assistant schon aus
  ist, gilt nicht als kürzliche Anwesenheit.
- **Ziel-Beleuchtungsstärke**, **Ziel-Farbtemperatur**, **Melanopische EDI** und
  **Angeforderte Lumen**: was der Raum gerade bekommen soll.
- **Fehlende Lumen** (Diagnose): Licht, das die Lampen nicht liefern können.
  Über null sind die Lampen für das Ziel zu schwach.
- **Entscheidung**: warum der Raum beleuchtet ist oder nicht. Die Attribute
  zeigen den gemessenen Wert, die Schwelle, die geplante Leistung jeder Lampe
  und wie sie gesteuert wird (`kind`: onoff, brightness, color_temp oder
  color), die Lampen, die nicht antworten (`unavailable_lamps`), und was den
  Raum am Einschalten hindert, wenn er nicht erlaubt ist (`not_allowed_by`:
  allow_entity oder schedule).
- **Zirkadiane Phase** (Diagnose): die Phase des Raums, mit seiner Schlafenszeit
  (`bedtime`), seiner Weckzeit (`wake_time`) und `wake_pending` (wahr zwischen der
  Weckzeit und der ersten Bewegung).
- **Szene**: normal, Putzen (alle Lampen voll), Kino (gedämpftes
  Umgebungslicht), Schlaf (Nachtlicht) oder Arbeit (Tageswert auch am Abend,
  mehr Arbeitslicht).
- **Intensität** (10 bis 200 %, Standard 100 %): skaliert die Ziele des Raums
  sofort, ohne die Integration neu zu starten, für Szenarien (Gäste,
  Kopfschmerzen) oder einen Drehregler. Am Abend gilt weiter die zirkadiane
  Obergrenze.
- **Anpassung** (Konfiguration): Helligkeit und Farbe (Standard), nur
  Helligkeit oder nur Farbe. Der ausgelassene Teil wird nie gesendet, und eine
  Änderung daran von Hand ist keine manuelle Steuerung.

Nur die Auswahl **Szene** und die **Intensität** sind normale Entitäten. Die Sensoren (Ziele, Lumen,
Anwesenheit, Entscheidung) sind Diagnose-Entitäten und die Schalter
Konfigurations-Entitäten: Home Assistant lässt sie in Bereichskarten und
automatisch erzeugten Dashboards weg, Automationen, Skripte und die
Geräteseite nutzen sie wie gewohnt.

Haushaltsentitäten: **Schlafmodus** (überall Nacht), **Pause bei Abwesenheit**
und **Zirkadiane Phase**, deren Attribute die Stunden bis zur Schlafenszeit, die
Sonnenhöhe und die Anteile der Ebenen zeigen.

Die Werte werden gerundet (1 lx, oder 0,1 lx für eine melanopische
EDI unter 10 lx; 10 K; 10 lm) und nur veröffentlicht, wenn sie
sich um mindestens 2 % ändern (mindestens alle 15 Minuten), damit die
Verlaufsdatenbank klein bleibt. Die Lampen folgen weiterhin der genauen
Berechnung. Die Detailattribute von **Entscheidung** (gemessener Wert, Schwelle,
Lampen) und **Zirkadiane Phase** (Stunden bis zur Schlafenszeit, Sonne, Anteile
der Ebenen) zeigen nur den aktuellen Zustand und werden nicht im Verlauf
gespeichert; sie können bis zu einer Minute nachhinken. Der Zustand selbst wird
immer sofort veröffentlicht.

Ohne Lichtsensor gilt der Raum als dunkel, sobald jemand da ist.

**Lichtsensor, der keine Lux liefert.** Jeder numerische Sensor kann gewählt
werden, auch die „Luminanz“ von Präsenzsensoren wie dem Tuya TS0601, die eigene
Einheiten nutzen und im Dunkeln deutlich über null liegen. Kalibrieren Sie ihn
unter **Raum ändern > Lichtsensor kalibrieren**: Der Assistent schaltet die
Lampen des Raums aus, dann auf 40 % und 100 %, wartet, bis sich der Sensor
stabilisiert, und zeigt jedes Mal seinen Wert. Geben Sie den Wert eines
Luxmeters neben dem Sensor ein (eine Handy-App genügt) oder lassen Sie das Feld
leer: Ohne Luxmeter-Wert wird nur der Grundwert im Dunkeln abgezogen. Die
Ergebnisseite zeigt vor dem Speichern die Korrektur
`Lux = (Wert − Versatz) × Faktor` und ihre Linearität (R²; unter 0,95 ist der
Sensor nicht linear und die Korrektur nur ungefähr). Am besten abends oder bei
geschlossenen Rollläden; die Lampen kehren in ihren vorherigen Zustand zurück.
Der Sensor **Entscheidung** zeigt den Rohwert `sensor_value` und den
korrigierten Wert `measured_lux`. Ein anderer Sensor in den Raumeinstellungen
verwirft die Kalibrierung. Ein Raum, der den Sensor eines anderen Raums als
eigenen Sensor oder als Ersatz nutzt, übernimmt dessen Kalibrierung, außer er
kalibriert den Sensor selbst.

## Dashboard-Karte

Die Integration bringt eine Karte für Dashboards mit. Sie wird von selbst
geladen: Es muss keine Ressource hinzugefügt werden. Bearbeite ein Dashboard,
wähle **Karte hinzufügen** und dann **Circadian Layers**, oder schreibe
`type: custom:circadian-layers-card` in eine manuelle Karte. Fehlt die Karte
nach einer Installation oder einem Update, lade die Seite neu (in der Companion
App: Einstellungen > Companion App > Fehlerbehebung > Frontend-Cache
zurücksetzen).

Die Karte zeigt:

- oben die **Zirkadiane Phase** und die Schlafenszeit, mit den Schaltern
  **Schlafmodus** und **Pause bei Abwesenheit**;
- für jeden Raum: eine Glühbirne, die leuchtet, wenn die Integration den Raum
  beleuchtet, die **Entscheidung**, ein Anwesenheitssymbol, die Ziel-
  Beleuchtungsstärke und -Farbtemperatur (mit einem Punkt in diesem Weiß), die
  Schalter **Automatik** und **Licht bei Bewegung**, den Regler **Intensität**
  und die **Szene**.

Tippe auf einen Raumnamen, um seine **Entscheidung** mit der geplanten Leistung
jeder Lampe zu öffnen, oder auf die Phase, um die Stunden bis zur Schlafenszeit
und die Anteile der Ebenen zu sehen. Die Beschriftungen folgen der Sprache des
Home-Assistant-Benutzers.

Optionen im YAML der Karte:

| Option | Standard | Zweck |
|---|---|---|
| `title` | keiner | Titel über der Karte |
| `rooms` | alle Räume | Bereichs-IDs oder Raumnamen, die angezeigt werden, in dieser Reihenfolge |
| `show_household` | `true` | Phase, Schlafenszeit und die Schalter des Haushalts anzeigen |

## Lichtsteuerung

- **Einschalten**: Wenn jemand da ist und der Raum dunkler als sein Ziel ist,
  gehen die Lampen mit geplanter Helligkeit und Farbe an (1 Sekunde Überblendung).
- **Tagesverlauf**: Solange der Raum beleuchtet ist, folgen die Lampen jede
  Minute dem Plan mit langsamer Überblendung (standardmäßig 30 Sekunden). Ein Befehl wird nur
  gesendet, wenn die Änderung sichtbar ist.
- **Anbleiben**: Einmal eingeschaltet, bleibt der Raum beleuchtet, solange jemand
  da ist, auch wenn der Lichtsensor genug Licht sieht, denn er sieht die Lampen
  selbst.
- **Ausschalten**: wenn der Raum leer ist (nach der Ausschaltverzögerung),
  während der Pause bei Abwesenheit oder wenn kein Licht geplant ist (nachts in
  einem Raum ohne Nachtlicht).
- **Farbe**: in Kelvin für weiße Lampen. Unterhalb des wärmsten Weiß einer Lampe
  bekommen Farblampen dasselbe warme Weiß als Farbe; reine Weißlampen bleiben
  bei ihrem wärmsten Weiß.
- **Schalten von außen**: Ein einfaches Ein, Aus oder Umschalten aus einer App,
  einem Sprachassistenten, einem Taster oder einem Wandschalter wird übernommen
  (**Externes Schalten übernehmen** an). Eine so eingeschaltete Lampe bekommt
  Helligkeit und Farbe des Raums und geht mit dem Raum aus; in einem Raum ohne
  Präsenzsensor bleibt sie an. Eine in einem beleuchteten Raum ausgeschaltete
  Lampe bleibt aus.
- **Manuelle Steuerung**: Ein Befehl mit Helligkeit, Farbe oder Effekt (oder
  jeder Befehl, wenn **Externes Schalten übernehmen** aus ist) lässt diese Lampe
  in Ruhe. Sie kehrt nach der in den Haushaltseinstellungen festgelegten Zeit
  (**Zurück zur Automatik nach**, standardmäßig 60 Minuten) oder wenn der Raum
  leer ist zur Automatik zurück. Den Schalter **Automatik** eines Raums
  auszuschalten, lässt seine Lampen, wie sie sind. Beim Wiedereinschalten
  werden die inzwischen eingeschalteten Lampen übernommen (wenn **Externes
  Schalten übernehmen** an ist).
- **Licht bei Bewegung** aus: Anwesenheit schaltet den Raum nicht mehr ein oder
  aus. Bereits eingeschaltete Lampen bleiben an und folgen weiter dem Tag.
- **Zirkadiane Steuerung** aus: Lampen werden nur ein- und ausgeschaltet, ohne
  berechnete Helligkeit oder Farbe.
- **Einschalten über Home Assistant**: Ein einfaches Einschalten aus einer
  App, einem Sprachassistenten oder über einen Taster erhält Helligkeit und
  Farbe des Raums, bevor es losgeht: Die Lampe geht sofort richtig an, mit
  einem Befehl, statt kurz ihre letzte Einstellung zu zeigen. Gruppen erhalten
  so die Helligkeit und die Farbe gleich danach.
- **Was eine Änderung von Hand übernimmt**: nur das Geänderte
  (Haushaltseinstellung **Eine Änderung von Hand übernimmt**). Eine von Hand
  gedimmte Lampe folgt weiter der Farbe des Raums; eine Lampe mit anderer Farbe
  behält ihren Anteil an der Helligkeit und geht mit dem Raum aus. Wählen Sie
  **Die ganze Lampe**, um die ganze Lampe dem Nutzer zu überlassen, wie bisher.
- **Änderungen außerhalb von Home Assistant** (Dimmer, Hersteller-App) an
  einer eingeschalteten Lampe gelten ebenfalls als manuelle Steuerung, sobald
  der Übergang der Lampe beendet ist. Eine Lampe, die dieselbe Farbe in einem
  anderen Modus meldet (eine Farbtemperatur als xy zurückgelesen), gilt nicht
  als Änderung.
- **Der Schlafmodus** gibt von Hand geänderte Lampen an die Automatik zurück:
  Sie folgen der Nacht.
- **Eine Lampe, die von selbst wieder angeht**, nachdem sie nicht erreichbar
  war (Stromausfall, Netzverlust), wird in einem per Anwesenheit beleuchteten
  Raum ausgeschaltet, wenn dort kein Licht gefragt ist; in einem beleuchteten
  Raum oder wenn sie übernommen war, erhält sie das Licht des Raums.

Dienste:

- **Schlafenszeit starten** (`circadian_layers.bedtime`): Schlafmodus jetzt oder
  zu einer bestimmten Uhrzeit. Der Schlafmodus endet von selbst bei der ersten
  Anwesenheit nach der Weckzeit.
- **Lampen an die Automatik zurückgeben** (`circadian_layers.reset_manual`): für
  bestimmte Bereiche oder für alle Räume.
- **Szene wählen** (`circadian_layers.set_scene`): setzt die Räume mehrerer
  Bereiche mit einem Aufruf in dieselbe Szene, etwa `cinema` für Wohnzimmer und
  Esstisch zusammen. `normal` kehrt zum üblichen Verhalten zurück.
- **Lampen dem Nutzer überlassen** (`circadian_layers.set_manual`): stellt
  Lampen (oder nur ihre Helligkeit oder Farbe) auf manuelle Steuerung, als wären
  sie von Hand geändert worden, oder gibt sie mit **Manuell** aus an die
  Automatik zurück.
- **Lampen neu kalibrieren** (`circadian_layers.recalibrate`): misst, was
  jede Lampe der Räume zum eigenen Lichtsensor des Raums beiträgt. Alle Lampen
  gehen aus, dann geht jede allein kurz auf volle Leistung, und danach werden
  sie wiederhergestellt. Am besten nach Einbruch der Dunkelheit. Der
  Tageslichtausgleich kann dann sofort starten. Mit **Vergessen** vergessen die
  Räume stattdessen, was sie gelernt haben.

Kommt eine Lampe unter manuelle Steuerung, löst Home Assistant das Ereignis
`circadian_layers_manual_control` aus, mit `entity_id`, `room`, `area_id` und
`parts` (brightness, color), für Automatisierungen.

**Schlafenszeit, die sich täglich ändert.** Die Schlafenszeit steuert den Abend
(weniger Licht in den 3 Stunden davor) und den Beginn der Nacht. In den
Haushaltseinstellungen nimmt **Schlafenszeit aus einer Entität** ein
`input_datetime` oder einen Zeitsensor (etwa eine Gebetszeit plus 30 Minuten
oder den Handywecker): Solange er eine Uhrzeit liefert, ersetzt er die feste
Schlafenszeit, und der Sensor **Zirkadiane Phase** zeigt die verwendete Zeit.
Der Dienst **Schlafenszeit starten** ist etwas anderes: Er verschiebt die
Schlafenszeit nicht, sondern schaltet den Schlafmodus (überall Nacht) jetzt oder
zur angegebenen Zeit für eine Nacht ein.

### Tageslichtausgleich

Standardmäßig aus. Schalten Sie ihn unter **Konfigurieren > Tageslichtausgleich
(geschlossener Regelkreis)** für den Haushalt ein und stellen Sie die
**Wolkenverzögerung** ein (standardmäßig 5 min). Ein Raum kann ihn in seinen
Einstellungen für sich ein- oder ausschalten (leer: die Einstellung des
Haushalts).

Ist er an, liefern die Lampen eines beleuchteten Raums nur, was das Tageslicht
nicht bringt: Sie gehen hoch, sobald das Tageslicht nachlässt, und erst wieder
herunter, wenn das Tageslicht während der Wolkenverzögerung höher geblieben ist,
damit eine vorbeiziehende Wolke sie nicht pumpen lässt. Solange der Raum
beleuchtet ist, gehen sie nie unter 10 % des Ziels. Die Nacht und die Szenen
Kino, Putzen und Schlafen werden nicht ausgeglichen.

Er verwendet nur den **eigenen** Lichtsensor des Raums. Ein von einem anderen
Raum geliehener Sensor oder die Ersatzkette entscheidet weiterhin nur über das
Einschalten.

Bevor er startet, lernt der Raum, was jede seiner Lampen zum Sensor beiträgt.
Sobald der Himmel dunkel ist, ist jede stabile Messung (Lampen seit 90 Sekunden
unverändert) eine Probe; der Ausgleich startet nach 3 Messungen mit
unterschiedlichen Lampenleistungen, meist nach einigen Abenden, oder sofort mit dem
Dienst **Lampen neu kalibrieren**. Der
Diagnosesensor des Raums zeigt `daylight_compensation` (off, no_own_sensor,
learning oder active), `daylight_lux` (das Tageslicht, das die Lampen auslassen)
und für jede Lampe `sensor_lux_per_1000_lm`.

### Zigbee-Netze und Gruppen

Ein Befehl an eine Zigbee-**Gruppe** (Zigbee2MQTT, deCONZ) ist ein Broadcast:
Er läuft durch das ganze Netz, und der Zigbee-Koordinator hält nur wenige
Broadcasts gleichzeitig, jeden für mehrere Sekunden. Zu viele auf einmal
(mehrere Gruppen in derselben Sekunde angepasst, Helligkeit und Farbe
zusammen gesendet), und der Koordinator verliert einige: Zigbee2MQTT meldet
dann `dataRequestExt`-Fehler, und Lampen lassen einen Schritt aus.

Circadian Layers taktet seine Befehle:

- Gruppen werden an ihrer Mitgliederliste (`group_entities`, `entity_id`) oder
  an ihrem Gerätemodell („Group“ in Zigbee2MQTT) erkannt; die Lampenoption
  **Lampengruppe** erzwingt die Wahl in die eine oder andere Richtung;
- eine Gruppe erhält die Helligkeit, dann die Farbe nach der Hälfte des
  Übergangs, und nur die Eigenschaft, die sich sichtbar ändert (5/255 bei der
  Helligkeit, 100 K bei der Farbe);
- alle Befehle des Haushalts laufen durch eine Warteschlange: mindestens
  300 ms zwischen zwei Befehlen, höchstens 4 Gruppenbefehle pro 10 Sekunden,
  Ein- und Ausschalten zuerst;
- die allmähliche Anpassung jedes Raums ist um einen festen Versatz (0 bis
  45 s) verschoben, damit die Räume nicht in derselben Sekunde senden; eine
  Lampe, deren Übergang noch läuft, erhält nichts Neues, außer die Entscheidung
  ändert sich (Ein- oder Ausschalten, Szene, Schlafmodus).

Einstellungen unter **Konfigurieren > Befehle an die Lampen**: Übergang der
Anpassung (30 s; 30 bis 45 s passen zu Gruppen), zusätzliche Pause zwischen
Helligkeit und Farbe (0 ms), Mindestabstand zwischen zwei Befehlen (300 ms) und
Gruppenbefehle pro 10 Sekunden (4). Bleiben Fehler, verlängern Sie den
Übergang, senken Sie das Gruppenbudget oder steuern Sie die Lampen einzeln
statt der Gruppe (jeder Befehl erreicht dann nur eine Lampe, ohne Broadcast).
Die Diagnosedaten der Integration (**Diagnosedaten herunterladen**) zeigen die
gesendeten, zurückgehaltenen, ersetzten und abgelehnten Befehle und den
größten Schwall innerhalb von 10 Sekunden.

Dort gibt es zwei weitere Einstellungen: **Einschaltbefehle ergänzen**
(standardmäßig an, siehe Lichtsteuerung) und **Änderungen außerhalb von Home
Assistant erkennen** (standardmäßig an). Schalten Sie die zweite aus, wenn eine
Lampe von sich aus Werte meldet und fälschlich als manuell gilt. Die Diagnose
listet außerdem jede Lampe: was sie meldet, was zuletzt angefordert wurde und ob
sie manuell oder übernommen ist.

## Standardwerte

Mittlere horizontale Beleuchtungsstärke in Lux.

| Raum | Tag | Abend | Nacht |
|---|---|---|---|
| Flur oder Diele | 100 | 40 | 3 |
| Treppe | 100 | 60 | 5 |
| Wohnzimmer | 150 | 60 | 3 |
| Küche | 300 | 100 | 5 |
| Schlafzimmer | 100 | 25 | 1 |
| Büro | 300 | 150 | aus |
| Badezimmer | 200 | 80 | 3 |

## Fehlerbehebung

Der Sensor **Entscheidung** nennt den Grund der letzten Entscheidung: Automatik aus, Licht bei Bewegung aus, derzeit nicht erlaubt, pausiert bei Abwesenheit, niemand anwesend, kein Licht
vorgesehen, hell genug, Sonne hoch genug oder Licht benötigt. Der Sensor **fehlende
Lumen** zeigt, wenn die Lampen eines Raums für sein Ziel nicht stark genug sind.

Außenbereiche kennen zwei weitere Gründe: draußen hell und außerhalb des Zeitplans.

Ein Neustart von Home Assistant behält alles: Schalter, Szenen, manuell
gesteuerte oder übernommene Lampen, beleuchtete Räume, Schlafmodus und eine
geplante Schlafenszeit.

**Reparaturen** (Einstellungen > Reparaturen) warnt, wenn eine Lampe auch in
Adaptive Lighting steht (beide würden sich um sie streiten), und schlägt Lichter
oder Sensoren vor, die dem Bereich eines Raums hinzugefügt, aber noch nicht
eingerichtet sind. Ein ignorierter Vorschlag kommt nur wieder, wenn sich die
Liste ändert. Ein Konflikt verschwindet, sobald die Lampe aus Adaptive Lighting
entfernt wird, und ausgeblendete Entitäten (etwa Status-LEDs) werden nie
vorgeschlagen.

Sie meldet auch Einstellungen, die die Automatisierungen brauchen: eine Lampe
ohne Leistung, einen Raum ohne aktive Lampe oder ohne Präsenzsensor, einen
Lichtsensor, der keine Lux liefert oder in 24 Stunden nie nahe 0 kommt (er muss
kalibriert werden), einen Lichtsensor, der seit mehr als einer Stunde nicht
verfügbar ist, eine Lampe, die seit mehr als 24 Stunden nicht verfügbar ist, und
eine Schlafenszeit- oder Weckzeit-Entität, die es nicht mehr gibt oder die keine
Uhrzeit liefert (Zeit-Entitäten haben nach dem Start von Home Assistant 5 Minuten,
bevor sie als nicht gefunden gemeldet werden). Jede Meldung verschwindet
von selbst, sobald sie behoben ist; ignorieren Sie die, die Gewolltes
beschreiben (etwa einen Raum absichtlich ohne Präsenzsensor).

**Licht bei ausgeschalteten Lampen, oder Lampe ohne Wirkung.** Hat ein Raum
einen eigenen Lichtsensor und hat die Integration gelernt, was jede Lampe dort
beiträgt (siehe *Tageslichtausgleich*), vergleicht sie bei dunklem Himmel das
gemessene Licht mit dem, was die Lampen liefern sollten. Ist der Raum leer,
melden sich alle Lampen als ausgeschaltet und misst der Sensor trotzdem deutlich
mehr als das zuvor gesehene Licht (mehr als das 3-Fache und mehr als 20 lx,
mindestens 2 Minuten lang), hat eine Lampe einer Gruppe das Ausschalten
vielleicht verpasst: Es wird an alle Lampen des Raums erneut gesendet, höchstens
zweimal, einige Minuten auseinander. Bleibt das Licht, zeigen die Reparaturen
**Licht gemessen, obwohl alle Lampen aus sind**, und nichts wird mehr gesendet,
bis der Raum wieder eingeschaltet wird. Nach einem Einschalten aus dem Dunkeln
zeigt ein Anstieg weit unter dem erwarteten **Lampe ohne messbare Wirkung
eingeschaltet** (versuchen Sie **Ohne Übergang einschalten** für diese Lampe).
Keine der Prüfungen läuft tagsüber, mit einem geliehenen oder Haushaltssensor,
solange eine Lampe des Bereichs an ist, die der Raum nicht steuert, oder
solange ein verbundener Raum oder ein anderer Raum, der den Sensor beleuchtet,
an ist. Der Sensor **Entscheidung** zeigt `anomaly`, `anomaly_lamps`,
`anomaly_details` und `switch_off_retries`.

**Wie eine Lampe ohne Wirkung erkannt wird.** Nur nachts (Sonne mehr als 6°
unter dem Horizont). Die Referenz ist der Median der Messwerte der letzten 10
Minuten bei ausgeschalteten Lampen: Eine kurze Spitze des Sensors zählt nicht,
ein anhaltender Anstieg schon. Der Messwert bei eingeschalteten Lampen ist der
Median von etwa einer Minute, 90 Sekunden nach dem Einschalten. Die Reparaturen
zeigen den Hinweis erst, wenn zweimal hintereinander dieselben Lampen ohne
Wirkung eingeschaltet wurden; das erste Mal steht nur im Protokoll (Stufe Info)
und in den Diagnosedaten, und ein normales Einschalten löscht alles. Der Hinweis
nennt die Referenz, den Messwert, den gemessenen und den erwarteten Anstieg:
Eine Referenz deutlich über dem üblichen Wert des dunklen Raums spricht für den
Sensor als Ursache, nicht für die Lampe.

Die Raumeinstellung **Wirkung der Lampen prüfen** schaltet diese Prüfung ein
oder aus. Leer ist sie an, außer wenn der Lichtsensor zu einem anderen Bereich
als der Raum gehört: Die Lampen tragen dort zu wenig bei, um verlässlich zu
vergleichen. Schalten Sie sie aus, wenn der Sensor verrauscht ist. Die Prüfung
auf Licht bei ausgeschalteten Lampen ist davon nicht betroffen.

## Quellen

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 und CIE TN 015:2023 (melanopische EDI).
- IES Lighting Handbook, 10. Auflage, und EN 12464-1:2021 (Beleuchtungsstärken).

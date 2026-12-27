# Werkzeuge für die Medienbibliothek

Starte die Oberfläche über `run-gui.command` auf macOS, `run-gui.bat` unter
Windows oder `run-gui.sh` unter Linux. Ziehe einen Ordner ins Fenster oder
wähle ihn mit **Browse**. Für Drag & Drop installierst du bei Bedarf
`python3 -m pip install tkinterdnd2` in der Python-Umgebung des Launchers.
Bei einem einzelnen Video verwendet die App dessen übergeordneten Ordner.
Bei mehreren gleichzeitig abgelegten Pfaden zählt der erste.

## Gemischten Download-Ordner sortieren

1. Wähle den gemeinsamen Download-Ordner und öffne **Tools → Auto preview**.
2. **Yes** liest Auflösung, HDR und Codecs mit [ffprobe](FFPROBE_MEDIA_TAGS.md)
   aus und ergänzt erkannte Merkmale im Dateinamen. **No** nutzt die Namen auf
   der Festplatte. **Cancel** bricht ab.
3. Prüfe die Zielpfade in den Details jedes Auftrags. **Apply OK Jobs** übernimmt
   nach Bestätigung alle geeigneten Aufträge, auch bei einfachen Warnungen.
   Die markierte Zeile steuert nur die Detailansicht.
4. Bearbeite unklare Fälle anschließend in der normalen Vorschau.

Der Scan durchsucht Unterordner anhand der eingestellten Videoendungen.
Er legt die Zielstruktur innerhalb des ausgewählten Ordners an. Beispiele
ohne zusätzliche Medienmerkmale sind

| Quelle | Ziel |
| --- | --- |
| `Film.2024.1080p.mkv` | `Film (2024)/Film (2024).mkv` |
| `Serie.S01E03.mkv` | `Serie/Season 01/Serie - S01E03.mkv` |
| `Serie.S01E03.de.srt` | `Serie/Season 01/Serie - S01E03.de.srt` |
| `Serie.S00E01/video.mkv` | `Serie/Season 00/Serie - S00E01.mkv` |

Der Auto-Modus nutzt eigene Regeln für Zielordner und namensgleiche
Begleitdateien. Er übernimmt keine manuellen Episodenkorrekturen oder
TMDB-Namen. Filme brauchen eine erkennbare Jahreszahl. Bei Serien müssen
Titel, Staffel und Folge erkennbar sein. Doppelte Zielnamen, belegte Pfade,
widersprüchliche Angaben und fehlgeschlagene Medienanalysen können einen
Auftrag blockieren. Getrennte Versionen mit unterschiedlichen Medienmerkmalen
können unterschiedliche Ziele ergeben. Die Erkennung ist heuristisch.
Kontrolliere besonders Zahlen im Filmtitel und Releases mit mehreren Versionen.

## Episoden prüfen und ändern

Im Show-Modus aktiviert das Ablegen eines Staffelordners die Erkennung aus
dem Pfad. **Path** kennzeichnet aus dem Pfad gelesene Nummern, **Check order**
eine fortlaufende Zuweisung und **Manual** eine Korrektur. Klicke für den
Bericht auf die Zusammenfassung über den Details. Angezeigt werden nur
Lücken zwischen vorhandenen Episoden derselben Staffel. Specials zählen
nicht mit. Doppelfolgen decken ihren gesamten Nummernbereich ab.

Doppelklicke in der normalen Vorschau auf ein Video und gib beispielsweise
`S02E04` oder `S02E04-E05` ein. Ein leeres Feld entfernt die Korrektur.
Verknüpfte Untertitel und Metadaten folgen der Änderung. Aktiviere die
Normalisierung der Staffelordner für einen Wechsel des Zielordners.
Korrekturen gelten für die aktuelle Vorschau und gehen beim Ordnerwechsel verloren.

## Deutsche Titel von TMDB

Wähle Film- oder Serienmodus und trage einen Suchbegriff ins Titelfeld ein.
Über **Tools → Find titles on TMDB** bestätigst du die Suche und wählst
anschließend den passenden Treffer. Die App übernimmt Titel und Jahr.
Für Serien kannst du zusätzlich die Namen der Episoden der erkannten Staffeln
abrufen. Bei fehlenden Namen bleibt der Episodencode erhalten.
**Clear TMDB episode names** entfernt die geladenen Folgennamen.
Titel und Jahr kannst du separat bearbeiten.

Benötigt wird ein [API Read Access Token](https://developer.themoviedb.org/docs/authentication-application).
Gib es im verdeckten Eingabefeld ein oder setze vor dem Start die
Umgebungsvariable `TMDB_READ_TOKEN`. Die App speichert das Token nicht in
Einstellungen oder Profilen. Sie sendet den Suchtext und bei Staffelabrufen
die Serien-ID und Staffelnummern an TMDB. Die lokale Vorschau funktioniert
ohne Zugangsdaten. Die API-Sprache ist `de-DE`.

[![TMDB](tmdb.svg)](https://www.themoviedb.org/)

This product uses the TMDB API but is not endorsed or certified by TMDB.

## Release-Dateien prüfen

**Tools → Review release extras** sucht mögliche Samples, Links, Prüfsummen
und ausgewählte Textdateien wie `Release.txt`. Wähle nur Dateien aus, die du
aus dem Medienordner entfernen möchtest. **Move selected to review** verschiebt
sie nach Bestätigung in `.jellyfin-review/<ID>/` unter dem ausgewählten Ordner.
Die relative Verzeichnisstruktur bleibt erhalten. Der Ordner ist versteckt
und benötigt weiterhin Speicherplatz. Die Bereinigung löscht keine Dateien.
NFO-Dateien, Bilder und Untertitel sind keine regulären Bereinigungskandidaten.

## Einen früheren Lauf zurücknehmen

Öffne **Tools → Rename history**, markiere den Lauf und prüfe vor der
Bestätigung die angezeigten Pfade. Jeder angewendete Batch-Auftrag hat
einen eigenen Eintrag. Mache voneinander abhängige Läufe vom neuesten zum
ältesten rückgängig. Fehlende Quellen und belegte Rückziele können die
Wiederherstellung verhindern. Der Verlauf prüft Pfade, keine Dateiinhalte.
Die Protokolle enthalten lokale Dateinamen und sollten privat bleiben.

Die Wiederherstellung erfasst Umbenennungen und Verschiebungen. Bereits
gelöschte Dateien aus anderen Funktionen kann sie nicht rekonstruieren.

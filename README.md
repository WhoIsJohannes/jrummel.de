# jrummel.de

Weiterleitungen für die QR-Codes in den Büchern von Johannes Rummel. Ein gedruckter Code zeigt immer nur auf
`jrummel.de/<name>`; wohin das führt (zum Beispiel ein Video), steht in `links.json`. So lässt sich ein Ziel austauschen,
ohne ein Buch neu zu drucken. `python3 build.py` erzeugt die Seiten, GitHub Pages liefert sie aus.

`sterne/index.html` ist die Seite zum »Großen Buch der Sternbilder«. Sie ist von Hand geschrieben, nicht von `build.py`,
deshalb darf `sterne` selbst kein Schlüssel in `links.json` werden. Solange ein Band noch nicht erschienen ist, führen seine
Codes (`sterne/band-2`, `sterne/band-3`, `sterne/bewerten-1`, `sterne/goodreads-1` bis `-3`) auf diese Seite. Sobald es ihn bei
Amazon gibt, kommt das neue Ziel in `links.json`. Die Goodreads-Codes stehen hinten in jedem Band neben dem Amazon-Code zur
Bewertung. Eine Goodreads-Seite gibt es erst, wenn Goodreads das erschienene Buch aufgenommen hat: dann zeigt
`sterne/goodreads-<n>` auf `https://www.goodreads.com/book/isbn/<ISBN>` (Goodreads leitet das mit 301 auf die Buchseite
weiter, solange es das Buch dort gibt; vorher ist es ein 404) oder gleich auf `https://www.goodreads.com/book/show/<id>`.

Auf `sterne/` steht die Warteliste »Sag mir Bescheid, wenn Band I erscheint«. Das Formular kommt von Brevo, die
Bestätigungsmail führt nach `sterne/danke/`. Das Formular ist als iframe eingebettet, und Brevo meldet seine Höhe nicht.
Darum hat `.wl-brevo` in `sterne/index.html` eine feste, je Bildschirmbreite gemessene Höhe. Ändert sich das Formular in
Brevo (Texte, Felder, Farben), muss sie neu gemessen werden, mit `research/marketing/warteliste/tools/brevo_hoehe.py` im
Buch-Repo. `impressum/` und `datenschutz/` sind ebenfalls von Hand geschrieben und von
jeder Seite verlinkt. Keiner dieser Pfade darf ein Schlüssel in `links.json` werden. Ändert sich etwas am Versand (anderer
Dienst, Messung von Öffnungen an oder aus, neue Adresse), muss die Datenschutzerklärung mitgehen.

## Die QR-Codes auf den Buchseiten: `s/<name>`

Die Codes neben den Themen im Sternbilder-Buch (zum Beispiel »Live: Wind auf der ganzen Welt«) zeigen auf
`jrummel.de/s/<name>`, etwa `jrummel.de/s/wind`. Die Liste mit Seite, Beschriftung und Prüfnotizen steht im Buch-Repo
unter `review/briefs/QR-LINKS-FINAL.json`.

## Die Geschichten zum Anhören: `s/hoer-<name>`

Jede Geschichte im Sternbilder-Buch hat auf ihrer ersten Seite einen Code »Zum Anhören« mit der Adresse
`jrummel.de/s/hoer-<name>` (57 Geschichten, Liste in `tools/hoeren.json`, erzeugt im Buch-Repo mit
`tools/qr/hoer_redirects.py export`). Jede Weiterleitung führt auf `sterne/hoeren/<name>/`. Solange es die Aufnahme noch
nicht gibt, steht dort eine Warteseite. Sie nennt die Geschichte, sagt »Diese Geschichte gibt es bald zum Anhören.« und
verlinkt die Warteliste und die Seite zum Buch. Wer liest, sagt die Warteseite nicht.

Ist eine Geschichte aufgenommen, steht unter derselben Adresse die Seite mit dem Player: Titel, Band und Sternbild, der
Player, die Länge, die nächste Geschichte, die Liste aller Geschichten des Bandes (`sterne/hoeren/band-1/`, `band-2/`,
`band-3/`) und unten die kleine Zeile »Gelesen mit einer KI-Stimme.«. Gesprochen wird über die KI nichts, das sagt nur
diese Zeile. Die Aufnahme liegt daneben als `sterne/hoeren/<name>/<name>.mp3` (mono, 64 kbit/s). Weil die Adresse gleich
bleibt, ändern sich dabei weder `links.json` noch der gedruckte Code.

`python3 tools/hoeren.py --aufnahmen ../kinderbuch-sterne/hoer/aufnahmen` holt neue oder geänderte Aufnahmen
(Liste mit Prüfsummen in `tools/hoeren-aufnahmen.json`), schreibt alle Warteseiten, Seiten mit Player und Listen, trägt die
Weiterleitungen in `links.json` und die Erwartungen in `tools/link-checks.json` ein (Stichwort »bald zum Anhören« auf der
Warteseite, »Gelesen mit einer KI-Stimme« auf der Seite mit Player), danach `python3 build.py`. Im Buch-Repo macht
`tools/qr/hoer_player.py build` alles zusammen samt Vorschau und Prüfung. Keiner der Pfade unter `sterne/hoeren/` darf ein
Schlüssel in `links.json` werden.

Die Warteseiten (Zweig `hoeren`) verlinken `sterne/#warteliste`, das Impressum und den Datenschutz und müssen vor dem
Hochladen eines Bandes zu KDP online sein. Das prüft im Buch-Repo
`python3 -I tools/qr/hoer_redirects.py check --ref main --live --band I`. Die Seiten mit Player liegen auf dem Zweig
`hoeren-player`, der auf `hoeren` aufbaut. Er geht erst online, wenn Johannes die Aufnahmen abgehört und freigegeben hat.
Vorher die Commits des Zweigs zu einem zusammenfassen, damit ersetzte Aufnahmen (Nachaufnahmen) nicht in der Geschichte
des Repos liegen bleiben.

## Monatliche Prüfung

`.github/workflows/check-links.yml` läuft am 1. jedes Monats und auf Knopfdruck (Actions → QR-Links prüfen → Run workflow).
Es startet `tools/check_links.py`. Das ruft jede Weiterleitung so auf, wie ein Handy den Code öffnet, und dann ihr Ziel wie
ein normaler Browser (ohne Namen oder Kontakt im Abruf). Fehler sind: keine Antwort, Status 4xx/5xx, eine andere
Endadresse als erwartet, ein fehlendes Stichwort auf der Seite oder (bei EPIC) Bilder, die älter als 30 Tage sind. Die
Erwartungen je Schlüssel stehen in `tools/link-checks.json`.

Ist etwas kaputt, öffnet der Lauf das Issue »QR-Links prüfen« (oder ergänzt das offene) mit der Liste; GitHub schickt dazu
eine Mail. Ist beim nächsten Lauf alles in Ordnung, schließt er das Issue selbst.

Einen Link reparieren: in `links.json` das Ziel ändern, `python3 build.py`, committen, pushen, dann den Check von Hand
starten. Der gedruckte Code bleibt gleich. Für ein neues Ziel prüft der Check nur, ob es antwortet, bis jemand in
`tools/link-checks.json` Adresse (`url`), Endadresse (`host`) und Stichwort (`keyword`) nachträgt.

Von Hand prüfen: `python3 tools/check_links.py` (alle), `python3 tools/check_links.py --only s/wind s/himmel`.

# jrummel.de

Weiterleitungen für die QR-Codes in den Büchern von Johannes Rummel. Ein gedruckter Code zeigt immer nur auf
`jrummel.de/<name>`; wohin das führt (zum Beispiel ein Video), steht in `links.json`. So lässt sich ein Ziel austauschen,
ohne ein Buch neu zu drucken. `python3 build.py` erzeugt die Seiten, GitHub Pages liefert sie aus.

`sterne/index.html` ist die Seite zum »Großen Buch der Sternbilder«. Sie ist von Hand geschrieben, nicht von `build.py`,
deshalb darf `sterne` selbst kein Schlüssel in `links.json` werden. Solange ein Band noch nicht erschienen ist, führen seine
Codes (`sterne/band-2`, `sterne/band-3`, `sterne/bewerten-1`) auf diese Seite. Sobald es ihn bei Amazon gibt, kommt das neue
Ziel in `links.json`.

#!/usr/bin/env python3
"""Prüft alle QR-Weiterleitungen aus links.json, damit kein gedruckter Code ins Leere führt.

Für jeden Schlüssel:
  1. die Weiterleitung selbst: https://jrummel.de/<schlüssel> (so steht es im QR-Code) muss antworten und auf das
     Ziel aus links.json zeigen (fängt ein vergessenes build.py oder einen nicht gepushten Stand ab);
  2. das Ziel: Abruf wie ein normaler Browser, Umleitungen folgen, Status, Endadresse und Seitentitel festhalten.
     Fehler sind: keine Antwort, Status 4xx/5xx, eine andere Endadresse (Host) als erwartet, ein fehlendes Stichwort.
  3. Zusatzprüfungen aus tools/link-checks.json (zum Beispiel: sind die neuesten Bilder noch frisch?).

Die Erwartungen (Host, Stichwort, Zusatzprüfungen) stehen in tools/link-checks.json, je Schlüssel mit der Zieladresse,
für die sie gelten. Ändert sich das Ziel in links.json, gelten die alten Erwartungen nicht mehr: dann prüft das Skript
nur noch, ob das neue Ziel antwortet, und sagt das im Bericht. Wer mag, trägt danach Host und Stichwort neu ein.

Nur die Standardbibliothek, keine Pakete. Aufruf: python3 tools/check_links.py [--report bericht.md] [--json ergebnis.json]
[--only s/himmel s/wind] [--no-site]. Rückgabe 0 = alles in Ordnung, 1 = mindestens ein Link kaputt.
"""
import argparse, concurrent.futures as cf, datetime as dt, html, http.cookiejar, json, pathlib, re, sys, time
import urllib.error, urllib.parse, urllib.request, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADERS = {  # ein gewöhnlicher Desktop-Browser, ohne Namen oder Kontakt
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
}
# Wikimedia (Commons, Wikipedia) behandelt einen Browser-Kennzeichner, der sich wie ein Skript verhält, als Missbrauch
# und antwortet Rechenzentren (GitHub) mit 429. Dort meldet sich der Check deshalb ehrlich als Werkzeug, ohne Namen.
TOOL_AGENT = "QR-Link-Check/1.0 (monthly check that printed QR codes in a book still lead somewhere) Python-urllib"
TOOL_HOSTS = ("wikimedia.org", "wikipedia.org", "wikidata.org")
LIMIT = 4_000_000  # Bytes je Seite; reicht für jedes Stichwort, lädt aber keine Filme herunter


class Page:
    def __init__(self, url, status=None, final=None, text="", error=None):
        self.url, self.status, self.final, self.text, self.error = url, status, final or url, text, error

    @property
    def host(self):
        return (urllib.parse.urlsplit(self.final).hostname or "").lower()

    @property
    def title(self):
        m = re.search(r"<title[^>]*>(.*?)</title>", self.text, re.I | re.S)
        return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()[:90] if m else ""


def _decode(resp, raw):
    enc = (resp.headers.get("Content-Encoding") or "").lower()
    if enc in ("gzip", "x-gzip", "deflate"):
        try:  # auch abgeschnittene Daten (LIMIT) lassen sich so entpacken
            raw = zlib.decompressobj(zlib.MAX_WBITS | 32).decompress(raw)
        except zlib.error:
            raw = zlib.decompressobj(-zlib.MAX_WBITS).decompress(raw)
    charset = resp.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(charset, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def fetch(url, tries=3):
    """GET wie ein Browser, Umleitungen folgen. Wiederholt bei Netzfehlern, 429 und 5xx (nach 5 und 20 s)."""
    page = None
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    headers = dict(HEADERS, **({"User-Agent": TOOL_AGENT} if host.endswith(TOOL_HOSTS) else {}))
    for i in range(tries):
        if i:
            time.sleep(5 * i * i)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            try:
                resp = opener.open(urllib.request.Request(url, headers=headers), timeout=45)
            except urllib.error.HTTPError as e:
                resp = e
            try:
                page = Page(url, resp.getcode(), resp.geturl(), _decode(resp, resp.read(LIMIT)))
            finally:
                resp.close()
        except Exception as e:  # noqa: BLE001 (ein einzelner Link darf den ganzen Lauf nie abbrechen)
            page = Page(url, error=f"{type(e).__name__}: {getattr(e, 'reason', e)}")
            continue
        if page.status and (page.status == 429 or page.status >= 500):
            continue
        return page
    return page


def contains(page, keyword):
    """Groß- und Kleinschreibung zählt, damit ein kurzes Stichwort nicht zufällig in irgendeinem Wort steckt."""
    return re.sub(r"\s+", " ", keyword) in re.sub(r"\s+", " ", html.unescape(page.text))


def check_page(page, host=None, keyword=None, accept=()):
    """Liste der Probleme einer geladenen Seite (leer = in Ordnung)."""
    if page.error:
        return [f"keine Antwort ({page.error})"]
    problems = []
    if page.status >= 400 and page.status not in accept:
        problems.append(f"Status {page.status}")
    if host and page.host != host.lower():
        problems.append(f"endet auf {page.host} statt {host}")
    if keyword and not problems and page.status < 400 and not contains(page, keyword):  # gesperrt: kein Inhalt
        problems.append(f"Stichwort »{keyword}« fehlt")
    return problems


def check_fresh(page, pattern, max_age_days, today):
    dates = []
    for m in re.finditer(pattern, page.text):
        try:
            dates.append(dt.date.fromisoformat(m.group(1)[:10]))
        except ValueError:
            pass
    if not dates:
        return ["kein Datum gefunden"]
    age = (today - max(dates)).days
    return [f"neuestes Datum {max(dates)} ist {age} Tage alt (erlaubt: {max_age_days})"] if age > max_age_days else []


def check_key(key, target, spec, site, today):
    row = {"key": key, "target": target, "problems": [], "notes": []}
    if site:  # 1. die Weiterleitung auf jrummel.de, genau wie der QR-Code sie aufruft
        red = fetch(f"{site}/{key}")
        bad = check_page(red, host=urllib.parse.urlsplit(site).hostname)
        if not bad and html.escape(target, quote=True) not in red.text:
            bad = ["die Weiterleitung zeigt noch nicht auf das Ziel aus links.json (build.py gelaufen und gepusht?)"]
        row["problems"] += [f"jrummel.de: {p}" for p in bad]
    if spec and spec.get("url") != target:
        row["notes"].append("Ziel geändert, die Erwartungen in tools/link-checks.json gelten für das alte Ziel; "
                            "geprüft wird nur, ob das neue Ziel antwortet")
        spec = {}
    spec = spec or {}
    page = fetch(target)  # 2. das Ziel
    row.update(status=page.status, final_host=page.host, title=page.title, error=page.error)
    row["problems"] += check_page(page, spec.get("host"), spec.get("keyword"), spec.get("accept_status", ()))
    for extra in spec.get("extra", []):  # 3. Zusatzprüfungen
        ep = fetch(extra["url"])
        bad = check_page(ep, extra.get("host"), extra.get("keyword"))
        if not bad and extra.get("date_pattern"):
            bad = check_fresh(ep, extra["date_pattern"], extra["max_age_days"], today)
        row["problems"] += [f"{extra.get('what', 'Zusatzprüfung')}: {p}" for p in bad]
    return row


def cell(s):
    return str(s if s is not None else "").replace("|", "/").replace("\n", " ")


def report(rows, when):
    bad = [r for r in rows if r["problems"]]
    out = [f"# QR-Links: Prüfung vom {when:%d.%m.%Y, %H:%M} UTC", ""]
    if bad:
        out += [f"**{len(bad)} von {len(rows)} Links sind kaputt:** " + ", ".join(f"`{r['key']}`" for r in bad), "",
                "| Schlüssel | Problem | Ziel in links.json |", "|---|---|---|"]
        out += [f"| `{r['key']}` | {cell('; '.join(r['problems']))} | {cell(r['target'])} |" for r in bad]
        out += ["", "So reparierst du einen Link: in `links.json` das Ziel des Schlüssels ändern, `python3 build.py`, "
                "committen, pushen. Der gedruckte Code bleibt gleich, kein Neudruck. Danach diesen Check von Hand "
                "starten (Actions → QR-Links prüfen → Run workflow); ist alles grün, schließt sich dieses Issue selbst.", ""]
    else:
        out += [f"Alle {len(rows)} Links in Ordnung.", ""]
    notes = [r for r in rows if r["notes"]]
    if notes:
        out += ["Hinweise:", ""] + [f"- `{r['key']}`: {'; '.join(r['notes'])}" for r in notes] + [""]
    out += ["<details><summary>Alle Links</summary>", "", "| Schlüssel | Status | Endet auf | Seitentitel | Ergebnis |",
            "|---|---|---|---|---|"]
    out += [f"| `{r['key']}` | {cell(r.get('status') or '-')} | {cell(r.get('final_host'))} | {cell(r.get('title'))} | "
            f"{'kaputt' if r['problems'] else 'ok'} |" for r in rows]
    out += ["", "</details>", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--report", help="Bericht als Markdown in diese Datei")
    ap.add_argument("--json", help="Ergebnisse als JSON in diese Datei")
    ap.add_argument("--only", nargs="*", help="nur diese Schlüssel prüfen")
    ap.add_argument("--site", default="https://jrummel.de", help="Adresse der Weiterleitungen")
    ap.add_argument("--no-site", action="store_true", help="die Weiterleitungen auf jrummel.de nicht prüfen")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    links = json.loads((ROOT / "links.json").read_text(encoding="utf-8"))
    checks = json.loads((ROOT / "tools" / "link-checks.json").read_text(encoding="utf-8"))
    checks = {k: v for k, v in checks.items() if not k.startswith("_")}
    for k in sorted(set(checks) - set(links)):
        print(f"Hinweis: {k} steht in tools/link-checks.json, aber nicht in links.json", file=sys.stderr)
    keys = sorted(a.only or links)
    unknown = [k for k in keys if k not in links]
    if unknown:
        sys.exit(f"nicht in links.json: {', '.join(unknown)}")
    now = dt.datetime.now(dt.timezone.utc)
    site = None if a.no_site else a.site.rstrip("/")
    with cf.ThreadPoolExecutor(a.workers) as pool:
        rows = list(pool.map(lambda k: check_key(k, links[k], checks.get(k), site, now.date()), keys))
    for r in rows:
        print(f"{'KAPUTT' if r['problems'] else 'ok    '} {r['key']:<28} {r.get('status') or '-'} {r.get('final_host', '')}"
              f"  {'; '.join(r['problems'])}")
    text = report(rows, now)
    if a.report:
        pathlib.Path(a.report).write_text(text, encoding="utf-8")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"checked": now.isoformat(timespec="seconds"), "rows": rows},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r["key"] for r in rows if r["problems"]]
    print(f"\n{len(rows) - len(bad)} von {len(rows)} in Ordnung" + (f"; kaputt: {' '.join(bad)}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

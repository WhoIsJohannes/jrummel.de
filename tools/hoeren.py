#!/usr/bin/env python3
"""Die Geschichten des Sternbilder-Buchs zum Anhören: Warteseiten, Seiten mit Player, eine Liste aller Geschichten, Weiterleitungen.

Jede Geschichte trägt auf ihrer ersten Seite einen Code »Zum Anhören« mit der Adresse jrummel.de/s/hoer-<name> (Liste:
tools/hoeren.json, erzeugt im Buch-Repo mit tools/qr/hoer_redirects.py export). Jede dieser Weiterleitungen führt auf
sterne/hoeren/<name>/. Dort steht
  - solange es die Aufnahme noch nicht gibt, die Warteseite: Sie nennt die Geschichte, sagt, dass es sie bald zum Anhören gibt,
    und verlinkt die Warteliste und die Seite zum Buch,
  - sobald die Aufnahme da ist, die Seite mit dem Player: Titel und Sternbild, der Player, die Länge, die nächste
    aufgenommene Geschichte in der Reihenfolge des Buchs, die Liste aller Geschichten, die Seite zum Buch und unten die kleine
    Zeile »Gelesen mit einer KI-Stimme.« (seine Regel vom 14. Dez. 2026: gesprochen wird nichts über die KI, die Seite sagt es
    in dieser Zeile).
    Die Aufnahme liegt daneben als sterne/hoeren/<name>/<name>.mp3 (MP3, mono, 64 kbit/s).
Die Adresse bleibt dieselbe, also ändert sich weder links.json noch der gedruckte Code, wenn die Warteseite dem Player weicht.
Sobald es mindestens eine Aufnahme gibt, steht die Liste aller Geschichten unter sterne/hoeren/. Die alten Adressen
sterne/hoeren/band-1/ und band-2/ leiten seit dem 17. Dez. 2026 dorthin weiter, damit geteilte Links weiter gehen.

Dieses Skript
  - holt mit --aufnahmen DIR die fertigen Aufnahmen DIR/<name>.mp3 (im Buch-Repo hoer/aufnahmen/, dort bleiben sie liegen):
    Eine Aufnahme, die schon MP3 mono 44,1 kHz 64 kbit/s ist (so schreibt sie das Buch-Repo, hoer/tools/master.py), wird
    Byte für Byte kopiert, jede andere einmal auf 64 kbit/s umkodiert. Eine Datei, die jünger als zwei Minuten ist, wird
    vielleicht gerade noch geschrieben und wartet auf den nächsten Lauf. Eine unveränderte Aufnahme wird nicht neu kopiert.
    Was hier liegt, steht in tools/hoeren-aufnahmen.json (Prüfsummen, Länge),
  - schreibt sterne/hoeren/<name>/index.html für jede Geschichte, die Warteseite oder die Seite mit Player (von Hand nichts
    daran ändern, sondern hier), die Liste sterne/hoeren/index.html und die Weiterleitungen der alten Listen,
  - trägt in links.json "s/hoer-<name>" -> https://jrummel.de/sterne/hoeren/<name>/ ein, aber nur, solange dort noch nichts
    anderes steht,
  - trägt für diese Weiterleitungen die Erwartungen in tools/link-checks.json ein (Endadresse jrummel.de, Stichwort »bald zum
    Anhören« auf der Warteseite, »Gelesen mit einer KI-Stimme« auf der Seite mit Player), damit die monatliche Prüfung beide liest,
  - schreibt mit --vorschau DIR dieselben Seiten mit Player und die Liste noch einmal nach DIR, zum Ansehen ohne Server
    (Links auf index.html ausgeschrieben, Impressum, Datenschutz und die Seite zum Buch auf der echten jrummel.de).
Danach: python3 build.py (macht s/hoer-<name>/index.html).
Aufruf: python3 tools/hoeren.py [--aufnahmen ../kinderbuch-sterne/hoer/aufnahmen] [--vorschau DIR]
"""
import argparse, hashlib, html, json, os, pathlib, shutil, subprocess, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://jrummel.de/"
SATZ = "Diese Geschichte gibt es bald zum Anhören."   # wer liest, sagt die Warteseite nicht
STICHWORT = "bald zum Anhören"
KI = "Gelesen mit einer KI-Stimme."                   # die einzige Zeile über die KI, klein unten auf der Seite mit Player
STICHWORT_PLAYER = "Gelesen mit einer KI-Stimme"
LISTE = ROOT / "tools/hoeren-aufnahmen.json"
BUCH = "Die Geschichte steht im »Großen Buch der Sternbilder«."
ALBUM = "Das große Buch der Sternbilder"              # der Name auf dem Sperrbildschirm des Handys
ALTE_LISTEN = ("band-1", "band-2")                   # alte Adressen der Liste, seit 17. Dez. 2026 Weiterleitungen
FRISCH = 120                                          # Sekunden: so jung wird eine Aufnahme vielleicht noch geschrieben
E = lambda s: html.escape(str(s), quote=True)        # noqa: E731

CSS = """@font-face{font-family:Bricolage;src:url(../../../bricolage.woff2) format("woff2");font-weight:200 800;font-display:swap}
@font-face{font-family:Instrument;src:url(../../../instrument.woff2) format("woff2");font-weight:400 700;font-display:swap}
:root{--bg:#0a0b0f;--panel:#12141b;--line:#262a36;--ink:#f1eee6;--soft:#a9adba;--blue:#5db4e6;--gold:#f4d27a}
*{box-sizing:border-box}
html{color-scheme:dark}
body{margin:0;background:var(--bg);color:var(--ink);font:400 1.06rem/1.6 Instrument,system-ui,sans-serif}
a{color:inherit}
:focus-visible{outline:2px solid var(--blue);outline-offset:4px;border-radius:6px}
.wrap{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
h1{font-family:Bricolage,system-ui,sans-serif;margin:0;text-wrap:balance}
nav{display:flex;flex-wrap:wrap;gap:4px clamp(16px,3vw,32px);justify-content:space-between;padding-top:26px;font-weight:500}
nav a{text-decoration:none;padding:6px 0;border-bottom:1px solid transparent}
nav a:hover{border-color:currentColor}
main.wrap>*{max-width:44em}
.kick{margin:clamp(40px,8vw,80px) 0 .7rem;font-weight:600;color:var(--gold)}
h1{font-size:clamp(2.2rem,6vw,3.6rem);line-height:1.05;letter-spacing:-.035em;font-weight:700}
p{margin:.8rem 0 0;color:#d9d8d3;text-wrap:pretty}
.lead{font-size:clamp(1.1rem,2vw,1.3rem);line-height:1.45;margin-top:1.4rem;color:var(--ink)}
.soft{color:var(--soft)}
.go{display:flex;flex-wrap:wrap;align-items:center;gap:12px 24px;margin-top:1.8rem}
.go a{font-weight:600;color:var(--gold)}
.go a.btn{color:#17140a;background:var(--gold);text-decoration:none;border-radius:12px;padding:10px 18px}
.go a.btn:hover{background:#f8dd94}
footer{font-size:.9rem;margin-top:clamp(56px,9vw,110px);border-top:1px solid var(--line);padding:28px 0 40px;color:var(--soft)}
footer .wrap{display:flex;flex-wrap:wrap;gap:8px 22px;justify-content:flex-end}
nav a{white-space:nowrap}
@media (max-width:560px){.go a.btn{width:100%;text-align:center}}"""

CSS_PLAYER = """.player{margin-top:1.6rem;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:clamp(16px,4vw,26px)}
.player audio{display:block;width:100%}
.ui{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;align-items:center}
.ui[hidden],.merk[hidden],.fehler[hidden]{display:none}
.play{grid-row:span 2;width:72px;height:72px;border:0;border-radius:50%;background:var(--gold);color:#17140a;display:grid;place-items:center;cursor:pointer;padding:0}
.play:hover{background:#f8dd94}
.play svg{width:30px;height:30px;fill:currentColor}
.seek{width:100%;height:32px;margin:0;accent-color:var(--gold);cursor:pointer;background:transparent}
.zeit{display:flex;justify-content:space-between;color:var(--soft);font-size:.95rem;font-variant-numeric:tabular-nums}
.spr{grid-column:1/-1;display:flex;gap:10px;margin-top:10px}
.spr button{flex:1;min-height:44px;background:transparent;color:var(--ink);border:1px solid var(--line);border-radius:12px;padding:8px 12px;font:inherit;font-weight:500;cursor:pointer}
.spr button:hover{border-color:var(--soft)}
.merk,.fehler{margin-top:14px;color:var(--soft);font-size:.95rem}
.merk button{background:none;border:0;color:var(--gold);font:inherit;font-weight:600;padding:0;cursor:pointer;text-decoration:underline}
.weiter{margin-top:1.6rem}
.weiter a{font-weight:600;color:var(--gold)}
.liste{list-style:none;padding:0;margin:1.8rem 0 0;border-top:1px solid var(--line)}
.liste li{border-bottom:1px solid var(--line)}
.liste a,.liste .off{display:grid;grid-template-columns:1fr auto;gap:0 16px;padding:12px 2px;text-decoration:none}
.liste a:hover .t{color:var(--gold)}
.liste .k{font-size:.9rem;color:var(--soft)}
.liste .t{grid-column:1;font-weight:600;font-size:1.08rem;line-height:1.35}
.liste .d{grid-column:2;grid-row:1/span 2;align-self:center;color:var(--soft);font-variant-numeric:tabular-nums;white-space:nowrap}
.liste .off .t{color:var(--soft);font-weight:500}
footer .ki{margin-right:auto}"""

PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.2-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>'
PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4.2" height="14" rx="1.2"/><rect x="13.8" y="5" width="4.2" height="14" rx="1.2"/></svg>'

# Der Player: ohne JavaScript spielt das <audio> mit den Knöpfen des Browsers. Mit JavaScript ein großer Knopf, eine Leiste,
# 15 Sekunden zurück und vor, die Stelle, an der man aufgehört hat (nur in diesem Browser gemerkt), und Titel und Buch auf dem
# Sperrbildschirm des Handys.
JS = """(function(){
var C=%s,a=document.querySelector('audio'),ui=document.querySelector('.ui'),btn=ui.querySelector('.play'),
seek=ui.querySelector('.seek'),cur=ui.querySelector('.cur'),dur=ui.querySelector('.dur'),merk=document.querySelector('.merk'),
fehler=document.querySelector('.fehler'),start=0,letzte=-9,ziehen=false,KEY='hoeren-'+C.name;
function fmt(t){t=Math.max(0,Math.floor(t||0));return Math.floor(t/60)+':'+String(t%%60).padStart(2,'0')}
function len(){return isFinite(a.duration)&&a.duration>0?a.duration:C.dauer}
function jetzt(){return start||a.currentTime}
function zeig(){var d=len(),t=jetzt();seek.max=Math.ceil(d);if(!ziehen)seek.value=Math.floor(t);cur.textContent=fmt(ziehen?+seek.value:t);
dur.textContent=fmt(d);seek.setAttribute('aria-valuetext',fmt(t)+' von '+fmt(d))}
function knopf(){var p=a.paused;btn.innerHTML=p?C.play:C.pause;btn.setAttribute('aria-label',p?'Abspielen':'Anhalten')}
function geh(t){t=Math.min(len(),Math.max(0,t));if(a.readyState>=1){a.currentTime=t;start=0}else{start=t}zeig()}
function merke(t){try{if(t>15&&t<len()-20)localStorage.setItem(KEY,String(Math.floor(t)));else localStorage.removeItem(KEY)}catch(e){}}
a.controls=false;ui.hidden=false;knopf();zeig();
var alt=0;try{alt=parseFloat(localStorage.getItem(KEY))||0}catch(e){}
if(alt>15&&alt<C.dauer-20){start=alt;merk.querySelector('span').textContent=fmt(alt);merk.hidden=false;zeig()}
merk.querySelector('button').onclick=function(){merk.hidden=true;geh(0);merke(0)};
a.addEventListener('loadedmetadata',function(){if(start){a.currentTime=start;start=0}zeig()});
btn.onclick=function(){if(a.paused){var p=a.play();if(p&&p.catch)p.catch(function(){})}else a.pause()};
seek.addEventListener('input',function(){ziehen=true;cur.textContent=fmt(+seek.value)});
seek.addEventListener('change',function(){ziehen=false;geh(+seek.value)});
ui.querySelectorAll('[data-s]').forEach(function(b){b.onclick=function(){geh(jetzt()+(+b.getAttribute('data-s')))}});
a.addEventListener('play',function(){knopf();merk.hidden=true});
a.addEventListener('pause',function(){knopf();merke(a.currentTime)});
a.addEventListener('timeupdate',function(){zeig();var t=a.currentTime;if(Math.abs(t-letzte)>=5){letzte=t;merke(t)}});
a.addEventListener('ended',function(){knopf();merke(0)});
a.addEventListener('error',function(){ui.hidden=true;a.controls=true;fehler.hidden=false});
if('mediaSession' in navigator){try{
navigator.mediaSession.metadata=new MediaMetadata({title:C.titel,artist:'Johannes Rummel',album:C.album,
artwork:[{src:new URL(C.bild,location.href).href,sizes:'1454x761',type:'image/webp'}]});
navigator.mediaSession.setActionHandler('play',function(){a.play()});
navigator.mediaSession.setActionHandler('pause',function(){a.pause()});
navigator.mediaSession.setActionHandler('seekbackward',function(){geh(jetzt()-15)});
navigator.mediaSession.setActionHandler('seekforward',function(){geh(jetzt()+15)});
}catch(e){}}
})();"""


def seite(s):
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(s["title"])} · Zum Anhören</title>
<meta name="description" content="{E(SATZ)}">
<meta name="robots" content="noindex">
<meta name="theme-color" content="#0a0b0f">
<style>
{CSS}
</style>
</head>
<body>
<div class="wrap"><nav><a href="../../../">Johannes Rummel</a><a href="../../">Das große Buch der Sternbilder</a></nav></div>
<main class="wrap">
<p class="kick">{E(s["kicker"])}</p>
<h1>{E(s["title"])}</h1>
<p class="lead">{E(SATZ)}</p>
<p class="soft">{E(BUCH)}</p>
<p class="go"><a class="btn" href="../../#warteliste">Zur Warteliste</a><a href="../../">Zum Buch</a></p>
</main>
<footer><div class="wrap"><a href="../../../impressum/">Impressum</a><a href="../../../datenschutz/">Datenschutz</a><a href="../../../">Startseite</a></div></footer>
</body></html>
"""


class Links:
    """Alle Seiten liegen drei Ebenen tief (sterne/hoeren/<x>/). Auf der Website zeigen die Links auf Ordner, in der Vorschau
    auf die Datei index.html, und was es nur auf der Website gibt (Startseite, Buch, Impressum, Datenschutz), auf jrummel.de."""

    def __init__(self, vorschau=False):
        self.vorschau = vorschau

    def nebenan(self, x):
        return f"../{x}/index.html" if self.vorschau else f"../{x}/"

    def liste(self):
        """von sterne/hoeren/<x>/ auf die Liste sterne/hoeren/"""
        return "../index.html" if self.vorschau else "../"

    def von_liste(self, x):
        """von der Liste sterne/hoeren/ auf sterne/hoeren/<x>/"""
        return f"{x}/index.html" if self.vorschau else f"{x}/"

    def website_von_liste(self, pfad=""):
        """von der Liste (zwei Ebenen tief) auf die Website"""
        if self.vorschau:
            return SITE + pfad
        return "../" + pfad[7:] if pfad.startswith("sterne/") else "../../" + pfad

    def website(self, pfad=""):
        if self.vorschau:
            return SITE + pfad
        return "../../" + pfad[7:] if pfad.startswith("sterne/") else "../../../" + pfad


def minuten(sek):
    m = max(1, round(sek / 60))
    return f"{m} Minute" if m == 1 else f"{m} Minuten"


def zusammen(sek):
    m = round(sek / 60)
    if m < 60:
        return minuten(sek)
    h, m = divmod(m, 60)
    st = "1 Stunde" if h == 1 else f"{h} Stunden"
    return st if m == 0 else f"{st} {m} {'Minute' if m == 1 else 'Minuten'}"


def kopf(titel, beschreibung, tiefe="../../../"):
    """der Kopf einer Seite; tiefe = der Weg zurück zur Wurzel der Website (für die Schriften)"""
    css = CSS.replace("url(../../../", f"url({tiefe}")
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(titel)}</title>
<meta name="description" content="{E(beschreibung)}">
<meta name="robots" content="noindex">
<meta name="theme-color" content="#0a0b0f">
<style>
{css}
{CSS_PLAYER}
</style>
</head>
<body>
"""


def fuss(L):
    return (f'<footer><div class="wrap"><span class="ki">{E(KI)}</span><a href="{L.website("impressum/")}">Impressum</a>'
            f'<a href="{L.website("datenschutz/")}">Datenschutz</a><a href="{L.website()}">Startseite</a></div></footer>\n')


def nav(L):
    return (f'<div class="wrap"><nav><a href="{L.website()}">Johannes Rummel</a>'
            f'<a href="{L.website("sterne/")}">Das große Buch der Sternbilder</a></nav></div>\n')


def player_seite(s, a, naechste, L, src):
    """die Seite mit Player für die Geschichte s mit der Aufnahme a (Eintrag in tools/hoeren-aufnahmen.json)"""
    name = s["key"][5:]
    cfg = dict(name=name, dauer=round(a["sekunden"], 2), titel=s["title"], album=ALBUM,
               bild="../../../sterne.webp", play=PLAY, pause=PAUSE)
    js = JS % json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    weiter = (f'<p class="weiter">Als Nächstes: <a href="{L.nebenan(naechste["key"][5:])}">{E(naechste["title"])}</a></p>\n'
              if naechste else "")
    return (kopf(f"{s['title']} · Zum Anhören", f"Die Geschichte »{s['title']}« aus dem großen Buch der Sternbilder zum Anhören.")
            + nav(L) + f"""<main class="wrap">
<p class="kick">{E(s["kicker"])}</p>
<h1>{E(s["title"])}</h1>
<p class="lead">Etwa {minuten(a["sekunden"])} zum Anhören.</p>
<section class="player" aria-label="Player">
<audio src="{E(src)}" preload="metadata" controls></audio>
<div class="ui" hidden>
<button class="play" type="button" aria-label="Abspielen">{PLAY}</button>
<input class="seek" type="range" min="0" max="{int(a["sekunden"]) + 1}" step="1" value="0" aria-label="Stelle in der Geschichte">
<div class="zeit"><span class="cur">0:00</span><span class="dur">{int(a["sekunden"]) // 60}:{int(a["sekunden"]) % 60:02d}</span></div>
<div class="spr"><button type="button" data-s="-15" aria-label="15 Sekunden zurück">15 s zurück</button><button type="button" data-s="15" aria-label="15 Sekunden vor">15 s vor</button></div>
</div>
<p class="merk" hidden>Du warst zuletzt bei <span></span>. <button type="button">Von vorn</button></p>
<p class="fehler" hidden>Die Aufnahme lädt gerade nicht. Lade die Seite bitte noch einmal.</p>
</section>
<p class="soft">{E(BUCH)}</p>
{weiter}<p class="go"><a class="btn" href="{L.liste()}">Alle Geschichten</a><a href="{L.website("sterne/")}">Zum Buch</a><a href="{E(src)}" download="{E(s["title"])}.mp3">Als MP3 speichern</a></p>
</main>
""" + fuss(L) + f"<script>\n{js}\n</script>\n</body></html>\n")


def liste_seite(geschichten, auf, L):
    """die Liste aller Geschichten in der Reihenfolge des Buchs, aufgenommene mit Link und Länge, die anderen mit »bald«
    (sterne/hoeren/index.html, zwei Ebenen tief)"""
    da = [s for s in geschichten if s["key"][5:] in auf]
    sek = sum(auf[s["key"][5:]]["sekunden"] for s in da)
    n = len(geschichten)
    satz = (f"Alle {n} Geschichten, zusammen etwa {zusammen(sek)}." if len(da) == n else
            f"{len(da)} Geschichten gibt es schon zum Anhören, zusammen etwa {zusammen(sek)}. Die anderen kommen bald.")
    zeilen = []
    for s in geschichten:
        nm = s["key"][5:]
        inhalt = f'<span class="k">{E(s["kicker"])}</span><span class="t">{E(s["title"])}</span>'
        if nm in auf:
            zeilen.append(f'<li><a href="{L.von_liste(nm)}">{inhalt}<span class="d">{minuten(auf[nm]["sekunden"]).replace("Minuten", "Min.").replace("Minute", "Min.")}</span></a></li>')
        else:
            zeilen.append(f'<li><div class="off">{inhalt}<span class="d">bald</span></div></li>')
    oben = (f'<div class="wrap"><nav><a href="{L.website_von_liste()}">Johannes Rummel</a>'
            f'<a href="{L.website_von_liste("sterne/")}">Das große Buch der Sternbilder</a></nav></div>\n')
    unten = (f'<footer><div class="wrap"><span class="ki">{E(KI)}</span><a href="{L.website_von_liste("impressum/")}">Impressum</a>'
             f'<a href="{L.website_von_liste("datenschutz/")}">Datenschutz</a><a href="{L.website_von_liste()}">Startseite</a></div></footer>\n')
    return (kopf("Alle Geschichten zum Anhören", "Die Geschichten aus dem großen Buch der Sternbilder zum Anhören.",
                 tiefe="../../")
            + oben + f"""<main class="wrap">
<p class="kick">Das große Buch der Sternbilder</p>
<h1>Alle Geschichten zum Anhören</h1>
<p class="lead">{E(satz)}</p>
<ol class="liste">
""" + "\n".join(zeilen) + f"""
</ol>
<p class="go"><a href="{L.website_von_liste("sterne/")}">Zum Buch</a></p>
</main>
""" + unten + "</body></html>\n")


def umleitung(url):
    """eine alte Adresse unter sterne/hoeren/, die weiterleitet (dieselbe Form wie die Seiten von build.py)"""
    u = E(url)
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Weiterleitung</title>'
            f'<meta http-equiv="refresh" content="0; url={u}"><link rel="canonical" href="{u}">'
            f'<meta name="robots" content="noindex"></head><body><p>Weiter zu <a href="{u}">{u}</a></p>'
            f'<script>location.replace({json.dumps(url)})</script></body></html>\n')


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,sample_rate,channels,bit_rate",
                        "-of", "json", str(p)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    st = (d.get("streams") or [{}])[0]
    return dict(codec=st.get("codec_name"), hz=int(st.get("sample_rate") or 0), kanaele=int(st.get("channels") or 0),
                bps=int(st.get("bit_rate") or 0), sekunden=float(d["format"]["duration"]))


def holen(stories, quelle, auf):
    """die fertigen Aufnahmen aus quelle/<name>.mp3 neben die Seiten legen und in auf eintragen"""
    neu = gleich = 0
    for s in stories:
        nm = s["key"][5:]
        q = pathlib.Path(quelle) / f"{nm}.mp3"
        if not q.is_file():
            continue
        if time.time() - q.stat().st_mtime < FRISCH:
            print(f"  {nm}: {q} ist jünger als {FRISCH} s, vielleicht wird sie noch geschrieben. Beim nächsten Lauf.")
            continue
        qs = sha(q)
        ziel = ROOT / s["path"] / f"{nm}.mp3"
        alt = auf.get(nm)
        if alt and alt["quelle_sha256"] == qs and ziel.is_file() and sha(ziel) == alt["sha256"]:
            gleich += 1
            continue
        pq = probe(q)
        assert pq["sekunden"] > 10, (q, pq)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        tmp = ziel.with_suffix(".tmp.mp3")
        if (pq["codec"], pq["hz"], pq["kanaele"], pq["bps"]) == ("mp3", 44100, 1, 64000):
            shutil.copyfile(q, tmp)
            wie = "kopiert"
        else:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(q), "-map_metadata", "0", "-vn", "-ac", "1", "-ar", "44100",
                            "-c:a", "libmp3lame", "-b:a", "64k", str(tmp)], check=True)
            wie = f"umkodiert ({pq['codec']} {pq['bps'] // 1000} kbit/s, {pq['kanaele']} Kanäle) auf 64 kbit/s"
        pz = probe(tmp)
        assert (pz["codec"], pz["kanaele"], pz["bps"]) == ("mp3", 1, 64000) and abs(pz["sekunden"] - pq["sekunden"]) < 0.5, (tmp, pz)
        os.replace(tmp, ziel)
        auf[nm] = dict(datei=f"{s['path']}/{nm}.mp3", quelle=q.name, quelle_sha256=qs, sha256=sha(ziel),
                       bytes=ziel.stat().st_size, sekunden=round(pz["sekunden"], 2), kopiert=wie == "kopiert")
        neu += 1
        print(f"  {nm}: {wie}, {pz['sekunden'] / 60:.1f} min, {ziel.stat().st_size / 1e6:.1f} MB")
    print(f"Aufnahmen: {neu} neu oder geändert, {gleich} unverändert")


def schreiben(stories, auf, L, ziel_root, quelle=None):
    """alle Seiten nach ziel_root; ohne Vorschau auch die Warteseiten und die Weiterleitungen der alten Listen, mit Vorschau nur
    Player und Liste. »Als Nächstes« ist die nächste aufgenommene Geschichte in der Reihenfolge des Buchs."""
    n_player = n_warte = 0
    for i, s in enumerate(stories):
        nm = s["key"][5:]
        out = ziel_root / s["path"] / "index.html"
        if nm not in auf:
            if not L.vorschau:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(seite(s), encoding="utf-8")
                n_warte += 1
            continue
        a = auf[nm]
        nach = [t for t in stories[i + 1:] if t["key"][5:] in auf]
        src = f"{nm}.mp3"
        out.parent.mkdir(parents=True, exist_ok=True)
        if L.vorschau:
            q = pathlib.Path(quelle) / a["quelle"] if quelle else None
            if a["kopiert"] and q and q.is_file() and sha(q) == a["sha256"]:
                src = os.path.relpath(q, out.parent)       # dieselben Bytes wie auf der Website, ohne Kopie
            else:
                shutil.copyfile(ROOT / a["datei"], out.parent / src)
        out.write_text(player_seite(s, a, nach[0] if nach else None, L, src), encoding="utf-8")
        n_player += 1
    if any(s["key"][5:] in auf for s in stories):
        out = ziel_root / "sterne/hoeren/index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(liste_seite(stories, auf, L), encoding="utf-8")
        if not L.vorschau:
            for alt in ALTE_LISTEN:
                o = ziel_root / f"sterne/hoeren/{alt}/index.html"
                o.parent.mkdir(parents=True, exist_ok=True)
                o.write_text(umleitung(f"{SITE}sterne/hoeren/"), encoding="utf-8")
    return n_player, n_warte


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aufnahmen", help="Ordner mit den fertigen Aufnahmen <name>.mp3 (Buch-Repo hoer/aufnahmen)")
    ap.add_argument("--vorschau", help="Ordner für eine Vorschau der Seiten mit Player, ohne Server zu öffnen")
    arg = ap.parse_args()
    d = json.loads((ROOT / "tools/hoeren.json").read_text(encoding="utf-8"))
    stories = d["stories"]
    for s in stories:
        assert s["key"].startswith("hoer-") and s["path"] == "sterne/hoeren/" + s["key"][5:], s
    assert not set(ALTE_LISTEN) & {s["key"][5:] for s in stories}
    assert not any({"band", "band_title"} & set(s) for s in stories), "tools/hoeren.json: die Felder band und band_title gibt es nicht mehr"
    liste = json.loads(LISTE.read_text(encoding="utf-8")) if LISTE.exists() else dict(
        _hinweis="Die Aufnahmen neben den Seiten sterne/hoeren/<name>/<name>.mp3, geholt von tools/hoeren.py --aufnahmen "
                 "(Quelle: hoer/aufnahmen/<name>.mp3 im Buch-Repo). sekunden = Länge, kopiert = Byte für Byte wie die Quelle.",
        aufnahmen={})
    auf = liste["aufnahmen"]
    if arg.aufnahmen:
        holen(stories, arg.aufnahmen, auf)
    for nm in list(auf):
        if not (ROOT / auf[nm]["datei"]).is_file():
            raise SystemExit(f"{auf[nm]['datei']} steht in {LISTE.name}, fehlt aber")
    liste["aufnahmen"] = dict(sorted(auf.items()))
    LISTE.write_text(json.dumps(liste, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    n_player, n_warte = schreiben(stories, auf, Links(), ROOT)
    links_p, chk_p = ROOT / "links.json", ROOT / "tools/link-checks.json"
    links = json.loads(links_p.read_text(encoding="utf-8"))
    chk = json.loads(chk_p.read_text(encoding="utf-8"))
    neu = 0
    for s in stories:
        ziel = f"{SITE}{s['path']}/"
        k = f"s/{s['key']}"
        if k not in links:
            links[k] = ziel
            neu += 1
        if links[k] == ziel:
            chk[k] = dict(url=ziel, host="jrummel.de", keyword=STICHWORT_PLAYER if s["key"][5:] in auf else STICHWORT)
    links_p.write_text(json.dumps(dict(sorted(links.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    chk_p.write_text(json.dumps(dict(sorted(chk.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{n_player} Seiten mit Player, {n_warte} Warteseiten, {neu} neue Weiterleitungen in links.json")

    if arg.vorschau:
        v = pathlib.Path(arg.vorschau)
        if (v / "sterne/hoeren").exists():
            shutil.rmtree(v / "sterne/hoeren")
        v.mkdir(parents=True, exist_ok=True)
        for f in ("bricolage.woff2", "instrument.woff2", "sterne.webp"):
            shutil.copyfile(ROOT / f, v / f)
        n, _ = schreiben(stories, auf, Links(vorschau=True), v, quelle=arg.aufnahmen)
        print(f"Vorschau: {n} Seiten mit Player in {v}/sterne/hoeren/")


if __name__ == "__main__":
    main()

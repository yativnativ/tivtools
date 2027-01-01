#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Statischer Site-Generator für die This-Is-Vegan-Tools (Cloudflare Pages).

Liest data/enummern-data.json und baut nach dist/:
  /                       Tool-Übersichtsseite (Hub)
  /e-nummern/             interaktiver E-Nummern-Checker + komplette Liste
  /e-nummern/<code>/      eine SEO-Seite pro Zusatzstoff (FAQ-Schema, Breadcrumbs)
  sitemap.xml, robots.txt, _headers, 404.html, /fonts/*, favicon.svg

Aufruf:  python3 build.py
"""
import base64
import hashlib
import html
import json
import os
import re
import shutil
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
DATA_FILE = ROOT / "data" / "enummern-data.json"

# Bei Wechsel auf Subdirectory-Deploy (this-is-vegan.com/tools) reicht es, beim
# Bauen zwei Umgebungsvariablen zu setzen, der Code bleibt unangetastet:
#   TIV_TOOLS_BASE_URL=https://this-is-vegan.com TIV_TOOLS_PREFIX=/tools python3 build.py
# Voraussetzung: der Cloudflare-Worker in ../tools-proxy laeuft, sonst zeigen die
# internen Links auf Pfade, die es unter der Subdomain nicht gibt.
BASE_URL = os.environ.get("TIV_TOOLS_BASE_URL", "https://tools.this-is-vegan.com")
PREFIX = os.environ.get("TIV_TOOLS_PREFIX", "")

MAIN_SITE = "https://this-is-vegan.com"


READ_MORE = [
    ("Versteckte tierische Inhaltsstoffe", f"{MAIN_SITE}/versteckte-tierische-inhaltsstoffe/"),
    ("Gelatine erkennen und vegane Alternativen", f"{MAIN_SITE}/gelatine-erkennen-und-vegane-alternativen/"),
    ("Ist Maltodextrin vegan?", f"{MAIN_SITE}/was-ist-eigentlich-maltodextrin-ist-maltodextrin-vegan/"),
    ("Die wichtigsten veganen Logos im Überblick", f"{MAIN_SITE}/die-wichtigsten-veganen-logos-im-ueberblick/"),
]

LABEL = {
    "yes": {"t": "Vegan", "s": "Pflanzlich, mineralisch oder synthetisch", "icon": "✓"},
    "no": {"t": "Nicht vegan", "s": "Tierischen Ursprungs", "icon": "✕"},
    "maybe": {"t": "Kommt drauf an", "s": "Kann tierisch oder pflanzlich sein", "icon": "?"},
}

CLASS_BLURB = {
    "Emulgator": "Emulgatoren verbinden Wasser und Fett, damit sich Zutaten nicht trennen. Typisch in Backwaren, Schokolade, Margarine und Fertigprodukten.",
    "Farbstoff": "Farbstoffe geben Lebensmitteln Farbe oder gleichen Farbverluste bei der Verarbeitung aus.",
    "Verdickungsmittel": "Verdickungsmittel binden Wasser und geben Soßen, Desserts und Drinks eine cremigere Konsistenz.",
    "Geschmacksverstärker": "Geschmacksverstärker intensivieren den Eigengeschmack, vor allem die herzhafte Umami-Note in Chips, Würzmischungen und Fertiggerichten.",
    "Säureregulator": "Säureregulatoren halten den Säuregrad eines Lebensmittels konstant und stabilisieren so Geschmack und Haltbarkeit.",
    "Süßstoff": "Süßstoffe süßen praktisch kalorienfrei und sind ein Vielfaches süßer als Zucker.",
    "Trennmittel": "Trennmittel verhindern, dass Pulver, Tabletten oder geriebene Lebensmittel verklumpen oder aneinander kleben.",
    "Süßungsmittel": "Süßungsmittel wie Zuckeralkohole süßen mit weniger Kalorien als Zucker und stecken oft in zuckerfreien Produkten.",
    "Konservierungsstoff": "Konservierungsstoffe verlängern die Haltbarkeit, indem sie Bakterien, Hefen und Schimmel hemmen.",
    "Säuerungsmittel": "Säuerungsmittel geben einen sauren Geschmack und senken den pH-Wert, was Lebensmittel haltbarer macht.",
    "Geliermittel": "Geliermittel lassen Flüssigkeiten fest werden, etwa in Gummibärchen, Marmelade, Tortenguss oder Desserts.",
    "Antioxidationsmittel": "Antioxidationsmittel schützen Lebensmittel vor Sauerstoff, damit Fette nicht ranzig werden und Farben stabil bleiben.",
    "Überzugsmittel": "Überzugsmittel geben Oberflächen Glanz und Schutz, etwa bei Süßigkeiten, Dragees, Obst oder Kaugummi.",
    "Trägerstoff": "Trägerstoffe lösen oder verdünnen andere Zusatzstoffe und Aromen, damit sie sich gleichmäßig verteilen lassen.",
    "Packgas": "Packgase ersetzen in der Verpackung den Sauerstoff und halten Lebensmittel so länger frisch.",
    "Mehlbehandlungsmittel": "Mehlbehandlungsmittel verbessern die Backeigenschaften von Teigen, vor allem bei industrieller Brötchen- und Brotproduktion.",
    "Backtriebmittel": "Backtriebmittel lockern Teige auf, indem sie beim Backen Gas freisetzen.",
    "Festigungsmittel": "Festigungsmittel halten Obst, Gemüse oder Tofu fest und formstabil.",
    "Feuchthaltemittel": "Feuchthaltemittel verhindern das Austrocknen von Lebensmitteln und halten sie geschmeidig.",
    "Farbstabilisator": "Farbstabilisatoren erhalten die natürliche Farbe eines Lebensmittels während Verarbeitung und Lagerung.",
    "Enzyme": "Enzyme beschleunigen als Hilfsstoffe Prozesse wie Teigreifung oder Saftklärung und sind im Endprodukt oft nicht mehr aktiv.",
    "Farbstoff / Trennmittel": "Wird sowohl als weißer Farbstoff als auch als Trennmittel gegen Verklumpen eingesetzt.",
    "Treibgas": "Treibgase drücken Lebensmittel aus der Verpackung, etwa bei Sprühsahne, oder sorgen für Kohlensäure.",
    "Entschäumer": "Entschäumer verhindern unerwünschte Schaumbildung bei der Herstellung, etwa beim Frittieren.",
}

STATUS_GUIDE = {
    "yes": "Du kannst Produkte mit {code} aus veganer Sicht entspannt kaufen. Der Stoff wird pflanzlich, mineralisch oder synthetisch hergestellt, tierische Quellen spielen in der Praxis keine Rolle.",
    "no": "{code} ist immer tierischen Ursprungs. Ein Produkt, das {code} enthält, ist damit nicht vegan. Die gute Nachricht: Für die meisten Einsatzzwecke gibt es pflanzliche Alternativen, und viele Hersteller steigen um.",
    "maybe": "Bei {code} hilft nur ein Blick aufs Produkt: Steht ein Vegan-Label drauf, ist die Herkunft pflanzlich. Ohne Label bleibt nur die Nachfrage beim Hersteller, denn die Herkunft muss auf der Zutatenliste nicht angegeben werden.",
}

# ---------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s), quote=True)


def js_json(obj):
    """JSON fuer die Einbettung in <script>: kompakt, und "</" entschaerft, damit Daten
    das Skript-Element nie vorzeitig schliessen koennen."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def slug(code):
    return code.lower()


ASSET_ORIGIN = os.environ.get("TIV_TOOLS_ASSET_ORIGIN", "")


def url(path):
    # Im /tools-Build unter this-is-vegan.com liefert Kinstas nginx statische Dateien
    # selbst aus (404), deshalb kommen Assets dort direkt von der Subdomain.
    last = path.rsplit("/", 1)[-1]
    if ASSET_ORIGIN and "." in last and not last.endswith((".html", ".xml", ".txt")):
        return ASSET_ORIGIN + PREFIX + path
    return PREFIX + path


def abs_url(path):
    u = url(path)
    return u if u.startswith("http") else BASE_URL + u


# ---- Amazon-Affiliate (Tag tiv0f-21), direkte Suchlinks + Pflicht-Offenlegung
AMZN_TAG = "tiv0f-21"


def amazon_url(term):
    return "https://www.amazon.de/s?k=" + urllib.parse.quote(term) + "&tag=" + AMZN_TAG


def amazon_btn(term, label="Bei Amazon ansehen"):
    return (f'<a class="amzn" href="{amazon_url(term)}" target="_blank" '
            f'rel="sponsored nofollow noopener">{esc(label)}</a>')


AFFILIATE_DISCLOSURE = ('<p class="afdisc">Anzeige · Als Amazon-Partner verdienen wir an '
                        'qualifizierten Käufen. Für dich ändert sich am Preis nichts.</p>')


def german_date(iso):
    months = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
              "August", "September", "Oktober", "November", "Dezember"]
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d}. {months[m - 1]} {y}"


def meta_description(a):
    first = a["info"].split(". ")[0].rstrip(".") + "."
    lead = {
        "yes": f"{a['code']} ist vegan.",
        "no": f"{a['code']} ist nicht vegan.",
        "maybe": f"{a['code']} ist nicht automatisch vegan.",
    }[a["status"]]
    desc = f"{lead} {first} Status, Erklärung und ähnliche Zusatzstoffe im E-Nummern-Checker von This Is Vegan."
    if len(desc) > 155:
        desc = f"{lead} {first}"
        if len(desc) > 155:
            desc = desc[:152].rstrip() + "..."
    return desc


# ---------------------------------------------------------------- CSS (CD 2026)
# These: der Service-Teil einer gut gesetzten Wochenzeitung. Ein Strukturprinzip
# (durchlaufende Haarlinie), ein Motiv (gruener Punkt, Markerstrich), zwei Familien
# (Fraunces als Display, Inter als Text). Tokens 1:1 aus dem Theme "TIV Wissen"
# (theme/tiv-wissen/assets/css/tiv.css). Kein Blur, keine Schatten, keine Verlaeufe,
# kleiner Radius (--r). Ampelfarben gedeckt und AA-fest (weiss auf Flaeche >= 6:1,
# Farbe auf Paper >= 5,8:1), immer zusaetzlich mit Textlabel.
CSS = """
@font-face{font-family:"Fraunces";src:url(/fonts/fraunces-var.woff2) format("woff2");font-weight:300 900;font-style:normal;font-display:swap}
@font-face{font-family:"Inter";src:url(/fonts/inter-400.woff2) format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"Inter";src:url(/fonts/inter-400i.woff2) format("woff2");font-weight:400;font-style:italic;font-display:swap}
@font-face{font-family:"Inter";src:url(/fonts/inter-600.woff2) format("woff2");font-weight:600;font-style:normal;font-display:swap}
@font-face{font-family:"Inter";src:url(/fonts/inter-700.woff2) format("woff2");font-weight:700;font-style:normal;font-display:swap}
:root{--paper:#FBF6EE;--light:#F3EBE3;--ink:#0A4A4A;--ink-2:#3B5753;--mute:#5B6F6B;--teal:#147D77;--green:#29A579;--yellow:#EBD75A;--dark:#0B2624;
--line:rgba(10,74,74,.16);--line-strong:rgba(10,74,74,.42);
--yes:#1C6B4E;--no:#A1321F;--maybe:#85560A;--yes-bg:#E2EFE6;--no-bg:#F5E1DB;--maybe-bg:#F3E8CC;
--display:"Fraunces",Georgia,"Times New Roman",serif;--text:"Inter",system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;
--w:1200px;--gutter:clamp(16px,4vw,32px);--r:3px;--ease:cubic-bezier(.2,.7,.2,1);color-scheme:light;
/* Typo-Skala. Text: 13 / 15 / 17 / 20. Versalien: 11 und 13. Display: 22, dann fluide Stufen. */
--t-cap-s:11px;--t-cap:13px;--t-xs:13px;--t-s:15px;--t-m:17px;--t-l:20px;
--d-s:22px;--d-m:clamp(24px,2.6vw,32px);--d-num:clamp(30px,3.6vw,46px);--d-l2:clamp(30px,4.4vw,52px);--d-l:clamp(34px,5.4vw,64px);
/* Laufweite: Display wird mit der Größe enger, Versalien in zwei Stufen (klein = weiter), Fließtext 0 */
--tr-d1:-.028em;--tr-d2:-.02em;--tr-d3:-.012em;--tr-caps:.08em;--tr-caps-s:.1em;
/* Wortabstand Display: Fraunces Black hat einen schmalen Wortzwischenraum, mit negativer Laufweite laufen Wörter sonst zusammen */
--ws-d1:.1em;--ws-d2:.07em;--ws-d3:.04em}
*,*::before,*::after{box-sizing:border-box}
*{margin:0;padding:0}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{background:var(--paper);color:var(--ink);font:400 var(--t-m)/1.6 var(--text);font-feature-settings:"kern","liga","calt";-webkit-font-smoothing:antialiased;overflow-x:hidden;min-height:100vh}
img,svg{max-width:100%;height:auto;display:block}
a{color:inherit;text-decoration-color:var(--line-strong);text-underline-offset:.16em;text-decoration-thickness:1px}
a:hover{text-decoration-color:var(--green)}
h1,h2,h3{font-family:var(--display);font-variation-settings:"opsz" 72;font-feature-settings:"kern","liga","ss01";font-weight:800;line-height:1.05;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);text-wrap:balance;color:var(--ink)}
h1{font-size:var(--d-l);letter-spacing:var(--tr-d1);word-spacing:var(--ws-d1)}
h1.detail{font-size:var(--d-l2)}
h2{font-size:var(--d-m)}
h3{font-size:var(--d-s);line-height:1.15;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
h1,h2,h3{hyphens:manual}
p,li,dd{text-wrap:pretty}
.prose,.lead,.info,.kkonter,.gdef{hyphens:auto}
.pval,.nval,.snum,.big,.ecount,.fprog,.qprog,.field input,.iunit input,.stat .seq,.nunit{font-variant-numeric:tabular-nums}
ul,ol{list-style:none}
button,input,select,textarea{font:inherit;color:inherit}
button{cursor:pointer;background:none;border:0}
em,i.tiv{font-style:italic}
:focus-visible{outline:2px solid var(--teal);outline-offset:3px}
[hidden]{display:none!important}
.sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:-999px;top:8px;background:var(--ink);color:var(--paper);padding:12px 16px;z-index:1400}
.skip:focus{left:8px}
.wrap{width:min(100% - 2*var(--gutter),var(--w));margin-inline:auto}
/* Motive: Punkt, Marker, Label, Sticker */
.dotw{white-space:nowrap}
.dotw::after{content:"";display:inline-block;width:.2em;height:.2em;margin-left:.12em;background:var(--green);border-radius:50%;vertical-align:baseline}
h1 .q{background:linear-gradient(transparent 62%,var(--green) 62%,var(--green) 92%,transparent 92%);padding:0 .06em;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.label,.eyebrow{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute)}
.eyebrow::after,.label.dot::after{content:"";display:inline-block;width:.45rem;height:.45rem;margin-left:.4em;background:var(--green);border-radius:50%}
.sticker,.badge{display:inline-block;background:var(--yellow);color:var(--ink);font:700 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;padding:7px 10px 6px;border-radius:2px;transform:rotate(-2deg)}
.sprite{position:absolute;width:0;height:0;overflow:hidden}
.ic{fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
/* Buttons: eckig, flach, ein Hauptton */
.btn,.go,.addbtn,.hcopy,.dlbtn,.copybtn,.sharebtn{display:inline-flex;align-items:center;justify-content:center;gap:.5em;min-height:44px;padding:12px 18px;border-radius:var(--r);font:600 var(--t-s)/1 var(--text);letter-spacing:0;text-decoration:none;border:1px solid var(--ink);background:var(--ink);color:var(--paper);cursor:pointer;transition:background .18s var(--ease),color .18s var(--ease),border-color .18s var(--ease)}
.btn:hover,.go:hover,.addbtn:hover,.hcopy:hover,.dlbtn:hover,.copybtn:hover,.sharebtn:hover{background:var(--teal);border-color:var(--teal);color:#fff}
.btn--line,.copybtn,.sharebtn{background:transparent;color:var(--ink)}
.btn--line:hover,.copybtn:hover,.sharebtn:hover{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.btn--light{background:transparent;border-color:var(--light);color:var(--light)}
.btn--light:hover{background:var(--light);border-color:var(--light);color:var(--dark)}
.btn--sm{min-height:44px;padding:9px 13px;font-size:var(--t-xs)}
.copybtn.done,.sharebtn.done,.hcopy.done{background:var(--yes);border-color:var(--yes);color:#fff}
.btnrow{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}
.tl{font-weight:600;text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
/* Kopf (wie this-is-vegan.com) */
.site-head{position:relative;z-index:1100;background:var(--light);border-bottom:1px solid var(--line)}
.head-top{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:16px;padding:35px 0}
.head-top__left,.head-top__right{display:flex;align-items:center;gap:16px}
.head-top__right{justify-content:flex-end}
.social{display:flex;gap:4px}
.social a{display:grid;place-items:center;width:44px;height:44px;color:var(--ink);border-radius:var(--r)}
.social a:hover{background:var(--paper)}
.social svg{width:18px;height:18px}
.brand{display:flex;flex-direction:column;align-items:center;gap:24px;text-decoration:none}
.brand img{width:clamp(150px,18vw,220px);height:auto}
.claim{font:700 var(--t-cap)/1 var(--text);letter-spacing:3px;text-transform:uppercase;color:var(--ink);padding-left:3px}
.ibtn{display:grid;place-items:center;width:44px;height:44px;border-radius:var(--r);color:var(--ink);-webkit-tap-highlight-color:transparent}
@media (hover:hover){.ibtn:hover{background:var(--paper)}}
.ibtn svg{width:20px;height:20px}
.nav{border-top:1px solid var(--line)}
.nav__row{display:grid;grid-template-columns:1fr auto;align-items:center}
.nav ul{display:flex;justify-content:center;gap:clamp(14px,2.4vw,34px);flex-wrap:wrap}
.nav li a{display:block;padding:16px 0 15px;font:600 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;text-decoration:none;border-bottom:2px solid transparent;margin-bottom:-1px;min-width:44px;text-align:center}
.nav li a:hover{border-bottom-color:var(--green)}
.nav__cta{padding:6px 0}
.nav__cta .btn{background:transparent;color:var(--ink)}
.nav__cta .btn:hover{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.menu-toggle{display:none;align-items:center;gap:8px;min-width:44px;min-height:44px;font:600 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--ink);-webkit-tap-highlight-color:transparent}
.menu-toggle svg{width:22px;height:22px}
.search-layer{background:var(--light);border-top:1px solid var(--line)}
.searchform{display:flex;gap:8px;padding:14px 0}
.searchform input{flex:1;min-width:0;min-height:44px;padding:12px 14px;border:1px solid var(--ink);border-radius:var(--r);background:#fff;font-size:var(--t-m)}
.searchform input:focus,.searchform input:focus-visible{outline:none;box-shadow:inset 0 0 0 1px var(--ink)}
/* Sticky-Kopf */
.head-sticky{position:fixed;top:0;left:0;right:0;z-index:1200;background:var(--light);border-bottom:1px solid var(--line);transform:translateY(-105%);transition:transform .28s var(--ease)}
.head-sticky.is-on{transform:none}
.head-sticky .wrap{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;height:70px}
.head-sticky .brand img{width:170px}
.head-sticky .menu-toggle{display:inline-flex}
.head-sticky .head-top__right{display:flex;justify-content:flex-end}
.head-sticky .hs-tools{font:600 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;text-decoration:none;display:inline-flex;align-items:center;min-height:44px}
/* Bereichszeile: Tools + Breadcrumb */
.toolstrip{background:var(--paper);border-bottom:1px solid var(--line)}
.toolstrip .wrap{display:flex;align-items:center;justify-content:space-between;gap:8px 20px;min-height:52px}
.toolstrip__t{font:800 var(--d-s)/1 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);text-decoration:none;display:inline-flex;align-items:center;min-height:44px;flex:none}
.crumbs{font-size:var(--t-cap-s);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.crumbs a{text-decoration:none;display:inline-flex;align-items:center;justify-content:center;min-height:44px;min-width:44px}
.crumbs a:hover{color:var(--teal)}
.crumbs span{margin:0 5px}
.crumbs .crumbs__home{margin:0}
/* Offcanvas (mobil) */
.offcanvas{position:fixed;inset:0;z-index:1300;background:var(--paper);overflow:auto;transform:translateX(-100%);visibility:hidden;transition:transform .3s var(--ease),visibility 0s .3s;display:flex;flex-direction:column}
.offcanvas.is-open{transform:none;visibility:visible;transition:transform .3s var(--ease)}
.offcanvas__bar{display:flex;align-items:center;justify-content:space-between;padding:10px var(--gutter);border-bottom:1px solid var(--line-strong);background:var(--light)}
.offcanvas__bar img{width:140px}
.offcanvas__body{padding:8px var(--gutter) 32px}
.offcanvas a.single{display:flex;align-items:center;min-height:56px;border-bottom:1px solid var(--line);font:800 var(--d-s)/1 var(--display);font-variation-settings:"opsz" 30;text-decoration:none;word-spacing:var(--ws-d3)}
.offcanvas .oc-h{margin:24px 0 4px;font:700 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute)}
.offcanvas .oc-l a{display:flex;align-items:center;min-height:44px;font-size:var(--t-m);text-decoration:none;border-bottom:1px solid var(--line)}
.offcanvas__cta{display:grid;gap:8px;margin:24px 0}
.offcanvas .social{justify-content:center;padding-top:12px}
body.menu-open{overflow:hidden}
/* Seitenkopf */
main{display:block}
.hero{padding:34px 0 6px}
.hero>*{max-width:100%}
.eyebrow{display:block;margin-bottom:16px}
.sub{margin-top:16px;max-width:60ch;font:600 var(--t-l)/1.5 var(--text);color:var(--ink-2)}
.sub--hint{margin-top:12px;font:400 var(--t-s)/1.5 var(--text);color:var(--mute)}
.hero--tab{padding-top:8px}
/* Sektionen: Haarlinie + Ueberschrift mit Punkt */
.section,.listsec{margin-top:48px;padding-top:32px;border-top:1px solid var(--line-strong)}
.section h2{margin-bottom:16px}
.lead,.section p.lead{font-size:var(--t-m);color:var(--ink-2);max-width:52ch}
.prose{margin-top:16px;font-size:var(--t-m);line-height:1.6;color:var(--ink-2);max-width:52ch}
.prose b{color:var(--ink)}
.prose a,.lead a{font-weight:600;text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
/* Listen: Zeilen mit Haarlinie */
.listhead{display:flex;align-items:flex-end;justify-content:space-between;gap:16px 24px;flex-wrap:wrap;margin-bottom:12px}
.listhead p{font-size:var(--t-s);color:var(--mute);max-width:52ch;margin-top:8px}
.filters{display:flex;gap:8px;flex-wrap:wrap}
.chip,.filt,.seg button,.months button,.htag,.langbtn,.decobtn,.amt{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:10px 14px;border:1px solid var(--line-strong);border-radius:var(--r);background:transparent;color:var(--ink);font:600 var(--t-xs)/1.3 var(--text);text-decoration:none;cursor:pointer;transition:background .16s var(--ease),color .16s var(--ease),border-color .16s var(--ease)}
.chip:hover,.filt:hover,.seg button:hover,.months button:hover,.htag:hover,.langbtn:hover,.decobtn:hover,.amt:hover{border-color:var(--ink)}
.filt.active,.seg button.on,.months button.on,.htag.sel,.langbtn.on,.langbtn.active{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.filt .swatch{width:10px;height:10px;border-radius:50%;flex:none;background:var(--mute)}
.filt.s-yes .swatch{background:var(--yes)}.filt.s-no .swatch{background:var(--no)}.filt.s-maybe .swatch{background:var(--maybe)}
.filt.active .swatch{box-shadow:0 0 0 2px var(--paper)}
.grid,.related{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:0 var(--gutter);border-top:1px solid var(--line)}
.related{margin-top:16px}
.item{display:flex;gap:12px;align-items:center;min-height:60px;padding:11px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink)}
a.item:hover .en{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.item .bar{width:4px;align-self:stretch;flex:none;background:var(--line-strong)}
.item.yes .bar{background:var(--yes)}.item.no .bar{background:var(--no)}.item.maybe .bar{background:var(--maybe)}
.item>div{min-width:0;flex:1}
.item .en{font:700 var(--t-m)/1.3 var(--text)}
.item .nm{font-size:var(--t-xs);line-height:1.3;color:var(--mute);margin-top:2px}
.item .st{flex:none;margin-left:auto;font:700 var(--t-cap-s)/1.3 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;text-align:right;white-space:nowrap}
.item.yes .st{color:var(--yes)}.item.no .st{color:var(--no)}.item.maybe .st{color:var(--maybe)}
.item.hidden{display:none}
.empty{grid-column:1/-1;color:var(--mute);padding:22px 0;font-size:var(--t-s);display:none}
.empty.show{display:block}
.linklist{margin-top:16px;display:grid;max-width:760px;border-top:1px solid var(--line)}
.linklist a{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:52px;padding:10px 0;border-bottom:1px solid var(--line);text-decoration:none;font-weight:600;font-size:var(--t-m)}
.linklist a:hover{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.linklist .arrow{color:var(--teal);flex:none}
.linklist--grid{max-width:none;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0 var(--gutter)}
.arrow--back{display:inline-block;transform:rotate(180deg)}
.detail-link,.more{display:inline-flex;align-items:center;min-height:44px;margin-top:12px;font:600 var(--t-s)/1.3 var(--text);color:var(--teal);text-decoration:none}
.detail-link:hover,.more:hover{text-decoration:underline}
/* Bindung: Zuletzt genutzt, Merken, Startbildschirm-Hinweis, ein Angebot, ein nächster Schritt */
.recent{margin-top:16px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.recent .label{margin-right:4px}
.saverow{margin-top:16px;display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center}
.savebtn{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:10px 16px;border:1px solid var(--ink);border-radius:var(--r);font:600 var(--t-s)/1 var(--text);color:var(--ink)}
.savebtn::before{content:"+";font-weight:400;font-size:var(--t-l);line-height:1}
.savebtn[aria-pressed=true]{background:var(--ink);color:var(--paper)}
.savebtn[aria-pressed=true]::before{content:"\2713";font-size:var(--t-s)}
.saverow a{display:inline-flex;align-items:center;min-height:44px;font:600 var(--t-s)/1.3 var(--text);color:var(--teal);text-decoration:none}
.saverow a:hover{text-decoration:underline}
.saveditem{display:flex;align-items:center;gap:8px;border-bottom:1px solid var(--line)}
.saveditem .item{flex:1;min-width:0;border-bottom:0}
.rmsave{flex:none;width:44px;height:44px;border-radius:var(--r);border:1px solid var(--line-strong);color:var(--ink);font-size:var(--t-l);line-height:1}
.rmsave:hover{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.hint{position:relative;margin-top:24px;max-width:640px;background:var(--light);border-radius:var(--r);padding:16px 56px 16px 16px}
.hint__t{font:700 var(--t-s)/1.3 var(--text);color:var(--ink)}
.hint__s{margin-top:4px;font-size:var(--t-xs);line-height:1.5;color:var(--ink-2)}
.hint__x{position:absolute;top:4px;right:4px;width:44px;height:44px;border-radius:var(--r);color:var(--ink);font-size:var(--t-l);line-height:1}
.hint__x:hover{background:var(--paper)}
.offer{margin-top:32px;max-width:760px;padding:16px 0;border-top:1px solid var(--ink);border-bottom:1px solid var(--line-strong);display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center;justify-content:space-between}
.offer p{flex:1 1 300px;font-size:var(--t-s);line-height:1.5;color:var(--ink-2)}
.offer b{display:block;font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3);color:var(--ink);margin-bottom:4px}
.next{margin-top:48px;padding-top:24px;border-top:1px solid var(--ink)}
.next a{display:block;max-width:760px;text-decoration:none;margin-top:12px}
.next h2{font-size:var(--d-m)}
.next a p{margin-top:8px;font-size:var(--t-m);line-height:1.6;color:var(--ink-2);max-width:52ch}
.next a:hover h2{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.sugg{margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:var(--t-s);color:var(--ink-2)}
.sugg .chip{background:#fff}
.ferr{flex-basis:100%;font:600 var(--t-xs)/1.5 var(--text);color:var(--no)}
[aria-invalid=true]{border-color:var(--no)!important}
/* CTA-Zeile */
.cta{margin-top:48px;padding:26px 0;border-top:1px solid var(--ink);border-bottom:1px solid var(--line-strong);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px 24px}
.cta p{font-size:var(--t-s);color:var(--ink-2);margin-top:8px;max-width:52ch}
/* Verwandte Tools + Magazin */
.reltools{display:grid;grid-template-columns:repeat(3,1fr);gap:0 var(--gutter);border-top:1px solid var(--line)}
.reltool{display:block;padding:14px 0;border-bottom:1px solid var(--line);text-decoration:none;min-height:60px}
.reltool b{display:block;font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.reltool small{display:block;font-size:var(--t-s);color:var(--mute);margin-top:4px}
.reltool:hover b{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.arts{display:grid;grid-template-columns:1fr 1fr;gap:0 var(--gutter);border-top:1px solid var(--line)}
.artcard{display:block;padding:16px 0;border-bottom:1px solid var(--line);text-decoration:none}
.artcard .kk{display:block;font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute);margin-bottom:8px}
.artcard .kk::after{content:"";display:inline-block;width:.45rem;height:.45rem;margin-left:.4em;background:var(--green);border-radius:50%}
.artcard h3{font-size:var(--d-s)}
.artcard:hover h3{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
/* Affiliate */
.amzn{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:10px 14px;border:1px solid var(--line-strong);border-radius:var(--r);font:600 var(--t-xs)/1.3 var(--text);text-decoration:none;color:var(--ink)}
.amzn::after{content:"\\2192"}
.amzn:hover{border-color:var(--ink)}
.afbox{margin-top:16px;display:flex;flex-wrap:wrap;gap:8px}
.afdisc{margin-top:12px;font-size:var(--t-xs);color:var(--mute);line-height:1.5;max-width:52ch}
/* Hinweiszeilen + Unterstuetzen */
.strips{margin-top:48px;border-top:1px solid var(--line-strong);display:grid;grid-template-columns:1fr 1fr;gap:0 var(--gutter)}
.stoerer{display:flex;align-items:center;gap:16px;min-height:72px;padding:14px 0;border-bottom:1px solid var(--line-strong);text-decoration:none;font-size:var(--t-s);line-height:1.3;color:var(--ink-2)}
.stoerer svg{flex:none;width:22px;height:22px;color:var(--ink)}
.stoerer strong{display:block;font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;color:var(--ink);margin-bottom:4px;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.stoerer .sarr{margin-left:auto;flex:none;color:var(--teal);font-size:var(--t-l)}
.stoerer:hover strong{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.support{position:relative;background:var(--light);border-radius:var(--r);padding:34px 28px 28px;margin-top:48px}
.support>.sticker{position:absolute;top:-12px;right:22px}
.support p{color:var(--ink-2);font-size:var(--t-m);max-width:52ch;margin-top:12px}
.slabel{font:700 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute);margin:24px 0 12px}
.sicons{display:flex;gap:8px;flex-wrap:wrap}
.sicon{width:46px;height:46px;border-radius:var(--r);border:1px solid var(--line-strong);display:grid;place-items:center;color:var(--ink);text-decoration:none}
.sicon:hover{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.sicon svg{width:20px;height:20px}
.amts{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.amt.pri{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.amt.pri:hover{background:var(--teal);border-color:var(--teal)}
.disc{font-size:var(--t-xs);color:var(--mute);max-width:64ch;line-height:1.6;margin:32px 0 0;padding-top:16px;border-top:1px solid var(--line)}
.disc b{color:var(--ink-2)}
main>.wrap{padding-bottom:48px}
/* Fuss (Dark, wie this-is-vegan.com) */
.site-foot{background:var(--dark);color:var(--light)}
.foot-top{padding:48px 0 36px;border-bottom:1px solid rgba(243,235,227,.16)}
.foot-top .brand{align-items:center;gap:12px;width:max-content}
.foot-top .brand img{width:200px}
.foot-top .claim{color:var(--light)}
.foot-top p{color:rgba(243,235,227,.72);font-size:var(--t-s);max-width:46ch;margin-top:1.5rem}
.foot-cols{display:grid;grid-template-columns:repeat(4,1fr);gap:var(--gutter);padding:34px 0}
.foot-h{color:var(--green);font:700 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;margin:0 0 8px}
.foot-cols li a{display:flex;align-items:center;min-height:44px;font-size:var(--t-s);color:var(--light);text-decoration:none;opacity:.86}
.foot-cols li a:hover{opacity:1;text-decoration:underline}
.foot-follow{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 0;border-top:1px solid rgba(243,235,227,.16);flex-wrap:wrap}
.foot-follow .label{color:var(--green)}
.foot-follow .social{flex-wrap:wrap}
.foot-follow .social a{color:var(--light)}
.foot-follow .social a:hover{background:rgba(243,235,227,.1)}
.foot-legal{display:flex;flex-wrap:wrap;gap:0 18px;padding:8px 0 28px;font-size:var(--t-xs);color:rgba(243,235,227,.7);border-top:1px solid rgba(243,235,227,.16)}
.foot-legal a,.foot-legal span{color:inherit;text-decoration:none;display:inline-flex;align-items:center;min-height:44px}
.foot-legal a:hover{color:var(--light)}
/* Teilen-Leiste */
.pshare{position:fixed;left:16px;top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:8px;z-index:40;align-items:center}
.pshare .sl{writing-mode:vertical-rl;font:700 var(--t-cap-s)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute);margin-bottom:4px}
.pshb{width:44px;height:44px;border-radius:var(--r);background:var(--paper);border:1px solid var(--line-strong);display:grid;place-items:center;color:var(--ink);text-decoration:none;transition:background .16s var(--ease),color .16s var(--ease)}
.pshb:hover{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.pshb svg{width:20px;height:20px}
.pshb.cp.done{background:var(--yes);color:#fff;border-color:var(--yes)}
@media(max-width:1359px){
.pshare{left:0;right:0;top:auto;bottom:0;transform:none;flex-direction:row;justify-content:center;gap:8px;background:var(--paper);border-top:1px solid var(--line-strong);padding:7px 12px calc(7px + env(safe-area-inset-bottom))}
.pshare .sl{writing-mode:horizontal-tb;margin:0 6px 0 0;align-self:center}
.site-foot{padding-bottom:calc(60px + env(safe-area-inset-bottom))}
}
/* Hilfsklassen (ersetzen Inline-Styles, damit die CSP ohne 'unsafe-inline' auskommt) */
.u-mt4{margin-top:4px}.u-mt6{margin-top:8px}.u-mt10{margin-top:12px}.u-mt14{margin-top:16px}.u-mt16{margin-top:16px}.u-mt18{margin-top:16px}.u-mt24{margin-top:24px}.u-mb8{margin-bottom:8px}
.u-row{display:flex;align-items:center;gap:16px}.u-grow{flex:1;min-width:0}.u-hide{display:none}
@media(max-width:1023px){
.head-top{grid-template-columns:auto 1fr auto;padding:25px 0}
.head-top__left .social{display:none}
.brand{gap:8px}
.brand img{width:150px}
.menu-toggle{display:inline-flex}
.nav{display:none}
.head-top__right{min-width:44px}
.foot-cols{grid-template-columns:repeat(2,1fr)}
.reltools{grid-template-columns:1fr}
}
@media(max-width:699px){
.arts,.strips{grid-template-columns:1fr}
}
@media(max-width:599px){
:root{--t-m:16px;--t-l:18px;--d-s:20px}
.head-top{padding:22px 0}
.head-top .claim{display:none}
.menu-toggle span{display:none}
.head-top__right [data-search]{visibility:hidden}
.head-sticky .wrap{height:60px}
.head-sticky .brand img{width:140px}
.head-sticky .hs-tools{display:none}
.crumbs__home{display:none}
.hero{padding-top:24px}
.sub{font-size:var(--t-m)}
.section,.listsec{margin-top:32px;padding-top:24px}
.support{padding:30px 18px 22px}
.foot-cols{gap:24px}
}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{animation:none!important;transition:none!important}}
@media print{.site-head,.head-sticky,.offcanvas,.toolstrip,.site-foot,.pshare,.strips,.support,.affad,.nlbox,.dealbox,.nlsheet,.nlscrim{display:none!important}}
""".strip()

# Tool-CSS in Modulen: page() haengt nur an, was die Seite wirklich braucht
# (Marker = Klassenname im Markup oder im Tool-Skript der Seite).
CSS_MODULES = [
    # Suche + Ergebnis-Karte (Checker, Detailseiten)
    (("search-shell", 'class="card', "verdict", 'class="miss'), """
.search-shell{margin-top:24px;max-width:600px}
.search-box{display:flex;align-items:center;gap:8px;background:#fff;border:1px solid var(--ink);border-radius:var(--r);padding:4px 4px 4px 14px}
.search-box:focus-within{box-shadow:inset 0 0 0 1px var(--ink)}
.search-box svg{flex:none;color:var(--mute)}
#q,#pq,#vq{flex:1;min-width:0;min-height:44px;border:0;background:transparent;outline:none;font-size:var(--t-m);color:var(--ink);padding:10px 0}
#q::placeholder,#pq::placeholder,#vq::placeholder{color:var(--mute);opacity:1}
.chips{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:16px;max-width:760px}
.chips>span{font-size:var(--t-xs);color:var(--mute);margin-right:4px}
#result{margin-top:24px;max-width:640px}
#result:empty{margin-top:0}
.result--static{margin-top:24px}
.card{background:#fff;color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--r);overflow:hidden;text-align:left}
.verdict{display:flex;align-items:center;gap:16px;padding:16px 20px;color:#fff}
.verdict.yes{background:var(--yes)}.verdict.no{background:var(--no)}.verdict.maybe{background:var(--maybe)}
.verdict .mark{width:38px;height:38px;flex:none;border-radius:50%;border:1.5px solid rgba(255,255,255,.75);display:grid;place-items:center;font:700 var(--t-l)/1 var(--text)}
.verdict .vtext{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.verdict .vtext small{display:block;font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;margin-top:4px}
.card-body{padding:20px 20px 22px}
.enum{font:800 var(--d-m)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink)}
.enum--sm{font-size:var(--t-l)}
.ename{font:600 var(--t-m)/1.3 var(--text);color:var(--ink-2);margin-top:4px}
.klasse{display:inline-block;margin-top:12px;font:600 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--ink);border:1px solid var(--line-strong);padding:6px 8px 5px;border-radius:2px}
.info{margin-top:16px;font-size:var(--t-m);color:var(--ink-2)}
.note{margin-top:16px;padding:13px 15px;border-radius:var(--r);font-size:var(--t-s);line-height:1.5;background:var(--maybe-bg);color:var(--ink);display:flex;gap:8px}
.note>span:first-child{flex:none;width:22px;height:22px;border-radius:50%;background:var(--maybe);color:#fff;font:700 var(--t-xs)/22px var(--text);text-align:center;margin-top:2px}
.miss{background:var(--light);color:var(--ink);border-radius:var(--r);padding:22px 20px}
.miss h3{font-size:var(--d-s)}
.miss p{margin-top:8px;color:var(--ink-2);font-size:var(--t-s)}
"""),
    # Hub + Creator-Hub
    (("toolcards",), """
.hubtools{margin-top:24px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.hubfind{display:flex;align-items:center;gap:8px;flex:1 1 280px;max-width:420px;background:#fff;border:1px solid var(--ink);border-radius:var(--r);padding:0 14px}
.hubfind:focus-within{box-shadow:inset 0 0 0 1px var(--ink)}
.hubfind svg{flex:none;width:20px;height:20px;color:var(--mute)}
.hubfind input{flex:1;min-width:0;min-height:46px;border:0;background:transparent;outline:none;font-size:var(--t-m)}
.hubfind input::placeholder{color:var(--mute);opacity:1}
.hubnone{margin-top:32px;font-size:var(--t-m);color:var(--ink-2)}
.hubsec{margin-top:48px;padding-top:24px;border-top:1px solid var(--line-strong);display:grid;grid-template-columns:4fr 8fr;gap:10px var(--gutter);align-items:start;scroll-margin-top:84px}
.hubsec__head p{margin-top:12px;font-size:var(--t-s);line-height:1.5;color:var(--mute);max-width:34ch}
.toolcards{display:grid;grid-template-columns:1fr 1fr;gap:0 var(--gutter)}
.section>.toolcards{margin-top:16px;border-top:1px solid var(--line)}
.toolcard{position:relative;display:flex;flex-direction:column;gap:8px;padding:16px 0 14px;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink)}
.hubsec .toolcard:nth-child(-n+2){padding-top:2px}
.toolcard h3{font-size:var(--d-s)}
.toolcard .badge{font-size:var(--t-cap-s);padding:5px 7px 4px;margin-left:8px;vertical-align:.35em;letter-spacing:var(--tr-caps-s)}
.toolcard p{font-size:var(--t-s);line-height:1.5;color:var(--ink-2);max-width:46ch}
.toolcard .meta{margin-top:auto;padding-top:4px;font:600 var(--t-xs)/1.3 var(--text);color:var(--teal)}
a.toolcard:hover h3{text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.nlline{margin-top:48px;background:var(--teal);color:#fff;border-radius:var(--r);padding:26px 28px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px 28px}
.nlline h2{color:#fff;font-size:var(--d-m)}
.nlline p{margin-top:8px;font-size:var(--t-s);color:#fff;max-width:52ch}
.nlline .btn{background:#fff;border-color:#fff;color:var(--ink)}
.nlline .btn:hover{background:var(--ink);border-color:var(--ink);color:#fff}
@media(max-width:899px){.hubsec{grid-template-columns:1fr}.hubsec__head p{max-width:52ch}.hubsec .toolcard:nth-child(-n+2){padding-top:16px}.hubsec .toolcards{border-top:1px solid var(--line);margin-top:12px}}
@media(max-width:599px){.toolcards{grid-template-columns:1fr}.nlline{padding:22px 18px}.hubfind{flex-basis:100%;max-width:none}}
"""),
    # Vegan-Ersatz-Finder, Pflanzendrinks
    (("optcard", "usecard"), """
.subs,.colstack{margin-top:16px;display:grid;gap:0;max-width:760px;border-top:1px solid var(--line)}
.optcard{padding:14px 0;border-bottom:1px solid var(--line)}
.optcard .sname{font:700 var(--t-m)/1.3 var(--text);color:var(--ink);display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.optcard .bf{font:700 var(--t-cap-s)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--ink);background:var(--yellow);padding:5px 7px 4px;border-radius:2px}
.optcard .bf--soft{background:transparent;border:1px solid var(--line-strong);color:var(--ink-2)}
.optcard .ratio{margin-top:4px;font-size:var(--t-s);color:var(--ink);font-weight:600}
.optcard .nt{margin-top:4px;font-size:var(--t-s);color:var(--ink-2);max-width:52ch}
.optcard .more{margin-top:4px}
.usecards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0 var(--gutter);margin-top:16px;border-top:1px solid var(--line)}
.usecard{padding:14px 0;border-bottom:1px solid var(--line)}
.usecard b{font:700 var(--t-s)/1.3 var(--text);color:var(--ink)}
.usecard span{display:block;margin-top:4px;font-size:var(--t-s);color:var(--mute)}
"""),
    # Rechner: Felder, Segmente, Ergebnis-Kacheln
    (('class="calc', 'class="field', "ncard", "infobox", 'class="seg'), """
.calc{background:var(--light);border-radius:var(--r);padding:22px;max-width:640px;margin-top:24px;display:grid;gap:16px}
.calc-grid{display:grid;grid-template-columns:1fr;gap:16px}
@media(min-width:620px){.calc-grid{grid-template-columns:1fr 1fr}}
.field{display:grid;gap:8px;align-content:start}
.field label{font:600 var(--t-s)/1.3 var(--text);color:var(--ink)}
.field input[type=number],.field select{min-height:46px;font:600 var(--t-m)/1.3 var(--text);border:1px solid var(--ink);border-radius:var(--r);padding:10px 12px;background:#fff;color:var(--ink);width:100%}
.field input[type=number]:focus,.field select:focus{outline:none;box-shadow:inset 0 0 0 1px var(--ink)}
.seg{display:flex;gap:8px;flex-wrap:wrap}
.calc .seg button{background:#fff}
.calc .seg button.on{background:var(--ink)}
.psort{margin-top:16px}
.nresults{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:0 var(--gutter);margin-top:24px;border-top:1px solid var(--ink)}
.ncard{padding:18px 0;border-bottom:1px solid var(--line-strong);display:flex;flex-direction:column;align-items:flex-start}
.ncard .nlabel{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute)}
.ncard .nval{font:700 var(--d-num)/1 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink);margin-top:8px}
.ncard .nunit{font-size:var(--t-xs);color:var(--ink-2);font-weight:600;margin-top:4px}
.ncard .nsrc{margin-top:12px;font-size:var(--t-s);line-height:1.5;color:var(--ink-2);flex:1}
.ncard .b2{margin-top:12px;font:700 var(--t-cap-s)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;padding:5px 7px 4px;border-radius:2px}
.b-ess{background:var(--no-bg);color:var(--no)}
.b-opt{background:var(--yes-bg);color:var(--yes)}
.ncard .more{margin-top:2px}
.infobox{margin-top:24px;background:var(--light);border-radius:var(--r);padding:16px 18px;font-size:var(--t-s);line-height:1.6;color:var(--ink-2);max-width:56ch}
.infobox b{color:var(--ink)}
.infobox p+p{margin-top:8px}
.infobox a{color:var(--ink)}
"""),
    # Impact-Rechner
    (("iunit", 'class="stat'), """
.iunit{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:24px}
.iunit input{font:700 var(--d-m)/1 var(--display);font-variation-settings:"opsz" 40;width:130px;min-height:52px;text-align:center;border:1px solid var(--ink);border-radius:var(--r);padding:8px 10px;background:#fff;color:var(--ink)}
.iunit input:focus{outline:none;box-shadow:inset 0 0 0 1px var(--ink)}
.stats{display:grid;grid-template-columns:repeat(2,1fr);margin-top:32px;border-top:1px solid var(--ink);border-bottom:1px solid var(--line-strong)}
.stat{padding:20px 16px 20px 0;border-right:1px solid var(--line-strong)}
.stat:nth-child(2n){border-right:0;padding-left:16px}
.stat:nth-child(n+3){border-top:1px solid var(--line-strong)}
.stat:nth-child(3):last-child{grid-column:1/-1;border-right:0}
@media(max-width:419px){.stats{grid-template-columns:1fr}.stat,.stat:nth-child(2n){border-right:0;padding:20px 0}.stat+.stat{border-top:1px solid var(--line-strong)}}
@media(min-width:760px){.stats{grid-template-columns:repeat(3,1fr)}.stat,.stat:nth-child(2n){border-right:1px solid var(--line-strong);padding:20px 18px 20px 0}.stat+.stat{padding-left:18px}.stat:last-child{border-right:0}.stat:nth-child(n+3){border-top:0}.stat:nth-child(3):last-child{grid-column:auto}}
.stat .snum{font:700 var(--d-num)/1 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink);overflow-wrap:anywhere}
.stat .slabel{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute);margin:8px 0 0}
.stat .seq{font-size:var(--t-xs);color:var(--ink-2);margin-top:8px;line-height:1.5}
"""),
    # Saisonkalender, Pflanzendrinks (Monats-/Zweck-Leiste)
    (('class="months', "subhead"), """
.months{display:flex;gap:8px;flex-wrap:wrap;margin-top:24px;max-width:760px}
.subhead{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;margin:32px 0 12px;color:var(--ink);display:flex;align-items:center;gap:8px;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.subhead .swatch{width:10px;height:10px;border-radius:50%;background:var(--yes)}
.subhead .swatch--b,.subhead.lager .swatch{background:var(--maybe)}
"""),
    # Protein-Tabelle, CO2, Mahlzeit
    (("ptable", "mealsum", 'class="prow'), """
.ptable{margin-top:12px;display:flex;flex-direction:column;max-width:760px;border-top:1px solid var(--ink)}
.prow{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:60px;padding:11px 0;border-bottom:1px solid var(--line)}
.prow .pname{font:700 var(--t-m)/1.3 var(--text);color:var(--ink)}
.prow .pcat{font-size:var(--t-xs);color:var(--mute);margin-top:2px}
.prow .pval{font:700 var(--d-s)/1 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink);white-space:nowrap}
.prow .pval small{font:600 var(--t-xs)/1 var(--text);letter-spacing:0;color:var(--mute)}
.prow.top .pname::after{content:"Top 3";margin-left:8px;font:700 var(--t-cap-s)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;background:var(--yellow);padding:4px 6px 3px;border-radius:2px;vertical-align:.15em}
.prow.tier .pval,.prow.tier .pcat{color:var(--no)}
.prow.pflanz .pval,.prow.pflanz .pcat{color:var(--yes)}
.addbtn{width:100%}
.rm{flex:none;width:44px;height:44px;border-radius:var(--r);border:1px solid var(--line-strong);color:var(--no);font-size:var(--t-l);line-height:1}
.rm:hover{background:var(--no);border-color:var(--no);color:#fff}
.mealsum{border-top:1px solid var(--ink);border-bottom:1px solid var(--line-strong);padding:18px 0;margin-top:24px;max-width:760px}
.mealsum .big{font:700 var(--d-num)/1 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink)}
.mealsum .pct{font-size:var(--t-s);color:var(--ink-2);margin-top:8px}
"""),
    # Schriftarten-Generator
    (("fontinput", "fontrow"), """
.fontinput{width:100%;max-width:760px;margin-top:24px;display:block;font-size:var(--t-l);border:1px solid var(--ink);border-radius:var(--r);padding:14px;background:#fff;color:var(--ink);resize:vertical;min-height:88px}
.fontinput:focus{outline:none;box-shadow:inset 0 0 0 1px var(--ink)}
.fontlist{margin-top:16px;display:flex;flex-direction:column;max-width:760px;border-top:1px solid var(--line)}
.fontrow{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:60px;padding:10px 0;border-bottom:1px solid var(--line)}
.fontrow .flabel{display:block;font:600 var(--t-cap-s)/1.3 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute);margin-bottom:4px}
.fontrow .fout{font-size:var(--t-l);overflow-wrap:anywhere;line-height:1.5;color:var(--ink)}
.copybtn{flex:none;padding:10px 14px;font-size:var(--t-xs)}
.decogrid{display:flex;flex-wrap:wrap;gap:8px;max-width:760px;margin-top:16px}
.decobtn{font-size:var(--t-l);min-width:44px;justify-content:center}
"""),
    # Bild freistellen
    (('class="drop',), """
.drop{max-width:640px;margin-top:24px;border:1px dashed var(--line-strong);border-radius:var(--r);padding:40px 24px;text-align:center;cursor:pointer;background:#fff;transition:border-color .16s var(--ease),background .16s var(--ease)}
.drop:hover,.drop.over{border-color:var(--ink);border-style:solid;background:var(--light)}
.drop .di{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;color:var(--ink);letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.drop .ds{font-size:var(--t-s);color:var(--mute);margin-top:8px}
.bgstatus{max-width:640px;margin-top:16px;font-size:var(--t-s);color:var(--ink-2);min-height:22px}
.bgbarwrap{max-width:640px;margin-top:12px;height:6px;background:var(--light);border-radius:2px;overflow:hidden;display:none}
.bgbar{height:100%;width:5%;background:var(--green);transition:width .3s}
.bgresult{max-width:640px;margin-top:24px;display:none}
.checker{border:1px solid var(--line-strong);border-radius:var(--r);padding:14px;background-image:linear-gradient(45deg,#d8d8d8 25%,transparent 25%),linear-gradient(-45deg,#d8d8d8 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#d8d8d8 75%),linear-gradient(-45deg,transparent 75%,#d8d8d8 75%);background-size:22px 22px;background-position:0 0,0 11px,11px -11px,-11px 0;background-color:#fff}
.checker img{max-width:100%;display:block;margin:0 auto}
.bgswatches{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
.sw{width:44px;height:44px;border-radius:var(--r);cursor:pointer;border:1px solid var(--line-strong);padding:0}
.sw.on{border:2px solid var(--ink);box-shadow:inset 0 0 0 2px var(--paper)}
.sw.t{background-image:linear-gradient(45deg,#ccc 25%,transparent 25%),linear-gradient(-45deg,#ccc 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#ccc 75%),linear-gradient(-45deg,transparent 75%,#ccc 75%);background-size:12px 12px;background-position:0 0,0 6px,6px -6px,-6px 0;background-color:#fff}
.sw-w{background:#fff}.sw-p{background:#0a4a4a}.sw-g{background:#29a579}.sw-s{background:#f8decd}
.dlbtn{margin-top:16px}
.hdtoggle{display:flex;align-items:center;gap:8px;max-width:640px;min-height:44px;margin-top:12px;font-size:var(--t-s);color:var(--ink-2);cursor:pointer}
.hdtoggle input{width:20px;height:20px;accent-color:var(--ink);flex:none}
"""),
    # Veganizer, Quiz, Teilen
    (("kcard", "qopt", "sharebar", "vcardimg", 'class="dlbtn'), """
.kcard{background:#fff;color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--r);padding:22px;max-width:680px;margin-top:24px;text-align:left}
.ktitle{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;color:var(--ink);margin-bottom:12px;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.kkonter{font-size:var(--t-m);line-height:1.6;color:var(--ink)}
.kfakt{margin-top:16px;font-size:var(--t-s);line-height:1.6;color:var(--ink-2);background:var(--light);border-radius:var(--r);padding:14px 16px}
.kfakt b{color:var(--ink)}
.kfakt .kq{display:block;margin-top:8px;font-size:var(--t-xs);color:var(--mute)}
.kstudie{display:inline-flex;align-items:center;min-height:44px;font-size:var(--t-xs);font-weight:600;color:var(--ink);text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.klinks{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.klinks a{display:inline-flex;align-items:center;min-height:44px;padding:10px 14px;border:1px solid var(--line-strong);border-radius:var(--r);font:600 var(--t-xs)/1.3 var(--text);color:var(--ink);text-decoration:none}
.klinks a:hover{border-color:var(--ink)}
.sharebar{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.ctaline{margin-top:16px;font-size:var(--t-s);color:var(--ink-2)}
.ctaline a{font-weight:600;text-decoration:underline;text-decoration-color:var(--green);text-decoration-thickness:2px}
.qbox{max-width:680px}
.qprog{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute);margin-bottom:12px}
.qfrage{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;color:var(--ink);margin-bottom:16px;max-width:680px;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.qopts{display:flex;flex-direction:column;gap:8px;max-width:680px}
.qopt{cursor:pointer;text-align:left;border:1px solid var(--line-strong);background:#fff;color:var(--ink);font:400 var(--t-m)/1.5 var(--text);min-height:48px;padding:12px 14px;border-radius:var(--r)}
.qopt:hover:not(:disabled){border-color:var(--ink)}
.qopt.good{background:var(--yes-bg);border-color:var(--yes)}
.qopt.good::after{content:" \\2713  richtig";font-weight:700;color:var(--yes);white-space:nowrap}
.qopt.bad{background:var(--no-bg);border-color:var(--no)}
.qopt.bad::after{content:" \\2715  falsch";font-weight:700;color:var(--no);white-space:nowrap}
.qopt.dim{color:var(--mute)}
.qfb{margin-top:16px;max-width:680px;font-size:var(--t-s);line-height:1.6;color:var(--ink);background:var(--light);border-radius:var(--r);padding:14px 16px}
.qfb:empty{display:none}
#qnext{margin-top:16px}
.qdone{font:700 var(--t-m)/1.5 var(--text);color:var(--ink);display:flex;flex-wrap:wrap;align-items:center;gap:12px}
.vcardimg{display:block;max-width:340px;width:100%;height:auto;margin-top:16px;border:1px solid var(--line-strong);border-radius:var(--r)}
.vcardimg--sm{max-width:300px}
"""),
    # Hashtag-Helfer
    (("htags",), """
.htags{display:flex;flex-wrap:wrap;gap:8px;max-width:860px;margin-top:24px}
.hcopybar{margin-top:24px}
"""),
]

# Unterordner-Build (/tools): Font-Pfade im CSS mitziehen
CSS = CSS.replace("url(/fonts/", "url(" + url("/fonts/x.woff2")[:-len("x.woff2")])


# ---------------------------------------------------------------- JS (Checker)

CHECKER_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const DATA = __DATA__;
const LABEL = {
  yes:{t:"Vegan", s:"Pflanzlich, mineralisch oder synthetisch", icon:"✓"},
  no:{t:"Nicht vegan", s:"Tierischen Ursprungs", icon:"✕"},
  maybe:{t:"Kommt drauf an", s:"Kann tierisch oder pflanzlich sein", icon:"?"}
};
const norm = str => str.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
const normNum = str => str.toLowerCase().replace(/\s+/g,"").replace(/^e/,"");
function find(query){
  const q = norm(query);
  if(!q) return null;
  const qn = normNum(query);
  let hit = DATA.find(d => normNum(d.n) === qn && /^[e]?\d/.test(norm(query)));
  if(hit) return hit;
  // exakter Name vor Teilstring, sonst gewinnt "Milchsäureester" gegen "Milchsäure"
  hit = DATA.find(d => norm(d.name) === q)
     || DATA.find(d => norm(d.name).split("(")[0] === q)
     || DATA.find(d => norm(d.name).startsWith(q))
     || DATA.find(d => norm(d.name).includes(q) || norm(d.n).includes(q));
  return hit || null;
}
function render(item){
  const r = document.getElementById("result");
  if(!item){
    r.innerHTML = '<div class="miss"><h3>Dazu habe ich keinen Eintrag</h3>'+
      '<p>Tippfehler? Versuch die reine Nummer (z. B. 471) oder den Namen. Diese Liste deckt die gängigsten Zusatzstoffe ab, nicht jeden seltenen Stoff.</p></div>';
    return;
  }
  const L = LABEL[item.s];
  r.innerHTML =
    '<div class="card">'+
      '<div class="verdict '+E(item.s)+'"><div class="mark">'+E(L.icon)+'</div>'+
      '<div class="vtext">'+E(L.t)+'<small>'+E(L.s)+'</small></div></div>'+
      '<div class="card-body">'+
        '<div class="enum">'+E(item.n)+'</div>'+
        '<div class="ename">'+E(item.name)+'</div>'+
        '<span class="klasse">'+E(item.k)+'</span>'+
        '<p class="info">'+E(item.info)+'</p>'+
        (item.note ? '<div class="note"><span>!</span><span><b>Gut zu wissen:</b> '+E(item.note)+'</span></div>' : '')+
        '<a class="detail-link" href="'+E(item.u)+'">Alle Details zu '+E(item.n)+' →</a>'+
      '</div></div>';
  document.dispatchEvent(new CustomEvent("tiv:used",{detail:{u:item.u}}));
}
function search(){
  const v = document.getElementById("q").value;
  if(!v.trim()){ document.getElementById("result").innerHTML=""; return; }
  const hit = find(v);
  render(hit);
  if(!hit) suggest(v);
}
// Kein Treffer: bis zu drei naheliegende Einträge als Vorschlag (gleicher Anfang oder kleiner Tippfehler)
function lev(a,b){const m=[];for(let i=0;i<=a.length;i++){m[i]=[i];}for(let j=1;j<=b.length;j++){m[0][j]=j;}
  for(let i=1;i<=a.length;i++){for(let j=1;j<=b.length;j++){m[i][j]=Math.min(m[i-1][j]+1,m[i][j-1]+1,m[i-1][j-1]+(a[i-1]===b[j-1]?0:1));}}return m[a.length][b.length];}
function suggest(v){
  const q=norm(v), box=document.querySelector("#result .miss"); if(!box||q.length<2) return;
  const hits=DATA.map(d=>{const n=norm(d.name), k=d.n?norm(d.n):"";
    let sc=99; if(n.startsWith(q.slice(0,3))) sc=1; else if(n.includes(q.slice(0,3))) sc=2;
    const dl=Math.min(lev(q,n.slice(0,q.length)), k?lev(q,k):9); if(dl<=2) sc=Math.min(sc,dl);
    return [sc,d];}).filter(x=>x[0]<99).sort((a,b)=>a[0]-b[0]).slice(0,3);
  if(!hits.length) return;
  const p=document.createElement("p"); p.className="sugg"; p.textContent="Meintest du:";
  hits.forEach(([_,d])=>{const b=document.createElement("button"); b.type="button"; b.className="chip";
    b.textContent=d.n?d.n+" "+d.name:d.name;
    b.addEventListener("click",()=>{document.getElementById("q").value=d.n||d.name; search(); document.getElementById("q").focus();});
    p.appendChild(b);});
  box.appendChild(p);
}

document.getElementById("go").addEventListener("click", search);
document.getElementById("q").addEventListener("keydown", e => { if(e.key==="Enter") search(); });
document.getElementById("q").addEventListener("input", e => {
  if(e.target.value.trim().length >= 2) search();
  else document.getElementById("result").innerHTML="";
});
document.querySelectorAll(".chip").forEach(c => c.addEventListener("click", () => {
  document.getElementById("q").value = c.dataset.c;
  search();
  document.getElementById("result").scrollIntoView({behavior:"smooth", block:"center"});
}));
document.querySelectorAll(".filt").forEach(f => f.addEventListener("click", () => {
  document.querySelectorAll(".filt").forEach(x=>x.classList.remove("active"));
  f.classList.add("active");
  const flt = f.dataset.f;
  let shown = 0;
  document.querySelectorAll("#grid .item").forEach(el => {
    const show = flt==="all" || el.classList.contains(flt);
    el.classList.toggle("hidden", !show);
    if(show) shown++;
  });
  document.querySelector("#grid .empty").style.display = shown ? "none" : "block";
}));
""".strip()

# ---------------------------------------------------------------- JS (Ersatz-Finder)

ERSATZ_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const DATA = __DATA__;
const norm = s => s.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
function find(query){
  const q = norm(query);
  if(!q) return null;
  let hit = DATA.find(d => norm(d.name) === q);
  if(hit) return hit;
  hit = DATA.find(d => d.aka.some(a => norm(a) === q));
  if(hit) return hit;
  hit = DATA.find(d => norm(d.name).startsWith(q));
  if(hit) return hit;
  return DATA.find(d => norm(d.name).includes(q) || d.aka.some(a => norm(a).includes(q))) || null;
}
function render(item){
  const r = document.getElementById("result");
  if(!item){
    r.innerHTML = '<div class="miss"><h3>Dazu habe ich noch keinen Eintrag</h3>'+
      '<p>Versuch die Grundzutat (z. B. Ei, Butter, Milch, Käse). Wir bauen die Liste laufend aus.</p></div>';
    return;
  }
  const subs = item.subs.map(s =>
    '<div class="optcard"><div class="sname">'+E(s.name)+(s.bf?'<span class="bf">'+E(s.bf)+'</span>':'')+'</div>'+
    '<div class="ratio">'+E(s.ratio)+'</div>'+(s.nt?'<div class="nt">'+E(s.nt)+'</div>':'')+'</div>').join("");
  r.innerHTML =
    '<div class="card"><div class="card-body">'+
      '<div class="enum">'+E(item.name)+' vegan ersetzen</div>'+
      (item.intro?'<p class="info">'+E(item.intro)+'</p>':'')+
      '<div class="subs">'+subs+'</div>'+
      '<a class="detail-link" href="'+E(item.u)+'">Alle Details und Tipps zu '+E(item.name)+' →</a>'+
    '</div></div>';
  document.dispatchEvent(new CustomEvent("tiv:used",{detail:{u:item.u}}));
}
function search(){
  const v = document.getElementById("q").value;
  if(!v.trim()){ document.getElementById("result").innerHTML=""; return; }
  const hit = find(v);
  render(hit);
  if(!hit) suggest(v);
}
// Kein Treffer: bis zu drei naheliegende Einträge als Vorschlag (gleicher Anfang oder kleiner Tippfehler)
function lev(a,b){const m=[];for(let i=0;i<=a.length;i++){m[i]=[i];}for(let j=1;j<=b.length;j++){m[0][j]=j;}
  for(let i=1;i<=a.length;i++){for(let j=1;j<=b.length;j++){m[i][j]=Math.min(m[i-1][j]+1,m[i][j-1]+1,m[i-1][j-1]+(a[i-1]===b[j-1]?0:1));}}return m[a.length][b.length];}
function suggest(v){
  const q=norm(v), box=document.querySelector("#result .miss"); if(!box||q.length<2) return;
  const hits=DATA.map(d=>{const n=norm(d.name), k=d.n?norm(d.n):"";
    let sc=99; if(n.startsWith(q.slice(0,3))) sc=1; else if(n.includes(q.slice(0,3))) sc=2;
    const dl=Math.min(lev(q,n.slice(0,q.length)), k?lev(q,k):9); if(dl<=2) sc=Math.min(sc,dl);
    return [sc,d];}).filter(x=>x[0]<99).sort((a,b)=>a[0]-b[0]).slice(0,3);
  if(!hits.length) return;
  const p=document.createElement("p"); p.className="sugg"; p.textContent="Meintest du:";
  hits.forEach(([_,d])=>{const b=document.createElement("button"); b.type="button"; b.className="chip";
    b.textContent=d.n?d.n+" "+d.name:d.name;
    b.addEventListener("click",()=>{document.getElementById("q").value=d.n||d.name; search(); document.getElementById("q").focus();});
    p.appendChild(b);});
  box.appendChild(p);
}

document.getElementById("go").addEventListener("click", search);
document.getElementById("q").addEventListener("keydown", e => { if(e.key==="Enter") search(); });
document.getElementById("q").addEventListener("input", e => {
  if(e.target.value.trim().length >= 2) search();
  else document.getElementById("result").innerHTML="";
});
document.querySelectorAll(".chip").forEach(c => c.addEventListener("click", () => {
  document.getElementById("q").value = c.dataset.c;
  search();
  document.getElementById("result").scrollIntoView({behavior:"smooth", block:"center"});
}));
""".strip()

# ---------------------------------------------------------------- JS (Nährstoff-Rechner)

NAEHR_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const N = __DATA__;
let weight = 70, sex = 'f', act = 'active';
function proteinRange(){
  const f = {low:[0.8,1.0], active:[1.2,1.4], sport:[1.4,1.6]}[act];
  return Math.round(weight*f[0]) + ' bis ' + Math.round(weight*f[1]);
}
function targetFor(n){
  if(n.type==='protein') return proteinRange();
  if(n.type==='sex') return String(sex==='f' ? n.tf : n.tm).replace('.', ',');
  return String(n.target);
}
function badge(n){
  if(n.sup==='essenziell') return '<span class="b2 b-ess">Supplement Pflicht</span>';
  if(n.sup==='sinnvoll') return '<span class="b2 b-opt">Supplement sinnvoll</span>';
  return '';
}
function render(){
  document.getElementById('nresults').innerHTML = N.map(n =>
    '<div class="ncard"><div class="nlabel">'+E(n.name)+'</div>'+
    '<div class="nval">'+E(targetFor(n))+'</div><div class="nunit">'+E(n.unit)+'</div>'+
    '<div class="nsrc">'+E(n.cover)+'</div>'+badge(n)+
    '<a class="more" href="'+E(n.u)+'">So deckst du es →</a></div>').join('');
}
const w = document.getElementById('w');
function ferr(inp,msg){let e=inp.parentNode.querySelector('.ferr');if(!e){e=document.createElement('p');e.className='ferr';e.setAttribute('role','alert');inp.parentNode.appendChild(e);}e.textContent=msg||'';e.hidden=!msg;inp.setAttribute('aria-invalid',msg?'true':'false');}
if(w){ w.addEventListener('input', () => { const v = parseFloat(w.value); if(v>=30 && v<=250){ weight = v; ferr(w,''); render(); } else ferr(w,'Bitte ein Gewicht zwischen 30 und 250 kg eingeben.'); }); }
document.querySelectorAll('[data-sex]').forEach(b => b.addEventListener('click', () => {
  sex = b.dataset.sex; document.querySelectorAll('[data-sex]').forEach(x=>x.classList.toggle('on', x===b)); render();
}));
document.querySelectorAll('[data-act]').forEach(b => b.addEventListener('click', () => {
  act = b.dataset.act; document.querySelectorAll('[data-act]').forEach(x=>x.classList.toggle('on', x===b)); render();
}));
render();
""".strip()

# ---------------------------------------------------------------- JS (Impact-Rechner)

IMPACT_JS = r"""
const P = __DATA__;
let amount = 1, unit = 'year';
function days(){ return amount * (unit==='day'?1:(unit==='month'?30.44:365)); }
function fmt(x){ return Math.round(x).toLocaleString('de-DE'); }
function card(n,l,e){ return '<div class="stat"><div class="snum">'+n+'</div><div class="slabel">'+l+'</div><div class="seq">'+e+'</div></div>'; }
function render(){
  const d = days();
  // Klima summiert sich ueber die Tage. Landtiere: nur volle Tiere (abgerundet). Flaeche: feste Groesse, kein Tageswert.
  const co2 = P.co2_kg_pro_tag*d;
  const animals = Math.floor(P.landtiere_pro_jahr*d/365 + 1e-9);
  const dec = x => x.toLocaleString('de-DE',{maximumFractionDigits:1});
  const co2str = co2>=1000 ? dec(co2/1000)+' t' : (co2<10 ? dec(co2) : fmt(co2))+' kg';
  document.getElementById('stats').innerHTML =
    card(co2str, 'Weniger Treibhausgase', dec(P.co2_kg_pro_tag)+' kg CO2e pro Tag, verglichen mit der durchschnittlichen Ernährung in Deutschland') +
    card(fmt(animals), 'Landtiere, rechnerisch', 'rund '+fmt(P.landtiere_pro_jahr)+' pro Jahr, überwiegend Hühner. Fische sind nicht mitgezählt') +
    card(fmt(P.flaeche_m2)+' m²', 'Weniger Agrarfläche', 'gerundet, dauerhaft. Feste Größe, die sich nicht über die Tage summiert');
}
const inp = document.getElementById('amt');
function ferr(inp,msg){let e=inp.parentNode.querySelector('.ferr');if(!e){e=document.createElement('p');e.className='ferr';e.setAttribute('role','alert');inp.parentNode.appendChild(e);}e.textContent=msg||'';e.hidden=!msg;inp.setAttribute('aria-invalid',msg?'true':'false');}
if(inp){ inp.addEventListener('input', ()=>{ const v=parseFloat(inp.value); if(v>0 && v<100000){ amount=v; ferr(inp,''); render(); } else ferr(inp,'Bitte eine Zahl zwischen 1 und 99.999 eingeben.'); }); }
document.querySelectorAll('[data-unit]').forEach(b=>b.addEventListener('click',()=>{
  unit=b.dataset.unit; document.querySelectorAll('[data-unit]').forEach(x=>x.classList.toggle('on',x===b)); render();
}));
render();
""".strip()

# ---------------------------------------------------------------- JS (Lebensmittel-Checker)

FOOD_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const DATA = __DATA__;
const L = {
  yes:{t:"In der Regel vegan", s:"meist ohne Tierisches", i:"✓"},
  maybe:{t:"Kommt drauf an", s:"oft versteckt tierisch", i:"?"},
  no:{t:"Meist nicht vegan", s:"enthält in der Regel Tierisches", i:"✕"}
};
const norm = s => s.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
function find(query){
  const q = norm(query);
  if(!q) return null;
  return DATA.find(d => norm(d.name) === q)
    || DATA.find(d => d.aka.some(a => norm(a) === q))
    || DATA.find(d => norm(d.name).startsWith(q))
    || DATA.find(d => norm(d.name).includes(q) || d.aka.some(a => norm(a).includes(q)))
    || null;
}
function render(item){
  const r = document.getElementById("result");
  if(!item){
    r.innerHTML = '<div class="miss"><h3>Dazu habe ich noch keinen Eintrag</h3>'+
      '<p>Versuch ein anderes Lebensmittel oder die Grundzutat. Die Liste wächst laufend.</p></div>';
    return;
  }
  const x = L[item.s];
  r.innerHTML =
    '<div class="card"><div class="verdict '+E(item.s)+'"><div class="mark">'+E(x.i)+'</div>'+
    '<div class="vtext">'+E(x.t)+'<small>'+E(x.s)+'</small></div></div>'+
    '<div class="card-body"><div class="enum">'+E(item.name)+'</div>'+
    '<span class="klasse">'+E(item.cat)+'</span><p class="info">'+E(item.info)+'</p>'+
    (item.note ? '<div class="note"><span>!</span><span><b>Achte drauf:</b> '+E(item.note)+'</span></div>' : '')+
    '<a class="detail-link" href="'+E(item.u)+'">Ist '+E(item.name)+' vegan? Alle Details →</a></div></div>';
  document.dispatchEvent(new CustomEvent("tiv:used",{detail:{u:item.u}}));
}
function search(){
  const v = document.getElementById("q").value;
  if(!v.trim()){ document.getElementById("result").innerHTML=""; return; }
  const hit = find(v);
  render(hit);
  if(!hit) suggest(v);
}
// Kein Treffer: bis zu drei naheliegende Einträge als Vorschlag (gleicher Anfang oder kleiner Tippfehler)
function lev(a,b){const m=[];for(let i=0;i<=a.length;i++){m[i]=[i];}for(let j=1;j<=b.length;j++){m[0][j]=j;}
  for(let i=1;i<=a.length;i++){for(let j=1;j<=b.length;j++){m[i][j]=Math.min(m[i-1][j]+1,m[i][j-1]+1,m[i-1][j-1]+(a[i-1]===b[j-1]?0:1));}}return m[a.length][b.length];}
function suggest(v){
  const q=norm(v), box=document.querySelector("#result .miss"); if(!box||q.length<2) return;
  const hits=DATA.map(d=>{const n=norm(d.name), k=d.n?norm(d.n):"";
    let sc=99; if(n.startsWith(q.slice(0,3))) sc=1; else if(n.includes(q.slice(0,3))) sc=2;
    const dl=Math.min(lev(q,n.slice(0,q.length)), k?lev(q,k):9); if(dl<=2) sc=Math.min(sc,dl);
    return [sc,d];}).filter(x=>x[0]<99).sort((a,b)=>a[0]-b[0]).slice(0,3);
  if(!hits.length) return;
  const p=document.createElement("p"); p.className="sugg"; p.textContent="Meintest du:";
  hits.forEach(([_,d])=>{const b=document.createElement("button"); b.type="button"; b.className="chip";
    b.textContent=d.n?d.n+" "+d.name:d.name;
    b.addEventListener("click",()=>{document.getElementById("q").value=d.n||d.name; search(); document.getElementById("q").focus();});
    p.appendChild(b);});
  box.appendChild(p);
}

document.getElementById("go").addEventListener("click", search);
document.getElementById("q").addEventListener("keydown", e => { if(e.key==="Enter") search(); });
document.getElementById("q").addEventListener("input", e => {
  if(e.target.value.trim().length >= 2) search();
  else document.getElementById("result").innerHTML="";
});
document.querySelectorAll(".chip").forEach(c => c.addEventListener("click", () => {
  document.getElementById("q").value = c.dataset.c;
  search();
  document.getElementById("result").scrollIntoView({behavior:"smooth", block:"center"});
}));
document.querySelectorAll(".filt").forEach(f => f.addEventListener("click", () => {
  document.querySelectorAll(".filt").forEach(x=>x.classList.remove("active"));
  f.classList.add("active");
  const flt = f.dataset.f;
  let shown = 0;
  document.querySelectorAll("#grid .item").forEach(el => {
    const show = flt==="all" || el.classList.contains(flt);
    el.classList.toggle("hidden", !show);
    if(show) shown++;
  });
  document.querySelector("#grid .empty").style.display = shown ? "none" : "block";
}));
""".strip()

# ---------------------------------------------------------------- JS (Saisonkalender)

SAISON_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const D = __DATA__;
const MO = ["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];
let m = (new Date()).getMonth() + 1;
function cards(arr){
  if(!arr.length) return '<div class="empty show">In diesem Monat ist regional nichts dabei.</div>';
  return arr.map(d => {
    const lager = !d.f.includes(m) && d.l.includes(m);
    return '<div class="item '+(lager?'maybe':'yes')+'"><span class="bar"></span><div>'+
      '<div class="en">'+E(d.name)+'</div><div class="nm">'+(lager?'aus dem Lager':'Freiland')+'</div></div></div>';
  }).join('');
}
function render(){
  document.querySelectorAll('[data-m]').forEach(b => b.classList.toggle('on', (+b.dataset.m)===m));
  document.getElementById('motitle').textContent = 'Saison im ' + MO[m-1];
  const inS = D.filter(d => d.f.includes(m) || d.l.includes(m));
  document.getElementById('gem').innerHTML = cards(inS.filter(d => d.type==='gemuese'));
  document.getElementById('obs').innerHTML = cards(inS.filter(d => d.type==='obst'));
}
document.querySelectorAll('[data-m]').forEach(b => b.addEventListener('click', () => { m = +b.dataset.m; render(); }));
render();
""".strip()

# ---------------------------------------------------------------- JS (Pflanzendrink-Vergleich)

PFLANZ_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const D = __DATA__, U = __UC__;
let uc = "kaffee";
function statline(d){ return d.protein+' g Protein · '+d.kcal+' kcal pro 100 ml'+(d.barista?' · Barista-tauglich':''); }
function render(){
  document.querySelectorAll('[data-uc]').forEach(b => b.classList.toggle('on', b.dataset.uc===uc));
  const u = U.find(x => x.key===uc);
  document.getElementById('uchint').textContent = u.hint;
  const sorted = [...D].sort((a,b) => b.r[uc]-a.r[uc] || a.name.localeCompare(b.name,'de'));
  const max = sorted[0].r[uc];
  document.getElementById('drinkout').innerHTML = sorted.map(d => {
    const top = d.r[uc]===max;
    const lvl = d.r[uc]===3?'top geeignet':(d.r[uc]===2?'gut geeignet':'weniger geeignet');
    const badge = top ? '<span class="bf">Top-Wahl</span>'
      : '<span class="bf bf--soft">'+lvl+'</span>';
    return '<div class="optcard"><div class="sname">'+E(d.name)+badge+'</div>'+
      '<div class="ratio">'+E(statline(d))+'</div><div class="nt">'+E(d.reason)+'</div>'+
      '<a class="more" href="'+E(d.u)+'">Mehr zu '+E(d.name)+' →</a></div>';
  }).join('');
}
document.querySelectorAll('[data-uc]').forEach(b => b.addEventListener('click', () => { uc = b.dataset.uc; render(); }));
render();
""".strip()

# ---------------------------------------------------------------- JS (Protein-Tabelle)

PROT_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const F = __DATA__;
let q = "", cat = "all", sort = "protein";
function rowsHtml(){
  let list = F.filter(f => (cat==="all" || f.c===cat) && (!q || f.n.toLowerCase().includes(q)));
  list.sort((a,b) => sort==="protein" ? b.p-a.p : a.n.localeCompare(b.n,'de'));
  if(!list.length) return '<div class="empty show">Dazu finde ich nichts. Prüf die Schreibweise oder such nach der Grundzutat, zum Beispiel Tofu oder Linsen.</div>';
  const top = new Set(list.slice(0,3).map(f => f.n));
  return list.map(f => '<div class="prow'+(sort==="protein" && top.has(f.n)?' top':'')+'">'+
    '<div><div class="pname">'+E(f.n)+'</div><div class="pcat">'+E(f.c)+'</div></div>'+
    '<div class="pval">'+f.p+'<small> g/100g</small></div></div>').join('');
}
function render(){ document.getElementById('ptable').innerHTML = rowsHtml(); }
const qi = document.getElementById('pq');
qi.addEventListener('input', () => { q = qi.value.trim().toLowerCase(); render(); });
document.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => {
  cat = b.dataset.cat; document.querySelectorAll('[data-cat]').forEach(x => x.classList.toggle('active', x===b)); render();
}));
document.querySelectorAll('[data-sort]').forEach(b => b.addEventListener('click', () => {
  sort = b.dataset.sort; document.querySelectorAll('[data-sort]').forEach(x => x.classList.toggle('on', x===b)); render();
}));
render();
""".strip()

# ---------------------------------------------------------------- JS (CO2-Vergleich)

CO2_JS = r"""
const F = __DATA__;
let q = "", cat = "all", sort = "desc";
function rowsHtml(){
  let list = F.filter(f => (cat==="all" || f.t===cat) && (!q || f.n.toLowerCase().includes(q)));
  list.sort((a,b) => sort==="desc" ? b.co2-a.co2 : a.co2-b.co2);
  if(!list.length) return '<div class="empty show">Dazu finde ich nichts. Prüf die Schreibweise oder such nach der Grundzutat, zum Beispiel Tofu oder Linsen.</div>';
  return list.map(f => '<div class="prow '+(f.t==="Tierisch"?"tier":"pflanz")+'">'+
    '<div><div class="pname">'+f.n+'</div><div class="pcat">'+f.t+'</div></div>'+
    '<div class="pval">'+f.co2+'<small> kg CO2</small></div></div>').join('');
}
function render(){ document.getElementById('ptable').innerHTML = rowsHtml(); }
const qi = document.getElementById('pq');
qi.addEventListener('input', () => { q = qi.value.trim().toLowerCase(); render(); });
document.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => {
  cat = b.dataset.cat; document.querySelectorAll('[data-cat]').forEach(x => x.classList.toggle('active', x===b)); render();
}));
document.querySelectorAll('[data-sort]').forEach(b => b.addEventListener('click', () => {
  sort = b.dataset.sort; document.querySelectorAll('[data-sort]').forEach(x => x.classList.toggle('on', x===b)); render();
}));
render();
""".strip()

# ---------------------------------------------------------------- JS (Protein-pro-Mahlzeit)

MEAL_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const FOODS = __DATA__;
let items = [], target = 60;
function round1(x){ return Math.round(x*10)/10; }
function render(){
  const list = document.getElementById('mealitems');
  if(!items.length){
    list.innerHTML = '<div class="empty show">Noch nichts drin. Wähl oben ein Lebensmittel und gib die Menge an.</div>';
  } else {
    list.innerHTML = items.map((it,i) =>
      '<div class="prow"><div><div class="pname">'+E(it.n)+'</div><div class="pcat">'+it.g+' g</div></div>'+
      '<div class="u-row"><div class="pval">'+round1(it.p*it.g/100)+'<small> g</small></div>'+
      '<button class="rm" data-i="'+i+'" aria-label="Entfernen">×</button></div></div>').join('');
  }
  const tot = items.reduce((s,it) => s + it.p*it.g/100, 0);
  document.getElementById('mealbig').textContent = round1(tot) + ' g Protein';
  document.getElementById('mealpct').textContent = items.length ? ('deckt rund '+Math.round(tot/target*100)+' % von '+target+' g Tagesziel') : 'Tagesziel '+target+' g';
  document.querySelectorAll('.rm').forEach(b => b.addEventListener('click', () => { items.splice(+b.dataset.i,1); render(); }));
}
document.getElementById('addbtn').addEventListener('click', () => {
  const sel = document.getElementById('foodsel');
  const gi = document.getElementById('grams'), g = parseFloat(gi.value);
  if(!g || g <= 0 || g > 2000){ ferr(gi,'Bitte eine Menge zwischen 1 und 2000 Gramm eingeben.'); return; }
  ferr(gi,'');
  const f = FOODS.find(x => x.n === sel.value);
  if(f){ items.push({n: f.n, p: f.p, g: g}); render(); }
});
function ferr(inp,msg){let e=inp.parentNode.querySelector('.ferr');if(!e){e=document.createElement('p');e.className='ferr';e.setAttribute('role','alert');inp.parentNode.appendChild(e);}e.textContent=msg||'';e.hidden=!msg;inp.setAttribute('aria-invalid',msg?'true':'false');}
const ti = document.getElementById('target');
ti.addEventListener('input', () => { const v = parseFloat(ti.value); if(v > 0){ target = v; render(); } });
render();
""".strip()

# ---------------------------------------------------------------- JS (Schriftarten-Generator)

FONT_JS = r"""
const SCRIPT_EX={B:'ℬ',E:'ℰ',F:'ℱ',H:'ℋ',I:'ℐ',L:'ℒ',M:'ℳ',R:'ℛ',e:'ℯ',g:'ℊ',o:'ℴ'};
const FRAK_EX={C:'ℭ',H:'ℌ',I:'ℑ',R:'ℜ',Z:'ℨ'};
const DS_EX={C:'ℂ',H:'ℍ',N:'ℕ',P:'ℙ',Q:'ℚ',R:'ℝ',Z:'ℤ'};
const SMALLCAPS={a:'ᴀ',b:'ʙ',c:'ᴄ',d:'ᴅ',e:'ᴇ',f:'ꜰ',g:'ɢ',h:'ʜ',i:'ɪ',j:'ᴊ',k:'ᴋ',l:'ʟ',m:'ᴍ',n:'ɴ',o:'ᴏ',p:'ᴘ',q:'ǫ',r:'ʀ',s:'s',t:'ᴛ',u:'ᴜ',v:'ᴠ',w:'ᴡ',x:'x',y:'ʏ',z:'ᴢ'};
const FLIP={a:'ɐ',b:'q',c:'ɔ',d:'p',e:'ǝ',f:'ɟ',g:'ƃ',h:'ɥ',i:'ᴉ',j:'ɾ',k:'ʞ',l:'l',m:'ɯ',n:'u',o:'o',p:'d',q:'b',r:'ɹ',s:'s',t:'ʇ',u:'n',v:'ʌ',w:'ʍ',x:'x',y:'ʎ',z:'z',A:'∀',B:'B',C:'Ɔ',D:'D',E:'Ǝ',F:'Ⅎ',G:'פ',H:'H',I:'I',J:'ſ',K:'K',L:'˥',M:'W',N:'N',O:'O',P:'Ԁ',Q:'Q',R:'R',S:'S',T:'⊥',U:'∩',V:'Λ',W:'M',X:'X',Y:'⅄',Z:'Z','1':'Ɩ','2':'ᄅ','3':'Ɛ','4':'ㄣ','5':'ϛ','6':'9','7':'ㄥ','8':'8','9':'6','0':'0','.':'˙','?':'¿','!':'¡'};
function mapc(str,up,low,dig,ex){
  ex=ex||{}; let o='';
  for(const ch of str){
    if(ex[ch]){o+=ex[ch];continue;}
    const c=ch.codePointAt(0);
    if(c>=65&&c<=90)o+=String.fromCodePoint(up+(c-65));
    else if(c>=97&&c<=122)o+=String.fromCodePoint(low+(c-97));
    else if(dig&&c>=48&&c<=57)o+=String.fromCodePoint(dig+(c-48));
    else o+=ch;
  }
  return o;
}
function circled(str){let o='';for(const ch of str){const c=ch.codePointAt(0);
  if(c>=65&&c<=90)o+=String.fromCodePoint(0x24B6+(c-65));
  else if(c>=97&&c<=122)o+=String.fromCodePoint(0x24D0+(c-97));
  else if(c===48)o+='⓪';
  else if(c>=49&&c<=57)o+=String.fromCodePoint(0x2460+(c-49));
  else o+=ch;}return o;}
function fullwidth(str){let o='';for(const ch of str){const c=ch.codePointAt(0);
  if(c>=33&&c<=126)o+=String.fromCodePoint(0xFF01+(c-33));
  else if(c===32)o+='　';else o+=ch;}return o;}
function combine(str,mark){return [...str].map(c=>c+mark).join('');}
function smallcaps(str){return [...str].map(c=>SMALLCAPS[c.toLowerCase()]||c).join('');}
function flip(str){return [...str].map(c=>FLIP[c]||FLIP[c.toLowerCase()]||c).reverse().join('');}
const STYLES=[
  ['Fett', s=>mapc(s,0x1D5D4,0x1D5EE,0x1D7EC)],
  ['Kursiv', s=>mapc(s,0x1D608,0x1D622,null)],
  ['Fett kursiv', s=>mapc(s,0x1D63C,0x1D656,null)],
  ['Schreibschrift', s=>mapc(s,0x1D49C,0x1D4B6,null,SCRIPT_EX)],
  ['Schreibschrift fett', s=>mapc(s,0x1D4D0,0x1D4EA,null)],
  ['Serif fett', s=>mapc(s,0x1D400,0x1D41A,0x1D7CE)],
  ['Gotisch', s=>mapc(s,0x1D504,0x1D51E,null,FRAK_EX)],
  ['Gotisch fett', s=>mapc(s,0x1D56C,0x1D586,null)],
  ['Outline', s=>mapc(s,0x1D538,0x1D552,0x1D7D8,DS_EX)],
  ['Monospace', s=>mapc(s,0x1D670,0x1D68A,0x1D7F6)],
  ['Eingekreist', circled],
  ['Fullwidth', fullwidth],
  ['Kapitälchen', smallcaps],
  ['Durchgestrichen', s=>combine(s,'̶')],
  ['Unterstrichen', s=>combine(s,'̲')],
  ['Kopfüber', flip],
  ['Rückwärts', s=>[...s].reverse().join('')],
  ['Gesperrt', s=>[...s].join(' ')]
];
const DECO=['🌱','🌿','🥑','🍃','☘️','🍀','💚','♻️','🐮','🐷','🐔','🐝','✿','❀','✦','✧','⋆','♡','·','˖'];
const DIVIDERS=['˚₊‧ꓰ᠁ 🌱 ᠂ꓱ ‧₊˚','⋆｡˚ 🌿 ˚｡⋆','·｡°✦ 🌱 ✦°｡·','╰┈➤ 🌱','⊚ ˚˖ 🌿 ˖˚ ⊚','･:＊¨ 🌱 ¨＊:･'];
function copy(text){
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text);}
  else{const ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');}catch(e){}ta.remove();}
}
function flash(b){const o=b.textContent;b.textContent='Kopiert!';b.classList.add('done');setTimeout(()=>{b.textContent=o;b.classList.remove('done');},1200);}
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
function row(label,out){
  const r=el('div','fontrow'),box=el('div','u-grow');
  if(label)box.appendChild(el('span','flabel',label));
  box.appendChild(el('div','fout',out));
  const b=el('button','copybtn','Kopieren');b.type='button';
  b.addEventListener('click',()=>{copy(out);flash(b);});
  r.appendChild(box);r.appendChild(b);return r;
}
function render(){
  const t=document.getElementById('ftext').value || 'vegan';
  document.getElementById('fontlist').replaceChildren(...STYLES.map(([name,fn])=>row(name,fn(t))));
}
document.getElementById('ftext').addEventListener('input',render);
document.getElementById('decogrid').replaceChildren(...DECO.map(d=>{
  const b=el('button','decobtn',d);b.type='button';
  b.addEventListener('click',()=>{const ta=document.getElementById('ftext');ta.value+=d;render();ta.focus();});
  return b;
}));
document.getElementById('divlist').replaceChildren(...DIVIDERS.map(d=>row('',d)));
render();
""".strip()

# ---------------------------------------------------------------- JS (Bild freistellen, Modul)

BGR_JS = r"""
import * as Imgly from "https://cdn.jsdelivr.net/npm/@imgly/background-removal@1.5.8/+esm";
const removeBackground = Imgly.removeBackground || Imgly.default;
const BiRefNet = "onnx-community/BiRefNet_lite";
const $ = id => document.getElementById(id);
const drop=$('drop'), file=$('file'), statusEl=$('bgstatus'), barWrap=$('bgbarwrap'), bar=$('bgbar'),
      resultWrap=$('bgresult'), checker=$('checker'), img=$('bgimg'), dl=$('bgdl');
let cutoutUrl=null, cutoutImg=null, bg='transparent';
let tf=null, model=null, processor=null, hdReady=false, hdBroken=false;
function prog(p){ bar.style.width=Math.round(p*100)+'%'; }
function hdWanted(){ const el=document.getElementById('hd'); return el && el.checked && 'gpu' in navigator; }
function setBg(b){
  bg=b;
  document.querySelectorAll('.sw').forEach(s=>s.classList.toggle('on', s.dataset.bg===b));
  if(b==='transparent'){ checker.style.backgroundImage=''; checker.style.backgroundColor=''; }
  else { checker.style.backgroundImage='none'; checker.style.backgroundColor=b; }
  updateDownload();
}
function updateDownload(){
  if(!cutoutImg) return;
  if(bg==='transparent'){ dl.href=cutoutUrl; return; }
  const c=document.createElement('canvas'); c.width=cutoutImg.naturalWidth; c.height=cutoutImg.naturalHeight;
  const ctx=c.getContext('2d'); ctx.fillStyle=bg; ctx.fillRect(0,0,c.width,c.height); ctx.drawImage(cutoutImg,0,0);
  dl.href=c.toDataURL('image/png');
}
function show(url){
  if(cutoutUrl) URL.revokeObjectURL(cutoutUrl);
  cutoutUrl=url; img.src=url;
  cutoutImg=new Image(); cutoutImg.onload=()=>setBg('transparent'); cutoutImg.src=url;
  prog(1); barWrap.style.display='none'; resultWrap.style.display='block';
  statusEl.textContent='Fertig. Dein Bild ist die ganze Zeit auf deinem Gerät geblieben.';
}
async function ensureHd(){
  if(hdReady) return true;
  if(hdBroken || !('gpu' in navigator)) return false;
  try{
    tf = tf || await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.1/+esm");
    tf.env.allowLocalModels=false;
    model = await tf.AutoModel.from_pretrained(BiRefNet, { dtype:'fp16', device:'webgpu' });
    processor = await tf.AutoProcessor.from_pretrained(BiRefNet);
    hdReady=true; return true;
  }catch(e){ console.warn('HD-Modell nicht verfügbar', e); hdBroken=true; return false; }
}
async function runHd(f){
  const u=URL.createObjectURL(f); const image=await tf.RawImage.fromURL(u); URL.revokeObjectURL(u);
  const inputs=await processor(image);
  const outputs=await model({ input_image: inputs.pixel_values });
  let m=outputs[Object.keys(outputs)[0]];
  const d=m.data; let mx=-Infinity,mn=Infinity; for(let i=0;i<d.length;i++){const v=d[i]; if(v>mx)mx=v; if(v<mn)mn=v;}
  if(mx>1.01||mn<-0.01) m=m.sigmoid();
  const mask=await tf.RawImage.fromTensor(m[0].mul(255).to('uint8')).resize(image.width,image.height);
  const c=document.createElement('canvas'); c.width=image.width; c.height=image.height;
  const ctx=c.getContext('2d'); ctx.drawImage(image.toCanvas(),0,0);
  const id=ctx.getImageData(0,0,c.width,c.height); const md=mask.data;
  for(let i=0;i<md.length;i++){ id.data[i*4+3]=md[i]; }
  ctx.putImageData(id,0,0);
  return await new Promise(res=>c.toBlob(b=>res(URL.createObjectURL(b)),'image/png'));
}
async function handle(f){
  if(!f || !f.type.startsWith('image/')){ statusEl.textContent='Bitte wähl eine Bilddatei, zum Beispiel JPG oder PNG.'; return; }
  resultWrap.style.display='none'; barWrap.style.display='block'; prog(0.05);
  try{
    if(hdWanted() && await ensureHd()){
      statusEl.textContent='HD-Modell stellt frei, das trennt Motiv und Hintergrund besonders sauber.';
      prog(0.55);
      try{ show(await runHd(f)); return; }
      catch(e){ console.warn('HD fehlgeschlagen, nutze Standard', e); hdBroken=true; }
    }
    statusEl.textContent='Hintergrund wird entfernt. Beim ersten Mal lädt einmalig das Modell, das dauert einen Moment.';
    const blob=await removeBackground(f,{ model:'isnet', output:{format:'image/png'}, progress:(k,c,t)=>{ if(t) prog(Math.min(0.99,c/t)); } });
    show(URL.createObjectURL(blob));
  }catch(e){
    console.error(e); barWrap.style.display='none';
    statusEl.textContent='Das hat leider nicht geklappt. Versuch ein anderes Bild oder lad die Seite neu.';
  }
}
file.addEventListener('change', e=>{ if(e.target.files[0]) handle(e.target.files[0]); });
drop.addEventListener('click', e=>{ if(e.target.id!=='hd') file.click(); });
['dragover','dragenter'].forEach(ev=>drop.addEventListener(ev, e=>{ e.preventDefault(); drop.classList.add('over'); }));
drop.addEventListener('dragleave', e=>{ e.preventDefault(); drop.classList.remove('over'); });
drop.addEventListener('drop', e=>{ e.preventDefault(); drop.classList.remove('over'); const f=e.dataTransfer.files[0]; if(f) handle(f); });
document.querySelectorAll('.sw').forEach(s=>s.addEventListener('click', ()=> setBg(s.dataset.bg)));
""".strip()

# ---------------------------------------------------------------- JS (Hashtag-Helfer)

HASH_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const T = __DATA__;
let topic = T[0].key, lang = 'mix', selected = new Set();
function current(){ return T.find(x => x.key === topic); }
function visibleTags(){ return current().tags.filter(t => lang === 'mix' || t.lang === lang); }
function selectAllVisible(){ selected = new Set(visibleTags().map(t => t.t)); }
function copyText(text){
  if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(text); }
  else { const ta=document.createElement('textarea'); ta.value=text; document.body.appendChild(ta); ta.select(); try{document.execCommand('copy');}catch(e){} ta.remove(); }
}
function updateBtn(){
  const n = visibleTags().filter(t => selected.has(t.t)).length;
  const b = document.getElementById('hcopy');
  if(!b.classList.contains('done')) b.textContent = 'Auswahl kopieren (' + n + ')';
}
function render(){
  document.querySelectorAll('[data-topic]').forEach(b => b.classList.toggle('active', b.dataset.topic === topic));
  document.querySelectorAll('[data-lang]').forEach(b => b.classList.toggle('on', b.dataset.lang === lang));
  document.getElementById('htags').innerHTML = visibleTags().map(t =>
    '<button class="htag' + (selected.has(t.t) ? ' sel' : '') + '" data-t="' + encodeURIComponent(t.t) + '">#' + E(t.t) + '</button>').join('');
  document.querySelectorAll('.htag').forEach(b => b.onclick = () => {
    const t = decodeURIComponent(b.dataset.t);
    if(selected.has(t)) selected.delete(t); else selected.add(t);
    render();
  });
  updateBtn();
}
document.querySelectorAll('[data-topic]').forEach(b => b.addEventListener('click', () => { topic = b.dataset.topic; selectAllVisible(); render(); }));
document.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => { lang = b.dataset.lang; selectAllVisible(); render(); }));
document.getElementById('hcopy').addEventListener('click', () => {
  const tags = visibleTags().filter(t => selected.has(t.t)).map(t => '#' + t.t);
  if(!tags.length) return;
  copyText(tags.join(' '));
  const b = document.getElementById('hcopy');
  b.textContent = 'Kopiert!'; b.classList.add('done');
  setTimeout(() => { b.classList.remove('done'); updateBtn(); }, 1300);
});
selectAllVisible(); render();
""".strip()

# ---------------------------------------------------------------- JS (Veganizer)

VEG_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const ARGS = __ARGS__, QUIZ = __QUIZ__;
const MAIN = "https://this-is-vegan.com";
const norm = s => s.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
function findArg(q){
  q = norm(q); if(!q) return null;
  return ARGS.find(a => norm(a.title) === q)
    || ARGS.find(a => a.aka.some(k => norm(k) === q))
    || ARGS.find(a => norm(a.title).includes(q) || a.aka.some(k => norm(k).includes(q))) || null;
}
function shareText(a){ return '„' + a.title + '“\n\n' + a.konter + '\n\nWenn du mehr wissen willst, schau auf this-is-vegan.com vorbei 🌱'; }
function linksHtml(a){
  if(!a.links || !a.links.length) return '';
  return '<div class="klinks">' + a.links.map(l =>
    '<a href="'+E(l[1])+'"'+(l[1].indexOf('http')===0?' target="_blank" rel="noopener"':'')+'>'+E(l[0])+' →</a>').join('') + '</div>';
}
function konterCard(a){
  const t = encodeURIComponent(shareText(a));
  return '<div class="kcard"><div class="ktitle">„'+E(a.title)+'“</div>'+
    '<div class="kkonter">'+E(a.konter)+'</div>'+
    '<div class="kfakt"><b>Der Fakt dahinter:</b> '+E(a.fakt)+(a.quelle?'<span class="kq">'+E(a.quelle)+'</span>':'')+(a.studie?'<a class="kstudie" href="'+E(a.studie[1])+'" target="_blank" rel="noopener">Quelle: '+E(a.studie[0])+' →</a>':'')+'</div>'+
    linksHtml(a)+
    '<div class="sharebar">'+
      '<a class="sharebtn" target="_blank" rel="noopener" href="https://wa.me/?text='+t+'">Per WhatsApp</a>'+
      '<a class="sharebtn" href="mailto:?subject='+encodeURIComponent('Kurz dazu')+'&body='+t+'">Per Mail</a>'+
      '<button class="sharebtn cp" data-t="'+t+'">Kopieren</button>'+
    '</div>'+
    '<div class="ctaline">Wenn du mehr wissen willst, schau auf <a href="'+MAIN+'/" target="_blank" rel="noopener">this-is-vegan.com</a> vorbei.</div>'+
  '</div>';
}
function wireCopy(scope){
  scope.querySelectorAll('.cp[data-t]').forEach(b => b.onclick = () => {
    const text = decodeURIComponent(b.dataset.t);
    if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text);
    else { const ta=document.createElement('textarea'); ta.value=text; document.body.appendChild(ta); ta.select(); try{document.execCommand('copy');}catch(e){} ta.remove(); }
    const o=b.textContent; b.textContent='Kopiert!'; b.classList.add('done');
    setTimeout(()=>{ b.textContent=o; b.classList.remove('done'); }, 1300);
  });
}
function searchKonter(){
  const v = document.getElementById('vq').value;
  const r = document.getElementById('kresult');
  if(!v.trim()){ r.innerHTML=''; return; }
  const a = findArg(v);
  if(a) document.dispatchEvent(new CustomEvent("tiv:used"));
  r.innerHTML = a ? konterCard(a) : '<div class="miss"><h3>Dazu habe ich noch keinen fertigen Konter</h3><p>Versuch ein Stichwort wie Protein, Löwen, Soja, B12 oder Bio-Fleisch.</p></div>';
  wireCopy(r);
}
const vq = document.getElementById('vq');
if(vq){
  vq.addEventListener('keydown', e => { if(e.key==='Enter') searchKonter(); });
  vq.addEventListener('input', e => { if(e.target.value.trim().length>=2) searchKonter(); else document.getElementById('kresult').innerHTML=''; });
  const go=document.getElementById('vgo'); if(go) go.addEventListener('click', searchKonter);
  document.querySelectorAll('.chip').forEach(c => c.addEventListener('click', () => {
    vq.value=c.dataset.c; searchKonter();
    document.getElementById('kresult').scrollIntoView({behavior:'smooth', block:'center'});
  }));
}
// Quiz
let qi=0, score=0, answered=false;
function renderQuiz(){
  const q=QUIZ[qi]; answered=false;
  document.getElementById('quizbox').innerHTML =
    '<div class="qprog">Frage '+(qi+1)+' von '+QUIZ.length+' · '+score+' richtig</div>'+
    '<div class="qfrage">'+E(q.frage)+'</div>'+
    '<div class="qopts">'+q.options.map((o,i)=>'<button class="qopt" data-i="'+i+'">'+E(o.t)+'</button>').join('')+'</div>'+
    '<div class="qfb" id="qfb"></div><div id="qnext"></div>';
  document.querySelectorAll('.qopt').forEach(b=>b.onclick=()=>answerQ(+b.dataset.i));
}
function answerQ(i){
  if(answered) return; answered=true;
  const q=QUIZ[qi], o=q.options[i];
  document.querySelectorAll('.qopt').forEach((b,j)=>{ b.disabled=true; b.classList.add(q.options[j].ok?'good':(j===i?'bad':'dim')); });
  if(o.ok) score++;
  document.getElementById('qfb').innerHTML='<b>'+(o.ok?'Stark. ':'Geht besser. ')+'</b>'+E(o.fb);
  const last = qi>=QUIZ.length-1;
  document.getElementById('qnext').innerHTML = last
    ? '<div class="qdone">Durch! '+score+' von '+QUIZ.length+' richtig.<button class="btn" id="qn">Nochmal üben</button></div>'
    : '<button class="btn" id="qn">Nächste Frage →</button>';
  document.getElementById('qn').onclick=()=>{ if(last){qi=0;score=0;} else qi++; renderQuiz(); };
}
function showTab(t){
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('on', b.dataset.tab===t));
  document.getElementById('tab-konter').style.display = t==='konter' ? 'block':'none';
  document.getElementById('tab-quiz').style.display = t==='quiz' ? 'block':'none';
  if(t==='quiz' && !document.querySelector('#quizbox .qopt')) renderQuiz();
}
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click', ()=>showTab(b.dataset.tab)));
""".strip()

# ---------------------------------------------------------------- page shell


OG_MAP = {
    "/": "hub",
    "/e-nummern/": "e-nummern",
    "/vegan-ersetzen/": "vegan-ersetzen",
    "/naehrstoffrechner/": "naehrstoffrechner",
    "/ist-das-vegan/": "ist-das-vegan",
    "/impact-rechner/": "impact-rechner",
    "/saisonkalender/": "saisonkalender",
    "/pflanzendrink-vergleich/": "pflanzendrink-vergleich",
    "/protein-tabelle/": "protein-tabelle",
    "/co2-fussabdruck/": "co2-fussabdruck",
    "/protein-pro-mahlzeit/": "protein-pro-mahlzeit",
    "/veganizer/": "veganizer",
    "/creator/": "creator",
    "/creator/schriftarten/": "schriftarten",
    "/creator/bild-freistellen/": "bild-freistellen",
    "/creator/hashtags/": "hashtags",
    "/vegan-auf-reisen/": "vegan-auf-reisen",
    "/versteckte-zutaten/": "versteckte-zutaten",
    "/vegane-materialien/": "vegane-materialien",
    "/getraenke-vegan/": "getraenke-vegan",
    "/vegane-einkaufsliste/": "vegane-einkaufsliste",
    "/vegan-vokabeln/": "vegan-vokabeln",
    "/weihnachtsbrief/": "weihnachtsbrief",
}


TOOLS = {
    "hub": ("/", "Alle Tools", "Die ganze Sammlung"),
    "e-nummern": ("/e-nummern/", "E-Nummern-Checker", "Ist der Zusatzstoff vegan?"),
    "vegan-ersetzen": ("/vegan-ersetzen/", "Vegan-Ersatz-Finder", "Die beste Alternative"),
    "naehrstoffrechner": ("/naehrstoffrechner/", "Nährstoff-Rechner", "B12, Jod, Eisen & Co."),
    "ist-das-vegan": ("/ist-das-vegan/", "Ist das vegan?", "Der Lebensmittel-Check"),
    "impact-rechner": ("/impact-rechner/", "Impact-Rechner", "Was deine Ernährung bewegt"),
    "saisonkalender": ("/saisonkalender/", "Saisonkalender", "Was gerade Saison hat"),
    "pflanzendrink-vergleich": ("/pflanzendrink-vergleich/", "Pflanzendrink-Vergleich", "Hafer, Soja, Mandel & Co."),
    "protein-tabelle": ("/protein-tabelle/", "Protein-Tabelle", "Eiweiß pro 100 g"),
    "co2-fussabdruck": ("/co2-fussabdruck/", "CO2-Fußabdruck", "Klimabilanz im Vergleich"),
    "protein-pro-mahlzeit": ("/protein-pro-mahlzeit/", "Protein pro Mahlzeit", "Eiweiß summieren"),
    "veganizer": ("/veganizer/", "Veganizer", "Konter auf Anti-Vegan-Sprüche"),
    "vegan-auf-reisen": ("/vegan-auf-reisen/", "Vegan auf Reisen", "Sätze in 12 Sprachen"),
    "versteckte-zutaten": ("/versteckte-zutaten/", "Versteckte Zutaten", "Tierisches enttarnen"),
    "vegane-materialien": ("/vegane-materialien/", "Vegane Materialien", "Leder, Wolle & Alternativen"),
    "getraenke-vegan": ("/getraenke-vegan/", "Ist mein Getränk vegan?", "Wein, Bier & Co."),
    "vegane-einkaufsliste": ("/vegane-einkaufsliste/", "Vegane Einkaufsliste", "Starter-Küche zum Abhaken"),
    "vegan-vokabeln": ("/vegan-vokabeln/", "Vegan-Vokabeln", "Begriffe in 12 Sprachen"),
    "creator": ("/creator/", "Creator-Tools", "Für deinen veganen Account"),
    "schriftarten": ("/creator/schriftarten/", "Schriftarten-Generator", "Text in 18 Stilen"),
    "bild-freistellen": ("/creator/bild-freistellen/", "Bild freistellen", "Hintergrund entfernen"),
    "hashtags": ("/creator/hashtags/", "Hashtag-Helfer", "Vegane Hashtag-Sets"),
    "weihnachtsbrief": ("/weihnachtsbrief/", "Weihnachtsbrief", "Post vom Festtagsbraten"),
}
RELATED = {
    "hub": ["ist-das-vegan", "naehrstoffrechner", "veganizer"],
    "e-nummern": ["ist-das-vegan", "versteckte-zutaten", "getraenke-vegan"],
    "vegan-ersetzen": ["ist-das-vegan", "vegane-einkaufsliste", "protein-tabelle"],
    "naehrstoffrechner": ["protein-tabelle", "protein-pro-mahlzeit", "vegane-einkaufsliste"],
    "ist-das-vegan": ["e-nummern", "versteckte-zutaten", "getraenke-vegan"],
    "impact-rechner": ["co2-fussabdruck", "ist-das-vegan", "veganizer"],
    "saisonkalender": ["ist-das-vegan", "vegane-einkaufsliste", "protein-tabelle"],
    "pflanzendrink-vergleich": ["vegan-ersetzen", "protein-tabelle", "ist-das-vegan"],
    "protein-tabelle": ["protein-pro-mahlzeit", "naehrstoffrechner", "vegane-einkaufsliste"],
    "co2-fussabdruck": ["impact-rechner", "ist-das-vegan", "saisonkalender"],
    "protein-pro-mahlzeit": ["protein-tabelle", "naehrstoffrechner", "vegane-einkaufsliste"],
    "veganizer": ["vegan-vokabeln", "versteckte-zutaten", "impact-rechner"],
    "vegan-auf-reisen": ["vegan-vokabeln", "getraenke-vegan", "ist-das-vegan"],
    "versteckte-zutaten": ["ist-das-vegan", "e-nummern", "getraenke-vegan"],
    "vegane-materialien": ["versteckte-zutaten", "veganizer", "ist-das-vegan"],
    "getraenke-vegan": ["ist-das-vegan", "versteckte-zutaten", "e-nummern"],
    "vegane-einkaufsliste": ["vegan-ersetzen", "protein-tabelle", "naehrstoffrechner"],
    "vegan-vokabeln": ["vegan-auf-reisen", "veganizer", "versteckte-zutaten"],
    "creator": ["schriftarten", "bild-freistellen", "hashtags"],
    "schriftarten": ["hashtags", "bild-freistellen", "veganizer"],
    "bild-freistellen": ["schriftarten", "hashtags", "creator"],
    "hashtags": ["schriftarten", "bild-freistellen", "creator"],
    "weihnachtsbrief": ["veganizer", "vegan-ersetzen", "vegane-einkaufsliste"],
}
# Echte Magazin-Artikel (per WP-API geprüft): key -> (kicker, title, pfad, thumb-slug)
ART_POOL = {
    "protein": ("Ernährung", "Vegane Proteinquellen: die 50 besten Lebensmittel", "/vegane-proteinquellen-liste-2026/", "protein-tabelle"),
    "b12": ("Nährstoffe", "Vitamin B12 vegan: was die Studienlage wirklich sagt", "/vitamin-b12-vegan-2026/", "naehrstoffrechner"),
    "reisen": ("Reisen", "Vegan auf Reisen 2026: der ehrliche Praxis-Guide", "/vegan-auf-reisen-2026/", "vegan-auf-reisen"),
    "start": ("Einstieg", "Vegan starten: der komplette 30-Tage-Plan", "/vegan-starten-30-tage-plan/", "vegane-einkaufsliste"),
    "markt": ("Trend", "Pflanzlich kaufen liegt im Trend", "/plantbased-markt-deutschland/", "hub"),
    "brunch": ("Genuss", "Veganer Brunch 2026: was du wirklich kaufst", "/veganer-brunch-pfingsten-2026/", "ist-das-vegan"),
    "grillen": ("Küche", "Vegan grillen: was wirklich funktioniert", "/vegan-grillen/", "ist-das-vegan"),
    "bali": ("Tierschutz", "Mission Bali: Femke Den Haas’ Kampf für den Tierschutz", "/femke-den-haas-interview-bali-tierschutz-vegan/", "veganizer"),
    "rumaenien": ("Tierschutz", "Nathan Goldblat über den Tierschutz in Rumänien", "/nathan-goldblat-interview-hunde-mafia-rumaenien-tierschutz/", "veganizer"),
    "schlacht": ("Hintergrund", "Schlachthofprozess: was das Urteil bedeutet", "/schlachthofprozess-urteil-olg-oldenburg/", "impact-rechner"),
}
ART_MAP = {
    "vegan-ersetzen": ["protein", "grillen"], "naehrstoffrechner": ["b12", "protein"],
    "impact-rechner": ["schlacht", "markt"], "saisonkalender": ["grillen", "markt"],
    "pflanzendrink-vergleich": ["markt", "brunch"], "protein-tabelle": ["protein", "b12"],
    "co2-fussabdruck": ["markt", "schlacht"], "protein-pro-mahlzeit": ["protein", "b12"],
    "veganizer": ["bali", "rumaenien"], "vegan-auf-reisen": ["reisen", "start"],
    "versteckte-zutaten": ["markt", "start"], "vegane-materialien": ["bali", "rumaenien"],
    "getraenke-vegan": ["brunch", "markt"], "vegane-einkaufsliste": ["start", "protein"],
    "vegan-vokabeln": ["reisen", "bali"], "e-nummern": ["markt", "start"],
    "ist-das-vegan": ["markt", "start"],
}


def page_extras(slug):
    """Verwandte Tools und Magazin-Artikel als Textzeilen mit Haarlinie (keine Illustrationen)."""
    rel = [r for r in RELATED.get(slug, []) if r in TOOLS]
    rel_cards = "".join(
        f'<a class="reltool" href="{url(TOOLS[r][0])}"><b>{esc(TOOLS[r][1])}</b><small>{esc(TOOLS[r][2])}</small></a>'
        for r in rel
    )
    arts = [ART_POOL[k] for k in ART_MAP.get(slug, ["markt", "start"]) if k in ART_POOL]
    art_cards = "".join(
        f'<a class="artcard" href="{MAIN_SITE}{a[2]}"><span class="kk">{esc(a[0])}</span><h3>{esc(a[1])}</h3></a>'
        for a in arts
    )
    out = ""
    if rel_cards:
        out += f'\n<section class="section"><h2>Diese Tools passen dazu</h2><div class="reltools">{rel_cards}</div></section>\n'
    if art_cards:
        out += f'<section class="section"><h2>Aus dem Magazin</h2><div class="arts">{art_cards}</div></section>\n'
    return out


# ---------------------------------------------------------------- Newsletter-Popup
# Gleiches Mailchimp-Formular wie das Overlay auf this-is-vegan.com/links/ (Liste 4752d525fc,
# Double-Opt-in, Pflicht-Checkbox). Erscheint beim ersten Seitenaufruf und danach bei jedem
# 20. Aufruf (Zähler im localStorage), nach einer Anmeldung auf dem Gerät gar nicht mehr.
NL_ACTION = "https://this-is-vegan.us19.list-manage.com/subscribe/post?u=2fbdb8085d9fdad303c73a1a0&id=4752d525fc&v_id=5302&f_id=002aa5e6f0"
NL_HONEYPOT = "b_2fbdb8085d9fdad303c73a1a0_4752d525fc"
NL_PRIVACY = "https://this-is-vegan.com/dateschutzerklaerung/"
NL_EVERY = 20
# Gleiche Accounts wie auf der Link-in-Bio-Seite, Icons aus dem Icon-Set der Seite (ICON_SPRITE)
NL_SOCIALS = [
    ("instagram", "Instagram", "https://www.instagram.com/thisisvegan.magazin/"),
    ("tiktok", "TikTok", "https://www.tiktok.com/@this_is_vegan"),
    ("youtube", "YouTube", "https://www.youtube.com/@thisisvegan"),
    ("spotify", "Spotify", "https://open.spotify.com/show/2FWDkL5SfNG9aeF9CvCpmU"),
    ("applepodcasts", "Apple Podcasts", "https://podcasts.apple.com/de/podcast/plantbased-podcast-by-this-is-vegan/id1621084378"),
    ("threads", "Threads", "https://www.threads.com/@thisisvegan.magazin"),
    ("pinterest", "Pinterest", "https://www.pinterest.de/this_is_vegan_official/"),
    ("twitch", "Twitch", "https://www.twitch.tv/thisisvgn"),
]

NL_CSS = """
.nlscrim{position:fixed;inset:0;z-index:1390;background:rgba(11,38,36,.5);opacity:0;transition:opacity .3s var(--ease)}
.nlsheet{position:fixed;z-index:1391;left:0;right:0;bottom:0;max-width:640px;max-height:92vh;overflow-y:auto;margin:0 auto;background:var(--ink);color:var(--light);border-radius:var(--r) var(--r) 0 0;padding:26px 22px calc(22px + env(safe-area-inset-bottom));transform:translateY(102%);transition:transform .42s var(--ease);text-align:left}
.nlscrim.open{opacity:1}
.nlsheet.open{transform:none}
.nlsheet h2{color:#fff;margin:0 0 8px;padding-right:52px;font-size:var(--d-m);max-width:22ch}
.nlsheet .nlsub{margin:0 0 16px;font-size:var(--t-s);line-height:1.5;color:var(--light);max-width:46ch}
.nlform{display:flex;gap:8px;flex-wrap:wrap}
.nlform input[type=email]{flex:1 1 200px;min-width:0;min-height:46px;font-size:var(--t-m);padding:10px 14px;border-radius:var(--r);border:1px solid var(--ink);background:#fff;color:var(--ink)}
.nlform input[type=email]::placeholder{color:var(--mute);opacity:1}
.nlform input[type=email]:focus-visible{outline:2px solid var(--yellow);outline-offset:2px}
.nlform button{flex:0 0 auto;min-height:46px;font:600 var(--t-s)/1 var(--text);letter-spacing:0;cursor:pointer;padding:12px 20px;border-radius:var(--r);border:1px solid var(--ink);background:var(--ink);color:var(--paper);transition:background .18s var(--ease),color .18s var(--ease)}
.nlform button:hover{background:var(--teal);border-color:var(--teal);color:#fff}
.nlsheet .nlform button{background:var(--light);border-color:var(--light);color:var(--ink)}
.nlsheet .nlform button:hover{background:#fff;border-color:#fff;color:var(--ink)}
.nlconsent{flex:1 1 100%;display:flex;gap:8px;align-items:flex-start;cursor:pointer;font-size:var(--t-xs);line-height:1.5;color:var(--ink-2);padding:6px 0}
.nlconsent input{flex:none;width:20px;height:20px;margin:0;cursor:pointer;accent-color:var(--ink)}
.nlconsent a{color:inherit}
.nlsheet .nlconsent{color:var(--light)}
.nlsheet .nlconsent input{accent-color:var(--yellow)}
.nllegal{margin:12px 0 0;font-size:var(--t-xs);line-height:1.5;color:var(--mute)}
.nlsheet .nllegal{color:rgba(243,235,227,.8)}
.nlx{position:absolute;top:10px;right:10px;width:44px;height:44px;border-radius:var(--r);display:grid;place-items:center;cursor:pointer;border:1px solid rgba(243,235,227,.3);color:var(--light);font-size:var(--t-l);line-height:1}
.nlx:hover{background:rgba(243,235,227,.12)}
.nlhp{position:absolute;left:-5000px}
.nlsr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.nlthanks{display:none;margin:0;font-size:var(--t-m)}
.nlsheet.done .nlform,.nlsheet.done .nllegal,.nlsheet.done .nlsub{display:none}
.nlsheet.done .nlthanks{display:block}
.nlfollow{margin-top:16px;padding-top:16px;border-top:1px solid rgba(243,235,227,.2)}
.nlflabel{display:block;font:700 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:rgba(243,235,227,.8);margin-bottom:8px}
.nlicons{display:flex;flex-wrap:wrap;gap:4px}
.nlicons a{width:44px;height:44px;border-radius:var(--r);display:grid;place-items:center;color:var(--light);border:1px solid rgba(243,235,227,.22)}
.nlicons a:hover{background:rgba(243,235,227,.12)}
.nlicons svg{width:18px;height:18px}
"""

NL_JS = """(function(){
var s=document.getElementById('nlsheet'),sc=document.getElementById('nlscrim');if(!s)return;
var K='tiv_tools_nl_views',D='tiv_tools_nl_done',n;
try{if(localStorage.getItem(D)==='1')return;n=(parseInt(localStorage.getItem(K),10)||0)+1;localStorage.setItem(K,String(n));}catch(e){return;}
if((n-1)%__EVERY__!==0)return;
var last=null;
function open(){last=document.activeElement;s.hidden=false;sc.hidden=false;requestAnimationFrame(function(){s.classList.add('open');sc.classList.add('open');var f=document.getElementById('nlsheet-mail');if(f&&window.matchMedia('(min-width:768px)').matches)f.focus();});}
function close(){s.classList.remove('open');sc.classList.remove('open');setTimeout(function(){s.hidden=true;sc.hidden=true;},420);if(last&&last.focus)last.focus();}
document.getElementById('nlsheet-x').addEventListener('click',close);
sc.addEventListener('click',close);
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!s.hidden)close();});
s.addEventListener('keydown',function(e){if(e.key!=='Tab')return;var f=s.querySelectorAll('button, input:not([tabindex="-1"]), a[href]');if(!f.length)return;var a=f[0],b=f[f.length-1];if(e.shiftKey&&document.activeElement===a){e.preventDefault();b.focus();}else if(!e.shiftKey&&document.activeElement===b){e.preventDefault();a.focus();}});
document.getElementById('nlsheet-form').addEventListener('submit',function(){try{localStorage.setItem(D,'1');}catch(e){}s.classList.add('done');setTimeout(close,3200);});
var go=false;function trig(){if(go)return;go=true;removeEventListener('scroll',onS);open();}function onS(){if(scrollY+innerHeight>=document.documentElement.scrollHeight*0.6)trig();}addEventListener('scroll',onS,{passive:true});setTimeout(function(){var a=document.activeElement;if(a&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))return;trig();},45000);
})();"""

_NL_CACHE = {}


def nl_popup():
    if "html" not in _NL_CACHE:
        icons = [
            f'<a href="{href}" target="_blank" rel="noopener" aria-label="{label}">{icon(key)}</a>'
            for key, label, href in NL_SOCIALS
        ]
        _NL_CACHE["html"] = (
            '<div class="nlscrim" id="nlscrim" hidden></div>\n'
            '<aside class="nlsheet" id="nlsheet" hidden role="dialog" aria-modal="true" aria-labelledby="nlsheet-h">\n'
            '  <button class="nlx" type="button" id="nlsheet-x" aria-label="Schließen">&times;</button>\n'
            '  <h2 id="nlsheet-h">Einmal pro Woche das Beste aus dem Magazin</h2>\n'
            '  <p class="nlsub">Rezepte, Recherchen und Deals. Kostenlos.</p>\n'
            f'  <form class="nlform" action="{esc(NL_ACTION)}" method="post" target="_blank" id="nlsheet-form">\n'
            '    <label class="nlsr" for="nlsheet-mail">E-Mail-Adresse</label>\n'
            '    <input type="email" name="EMAIL" id="nlsheet-mail" placeholder="deine@email.de" required autocomplete="email" inputmode="email">\n'
            f'    <div class="nlhp" aria-hidden="true"><input type="text" name="{NL_HONEYPOT}" tabindex="-1" value="" autocomplete="off"></div>\n'
            '    <button type="submit" name="subscribe">Rein da</button>\n'
            '    <label class="nlconsent" for="nlsheet-ok"><input type="checkbox" name="consent" id="nlsheet-ok" value="1" required>'
            '<span>Ja, schickt mir den Newsletter mit Artikeln, Rezepten und Angeboten von uns und unseren Partnern. '
            f'Die <a href="{NL_PRIVACY}" target="_blank" rel="noopener">Datenschutzerklärung</a> habe ich gelesen, abmelden kann ich mich jederzeit.</span></label>\n'
            '  </form>\n'
            '  <p class="nllegal">Versand über Mailchimp (Intuit Inc., USA). Du bekommst zuerst eine Mail mit Bestätigungslink, eingetragen bist du erst danach.</p>\n'
            '  <p class="nlthanks">Fast geschafft. Bestätige die Anmeldung im Postfach, dann bist du dabei.</p>\n'
            '  <div class="nlfollow"><span class="nlflabel">Oder folg uns</span>\n'
            '    <div class="nlicons">' + "".join(icons) + '</div></div>\n'
            '</aside>'
        )
    return _NL_CACHE["html"]

# ---------------------------------------------------------------- Einschübe zwischen den Inhalten
# Ersatz für Google AdSense: selbst gehostete Awin-Banner (Nutri+, KoRo, Velivery), Newsletter-Boxen
# mit Eintragfeld und Hinweise auf die Community Deals, abwechselnd zwischen den Abschnitten.
# Bilder liegen in partner-ads/ (Kopien der Banner aus der WP-Mediathek, siehe Ad Engine #112),
# geklickt wird über Awin cread.php. Beim Seitenaufruf gehen keine Requests an Awin.
AWIN_PUB = "582755"
AFF_BRANDS = ["Nutri+", "KoRo", "Velivery"]
AFF_BANNERS = [
    # (Marke, Awin v, Awin q, Creative s, Datei, Breite, Höhe, Alt-Text)
    ("Nutri+", "31617", "440556", "3524971", "awin-31617-3524971.jpg", 300, 250, "Nutri+: vegane Supplemente und Proteine"),
    ("Nutri+", "31617", "440556", "3524980", "awin-31617-3524980.jpg", 300, 250, "Nutri+: vegane Supplemente und Proteine"),
    ("Nutri+", "31617", "440556", "3525001", "awin-31617-3525001.jpg", 300, 250, "Nutri+: vegane Supplemente und Proteine"),
    ("Nutri+", "31617", "440556", "3525004", "awin-31617-3525004.jpg", 300, 250, "Nutri+: vegane Supplemente und Proteine"),
    ("Nutri+", "31617", "440556", "3525006", "awin-31617-3525006.jpg", 300, 250, "Nutri+: vegane Supplemente und Proteine"),
    ("KoRo", "107808", "504638", "3839508", "awin-107808-3839508.png", 300, 250, "KoRo: Lebensmittel in Großpackungen"),
    ("Velivery", "15953", "0", "3300217", "awin-15953-3300217.gif", 250, 250, "Velivery: veganer Onlinesupermarkt"),
    ("Velivery", "15953", "0", "3300235", "awin-15953-3300235.gif", 250, 250, "Velivery: veganer Onlinesupermarkt"),
    ("Velivery", "15953", "0", "3300271", "awin-15953-3300271.gif", 250, 250, "Velivery: veganer Onlinesupermarkt"),
]
DEALS_URL = MAIN_SITE + "/community-deals/"
UNIT_TYPES = ["banner", "newsletter", "banner", "deals"]
UNIT_MAX = 3

UNIT_CSS = """
.affad,.nlbox,.dealbox{margin:48px 0;max-width:760px}
.affad-l{display:block;font:600 var(--t-cap-s)/1.3 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute);margin-bottom:8px}
.affad a{display:inline-block;line-height:0;border:1px solid var(--line)}
.affad img{display:block;max-width:100%;height:auto}
.nlbox{position:relative;display:block;background:var(--light);color:var(--ink);border-radius:var(--r);padding:32px 28px 22px;text-align:left}
.nlbox-k{position:absolute;top:-12px;right:22px;display:inline-block;background:var(--yellow);color:var(--ink);font:700 var(--t-cap)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;padding:7px 10px 6px;border-radius:2px;transform:rotate(-2deg)}
.nlbox-h{font:800 var(--d-m)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d2);word-spacing:var(--ws-d2);color:var(--ink);margin:0 0 8px}
.nlbox .nlsub{margin:0 0 16px;font-size:var(--t-s);line-height:1.5;color:var(--ink-2)}
.nlbox.done .nlform,.nlbox.done .nllegal,.nlbox.done .nlsub{display:none}
.nlbox.done .nlthanks{display:block}
.dealbox{display:flex;align-items:center;gap:16px;padding:18px 0;border-top:1px solid var(--ink);border-bottom:1px solid var(--line-strong);text-decoration:none;color:var(--ink)}
.dealbox-i{flex:none;width:44px;height:44px;display:grid;place-items:center;color:var(--ink)}
.dealbox-b{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px}
.dealbox-k{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute)}
.dealbox-t{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:"opsz" 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3)}
.dealbox-s{font-size:var(--t-s);color:var(--ink-2);line-height:1.5}
.dealbox-c{flex:none;display:inline-flex;align-items:center;min-height:44px;font:600 var(--t-s)/1 var(--text);border:1px solid var(--ink);border-radius:var(--r);padding:12px 16px;white-space:nowrap}
.dealbox:hover .dealbox-c{background:var(--ink);color:var(--paper)}
@media (max-width:599px){.dealbox{flex-wrap:wrap}.dealbox-i{display:none}.dealbox-c{width:100%;justify-content:center}.nlbox{padding:30px 18px 18px}}
"""


def _unit_banner(k, h):
    brand = AFF_BRANDS[(h + k) % len(AFF_BRANDS)]
    pool = [b for b in AFF_BANNERS if b[0] == brand]
    b = pool[(h // 7 + k) % len(pool)]
    href = f"https://www.awin1.com/cread.php?s={b[3]}&v={b[1]}&q={b[2]}&r={AWIN_PUB}"
    return (
        f'<aside class="affad" data-v="{b[1]}"><span class="affad-l">Anzeige</span>'
        f'<a href="{esc(href)}" target="_blank" rel="sponsored nofollow noopener">'
        f'<img src="{url("/partner/" + b[4])}" width="{b[5]}" height="{b[6]}" alt="{esc(b[7])}" loading="lazy" decoding="async"></a></aside>'
    )


def _unit_newsletter(k):
    i = f"nlb{k}"
    return (
        f'<aside class="nlbox" aria-labelledby="{i}-h"><div class="nlbox-k">Newsletter</div>'
        f'<div class="nlbox-h" id="{i}-h">Einmal pro Woche das Beste aus dem Magazin</div>'
        '<p class="nlsub">Rezepte, Recherchen und Deals direkt ins Postfach. Kostenlos.</p>'
        f'<form class="nlform" action="{esc(NL_ACTION)}" method="post" target="_blank">'
        f'<label class="nlsr" for="{i}-mail">E-Mail-Adresse</label>'
        f'<input type="email" name="EMAIL" id="{i}-mail" placeholder="deine@email.de" required autocomplete="email" inputmode="email">'
        f'<div class="nlhp" aria-hidden="true"><input type="text" name="{NL_HONEYPOT}" tabindex="-1" value="" autocomplete="off"></div>'
        '<button type="submit" name="subscribe">Rein da</button>'
        f'<label class="nlconsent" for="{i}-ok"><input type="checkbox" name="consent" id="{i}-ok" value="1" required>'
        '<span>Ja, schickt mir den Newsletter mit Artikeln, Rezepten und Angeboten von uns und unseren Partnern. '
        f'Die <a href="{NL_PRIVACY}" target="_blank" rel="noopener">Datenschutzerklärung</a> habe ich gelesen, abmelden kann ich mich jederzeit.</span></label>'
        '</form>'
        '<p class="nllegal">Versand über Mailchimp (Intuit Inc., USA). Du bekommst zuerst eine Mail mit Bestätigungslink, eingetragen bist du erst danach.</p>'
        '<p class="nlthanks">Fast geschafft. Bestätige die Anmeldung im Postfach, dann bist du dabei.</p></aside>'
    )


def _unit_deals():
    return (
        f'<a class="dealbox" href="{DEALS_URL}" target="_blank" rel="noopener">'
        f'<span class="dealbox-i">{_SVG_DEALS}</span>'
        '<span class="dealbox-b"><span class="dealbox-k">Community Deals</span>'
        '<span class="dealbox-t">Rabattcodes für vegane Lieblingsmarken</span>'
        '<span class="dealbox-s">Nutri+, KoRo, SIRPLUS und mehr: alle aktuellen Codes und Angebote auf einer Seite.</span></span>'
        '<span class="dealbox-c">Zu den Deals →</span></a>'
    )


def place_units(body, path):
    """Setzt Banner, Newsletter-Box und Deals-Hinweis zwischen die Abschnitte (<section class="section">).
    Immer VOR einen Abschnitt, also über dessen Überschrift, nie direkt darunter."""
    import re, zlib
    starts = [m.start() for m in re.finditer(r'<section class="section', body)]
    if not starts:
        return body
    points = starts[1:]
    end = body.find("</section>", starts[-1])
    last = end + len("</section>") if end != -1 else None
    if last is not None:
        points.append(last)

    def next_to_amazon(pos):
        prev = body.rfind("<section", 0, pos)
        nxt = body.find("</section>", pos)
        return 'class="afbox"' in body[prev:pos] or (pos in starts and 'class="afbox"' in body[pos:nxt])

    chosen = points[::2]
    if points and points[-1] not in chosen:
        chosen.append(points[-1])
    chosen = [p for p in chosen if not next_to_amazon(p)][:UNIT_MAX]
    if not chosen:
        return body
    h = zlib.crc32(path.encode("utf-8"))
    offset = h % len(UNIT_TYPES)
    units, nb = [], 0
    for i, pos in enumerate(chosen):
        kind = UNIT_TYPES[(offset + i) % len(UNIT_TYPES)]
        if kind == "deals" and pos == last:
            kind = "newsletter"  # direkt danach folgt schon der Deals-Störer
        ptool = _tool_of(path)
        if kind == "newsletter" and (path == "/" or (ptool and ptool[1] in OFFERS)):
            kind = "banner"      # ein Angebot je Seite: Hub und Seiten mit eigenem Hinweis bekommen keinen zweiten
        if kind == "banner":
            html = _unit_banner(nb, h); nb += 1
        elif kind == "newsletter":
            html = _unit_newsletter(i)
        else:
            html = _unit_deals()
        units.append((pos, html))
    for pos, html in sorted(units, reverse=True):
        body = body[:pos] + "\n" + html + "\n" + body[pos:]
    return body


CSS = CSS + UNIT_CSS
CSS = CSS + NL_CSS


# ---------------------------------------------------------------- Icons, Kopf, Fuss (wie this-is-vegan.com)
# Icon-Set 1:1 aus dem Theme (inc/template-tags.php, tivw_icon): wenige eigene Striche, 24er Raster.
_ICON_PATHS = {
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    "menu": '<path d="M3 7h18M3 12h18M3 17h18"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="m3 7 9 6 9-6"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "whatsapp": '<path d="M4 20l1.3-3.8A8 8 0 1 1 8 19.1L4 20z"/><path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1-1.5-2-1-1 1a4 4 0 0 1-2-2l1-1-1-2L9 9.5z"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/>',
    "youtube": '<path d="M3 8.5c0-1.4 1-2.4 2.3-2.5C7.5 5.8 9.7 5.7 12 5.7s4.5.1 6.7.3C20 6.1 21 7.1 21 8.5v7c0 1.4-1 2.4-2.3 2.5-2.2.2-4.4.3-6.7.3s-4.5-.1-6.7-.3C4 17.9 3 16.9 3 15.5z"/><path d="m10 9 5 3-5 3z" fill="currentColor" stroke="none"/>',
    "tiktok": '<path d="M14 4v9.5a3.5 3.5 0 1 1-3.5-3.5"/><path d="M14 4c.5 2.5 2 4 4.5 4.5"/>',
    "spotify": '<circle cx="12" cy="12" r="9"/><path d="M7.5 10c3-1 6.5-.8 9.5.8M8 13c2.5-.8 5.3-.6 7.5.7M8.5 15.7c2-.6 4-.5 5.8.5"/>',
    "threads": '<path d="M12 21c-5 0-7.5-3-7.5-9S7 3 12 3c4 0 6.5 2 7.2 5.5M12 21c3.5 0 5.5-1.8 5.5-4.2 0-2.5-2-3.8-4.5-3.8-1.8 0-3.5 1-3.5 2.6s1.5 2.4 3 2.4c2 0 3.5-1.5 3.5-5 0-2.5-1.5-4-3.8-4-1.6 0-2.7.7-3.4 1.6"/>',
    "facebook": '<path d="M14 8h2V5h-2a3 3 0 0 0-3 3v2H9v3h2v7h3v-7h2.2l.8-3h-3V8z"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 10v7M8 7v.5M12 17v-4a2 2 0 0 1 4 0v4M12 10v7"/>',
    "podcast": '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v4M8.5 21h7"/>',
    "bag": '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><path d="M3 6h18M16 10a4 4 0 0 1-8 0"/>',
    "heart": '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.7 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.7 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/>',
    "applepodcasts": '<circle cx="12" cy="10" r="2"/><path d="M11 14h2l-.5 7h-1z"/><path d="M8 13.5a5 5 0 1 1 8 0M5.6 16a8.5 8.5 0 1 1 12.8 0"/>',
    "pinterest": '<circle cx="12" cy="12" r="9"/><path d="M9.5 20 12 9.5M12 9.5c-2 0-3.3 1.5-3.3 3.2 0 1 .4 1.8 1 2.2M12 9.5c2 0 3.3 1.3 3.3 3.1 0 2.2-1.3 4.2-3.1 4.2-.8 0-1.6-.5-1.8-1.1"/>',
    "twitch": '<path d="M5 3h15v10l-4 4h-4l-3 3v-3H5z"/><path d="M11 7v4M15.5 7v4"/>',
}

# Jedes Icon steht einmal als <symbol> im Dokument (ICON_SPRITE), alle Verwendungen zeigen
# per <use> darauf. Spart je Seite rund 10 KB gegenueber wiederholten Inline-Pfaden.
ICON_SPRITE = ('<svg class="sprite" aria-hidden="true" focusable="false">'
               + "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in _ICON_PATHS.items())
               + '</svg>')


def icon(name):
    assert name in _ICON_PATHS, name
    return f'<svg class="ic" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><use href="#i-{name}"/></svg>'


# Hauptnavigation wie inc/nav.php im Theme (sechs Punkte + Button), absolute Links ins Magazin
NAV_MAIN = [
    ("Tierschutz", "/category/tierschutz/"),
    ("Rezepte", "/vegane-rezepte/"),
    ("Produkte", "/food/"),
    ("Ernährung", "/category/gesundheit-wissen/"),
    ("Leben", "/lifestyle/"),
    ("News", "/news/"),
]
START_URL = MAIN_SITE + "/vegan-starten-30-tage-plan/"
NEWSLETTER_URL = MAIN_SITE + "/newsletter/"
SOCIAL_MAIN = [
    ("instagram", "Instagram", "https://www.instagram.com/thisisvegan.magazin/"),
    ("youtube", "YouTube", "https://www.youtube.com/@thisisvegan"),
    ("tiktok", "TikTok", "https://www.tiktok.com/@this_is_vegan"),
    ("spotify", "Plantbased Podcast auf Spotify", "https://open.spotify.com/show/2FWDkL5SfNG9aeF9CvCpmU"),
]
SOCIAL_MORE = [
    ("threads", "Threads", "https://www.threads.com/@thisisvegan.magazin"),
    ("facebook", "Facebook", "https://www.facebook.com/thisisvegan"),
    ("linkedin", "LinkedIn", "https://www.linkedin.com/company/this-is-vegan/"),
]


def social_row(all_channels=False):
    links = SOCIAL_MAIN + (SOCIAL_MORE if all_channels else [])
    return '<ul class="social">' + "".join(
        f'<li><a href="{href}" target="_blank" rel="noopener" aria-label="{esc(label)}">{icon(key)}</a></li>'
        for key, label, href in links
    ) + '</ul>'


def _searchform(uid):
    return (
        f'<form class="searchform" role="search" action="{MAIN_SITE}/" method="get">'
        f'<label class="sr" for="{uid}">Magazin durchsuchen</label>'
        f'<input id="{uid}" type="search" name="s" placeholder="Magazin durchsuchen" autocomplete="off">'
        '<button class="btn" type="submit">Suchen</button></form>'
    )


def render_header(crumbs_inner):
    """Kopf wie auf this-is-vegan.com: Social | Logo + Claim | Suche, sechs Hauptpunkte + Button,
    darunter die Bereichszeile (Tools + Breadcrumb), Sticky-Kompaktkopf und mobiles Menue."""
    nav = "".join(f'<li><a href="{MAIN_SITE}{p}">{esc(t)}</a></li>' for t, p in NAV_MAIN)
    nav_mobile = "".join(f'<a class="single" href="{MAIN_SITE}{p}">{esc(t)}</a>' for t, p in NAV_MAIN)
    tools_mobile = "".join(
        f'<li><a href="{url(TOOLS[k][0])}">{esc(TOOLS[k][1])}</a></li>'
        for k in ("hub", "e-nummern", "ist-das-vegan", "naehrstoffrechner", "veganizer", "creator")
    )
    trail = f'<span class="crumbs__home"><a href="{MAIN_SITE}/">Startseite</a><span>›</span></span>'
    trail += crumbs_inner if crumbs_inner else "Tools"
    burger = (f'<button class="menu-toggle" type="button" aria-expanded="false" aria-controls="offcanvas" '
              f'aria-label="Menü öffnen">{icon("menu")}<span>Menü</span></button>')
    return f"""<a class="skip" href="#inhalt">Zum Inhalt</a>
<header class="site-head">
  <div class="wrap">
    <div class="head-top">
      <div class="head-top__left">{burger}{social_row()}</div>
      <a class="brand" href="{MAIN_SITE}/" aria-label="This Is Vegan, zur Startseite"><img src="{url('/logo-dark.svg')}" alt="This Is Vegan" width="220" height="74"><span class="claim" aria-hidden="true">Wissen bewegt</span></a>
      <div class="head-top__right"><button class="ibtn" type="button" data-search aria-expanded="false" aria-controls="search-layer" aria-label="Suche öffnen">{icon("search")}</button></div>
    </div>
  </div>
  <nav class="nav" aria-label="Hauptnavigation"><div class="wrap"><div class="nav__row">
    <ul>{nav}</ul>
    <div class="nav__cta"><a class="btn btn--sm" href="{START_URL}">Vegan starten</a></div>
  </div></div></nav>
  <div class="search-layer" id="search-layer" hidden><div class="wrap">{_searchform("s-top")}</div></div>
</header>
<div class="toolstrip"><div class="wrap">
  <a class="toolstrip__t" href="{url('/')}"><span class="dotw">Tools</span></a>
  <nav class="crumbs" aria-label="Breadcrumb">{trail}</nav>
</div></div>
<div class="head-sticky" inert>
  <div class="wrap">
    <div>{burger}</div>
    <a class="brand" href="{MAIN_SITE}/" aria-label="This Is Vegan, zur Startseite"><img src="{url('/logo-dark-kompakt.svg')}" alt="This Is Vegan" width="170" height="28" loading="lazy"></a>
    <div class="head-top__right"><a class="hs-tools" href="{url('/')}">Alle Tools</a></div>
  </div>
</div>
<div class="offcanvas" id="offcanvas" aria-label="Menü">
  <div class="offcanvas__bar">
    <img src="{url('/logo-dark-kompakt.svg')}" alt="This Is Vegan" width="140" height="23" loading="lazy">
    <button class="ibtn" type="button" data-close-menu aria-label="Menü schließen">{icon("close")}</button>
  </div>
  <div class="offcanvas__body">
    {_searchform("s-menu")}
    {nav_mobile}
    <p class="oc-h">Tools</p>
    <ul class="oc-l">{tools_mobile}</ul>
    <div class="offcanvas__cta">
      <a class="btn" href="{NEWSLETTER_URL}">Newsletter abonnieren</a>
      <a class="btn btn--line" href="{START_URL}">Vegan starten</a>
    </div>
    {social_row(True)}
  </div>
</div>"""


def render_footer():
    """Fuss wie footer.php im Theme: Logo + Claim, Spalten, Folgen-Zeile, Rechtliches.
    Die Spalte "In Zahlen" (Live-Werte aus WordPress) ist hier durch die Tool-Links ersetzt."""
    h = MAIN_SITE
    def col(title, links):
        return (f'<div><p class="foot-h">{title}</p><ul>'
                + "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for t, u in links) + '</ul></div>')
    cols = (
        col("Magazin", [("News", h + "/news/"), ("Tierschutz", h + "/category/tierschutz/"),
                        ("Ernährung", h + "/category/gesundheit-wissen/"), ("Rezepte", h + "/vegane-rezepte/"),
                        ("Plantbased Podcast", h + "/podcast/"), ("Vegan reisen", h + "/vegan-reisen/")])
        + col("Mitmachen", [("Newsletter", NEWSLETTER_URL), ("Unterstützen", h + "/spenden/"),
                            ("Vriends", h + "/vriends/"), ("Thema vorschlagen", h + "/kontakt/"),
                            ("Events eintragen", h + "/category/events-2/")])
        + col("Über uns", [("Team", h + "/team/"), ("Redaktionelle Richtlinien", h + "/redaktionelle-richtlinien/"),
                           ("Korrekturen", h + "/korrekturen/"), ("Für Marken", h + "/work-with-us/"),
                           ("Kontakt", h + "/kontakt/")])
        + col("Tools", [(TOOLS[k][1], url(TOOLS[k][0])) for k in
                        ("hub", "e-nummern", "ist-das-vegan", "naehrstoffrechner", "veganizer", "creator")])
    )
    return f"""<footer class="site-foot">
  <div class="wrap">
    <div class="foot-top">
      <a class="brand" href="{h}/" aria-label="This Is Vegan, zur Startseite"><img src="{url('/logo-light.svg')}" alt="This Is Vegan" width="200" height="67" loading="lazy"><span class="claim">Wissen bewegt</span></a>
      <p><em>This Is Vegan</em> ist das unabhängige Magazin für veganes Leben, Tierschutz und Umwelt. Wir recherchieren selbst, ordnen ein und verlinken Quellen, damit du dir dein eigenes Bild machen kannst.</p>
    </div>
    <div class="foot-cols">{cols}</div>
    <div class="foot-follow"><span class="label">Folgen</span>{social_row(True)}</div>
    <div class="foot-legal">
      <span>© {date.today().year} This Is Vegan</span>
      <a href="{h}/impressum/">Impressum</a>
      <a href="{h}/dateschutzerklaerung/">Datenschutz</a>
      <a href="{h}/cookie-richtlinie-eu/">Cookies</a>
      <a href="{h}/haftungsausschluss/">Haftungsausschluss</a>
      <a href="{h}/en/" lang="en">English</a>
    </div>
  </div>
</footer>"""


# Ein Skript fuer alle Seiten (Menue, Suche, Sticky-Kopf, Link kopieren, Newsletter-Hinweis).
# Bleibt inline (kein zusaetzlicher Request) und steht per SHA-256 in der CSP.
SITE_JS = """(function(){
var d=document,oc=d.getElementById('offcanvas'),lastT=null;
function menu(open,t){if(!oc)return;oc.classList.toggle('is-open',open);d.body.classList.toggle('menu-open',open);
d.querySelectorAll('.menu-toggle').forEach(function(b){b.setAttribute('aria-expanded',open?'true':'false');});
if(open){lastT=t||null;var c=oc.querySelector('[data-close-menu]');if(c)c.focus();}else if(lastT&&lastT.focus){lastT.focus();}}
d.querySelectorAll('.menu-toggle').forEach(function(b){b.addEventListener('click',function(){menu(!oc.classList.contains('is-open'),b);});});
d.querySelectorAll('[data-close-menu]').forEach(function(b){b.addEventListener('click',function(){menu(false);});});
var sl=d.getElementById('search-layer');
d.querySelectorAll('[data-search]').forEach(function(b){b.addEventListener('click',function(){if(!sl)return;var o=sl.hidden;sl.hidden=!o;b.setAttribute('aria-expanded',o?'true':'false');if(o){var i=sl.querySelector('input');if(i)i.focus();}});});
d.addEventListener('keydown',function(e){if(e.key!=='Escape')return;if(oc&&oc.classList.contains('is-open'))menu(false);else if(sl&&!sl.hidden){sl.hidden=true;var b=d.querySelector('[data-search]');if(b){b.setAttribute('aria-expanded','false');b.focus();}}});
var hs=d.querySelector('.head-sticky'),hd=d.querySelector('.site-head');
if(hs&&hd&&'IntersectionObserver' in window){new IntersectionObserver(function(en){var on=!en[0].isIntersecting;hs.classList.toggle('is-on',on);if(on)hs.removeAttribute('inert');else hs.setAttribute('inert','');}).observe(hd);}
var c=d.querySelector('.pshb.cp');
if(c)c.addEventListener('click',function(e){e.preventDefault();var u=c.dataset.u;if(navigator.share){navigator.share({url:u}).catch(function(){});return;}if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(u);c.classList.add('done');setTimeout(function(){c.classList.remove('done');},1200);});
var tool=d.body.dataset.tool;
if(tool){try{var rc=JSON.parse(localStorage.getItem('tiv_tools_recent')||'[]');if(!Array.isArray(rc))rc=[];rc=rc.filter(function(x){return typeof x==='string'&&x!==tool;});rc.unshift(tool);localStorage.setItem('tiv_tools_recent',JSON.stringify(rc.slice(0,4)));}catch(e){}}
d.addEventListener('tiv:used',function(){try{localStorage.setItem('tiv_tools_used','1');}catch(e){}var o=d.querySelector('.offer[hidden]');if(o)o.hidden=false;});
var ff=d.querySelector('#q,#vq,#pq,#toolq');if(ff&&!location.hash&&window.matchMedia('(hover:hover) and (pointer:fine)').matches)ff.focus({preventScroll:true});
var done=false;try{done=localStorage.getItem('tiv_tools_nl_done')==='1';}catch(e){}
d.querySelectorAll('.nlbox').forEach(function(x){if(done){x.hidden=true;return;}var f=x.querySelector('form');if(f)f.addEventListener('submit',function(){try{localStorage.setItem('tiv_tools_nl_done','1');}catch(e){}x.classList.add('done');});});
})();
""" + NL_JS.replace("__EVERY__", str(NL_EVERY))


def _dot_heading(m):
    """Gruener Punkt hinter H1/H2 (ein Punkt, nie nach ? oder !, nie allein in der naechsten Zeile).
    Endet die Ueberschrift auf dem Markerwort (.q), traegt der Markerstrich allein."""
    tag, attrs, inner = m.group(1), m.group(2) or "", m.group(3)
    if "dotw" in inner or "nodot" in attrs:
        return m.group(0)
    t = re.search(r'((?:\s*</[a-z0-9]+>)*)\s*$', inner)
    core, closers = inner[:t.start()], t.group(1)
    text = html.unescape(re.sub(r'<[^>]+>', '', core)).strip()
    if not text or text[-1] in "?!:":
        return m.group(0)
    if core.endswith("."):
        core, text = core[:-1], text[:-1]
    if closers.strip():            # letztes Wort steckt im Markerwort: kein zusaetzlicher Punkt
        return f"<{tag}{attrs}>{core}{closers}</{tag}>"
    if not text or not (text[-1].isalnum() or text[-1] == ")"):
        return f"<{tag}{attrs}>{core}</{tag}>"
    w = re.search(r'([^\s<>]+)$', core)
    if not w:
        return f"<{tag}{attrs}>{core}</{tag}>"
    return f'<{tag}{attrs}>{core[:w.start()]}<span class="dotw">{w.group(1)}</span></{tag}>'


_UNITS = r"(?:µg|mg|kg|g|ml|l|L|kcal|kJ|km|cm|mm|m²|m|%|€|°C)"
_NBSP_RE = re.compile(r"(?<=\d) (?=" + _UNITS + r"(?![\wäöüÄÖÜ]))")
_ABBR_RE = re.compile(r"\b(z|u|d|o)\. (B|a|h|Ä)\.")
_QUOTE_RE = re.compile(r'(?:&quot;|")([^"<>&][^"<>]*?)(?:&quot;|")')
_NODE_RE = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<textarea\b.*?</textarea>|<[^>]+>)", re.S)


def typo(text):
    """Deutsche Typografie für einen Textknoten: „ “ statt gerader Anführungszeichen,
    geschütztes Leerzeichen vor Einheiten und in Abkürzungen wie z. B."""
    text = _QUOTE_RE.sub(lambda m: "„" + m.group(1) + "“", text)
    text = _NBSP_RE.sub(" ", text)
    return _ABBR_RE.sub(lambda m: m.group(1) + ". " + m.group(2) + ".", text)


def typo_html(markup):
    """Wendet typo() nur auf Textknoten an. Tags, Attribute, Skripte und Styles bleiben unberührt."""
    parts = _NODE_RE.split(markup)
    return "".join(p if i % 2 else typo(p) for i, p in enumerate(parts))


_HEAD_RE = re.compile(r'<(h[12])(\s[^>]*)?>(.*?)</\1>', re.S)
_INLINE_SCRIPT_RE = re.compile(r'<script(?![^>]*\ssrc=)(?![^>]*application/(?:ld\+)?json)[^>]*>(.*?)</script>', re.S)


def _sha256(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


# Zusaetzliche CSP-Quellen einzelner Seiten (alle anderen Seiten laden nichts von Dritten).
# Bild freistellen: Bibliotheken und Modelle kommen von jsDelivr, staticimgly und Hugging Face,
# siehe SECURITY.md (kein SRI moeglich, weil die ESM-Buendel ihre Teile dynamisch nachladen).
CSP_EXTRA = {
    "/creator/bild-freistellen/": {
        "script-src": ["https://cdn.jsdelivr.net", "'unsafe-eval'", "'wasm-unsafe-eval'", "blob:"],
        "connect-src": ["https://cdn.jsdelivr.net", "https://staticimgly.com", "https://huggingface.co",
                        "https://*.huggingface.co", "https://*.hf.co", "blob:", "data:"],
        "img-src": ["blob:"],
        "worker-src": ["blob:"],
    },
}
NL_FORM_ORIGIN = "https://this-is-vegan.us19.list-manage.com"


# ---- Bindung ohne Konto und ohne Popups: alles bleibt im Browser (localStorage), nichts geht an einen Server.
SAVE_TOOLS = {"e-nummern", "ist-das-vegan", "versteckte-zutaten", "getraenke-vegan", "vegane-materialien"}   # mit Merkliste
A2HS_TOOLS = {"hub", "e-nummern", "ist-das-vegan", "versteckte-zutaten", "getraenke-vegan"}                    # „im Laden gebraucht“
OFFERS = {"veganizer": "ig", "naehrstoffrechner": "nl", "protein-tabelle": "nl", "protein-pro-mahlzeit": "nl"}  # ein Angebot je Seite
# Der eine nächste Schritt am Ende jeder Detailseite: ("tool", Slug aus TOOLS, Satz) oder ("art", Schlüssel aus ART_POOL, Satz)
NEXT_STEP = {
    "e-nummern": ("tool", "versteckte-zutaten", "Nicht jede tierische Zutat hat eine E-Nummer. Schlag nach, was sich hinter Zutatennamen verbirgt."),
    "ist-das-vegan": ("tool", "e-nummern", "Auf der Packung steht eine E-Nummer? Prüf sie direkt im Checker."),
    "versteckte-zutaten": ("tool", "ist-das-vegan", "Vom einzelnen Stoff zum ganzen Produkt: der Check für Lebensmittel von Brot bis Wein."),
    "getraenke-vegan": ("tool", "versteckte-zutaten", "Gelatine, Hausenblase, Karmin: was hinter den Zutatennamen steckt."),
    "vegane-materialien": ("tool", "veganizer", "Warum kein Leder, warum keine Wolle? Die Antworten für das nächste Gespräch."),
    "vegan-ersetzen": ("tool", "vegane-einkaufsliste", "Ersatz gefunden? Die Starter-Liste zeigt, was sonst noch in den Einkaufswagen gehört."),
    "naehrstoffrechner": ("tool", "vegane-einkaufsliste", "Vom Bedarf zum Einkauf: die Liste mit Basics, Eiweißquellen und Supplementen."),
    "saisonkalender": ("tool", "co2-fussabdruck", "Wie viel CO2 in Lebensmitteln steckt, tierisch gegen pflanzlich im Vergleich."),
    "pflanzendrink-vergleich": ("tool", "vegan-ersetzen", "Milch ist nur der Anfang: Ersatz für Ei, Butter, Sahne und Käse, mit Mengenangabe."),
    "veganizer": ("art", "start", "Neugierig geworden? Im Magazin steht der Plan für die ersten 30 Tage."),
    "vegan-auf-reisen": ("art", "reisen", "Restaurants finden, Unterkunft, Vorbereitung: der Praxis-Guide aus dem Magazin."),
}
IG_URL = "https://www.instagram.com/thisisvegan.magazin/"


def _tool_of(path):
    """Tool-Slug zu einem Pfad (Landingpage oder Detailseite), sonst None."""
    best = None
    for pth, slug in OG_MAP.items():
        if pth != "/" and path.startswith(pth) and (best is None or len(pth) > len(best[0])):
            best = (pth, slug)
    return best


def next_html(tool):
    kind, key, text = NEXT_STEP[tool]
    if kind == "tool":
        href, title, more = url(TOOLS[key][0]), TOOLS[key][1], "Zum Tool"
    else:
        href, title, more = MAIN_SITE + ART_POOL[key][2], ART_POOL[key][1], "Im Magazin lesen"
    return (f'<aside class="next" aria-labelledby="next-h"><p class="label dot">Weiter im Thema</p>'
            f'<a href="{href}"><h2 class="nodot" id="next-h">{esc(title)}</h2><p>{esc(text)}</p>'
            f'<span class="more">{more} →</span></a></aside>\n')


def offer_html(kind, hidden=False):
    h = " hidden" if hidden else ""
    if kind == "ig":
        return (f'<aside class="offer"{h} aria-label="Angebot: Instagram"><p><b>Mehr davon auf Instagram</b>'
                'Neue Antworten, Recherchen und Tierschutz-News bei @thisisvegan.magazin.</p>'
                f'<a class="btn btn--line" href="{IG_URL}" target="_blank" rel="noopener">Auf Instagram folgen</a></aside>\n')
    return (f'<aside class="offer"{h} aria-label="Angebot: Newsletter"><p><b>Einmal pro Woche per Mail</b>'
            'Das Beste aus dem Magazin: Recherchen, Tests und Rezepte. Kostenlos, jederzeit abbestellbar.</p>'
            f'<a class="btn btn--line" href="{NEWSLETTER_URL}">Newsletter abonnieren</a></aside>\n')


def a2hs_html(when):
    return (f'<aside class="hint" id="a2hs" data-when="{when}" hidden aria-labelledby="a2hs-h">'
            '<p class="hint__t" id="a2hs-h">Oft im Laden gebraucht? Leg dir die Seite auf den Startbildschirm.</p>'
            '<p class="hint__s" data-os="ios">iPhone: in Safari auf „Teilen“ tippen, dann „Zum Home-Bildschirm“.</p>'
            '<p class="hint__s" data-os="android">Android: im Browser-Menü „Zum Startbildschirm hinzufügen“ wählen.</p>'
            '<p class="hint__s" data-os="desktop">Am Rechner: Lesezeichen setzen mit Strg + D oder ⌘ + D.</p>'
            '<button class="hint__x" type="button" aria-label="Hinweis schließen und nicht mehr zeigen">×</button></aside>\n')


A2HS_JS = """(function(){
var h=document.getElementById('a2hs');if(!h)return;var K='tiv_tools_a2hs';
function off(){try{return localStorage.getItem(K)==='0';}catch(e){return true;}}
function show(){if(!h.hidden||off())return;if(window.matchMedia('(display-mode: standalone)').matches||navigator.standalone)return;
var ua=navigator.userAgent,k=/iPhone|iPad|iPod/.test(ua)?'ios':(/Android/.test(ua)?'android':'desktop');
h.querySelectorAll('[data-os]').forEach(function(p){p.hidden=p.dataset.os!==k;});h.hidden=false;}
h.querySelector('.hint__x').addEventListener('click',function(){h.hidden=true;try{localStorage.setItem(K,'0');}catch(e){}});
if(h.dataset.when==='load'){try{if(localStorage.getItem('tiv_tools_used')==='1')show();}catch(e){}}
document.addEventListener('tiv:used',show);
})();"""

# Merkliste: gespeichert werden nur die Pfade der Einträge. Angezeigt wird, was die Seite selbst
# unter diesem Pfad kennt (Kopie der Listenzeile), Inhalte aus dem Speicher landen nie im DOM.
SAVE_JS = """(function(){
var K='tiv_tools_saved';
function get(){try{var a=JSON.parse(localStorage.getItem(K)||'[]');return Array.isArray(a)?a.filter(function(x){return typeof x==='string';}):[];}catch(e){return [];}}
function set(a){try{localStorage.setItem(K,JSON.stringify(a.slice(0,60)));}catch(e){}}
function paint(b){var on=get().indexOf(b.dataset.save)>-1;b.setAttribute('aria-pressed',on?'true':'false');b.textContent=on?'Gemerkt':'Merken';}
function all(){document.querySelectorAll('.savebtn').forEach(paint);list();}
function toggle(u){var a=get(),i=a.indexOf(u);if(i>-1)a.splice(i,1);else a.unshift(u);set(a);all();}
function wire(b){b.addEventListener('click',function(){toggle(b.dataset.save);});paint(b);}
document.querySelectorAll('.savebtn').forEach(wire);
document.addEventListener('tiv:used',function(e){var u=e.detail&&e.detail.u,c=document.querySelector('#result .card-body');if(!u||!c||c.querySelector('.savebtn'))return;
var p=document.createElement('p');p.className='saverow';var b=document.createElement('button');b.type='button';b.className='savebtn';b.dataset.save=u;p.appendChild(b);c.appendChild(p);wire(b);});
var sec=document.getElementById('merkliste'),grid=document.getElementById('savedgrid');
function list(){if(!sec)return;grid.replaceChildren();var rows=[].slice.call(document.querySelectorAll('#grid a.item'));
get().forEach(function(u){var src=rows.filter(function(x){return x.getAttribute('href')===u;})[0];if(!src)return;
var w=document.createElement('div');w.className='saveditem';var a=src.cloneNode(true);a.classList.remove('hidden');w.appendChild(a);
var x=document.createElement('button');x.type='button';x.className='rmsave';x.setAttribute('aria-label',src.querySelector('.en').textContent+' von der Merkliste entfernen');x.textContent='\\u00d7';
x.addEventListener('click',function(){toggle(u);});w.appendChild(x);grid.appendChild(w);});
sec.hidden=!grid.children.length;}
var cl=document.getElementById('saved-clear');if(cl)cl.addEventListener('click',function(){set([]);all();});
list();
})();"""


def build_csp(path, css, doc):
    """Content-Security-Policy als <meta> (GitHub Pages kann keine Header setzen).
    Skripte und das eine <style> sind per SHA-256 freigegeben, es gibt kein 'unsafe-inline'."""
    own = ["'self'"] + ([ASSET_ORIGIN] if ASSET_ORIGIN else [])
    pol = {
        "default-src": ["'none'"],
        "script-src": own + sorted({_sha256(s) for s in _INLINE_SCRIPT_RE.findall(doc) if s.strip()}),
        "style-src": [_sha256(css)],
        "img-src": own + ["data:"],
        "font-src": list(own),
        "connect-src": list(own),
        "manifest-src": list(own),
        "form-action": [NL_FORM_ORIGIN, MAIN_SITE],
        "base-uri": ["'none'"],
    }
    for k, v in CSP_EXTRA.get(path, {}).items():
        pol.setdefault(k, [])
        pol[k] += [x for x in v if x not in pol[k]]
    return "; ".join(k + " " + " ".join(v) for k, v in pol.items())


# Mitglieder-Schranke (Mitgliederbereich der Hauptseite): fragt die Einstellung der Hauptseite ab
# (GET /wp-json/tivw/v1/tools-tor, im Browser 6 bzw. 24 Stunden gemerkt) und laedt nur dann das
# Schranken-Skript aus dem Theme, wenn der Mitgliederbereich dort eingeschaltet ist. Sonst passiert nichts.
TOR_LADER = r"""<script>(function(){var k='tivTorCfg',n=Date.now(),z;try{z=JSON.parse(localStorage.getItem(k))}catch(e){}function los(c){if(!c||!c.aktiv||!/^\/wp-content\/themes\/[a-z0-9-]+\/assets\/js\/tools-tor\.js\?v=\d+$/.test(c.skript||''))return;window.tivTor=c;var s=document.createElement('script');s.src=c.skript;document.head.appendChild(s)}if(z&&z.t&&n-z.t<(z.c&&z.c.aktiv?216e5:864e5)){los(z.c);return}fetch('/wp-json/tivw/v1/tools-tor',{credentials:'same-origin'}).then(function(r){return r.ok?r.json():{aktiv:false}}).then(function(c){try{localStorage.setItem(k,JSON.stringify({t:n,c:c}))}catch(e){}los(c)}).catch(function(){})})();</script>"""


def page(title, desc, path, body, jsonld=None, og_type="website", og_image=None):
    canonical = abs_url(path)
    if og_image is None:
        og_image = OG_MAP.get(path)
    # Verwandte Tools + Magazin-Artikel vor den Hinweiszeilen (nur Tool-Landingpages, nicht der Hub)
    if path in OG_MAP and path != "/":
        ex = page_extras(OG_MAP[path])
        if ex and '<div class="strips">' in body:
            body = body.replace('<div class="strips">', ex + '<div class="strips">', 1)
    body = place_units(body, path)
    # Bindung: Merkliste, Startbildschirm-Hinweis, ein Angebot, ein nächster Schritt
    hit = _tool_of(path)
    tool = "hub" if path == "/" else (hit[1] if hit else None)
    landing = path in OG_MAP
    first_sec = '<section class="section">'
    extra_js = ""
    if tool in SAVE_TOOLS:
        if landing and '<section class="listsec">' in body:
            body = body.replace('<section class="listsec">', (
                '<section class="listsec" id="merkliste" hidden><div class="listhead"><div><h2>Deine Merkliste</h2>'
                '<p>Nur auf diesem Gerät gespeichert, ohne Konto.</p></div>'
                '<button class="btn btn--line" type="button" id="saved-clear">Merkliste leeren</button></div>'
                '<div class="grid" id="savedgrid"></div></section>\n<section class="listsec">'), 1)
        elif not landing and first_sec in body:
            body = body.replace(first_sec, (
                f'<p class="saverow"><button class="savebtn" type="button" data-save="{url(path)}" aria-pressed="false">Merken</button>'
                f'<a href="{url(hit[0])}#merkliste">Zur Merkliste</a></p>\n' + first_sec), 1)
        extra_js += f"<script>{SAVE_JS}</script>"
    if tool in A2HS_TOOLS and landing:
        anchor = '<p class="sub--hint" id="toolcount" aria-live="polite"></p>' if tool == "hub" else '<div id="result" aria-live="polite"></div>'
        if anchor in body:
            body = body.replace(anchor, anchor + "\n" + a2hs_html("load" if tool == "hub" else "use"), 1)
            extra_js += f"<script>{A2HS_JS}</script>"
    if tool in OFFERS:
        live = '<div id="kresult" aria-live="polite"></div>'
        if landing and live in body:        # Veganizer: erst nach dem ersten Konter
            body = body.replace(live, live + "\n" + offer_html(OFFERS[tool], hidden=True), 1)
        elif first_sec in body:
            body = body.replace(first_sec, offer_html(OFFERS[tool]) + first_sec, 1)
    if tool in NEXT_STEP and not landing and '<div class="strips">' in body:
        body = body.replace('<div class="strips">', next_html(tool) + '<div class="strips">', 1)
    body += extra_js
    body_attr = f' data-tool="{url(hit[0])}"' if hit else ""
    # Breadcrumb wandert aus dem Inhalt in die Bereichszeile unter der Navigation
    crumbs_inner = ""
    m = re.search(r'<nav class="crumbs" aria-label="Breadcrumb">(.*?)</nav>\n?', body, re.S)
    if m:
        crumbs_inner = m.group(1)
        body = body[:m.start()] + body[m.end():]
    # Tool-eigenes CSS aus dem Inhalt ins eine <style> im Kopf ziehen (ein Hash in der CSP)
    extra_css = "".join(re.findall(r'<style>(.*?)</style>', body, re.S))
    body = re.sub(r'<style>.*?</style>\n?', '', body, flags=re.S)
    body = typo_html(_HEAD_RE.sub(_dot_heading, body))
    css = CSS + "".join(mod.strip() for marks, mod in CSS_MODULES if any(k in body for k in marks)) + extra_css
    if og_image:
        og_url = abs_url(f"/og/{og_image}.png")
        og_alt = esc(title)
        og_tags = (
            f'<meta property="og:image" content="{og_url}">\n'
            f'<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{og_alt}">\n'
            f'<meta name="twitter:image" content="{og_url}">'
        )
    else:
        d = f"{abs_url('/og-image.png')}"
        og_tags = (
            f'<meta property="og:image" content="{d}">\n'
            f'<meta name="twitter:image" content="{d}">'
        )
    ld = ""
    if jsonld:
        for block in jsonld:
            ld += '<script type="application/ld+json">' + json.dumps(block, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    # Preload nur fuer das, was im ersten Bildschirm steht: Display (H1), Text 400 und 600 (Navigation, Labels)
    fonts = "\n".join(
        f'<link rel="preload" href="{url("/fonts/" + f)}" as="font" type="font/woff2" crossorigin>'
        for f in ("fraunces-var.woff2", "inter-400.woff2", "inter-600.woff2")
    )
    # Globale Teilen-Leiste (Desktop seitlich, Mobil unten), serverseitig befüllt.
    ptitle = title.split(" | ")[0].split(" – ")[0].strip()
    sh_txt = urllib.parse.quote(ptitle + " – " + canonical)
    sh_url = urllib.parse.quote(canonical, safe="")
    sharebar = (
        '<div class="pshare" aria-label="Diese Seite teilen"><span class="sl">Teilen</span>'
        f'<a class="pshb wa" target="_blank" rel="noopener" aria-label="Per WhatsApp teilen" href="https://wa.me/?text={sh_txt}">{icon("whatsapp")}</a>'
        f'<a class="pshb ml" aria-label="Per Mail teilen" href="mailto:?subject={urllib.parse.quote(ptitle)}&amp;body={sh_txt}">{icon("mail")}</a>'
        f'<a class="pshb fb" target="_blank" rel="noopener" aria-label="Auf Facebook teilen" href="https://www.facebook.com/sharer/sharer.php?u={sh_url}">{icon("facebook")}</a>'
        f'<a class="pshb cp" aria-label="Link kopieren" href="#" data-u="{canonical}">{icon("link")}</a></div>'
    )
    doc = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="__CSP__">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="google-site-verification" content="goDDojelnxvp5ZZ0cbrFsmKSMQ9wkDcZ-xnkVA3xXsA">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#F3EBE3">
<link rel="icon" href="{url('/favicon.ico')}" sizes="any">
<link rel="icon" href="{url('/favicon-32x32.png')}" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{url('/apple-touch-icon.png')}">
<link rel="manifest" href="{url('/manifest.webmanifest')}">
<meta property="og:site_name" content="This Is Vegan Tools">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{canonical}">
<meta property="og:locale" content="de_DE">
{og_tags}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
{fonts}
<style>{css}</style>
{ld}</head>
<body{body_attr}>
{ICON_SPRITE}
{render_header(crumbs_inner)}
<main id="inhalt"><div class="wrap">
{body}
</div></main>
{render_footer()}
{sharebar}
{nl_popup()}
<script>{SITE_JS}</script>
{TOR_LADER}
<script src="{url('/webmcp.js')}" defer></script>
</body>
</html>"""
    assert ' style="' not in doc, f"Inline-Style auf {path}: die CSP laesst keine style-Attribute zu"
    return doc.replace("__CSP__", esc(build_csp(path, css, doc)), 1)


def site_header(subtitle, tagline=""):
    """Der Kopf entsteht zentral in page() (render_header). Die Funktion bleibt, damit die
    Seiten-Bauer unveraendert `site_header(...) + inhalt + site_footer(...)` schreiben koennen."""
    return ""


SUPPORT_BLOCK = f"""
<section class="support">
  <span class="sticker">Gratis</span>
  <h2>Unsere Tools sind und bleiben gratis.</h2>
  <p>Wir bauen sie aus Überzeugung, ohne Anmeldung und ohne Bezahlschranke. Wenn sie dir helfen, freuen wir uns, wenn du <em>This Is Vegan</em> folgst oder die Redaktion unterstützt. Genau das hält das Projekt am Leben.</p>
  <div class="slabel">Unterstütz die Redaktion</div>
  <div class="amts">
    <a class="amt" href="{MAIN_SITE}/spenden/" target="_blank" rel="noopener">5 €</a>
    <a class="amt" href="{MAIN_SITE}/spenden/" target="_blank" rel="noopener">15 €</a>
    <a class="amt" href="{MAIN_SITE}/spenden/" target="_blank" rel="noopener">30 €</a>
    <a class="amt pri" href="{MAIN_SITE}/spenden/" target="_blank" rel="noopener">Jetzt spenden →</a>
    <a class="amt bmc" href="https://buymeacoffee.com/thisisvegan" target="_blank" rel="noopener">Monatlich bei Buy Me a Coffee</a>
  </div>
</section>"""

_SVG_DEALS = icon("bag")
_SVG_HEART = icon("heart")

STOERER_DEALS = (
    f'<a class="stoerer stoerer-deals" href="{MAIN_SITE}/community-deals/" target="_blank" rel="noopener">'
    f'{_SVG_DEALS}'
    '<span><strong>Community Deals</strong>Aktuelle vegane Angebote und Rabattcodes</span>'
    '<span class="sarr">&#8594;</span>'
    '</a>'
)
STOERER_SPENDEN = (
    f'<a class="stoerer stoerer-spenden" href="{MAIN_SITE}/spenden/" target="_blank" rel="noopener">'
    f'{_SVG_HEART}'
    '<span><strong>This Is Vegan unterstützen</strong>Unabhängiger Journalismus für Tiere &amp; Pflanzenkost</span>'
    '<span class="sarr">&#8594;</span>'
    '</a>'
)


def site_footer(meta, full_disclaimer=True):
    """Seitenende im Inhalt: Hinweiszeilen, Unterstuetzen-Kasten, Pflicht-Hinweis.
    Der eigentliche Fuss (dunkel, wie auf der Hauptseite) kommt aus render_footer() in page()."""
    stand = german_date(meta["lastUpdated"])
    if full_disclaimer:
        disc = '<p class="disc"><b>Angaben ohne Gewähr.</b> Die Einordnungen dienen der Orientierung. Bei vielen Stoffen hängt die Herkunft vom Hersteller ab und ist auf der Verpackung nicht erkennbar. Im Zweifel beim Hersteller nachfragen oder auf ein Vegan-Siegel achten. Klärhilfen, die im Endprodukt nicht mehr enthalten sind, müssen nicht deklariert werden.</p>'
    else:
        disc = f'<p class="disc">Alle Tools sind kostenlos, laufen direkt im Browser und speichern nichts. Stand: {esc(stand)}.</p>'
    return '<div class="strips">' + STOERER_DEALS + STOERER_SPENDEN + '</div>' + SUPPORT_BLOCK + "\n" + disc


# ---------------------------------------------------------------- pages


HUB_JS = """(function(){
var q=document.getElementById('toolq');if(!q)return;
var cards=[].slice.call(document.querySelectorAll('.toolcard[data-k]')),secs=[].slice.call(document.querySelectorAll('.hubsec')),none=document.getElementById('toolnone'),cnt=document.getElementById('toolcount');
function norm(s){return s.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');}
q.addEventListener('input',function(){
var v=norm(q.value.trim()),n=0;
cards.forEach(function(c){var hit=!v||norm(c.textContent+' '+c.dataset.k).indexOf(v)>-1;c.hidden=!hit;if(hit)n++;});
secs.forEach(function(s){s.hidden=!s.querySelector('.toolcard:not([hidden])');});
none.hidden=n>0;cnt.textContent=v?(n+(n===1?' Tool passt':' Tools passen')):'';
});
var rc=document.getElementById('recent'),rl=document.getElementById('recent-list');
try{var r=JSON.parse(localStorage.getItem('tiv_tools_recent')||'[]');if(Array.isArray(r)){r.slice(0,12).forEach(function(p){if(rl.children.length>=4)return;var c=cards.filter(function(x){return x.getAttribute('href')===p;})[0];if(!c)return;var a=document.createElement('a');a.className='chip';a.href=c.getAttribute('href');a.textContent=c.dataset.t;rl.appendChild(a);});rc.hidden=!rl.children.length;}}catch(e){}
})();"""


def build_hub(meta, adds, ings, nutrients):
    counts = {s: sum(1 for a in adds if a["status"] == s) for s in ("yes", "no", "maybe")}
    # (Titel, Pfad, ein Satz Nutzen, Linktext, Suchwoerter, neu?)
    groups = [
        ("alltag", "Alltag", "Supermarkt, Küche, Kleiderschrank: schnell prüfen, was vegan ist und was du stattdessen nimmst.", [
            ("E-Nummern-Checker", "/e-nummern/", f"E-Nummer oder Zutat eingeben und sofort sehen, ob einer der {len(adds)} Zusatzstoffe vegan ist.", "Jetzt prüfen", "zusatzstoff e471 e120 zutatenliste", False),
            ("Ist das vegan?", FOOD_BASE, "Lebensmittel eingeben und sofort sehen, ob es vegan ist und wo die versteckten tierischen Zutaten lauern, von Wein bis Gummibärchen.", "Lebensmittel prüfen", "lebensmittel check wein brot gummibaerchen", False),
            ("Versteckte tierische Zutaten", VZUT_BASE, "Gelatine, Karmin, Molke, Lab: welche Zutaten heimlich tierisch sind, was dahintersteckt und wo du sie findest.", "Zutat enttarnen", "gelatine karmin molke lab zutaten", True),
            ("Ist mein Getränk vegan?", GET_BASE, "Wein, Bier, Sekt und Spirituosen im Check, samt der versteckten Klärhilfen wie Hausenblase und Gelatine.", "Getränk prüfen", "wein bier sekt saft klaerung", True),
            ("Vegan-Ersatz-Finder", ERSATZ_BASE, f"Zutat eingeben und die besten veganen Alternativen sehen, mit Menge und Einsatzzweck, für {len(ings)} Zutaten von Ei bis Gelatine.", "Ersatz finden", "ersetzen ei butter milch sahne kaese backen", False),
            ("Vegane Einkaufsliste", EINK_BASE, "Die komplette Starter-Küche zum Abhaken, Kopieren und Drucken: Basics, Eiweiß, Milchersatz und Co. nach Kategorien.", "Liste öffnen", "einkaufen einkaufszettel starter vorrat", True),
            ("Saisonkalender", SAISON_BASE, "Monat wählen und sehen, welches Obst und Gemüse regional gerade Saison hat, frisch vom Feld oder aus dem Lager.", "Saison checken", "obst gemuese regional monat", False),
            ("Vegane Materialien", MAT_BASE, "Leder, Wolle, Seide oder doch Kork und Apfelleder: welche Stoffe tierisch sind und welche vegane Alternative es gibt.", "Material checken", "leder wolle seide daunen mode kleidung", True),
        ]),
        ("ernaehrung", "Ernährung & Rechner", "Bedarf, Protein und Klimabilanz in Zahlen.", [
            ("Nährstoff-Rechner", NAEHR_BASE, "Gewicht und Aktivität eingeben und sofort sehen, wie viel Protein, B12, Jod, Eisen, Zink, Omega-3 und Calcium du brauchst.", "Bedarf berechnen", "b12 eisen jod zink omega calcium supplement", False),
            ("Protein-Tabelle", PROT_BASE, "Die proteinreichsten pflanzlichen Lebensmittel, durchsuchbar und sortierbar, mit Eiweiß pro 100 Gramm.", "Protein finden", "eiweiss tofu linsen seitan", False),
            ("Protein pro Mahlzeit", MEAL_BASE, "Stell deine Mahlzeit aus pflanzlichen Lebensmitteln zusammen und sieh sofort, wie viel Protein zusammenkommt.", "Mahlzeit rechnen", "eiweiss rechner tagesziel", False),
            ("Pflanzendrink-Vergleich", PFLANZ_BASE, "Hafer, Soja, Mandel und Co. im Vergleich: welcher Drink für Kaffee, Backen, Protein oder Klima am besten passt.", "Drink finden", "hafermilch sojamilch mandelmilch barista", False),
            ("Impact-Rechner", IMPACT_BASE, "Sieh, was deine vegane Ernährung rechnerisch bewegt: Klima, Landtiere und Agrarfläche, mit Quellen.", "Wirkung sehen", "tiere landtiere co2 klima fläche agrarfläche wirkung", False),
            ("CO2-Fußabdruck", CO2_BASE, "Der Klima-Fußabdruck von Lebensmitteln im Vergleich, tierisch gegen pflanzlich, in kg CO2 pro Kilo.", "Klimabilanz sehen", "klima treibhausgas rindfleisch vergleich", False),
        ]),
        ("unterwegs", "Unterwegs", "Für die Reise, das Restaurant und das Gespräch am Familientisch.", [
            ("Vegan auf Reisen", REISE_BASE, "„Ich bin vegan“ und die wichtigsten Sätze in 12 Sprachen, zum Vorlesen oder Zeigen im Restaurant.", "Spickzettel öffnen", "urlaub restaurant sprache uebersetzung englisch spanisch", True),
            ("Vegan-Vokabeln", VOK_BASE, "Begriffe rund um Tierschutz und Veganismus in 12 Sprachen lernen, mit Karteikarten, Quiz und Glossar.", "Vokabeln lernen", "sprachen glossar lernen quiz", True),
            ("Weihnachtsbrief", WB_BASE, "Ein Brief, der wie Post vom alten Freund beginnt und zum veganen Festessen einlädt. Als PDF, Ausdruck oder E-Mail.", "Brief schreiben", "weihnachten fest familie brief streich gans karpfen menue", True),
            ("Veganizer", VEG_BASE, "Ruhige, fundierte Antworten auf die häufigsten Sprüche gegen Veganer, mit Studien und Links, zum Teilen per WhatsApp.", "Onkel Bernd kontern", "argumente sprueche antworten konter diskussion", False),
        ]),
        ("creator", "Creator", "Für vegane, Tierschutz- und Food-Accounts auf Instagram, TikTok und Co.", [
            ("Schriftarten-Generator", FONT_BASE, "Text in 18 Stilen kopieren: fett, kursiv, Schreibschrift, durchgestrichen, kopfüber und mehr.", "Schrift stylen", "fonts bio caption instagram", False),
            ("Bild freistellen", FREI_BASE, "Hintergrund automatisch entfernen, komplett im Browser und ohne Upload, als transparentes PNG.", "Bild freistellen", "hintergrund entfernen png produktbild", False),
            ("Hashtag-Helfer", HASH_BASE, "Kuratierte vegane Hashtag-Sets nach Thema, auf Deutsch und Englisch, zum Auswählen und Kopieren.", "Hashtags finden", "hashtags reichweite instagram tiktok", False),
            ("Creator-Bereich", CREATOR_BASE, "Alle Tools für deinen veganen Account an einem Ort.", "Bereich ansehen", "creator social media", False),
        ]),
    ]
    total = sum(len(g[3]) for g in groups) - 1  # der Creator-Bereich ist eine Übersicht, kein eigenes Tool
    secs = ""
    for gid, gtitle, gdesc, tools in groups:
        cards = "".join(
            f'''
      <a class="toolcard" href="{url(p)}" data-k="{esc(kw)}" data-t="{esc(t)}">
        <h3>{esc(t)}{' <span class="badge">Neu</span>' if new else ''}</h3>
        <p>{esc(d)}</p>
        <span class="meta">{esc(cta)} →</span>
      </a>''' for t, p, d, cta, kw, new in tools
        )
        secs += f'''
<section class="hubsec" id="{gid}">
  <div class="hubsec__head">
    <h2>{esc(gtitle)}</h2>
    <p>{esc(gdesc)}</p>
  </div>
  <div class="toolcards">{cards}
  </div>
</section>
'''
    jump = "".join(f'<a class="chip" href="#{gid}">{esc(gtitle)}</a>' for gid, gtitle, _, _ in groups)
    body = site_header("Tools") + f"""
<section class="hero left">
  <div class="eyebrow">Kleine Helfer für den veganen Alltag</div>
  <h1>Vegane <span class="q">Tools.</span></h1>
  <p class="sub">{total} Checker, Rechner und Helfer für die Fragen aus Supermarkt und Küche. Alles kostenlos, ohne Anmeldung, direkt im Browser, keine App nötig.</p>
  <div class="hubtools">
    <label class="hubfind"><span class="sr">Tool suchen</span>{icon("search")}<input id="toolq" type="search" autocomplete="off" placeholder="Tool suchen, z. B. Protein oder Wein"></label>
    {jump}
  </div>
  <p class="sub--hint" id="toolcount" aria-live="polite"></p>
  <div class="recent" id="recent" hidden><span class="label">Zuletzt genutzt</span><span class="recent" id="recent-list"></span></div>
</section>
{secs}
<p class="hubnone" id="toolnone" hidden>Dazu gibt es noch kein Tool. Wenn dir eins fehlt, das dir den veganen Alltag leichter machen würde, <a class="tl" href="{MAIN_SITE}/kontakt/">sag uns Bescheid</a>.</p>

<section class="section">
  <h2>Mehr von This Is Vegan</h2>
  <p class="lead">Die Tools gehören zum <em>This-Is-Vegan</em>-Magazin. Dort findest du Tests, Guides und Rezepte rund um den veganen Alltag. Wir bauen die Tool-Sammlung Stück für Stück aus. Wenn dir ein Tool fehlt, <a href="{MAIN_SITE}/kontakt/">sag uns Bescheid</a>.</p>
  <div class="linklist">
""" + "\n".join(
        f'    <a href="{href}">{esc(t)}<span class="arrow">→</span></a>' for t, href in READ_MORE
    ) + f"""
    <a href="{MAIN_SITE}/">Zum Magazin<span class="arrow">→</span></a>
  </div>
</section>

<aside class="nlline" aria-labelledby="nlline-h">
  <div>
    <h2 class="nodot" id="nlline-h">Der Newsletter</h2>
    <p>Einmal pro Woche das Beste aus dem Magazin: Recherchen, Tests und Rezepte. Kostenlos, jederzeit abbestellbar.</p>
  </div>
  <a class="btn" href="{NEWSLETTER_URL}">Newsletter abonnieren →</a>
</aside>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{HUB_JS}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "Vegane Tools von This Is Vegan",
            "description": "Kostenlose Web-Tools für den veganen Alltag, vom E-Nummern-Checker bis zu weiteren Helfern.",
            "url": abs_url("/"),
            "isPartOf": {"@type": "WebSite", "name": "This Is Vegan", "url": MAIN_SITE},
            "mainEntity": {
                "@type": "ItemList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "E-Nummern-Checker: Ist das vegan?",
                        "url": abs_url("/e-nummern/"),
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Vegan-Ersatz-Finder",
                        "url": abs_url(ERSATZ_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": "Veganer Nährstoff-Rechner",
                        "url": abs_url(NAEHR_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 4,
                        "name": "Veganer Impact-Rechner",
                        "url": abs_url(IMPACT_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 5,
                        "name": "Ist das vegan? Lebensmittel-Checker",
                        "url": abs_url(FOOD_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 6,
                        "name": "Vegan-Saisonkalender",
                        "url": abs_url(SAISON_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 7,
                        "name": "Pflanzendrink-Vergleich",
                        "url": abs_url(PFLANZ_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 8,
                        "name": "Vegane Protein-Tabelle",
                        "url": abs_url(PROT_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 9,
                        "name": "CO2-Fußabdruck von Lebensmitteln",
                        "url": abs_url(CO2_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 10,
                        "name": "Protein-pro-Mahlzeit-Rechner",
                        "url": abs_url(MEAL_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 11,
                        "name": "Veganizer: Antworten auf Anti-Vegan-Sprüche",
                        "url": abs_url(VEG_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 12,
                        "name": "Schriftarten-Generator für Creator",
                        "url": abs_url(FONT_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 13,
                        "name": "Bild freistellen",
                        "url": abs_url(FREI_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 14,
                        "name": "Vegane Hashtags",
                        "url": abs_url(HASH_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 15,
                        "name": "Versteckte tierische Zutaten erkennen",
                        "url": abs_url(VZUT_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 16,
                        "name": "Vegan auf Reisen: Sprach-Spickzettel",
                        "url": abs_url(REISE_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 17,
                        "name": "Ist mein Getränk vegan? Wein, Bier und Co.",
                        "url": abs_url(GET_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 18,
                        "name": "Vegane Materialien: Stoff-Check",
                        "url": abs_url(MAT_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 19,
                        "name": "Vegane Einkaufsliste: Starter-Küche",
                        "url": abs_url(EINK_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 20,
                        "name": "Vegan- & Tierschutz-Vokabeln in 12 Sprachen",
                        "url": abs_url(VOK_BASE),
                    },
                    {
                        "@type": "ListItem",
                        "position": 21,
                        "name": "Weihnachtsbrief-Generator",
                        "url": abs_url(WB_BASE),
                    },
                ],
            },
        }
    ]
    return page(
        "Vegane Tools & Rechner: kostenlose Helfer | This Is Vegan",
        f"Kostenlose vegane Tools, Rechner und Checker für den Alltag: ist das vegan, E-Nummern, Nährstoffe, Pflanzendrinks und mehr. Ohne Anmeldung, direkt im Browser.",
        "/",
        body,
        jsonld,
    )


def build_checker(meta, adds):
    order = {"no": 0, "maybe": 1, "yes": 2}
    sorted_adds = sorted(adds, key=lambda a: (order[a["status"]], _numkey(a["code"])))
    items = "\n".join(
        f'    <a class="item {a["status"]}" href="{url("/e-nummern/" + slug(a["code"]) + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(a["code"])}</div>'
        f'<div class="nm">{esc(a["name"])}</div></div><span class="st">{LABEL[a["status"]]["t"]}</span></a>'
        for a in sorted_adds
    )
    compact = [
        {
            "n": a["code"], "name": a["name"], "k": a["class"], "s": a["status"],
            "info": a["info"], **({"note": a["note"]} if a.get("note") else {}),
            "u": url("/e-nummern/" + slug(a["code"]) + "/"),
        }
        for a in adds
    ]
    js = CHECKER_JS.replace("__DATA__", js_json(compact))
    counts = {s: sum(1 for a in adds if a["status"] == s) for s in ("yes", "no", "maybe")}

    body = site_header("E-Nummern-Checker") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>E-Nummern-Checker</nav>
<section class="hero">
  <div class="eyebrow">Steh nicht mehr ratlos im Supermarkt</div>
  <h1>Ist das <span class="q">vegan?</span></h1>
  <p class="sub">E-Nummer oder Zutat eingeben und sofort sehen, ob der Zusatzstoff vegan, nicht vegan oder grenzwertig ist.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="q" type="text" autocomplete="off" placeholder="z. B. E471, Gelatine oder Karmin" aria-label="E-Nummer oder Zutat suchen">
      <button class="go" id="go">Prüfen</button>
    </div>
  </div>

  <div class="chips">
    <span>Häufig gesucht:</span>
    <button class="chip" data-c="E120">E120 Karmin</button>
    <button class="chip" data-c="E471">E471</button>
    <button class="chip" data-c="E441">Gelatine</button>
    <button class="chip" data-c="E270">Milchsäure</button>
    <button class="chip" data-c="E621">Glutamat</button>
    <button class="chip" data-c="E920">L-Cystein</button>
  </div>

  <div id="result" aria-live="polite"></div>
</section>

<section class="listsec">
  <div class="listhead">
    <div>
      <h2>Alle Zusatzstoffe</h2>
      <p>{len(adds)} Einträge: {counts['yes']} vegan, {counts['maybe']} herkunftsabhängig, {counts['no']} immer tierisch. Tippe einen Eintrag an für die Details.</p>
    </div>
    <div class="filters" id="filters">
      <button class="filt active" data-f="all">Alle</button>
      <button class="filt s-yes" data-f="yes"><span class="swatch"></span>Vegan</button>
      <button class="filt s-maybe" data-f="maybe"><span class="swatch"></span>Kommt drauf an</button>
      <button class="filt s-no" data-f="no"><span class="swatch"></span>Nicht vegan</button>
    </div>
  </div>
  <div class="grid" id="grid">
{items}
    <div class="empty">Keine Einträge in diesem Filter.</div>
  </div>
</section>

<section class="section">
  <h2>Die häufigsten Verwechslungen</h2>
  <p class="prose"><b>Milchsäure (E270) ist vegan.</b> Sie klingt tierisch, entsteht aber durch Fermentation von Zucker und steckt auch in Sauerkraut. Mit Milch hat sie nichts zu tun.</p>
  <p class="prose"><b>Glutamat (E621) ist vegan.</b> Trotz schlechtem Ruf wird MSG durch Fermentation von pflanzlicher Stärke oder Melasse hergestellt.</p>
  <p class="prose"><b>E471 ist die häufigste Falle.</b> Die Mono- und Diglyceride können aus tierischen oder pflanzlichen Fetten stammen, und auf der Verpackung steht es nicht. Ohne Vegan-Label hilft nur die Nachfrage beim Hersteller.</p>
  <p class="prose"><b>L-Cystein (E920) steckt oft in Brötchen.</b> Es wird häufig aus Schweineborsten oder Federn gewonnen, zunehmend aber auch mikrobiell. Als technisches Hilfsmittel muss es oft nicht mal deklariert werden.</p>
</section>
""" + site_footer(meta) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "E-Nummern-Checker: Ist das vegan?",
            "url": abs_url("/e-nummern/"),
            "applicationCategory": "UtilityApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Kostenloser Checker für {len(adds)} Lebensmittelzusatzstoffe: E-Nummer eingeben und sofort sehen, ob der Stoff vegan ist.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": "Ist Milchsäure (E270) vegan?",
                    "acceptedAnswer": {"@type": "Answer", "text": "Ja. Milchsäure klingt tierisch, entsteht aber durch Fermentation von Zucker und steckt auch in Sauerkraut. Mit Milch hat sie nichts zu tun."},
                },
                {
                    "@type": "Question",
                    "name": "Ist Glutamat (E621) vegan?",
                    "acceptedAnswer": {"@type": "Answer", "text": "Ja. Mononatriumglutamat wird durch Fermentation von pflanzlicher Stärke oder Melasse hergestellt und ist trotz schlechtem Ruf nicht tierisch."},
                },
                {
                    "@type": "Question",
                    "name": "Ist E471 vegan?",
                    "acceptedAnswer": {"@type": "Answer", "text": "Nicht automatisch. Die Mono- und Diglyceride von Speisefettsäuren können aus tierischen oder pflanzlichen Fetten stammen. Ohne Vegan-Label hilft nur die Nachfrage beim Hersteller."},
                },
                {
                    "@type": "Question",
                    "name": "Welche E-Nummern sind nie vegan?",
                    "acceptedAnswer": {"@type": "Answer", "text": "Immer tierischen Ursprungs sind E120 (Karmin), E441 (Gelatine), E542 (Knochenphosphat), E901 (Bienenwachs), E904 (Schellack), E913 (Lanolin), E966 (Lactit) und E1105 (Lysozym)."},
                },
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "E-Nummern-Checker", "item": abs_url("/e-nummern/")},
            ],
        },
    ]
    return page(
        "E-Nummern-Checker: Ist das vegan? | This Is Vegan",
        f"E-Nummer oder Zutat eingeben und in Sekunden sehen, ob ein Zusatzstoff vegan ist. {len(adds)} E-Nummern mit Erklärung. Kostenlos, ohne Anmeldung.",
        "/e-nummern/",
        body,
        jsonld,
    )


def _numkey(code):
    num = "".join(c for c in code[1:] if c.isdigit())
    suffix = "".join(c for c in code[1:] if not c.isdigit())
    return (int(num), suffix)


def related_additives(a, adds, n=6):
    others = [x for x in adds if x["code"] != a["code"]]
    same_class = [x for x in others if x["class"] == a["class"]]
    same_status = [x for x in others if x["status"] == a["status"] and x["class"] != a["class"]]
    rel = same_class[:n]
    for x in same_status:
        if len(rel) >= n:
            break
        rel.append(x)
    return rel[:n]


def build_detail(a, meta, adds):
    code, name, status = a["code"], a["name"], a["status"]
    L = LABEL[status]
    s = slug(code)
    path = f"/e-nummern/{s}/"
    title = f"{code} vegan? – {name} | This Is Vegan"
    desc = meta_description(a)
    note_html = ""
    if a.get("note"):
        note_html = f'<div class="note"><span>!</span><span><b>Gut zu wissen:</b> {esc(a["note"])}</span></div>'
    guide = STATUS_GUIDE[status].format(code=code)
    blurb = CLASS_BLURB.get(a["class"], "")
    rel = related_additives(a, adds)
    rel_html = "\n".join(
        f'    <a class="item {x["status"]}" href="{url("/e-nummern/" + slug(x["code"]) + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(x["code"])}</div>'
        f'<div class="nm">{esc(x["name"])}</div></div><span class="st">{LABEL[x["status"]]["t"]}</span></a>'
        for x in rel
    )
    # pro Seite zwei wechselnde Magazin-Links, damit nicht jede Seite identisch verlinkt
    idx = sum(ord(c) for c in code)
    picks = [READ_MORE[idx % 4], READ_MORE[(idx + 1) % 4]]
    read_html = "\n".join(
        f'    <a href="{href}">{esc(t)}<span class="arrow">→</span></a>' for t, href in picks
    )

    answer_text = f"{L['t']}: {a['info']}"
    if a.get("note"):
        answer_text += f" {a['note']}"

    body = site_header("E-Nummern-Checker") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url('/e-nummern/')}">E-Nummern-Checker</a><span>›</span>{esc(code)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(a["class"])} · E-Nummern-Check</div>
  <h1 class="detail">Ist {esc(code)} <span class="q">vegan?</span></h1>
</section>

<div class="result--static" id="result">
  <div class="card">
    <div class="verdict {status}">
      <div class="mark">{L["icon"]}</div>
      <div class="vtext">{L["t"]}<small>{L["s"]}</small></div>
    </div>
    <div class="card-body">
      <div class="enum">{esc(code)}</div>
      <div class="ename">{esc(name)}</div>
      <span class="klasse">{esc(a["class"])}</span>
      <p class="info">{esc(a["info"])}</p>
      {note_html}
    </div>
  </div>
</div>

<section class="section">
  <h2>Was heißt das für dich?</h2>
  <p class="prose">{esc(guide)}</p>
</section>

<section class="section">
  <h2>Wofür wird {esc(code)} eingesetzt?</h2>
  <p class="prose">{esc(name)} gehört zur Gruppe der Zusatzstoffe mit der Funktion {esc(a["class"])}. {esc(blurb)}</p>
</section>

<section class="section">
  <h2>Ähnliche Zusatzstoffe</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Anderen Zusatzstoff prüfen?</h2>
    <p>Der E-Nummern-Checker kennt {len(adds)} Zusatzstoffe und zeigt dir sofort die Einordnung.</p>
  </div>
  <a class="btn" href="{url('/e-nummern/')}">Zum Checker →</a>
</div>

""" + site_footer(meta)

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"Ist {code} vegan?",
                    "acceptedAnswer": {"@type": "Answer", "text": answer_text},
                }
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "E-Nummern-Checker", "item": abs_url("/e-nummern/")},
                {"@type": "ListItem", "position": 3, "name": code, "item": abs_url(path)},
            ],
        },
    ]
    return page(title, desc, path, body, jsonld, og_type="article")


ERSATZ_BASE = "/vegan-ersetzen/"

ERSATZ_POPULAR = ["Ei", "Butter", "Milch", "Schlagsahne", "Käse", "Gelatine"]


def build_ersatz_hub(meta, ings):
    sorted_ings = sorted(ings, key=lambda x: x["name"].lower())
    items = "\n".join(
        f'    <a class="item" href="{url(ERSATZ_BASE + i["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(i["name"])}</div>'
        f'<div class="nm">{esc(i["category"])}</div></div></a>'
        for i in sorted_ings
    )
    compact = [
        {
            "name": i["name"], "aka": i.get("aka", []), "intro": i.get("intro", ""),
            "subs": [
                {"name": s["name"], "ratio": s["ratio"], "bf": s.get("best_for", ""), "nt": s.get("note", "")}
                for s in i["substitutes"]
            ],
            "u": url(ERSATZ_BASE + i["slug"] + "/"),
        }
        for i in ings
    ]
    js = ERSATZ_JS.replace("__DATA__", js_json(compact))
    chips = "\n".join(f'    <button class="chip" data-c="{esc(c)}">{esc(c)}</button>' for c in ERSATZ_POPULAR)

    body = site_header("Vegan-Ersatz-Finder") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Vegan-Ersatz-Finder</nav>
<section class="hero">
  <div class="eyebrow">Kochen und Backen ohne Tierisches</div>
  <h1>Womit <span class="q">ersetzen?</span></h1>
  <p class="sub">Zutat eingeben und sofort die besten veganen Alternativen sehen, mit Menge und wofür sie sich am besten eignen.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="q" type="text" autocomplete="off" placeholder="z. B. Ei, Butter, Sahne oder Gelatine" aria-label="Zutat suchen, die du vegan ersetzen willst">
      <button class="go" id="go">Finden</button>
    </div>
  </div>

  <div class="chips">
    <span>Beliebt:</span>
{chips}
  </div>

  <div id="result" aria-live="polite"></div>
</section>

<section class="listsec">
  <div class="listhead">
    <div>
      <h2>Alle Zutaten</h2>
      <p>{len(ings)} Zutaten mit veganen Alternativen. Tipp antippen für alle Details.</p>
    </div>
  </div>
  <div class="grid" id="grid">
{items}
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Vegan-Ersatz-Finder",
            "url": abs_url(ERSATZ_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Kostenloser Finder für vegane Alternativen zu {len(ings)} Zutaten wie Ei, Butter, Milch und Käse, mit Mengenangaben.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Vegan-Ersatz-Finder", "item": abs_url(ERSATZ_BASE)},
            ],
        },
    ]
    return page(
        "Vegan ersetzen: der Ersatz-Finder für Ei, Butter, Milch und mehr | This Is Vegan",
        f"Zutat eingeben und die besten veganen Alternativen sehen, mit Menge und Einsatzzweck. {len(ings)} Zutaten von Ei bis Gelatine. Kostenlos, ohne Anmeldung.",
        ERSATZ_BASE,
        body,
        jsonld,
    )


def build_ersatz_detail(ing, meta, ings):
    name = ing["name"]
    s = ing["slug"]
    path = ERSATZ_BASE + s + "/"
    subs = ing["substitutes"]
    top = subs[0]

    subs_html = "\n".join(
        f'    <div class="optcard"><div class="sname">{esc(x["name"])}'
        + (f'<span class="bf">{esc(x["best_for"])}</span>' if x.get("best_for") else "")
        + f'</div><div class="ratio">{esc(x["ratio"])}</div>'
        + (f'<div class="nt">{esc(x["note"])}</div>' if x.get("note") else "")
        + "</div>"
        for x in subs
    )

    related = [x for x in ings if x["category"] == ing["category"] and x["slug"] != s][:6]
    if len(related) < 4:
        related += [x for x in ings if x["slug"] != s and x not in related][: 4 - len(related)]
    rel_html = "\n".join(
        f'    <a class="item" href="{url(ERSATZ_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{esc(r["category"])}</div></div></a>'
        for r in related
    )

    read_links = ing.get("readmore", [])
    read_html = ""
    if read_links:
        read_html = (
            '<section class="section"><h2>Weiterlesen im Magazin</h2><div class="linklist">'
            + "".join(
                f'<a href="{MAIN_SITE}{href}">{esc(t)}<span class="arrow">→</span></a>'
                for t, href in read_links
            )
            + "</div></section>"
        )

    intro = ing.get("intro", "")
    answer = f"Am vielseitigsten ist {top['name']} ({top['ratio']}). Insgesamt gibt es {len(subs)} gute vegane Alternativen, je nachdem, was {name} im Rezept tun soll."
    af_block = (
        f'<section class="section"><h2>{esc(name)}-Ersatz kaufen</h2>'
        '<p class="lead">Viele Alternativen gibt es im Supermarkt oder online:</p>'
        '<div class="afbox">' + "".join(amazon_btn(x["name"] + " vegan", x["name"]) for x in subs[:3]) + '</div>'
        + AFFILIATE_DISCLOSURE + '</section>'
    )

    body = site_header("Vegan-Ersatz-Finder") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(ERSATZ_BASE)}">Vegan ersetzen</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(ing["category"])} · vegan ersetzen</div>
  <h1 class="detail">{esc(name)} vegan <span class="q">ersetzen</span></h1>
  <p class="sub">{esc(intro)}</p>
</section>

<div class="result--static" id="result">
  <div class="card"><div class="card-body">
    <div class="enum enum--sm">Die besten Alternativen</div>
    <div class="subs">
{subs_html}
    </div>
  </div></div>
</div>

{af_block}

<section class="section">
  <h2>Was eignet sich wofür?</h2>
  <div class="usecards">
""" + "\n".join(
        f'    <div class="usecard"><b>{esc(x["name"])}</b><span>{esc(x.get("best_for", "Allrounder"))}</span></div>'
        for x in subs
    ) + f"""
  </div>
</section>

<section class="section">
  <h2>Ähnliche Zutaten ersetzen</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Noch eine Zutat ersetzen?</h2>
    <p>Der Vegan-Ersatz-Finder kennt {len(ings)} Zutaten und zeigt dir sofort die passende Alternative.</p>
  </div>
  <a class="btn" href="{url(ERSATZ_BASE)}">Zum Finder →</a>
</div>

{read_html}
""" + site_footer(meta, full_disclaimer=False)

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"Wie kann ich {name} vegan ersetzen?",
                    "acceptedAnswer": {"@type": "Answer", "text": answer},
                }
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Vegan ersetzen", "item": abs_url(ERSATZ_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    desc = f"{name} vegan ersetzen: {len(subs)} Alternativen mit Menge und Einsatzzweck. Bester Allrounder: {top['name']}. Kostenlos im Ersatz-Finder von This Is Vegan."
    if len(desc) > 155:
        desc = f"{name} vegan ersetzen: {len(subs)} Alternativen mit Menge und Einsatzzweck, vom This-Is-Vegan-Ersatz-Finder."
    return page(
        f"{name} vegan ersetzen: die besten Alternativen | This Is Vegan",
        desc,
        path,
        body,
        jsonld,
        og_type="article",
    )


NAEHR_BASE = "/naehrstoffrechner/"


def _cover(n):
    return "z. B. " + ", ".join(s["food"] for s in n["sources"][:3])


def build_naehrstoff_hub(meta, nutrients):
    compact = [
        {
            "name": n["name"], "unit": n["unit"], "type": n["target_type"],
            "target": n.get("target"), "tf": n.get("target_female"), "tm": n.get("target_male"),
            "cover": _cover(n), "sup": n["supplement"]["level"],
            "u": url(NAEHR_BASE + n["slug"] + "/"),
        }
        for n in nutrients
    ]
    js = NAEHR_JS.replace("__DATA__", js_json(compact))

    blurbs = "\n".join(
        f'  <p class="prose"><b>{esc(n["name"])}.</b> {esc(n["intro"])} '
        f'<a class="tl" href="{url(NAEHR_BASE + n["slug"] + "/")}">Mehr →</a></p>'
        for n in nutrients
    )

    body = site_header("Nährstoff-Rechner") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Nährstoff-Rechner</nav>
<section class="hero">
  <div class="eyebrow">Dein veganer Nährstoff-Check</div>
  <h1>Deckst du deinen <span class="q">Bedarf?</span></h1>
  <p class="sub">Gewicht und Aktivität eingeben, sofort deine Richtwerte für die Nährstoffe sehen, auf die du vegan besonders achten solltest, mit den besten pflanzlichen Quellen.</p>

  <div class="calc">
    <div class="calc-grid">
      <div class="field">
        <label for="w">Dein Gewicht in kg</label>
        <input id="w" type="number" value="70" min="30" max="250" inputmode="numeric" aria-label="Gewicht in Kilogramm">
      </div>
      <div class="field">
        <label>Geschlecht</label>
        <div class="seg">
          <button type="button" data-sex="f" class="on">weiblich</button>
          <button type="button" data-sex="m">männlich</button>
        </div>
      </div>
    </div>
    <div class="field">
      <label>Wie aktiv bist du?</label>
      <div class="seg">
        <button type="button" data-act="low">wenig aktiv</button>
        <button type="button" data-act="active" class="on">aktiv</button>
        <button type="button" data-act="sport">Sport oder Kraft</button>
      </div>
    </div>
  </div>

  <div class="nresults" id="nresults"></div>
  <div class="infobox">{esc(meta["disclaimer"])}</div>
</section>

<section class="section">
  <h2>Warum genau diese sieben?</h2>
  <p class="lead">Die DGE nennt in ihrer <a class="tl" href="https://www.dge.de/fileadmin/dok/wissenschaft/positionen/DGE_Position_Neubewertung_Vegane_Ern%C3%A4hrung_EU_2024_60-84.pdf" target="_blank" rel="noopener">Position zur veganen Ernährung (2024)</a> eine ganze Reihe potenziell kritischer Nährstoffe. Zwei stechen heraus: B12 musst du immer supplementieren, bei Jod empfiehlt die DGE Veganern meist ein Supplement. Protein, Eisen, Zink, Omega-3 und Calcium bekommst du mit guter Auswahl über das Essen.</p>
  <p class="prose u-mt10">Ebenfalls auf der DGE-Liste stehen Selen, Riboflavin (Vitamin B2) und Vitamin D. Vitamin D betrifft alle, die wenig Sonne abbekommen, unabhängig von der Ernährung. Diese Nährstoffe sind im Rechner noch nicht drin.</p>
  <div class="u-mt16">
{blurbs}
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Veganer Nährstoff-Rechner",
            "url": abs_url(NAEHR_BASE),
            "applicationCategory": "HealthApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Berechnet Richtwerte nach DGE für Protein, B12, Jod, Eisen, Zink, Omega-3 und Calcium bei veganer Ernährung, mit den besten pflanzlichen Quellen.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Wie viel Protein brauche ich vegan?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Je nach Aktivität rund 0,8 bis 1,6 g pro Kilo Körpergewicht. Wenig aktiv 0,8 bis 1,0, aktiv 1,2 bis 1,4, bei Kraft- oder Ausdauersport 1,4 bis 1,6 g pro kg."}},
                {"@type": "Question", "name": "Muss ich B12 supplementieren?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Ja. B12 musst du bei veganer Ernährung immer über ein Supplement zuführen, da Pflanzen es nicht in verlässlicher Form liefern. Die DGE rät außerdem, den B12-Status regelmäßig kontrollieren zu lassen."}},
                {"@type": "Question", "name": "Welche Nährstoffe sind bei veganer Ernährung kritisch?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Laut DGE-Position von 2024 haben Vitamin B12 und Jod eine Sonderstellung: B12 muss immer supplementiert werden, bei Jod empfiehlt die DGE Veganern meist 100 µg pro Tag als Supplement. Potenziell kritisch sind außerdem Protein, langkettige Omega-3-Fettsäuren, Vitamin D, Riboflavin, Calcium, Eisen, Zink und Selen."}},
                {"@type": "Question", "name": "Brauche ich als Veganer ein Jod-Supplement?",
                 "acceptedAnswer": {"@type": "Answer", "text": "In den meisten Fällen ja. Die DGE empfiehlt Veganern 100 µg Jod pro Tag als Supplement, wenn sie nicht genug jodhaltige Lebensmittel essen, am besten ärztlich abgesprochen. Jodsalz allein reicht laut DGE nicht aus. Der Referenzwert für Erwachsene liegt seit 2025 bei 150 µg pro Tag."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Nährstoff-Rechner", "item": abs_url(NAEHR_BASE)},
            ],
        },
    ]
    return page(
        "Veganer Nährstoff-Rechner: dein Bedarf in 10 Sekunden | This Is Vegan",
        "Gewicht und Aktivität eingeben und sehen, wie viel Protein, B12, Jod, Eisen, Zink, Omega-3 und Calcium du vegan brauchst. Mit DGE-Werten und Quellen.",
        NAEHR_BASE,
        body,
        jsonld,
    )


def build_naehrstoff_detail(n, meta, nutrients):
    name = n["name"]
    s = n["slug"]
    path = NAEHR_BASE + s + "/"
    sup = n["supplement"]
    sup_class = "b-ess" if sup["level"] == "essenziell" else "b-opt"

    sources_html = "\n".join(
        f'    <div class="usecard"><b>{esc(src["food"])}</b><span>{esc(src["amount"])}</span></div>'
        for src in n["sources"]
    )
    related = [x for x in nutrients if x["slug"] != s]
    rel_html = "\n".join(
        f'    <a class="item" href="{url(NAEHR_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{esc(r["unit"])}</div></div></a>'
        for r in related
    )
    read_links = n.get("readmore", [])
    read_html = ""
    if read_links:
        read_html = (
            '<section class="section"><h2>Weiterlesen im Magazin</h2><div class="linklist">'
            + "".join(f'<a href="{MAIN_SITE}{href}">{esc(t)}<span class="arrow">→</span></a>' for t, href in read_links)
            + "</div></section>"
        )

    # Affiliate nur für echte Supplemente, Nutri+ als erster Pick (Markenvorgabe)
    af_block = ""
    amzn_terms = None
    if "b12" in s.lower():
        amzn_terms = ("Nutri+ Vitamin B12 vegan", "veganes Vitamin B12")
    elif "omega" in s.lower():
        amzn_terms = ("Nutri+ Omega-3 Algenöl vegan", "Omega-3 Algenöl vegan")
    if amzn_terms:
        af_block = (
            '<section class="section"><h2>Passende Supplemente</h2>'
            '<p class="lead">Wenn du ergänzt, achte auf rein pflanzliche Produkte. Unsere Empfehlung zuerst:</p>'
            '<div class="afbox">' + amazon_btn(amzn_terms[0], "Nutri+ bei Amazon")
            + amazon_btn(amzn_terms[1], "Weitere Optionen") + '</div>' + AFFILIATE_DISCLOSURE + '</section>'
        )

    # Jod: kein Nutri+-Produkt, deshalb nur eine neutrale Suche nach 100-µg-Tabletten (BfR-Höchstmenge)
    if s == "jod":
        af_block = (
            '<section class="section"><h2>Passende Supplemente</h2>'
            '<p class="lead">Die DGE rät Veganern zu 100 µg Jod pro Tag, am besten ärztlich abgesprochen. '
            'Für Nahrungsergänzungsmittel schlägt das BfR höchstens 100 µg pro Tagesdosis vor, achte also auf die Dosierung.</p>'
            '<div class="afbox">' + amazon_btn("Jod 100 µg vegan Tabletten", "Jod-Tabletten bei Amazon") + '</div>'
            + AFFILIATE_DISCLOSURE + '</section>'
        )

    body = site_header("Nährstoff-Rechner") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(NAEHR_BASE)}">Nährstoff-Rechner</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">Vegan versorgt</div>
  <h1 class="detail">{esc(name)} <span class="q">vegan</span> decken</h1>
  <p class="sub">{esc(n["intro"])}</p>
</section>

<section class="section">
  <h2>Wie viel brauchst du?</h2>
  <p class="prose">{esc(n["targets"])}</p>
  <div class="infobox"><b>{esc(sup["level"].capitalize())}:</b> {esc(sup["text"])}</div>
</section>

<section class="section">
  <h2>Warum es zählt</h2>
  <p class="prose">{esc(n["why"])}</p>
</section>

<section class="section">
  <h2>Die besten pflanzlichen Quellen</h2>
  <div class="usecards">
{sources_html}
  </div>
  <div class="infobox"><b>Tipp:</b> {esc(n["tip"])}</div>
</section>

{af_block}

<section class="section">
  <h2>Weitere Nährstoffe</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Deinen Bedarf berechnen?</h2>
    <p>Der Nährstoff-Rechner zeigt dir deine persönlichen Richtwerte in zehn Sekunden.</p>
  </div>
  <a class="btn" href="{url(NAEHR_BASE)}">Zum Rechner →</a>
</div>

{read_html}
""" + site_footer(meta, full_disclaimer=False)

    answer = n["targets"]
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Wie viel {name} brauchen Veganer?",
                 "acceptedAnswer": {"@type": "Answer", "text": answer}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Nährstoff-Rechner", "item": abs_url(NAEHR_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    first = n["intro"].split(". ")[0].rstrip(".") + "."
    desc = f"{name} vegan decken: Bedarf, beste pflanzliche Quellen und Tipps. {first}"
    if len(desc) > 155:
        desc = f"{name} vegan: Bedarf, beste pflanzliche Quellen und Tipps zur Versorgung. Vom This-Is-Vegan-Nährstoff-Rechner."
    titles = {
        "protein": "Veganer Proteinbedarf: wie viel brauchst du wirklich? | This Is Vegan",
        "b12": "Vitamin B12 vegan: Bedarf, Quellen und Supplement | This Is Vegan",
        "jod": "Jod vegan: Bedarf, Jodsalz und Supplement | This Is Vegan",
        "zink": "Zink vegan: Bedarf, Quellen und Phytat-Trick | This Is Vegan",
        "eisen": "Eisen vegan: Bedarf und die besten Quellen | This Is Vegan",
        "omega-3": "Omega-3 vegan: ALA, EPA, DHA und Algenöl | This Is Vegan",
        "calcium": "Calcium vegan: Bedarf ohne Milch decken | This Is Vegan",
    }
    return page(titles.get(s, f"{name} vegan: Bedarf und Quellen | This Is Vegan"), desc, path, body, jsonld, og_type="article")


FOOD_BASE = "/ist-das-vegan/"

FOOD_LABEL = {
    "yes": {"t": "In der Regel vegan", "s": "meist ohne Tierisches", "icon": "✓"},
    "maybe": {"t": "Kommt drauf an", "s": "oft versteckt tierisch", "icon": "?"},
    "no": {"t": "Meist nicht vegan", "s": "enthält in der Regel Tierisches", "icon": "✕"},
}

FOOD_POPULAR = ["Wein", "Pommes frites", "Brot", "Gummibärchen", "Dunkle Schokolade", "Honig"]


def build_food_hub(meta, foods):
    order = {"no": 0, "maybe": 1, "yes": 2}
    sorted_foods = sorted(foods, key=lambda x: (order[x["status"]], x["name"].lower()))
    items = "\n".join(
        f'    <a class="item {f["status"]}" href="{url(FOOD_BASE + f["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(f["name"])}</div>'
        f'<div class="nm">{esc(f["category"])}</div></div><span class="st">{FOOD_LABEL[f["status"]]["t"]}</span></a>'
        for f in sorted_foods
    )
    compact = [
        {"name": f["name"], "aka": f.get("aka", []), "cat": f["category"], "s": f["status"],
         "info": f["info"], **({"note": f["note"]} if f.get("note") else {}),
         "u": url(FOOD_BASE + f["slug"] + "/")}
        for f in foods
    ]
    js = FOOD_JS.replace("__DATA__", js_json(compact))
    chips = "\n".join(f'    <button class="chip" data-c="{esc(c)}">{esc(c)}</button>' for c in FOOD_POPULAR)
    counts = {s: sum(1 for f in foods if f["status"] == s) for s in ("yes", "no", "maybe")}

    body = site_header("Ist das vegan?") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Ist das vegan?</nav>
<section class="hero">
  <div class="eyebrow">Der schnelle Check fürs Regal</div>
  <h1>Ist das <span class="q">vegan?</span></h1>
  <p class="sub">Lebensmittel eingeben und sofort sehen, ob es in der Regel vegan ist, wo die versteckten Fallen liegen und worauf du achten musst.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="q" type="text" autocomplete="off" placeholder="z. B. Wein, Brot oder Gummibärchen" aria-label="Lebensmittel suchen">
      <button class="go" id="go">Prüfen</button>
    </div>
  </div>

  <div class="chips">
    <span>Häufig gesucht:</span>
{chips}
  </div>

  <div id="result" aria-live="polite"></div>
</section>

<section class="listsec">
  <div class="listhead">
    <div>
      <h2>Alle Lebensmittel</h2>
      <p>{len(foods)} Einträge: {counts['yes']} meist vegan, {counts['maybe']} kommt drauf an, {counts['no']} meist nicht vegan.</p>
    </div>
    <div class="filters" id="filters">
      <button class="filt active" data-f="all">Alle</button>
      <button class="filt s-yes" data-f="yes"><span class="swatch"></span>Vegan</button>
      <button class="filt s-maybe" data-f="maybe"><span class="swatch"></span>Kommt drauf an</button>
      <button class="filt s-no" data-f="no"><span class="swatch"></span>Nicht vegan</button>
    </div>
  </div>
  <div class="grid" id="grid">
{items}
    <div class="empty">Keine Einträge in diesem Filter.</div>
  </div>
</section>
""" + site_footer(meta) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Ist das vegan? Lebensmittel-Checker",
            "url": abs_url(FOOD_BASE),
            "applicationCategory": "UtilityApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Checker für {len(foods)} Lebensmittel: sofort sehen, ob ein Produkt vegan ist und wo die versteckten tierischen Zutaten liegen.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Ist das vegan?", "item": abs_url(FOOD_BASE)},
            ],
        },
    ]
    return page(
        "Ist das vegan? Der Lebensmittel-Checker | This Is Vegan",
        f"Lebensmittel eingeben und sofort sehen, ob es vegan ist, von Wein über Brot bis Gummibärchen. {len(foods)} Produkte mit den versteckten Fallen. Kostenlos.",
        FOOD_BASE,
        body,
        jsonld,
    )


def build_food_detail(f, meta, foods):
    name = f["name"]
    s = f["slug"]
    status = f["status"]
    path = FOOD_BASE + s + "/"
    L = FOOD_LABEL[status]
    note_html = ""
    if f.get("note"):
        note_html = f'<div class="note"><span>!</span><span><b>Achte drauf:</b> {esc(f["note"])}</span></div>'

    related = [x for x in foods if x["category"] == f["category"] and x["slug"] != s][:6]
    if len(related) < 4:
        related += [x for x in foods if x["slug"] != s and x not in related][: 4 - len(related)]
    rel_html = "\n".join(
        f'    <a class="item {r["status"]}" href="{url(FOOD_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{esc(r["category"])}</div></div><span class="st">{FOOD_LABEL[r["status"]]["t"]}</span></a>'
        for r in related
    )

    verdict_long = {
        "yes": f"{name} ist in der Regel vegan. Du kannst meist ohne langes Prüfen zugreifen, ein kurzer Blick auf die Zutatenliste schadet bei verarbeiteten Produkten trotzdem nie.",
        "maybe": f"Ob {name} vegan ist, hängt vom Produkt ab. Es gibt vegane und nicht vegane Varianten, und die Herkunft steht nicht immer offensichtlich auf der Packung. Im Zweifel hilft das Vegan-Siegel.",
        "no": f"{name} ist in der klassischen Form nicht vegan. Die gute Nachricht: Für fast alles gibt es heute eine pflanzliche Alternative, oft direkt daneben im Regal.",
    }[status]

    body = site_header("Ist das vegan?") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(FOOD_BASE)}">Ist das vegan?</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(f["category"])} · Vegan-Ratgeber</div>
  <h1 class="detail">Ist {esc(name)} <span class="q">vegan?</span></h1>
</section>

<div class="result--static" id="result">
  <div class="card">
    <div class="verdict {status}">
      <div class="mark">{L["icon"]}</div>
      <div class="vtext">{L["t"]}<small>{L["s"]}</small></div>
    </div>
    <div class="card-body">
      <div class="enum">{esc(name)}</div>
      <span class="klasse">{esc(f["category"])}</span>
      <p class="info">{esc(f["info"])}</p>
      {note_html}
    </div>
  </div>
</div>

<section class="section">
  <h2>Was heißt das für dich?</h2>
  <p class="prose">{esc(verdict_long)}</p>
</section>

<section class="section">
  <h2>Ähnliche Lebensmittel</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Noch was prüfen?</h2>
    <p>Der Checker kennt {len(foods)} Lebensmittel und zeigt dir sofort, ob etwas vegan ist.</p>
  </div>
  <a class="btn" href="{url(FOOD_BASE)}">Zum Checker →</a>
</div>
""" + site_footer(meta)

    answer = f"{L['t']}. {f['info']}"
    if f.get("note"):
        answer += f" {f['note']}"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Ist {name} vegan?",
                 "acceptedAnswer": {"@type": "Answer", "text": answer}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Ist das vegan?", "item": abs_url(FOOD_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    lead = {"yes": f"{name} ist in der Regel vegan.", "maybe": f"{name} ist nicht immer vegan.", "no": f"{name} ist meist nicht vegan."}[status]
    desc = f"{lead} {f['info']} Status, Erklärung und Fallen im Vegan-Ratgeber von This Is Vegan."
    if len(desc) > 155:
        desc = f"{lead} {f['info']}"
        if len(desc) > 155:
            desc = desc[:152].rstrip() + "..."
    return page(f"Ist {name} vegan? | This Is Vegan", desc, path, body, jsonld, og_type="article")


IMPACT_BASE = "/impact-rechner/"


def build_impact(meta):
    js = IMPACT_JS.replace("__DATA__", js_json(meta["werte"]))
    m = meta["methodik"]
    methodik_html = f'<p><b>So rechnen wir:</b> {esc(m["einleitung"])}</p>' + "".join(
        f'<p><b>{esc(g["name"])}:</b> {esc(g["text"])} Quelle: '
        f'<a href="{esc(g["url"])}" target="_blank" rel="noopener">{esc(g["quelle"])}</a>.</p>'
        for g in m["groessen"]
    ) + "".join(
        f'<p><b>{esc(h["name"])}:</b> {esc(h["text"])}</p>' for h in m["hinweise"]
    ) + f'<p>Stand der Prüfung: {esc(german_date(meta["lastUpdated"]))}.</p>'
    body = site_header("Impact-Rechner") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Impact-Rechner</nav>
<section class="hero">
  <div class="eyebrow">Zahlen, die motivieren</div>
  <h1>Was du wirklich <span class="q">bewegst.</span></h1>
  <p class="sub">Gib ein, wie lange du schon vegan lebst, und sieh, was das rechnerisch für Klima, Tiere und Agrarfläche bedeutet.</p>

  <div class="iunit">
    <input id="amt" type="number" value="1" min="1" max="99999" inputmode="numeric" aria-label="Zeitraum">
    <div class="seg">
      <button type="button" data-unit="day">Tage</button>
      <button type="button" data-unit="month">Monate</button>
      <button type="button" data-unit="year" class="on">Jahre</button>
    </div>
  </div>

  <div class="stats" id="stats"></div>
  <div class="infobox">{methodik_html}</div>
</section>

<section class="section">
  <h2>So liest du die Zahlen</h2>
  <p class="prose">Klima und Landtiere summieren sich über die Zeit: Jeder vegane Tag zählt rechnerisch mit. Die Fläche summiert sich nicht. Eine vegane Ernährung beansprucht dauerhaft rund 990 m² weniger Agrarfläche, nach einem Monat genauso wie nach zehn Jahren.</p>
  <p class="prose">Alle Werte sind Durchschnittswerte für Deutschland und bewusst vorsichtig gewählt. Beim Klima kommen andere Quellen auf mehr, etwa WWF Deutschland 2021 auf rund 3,4 kg CO2e pro Tag. Die Quellen und alles, was nicht mitgezählt ist, stehen oben unter „So rechnen wir“.</p>
</section>

<section class="section">
  <h2>Mehr von This Is Vegan</h2>
  <div class="linklist">
""" + "\n".join(
        f'    <a href="{href}">{esc(t)}<span class="arrow">→</span></a>' for t, href in READ_MORE
    ) + f"""
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Veganer Impact-Rechner",
            "url": abs_url(IMPACT_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Zeigt für einen Zeitraum, was eine vegane gegenüber der durchschnittlichen Ernährung in Deutschland rechnerisch bedeutet: Treibhausgase, Landtiere und Agrarfläche, mit Quellen.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Wie viel CO2 verursacht eine vegane Ernährung weniger?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Im Vergleich zur durchschnittlichen Ernährung in Deutschland rund 2,2 kg CO2-Äquivalente pro Tag, also 0,81 Tonnen im Jahr. Grundlage ist der CO2-Rechner des Umweltbundesamts (Datenstand 2025): 1,57 Tonnen gegenüber 0,76 Tonnen pro Person und Jahr. Andere Studien nennen höhere Werte, WWF Deutschland 2021 etwa rund 3,4 kg pro Tag."}},
                {"@type": "Question", "name": "Wie viele Landtiere entfallen rechnerisch auf die Ernährung einer Person in Deutschland?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Rechnerisch rund 7 Landtiere pro Person und Jahr, überwiegend Hühner. Grundlage sind die Schlachtzahlen des Statistischen Bundesamts für 2023 (rund 750 Millionen Landtiere), umgerechnet über den Verzehr pro Kopf laut BLE. Fische und männliche Küken sind nicht mitgezählt. Die Zahl ist ein Durchschnittswert, einem einzelnen Menschen lässt sich kein einzelnes Tier zuordnen."}},
                {"@type": "Question", "name": "Wie viel Fläche braucht eine vegane Ernährung weniger?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Rund 990 m² Agrarfläche weniger, dauerhaft. WWF Deutschland (2021) nennt 2.022 m² pro Person und Jahr für die derzeitige und 1.030 m² für eine vegane Ernährungsweise. Das ist kein Tageswert, der sich aufsummiert, sondern eine feste Größe."}},
                {"@type": "Question", "name": "Warum zeigt der Rechner keine Wasserzahl?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Weil es dafür keine belastbare Grundlage gibt. Belegt sind in britischen Daten 370 bis 480 Liter pro Tag beim gesamten Wasserverbrauch, überwiegend Regenwasser. Beim knappen Bewässerungswasser findet eine Meta-Analyse nur 11,6 % weniger, einzelne Studien für Deutschland gar keinen Vorteil."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Impact-Rechner", "item": abs_url(IMPACT_BASE)},
            ],
        },
    ]
    return page(
        "Veganer Impact-Rechner: Klima, Tiere und Fläche in Zahlen | This Is Vegan",
        "Was vegane Ernährung in Deutschland rechnerisch bedeutet: 2,2 kg CO2e weniger pro Tag, rund 7 Landtiere pro Jahr, rund 990 m² weniger Agrarfläche. Mit Quellen.",
        IMPACT_BASE,
        body,
        jsonld,
    )


SAISON_BASE = "/saisonkalender/"
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
MONTH_SLUGS = ["januar", "februar", "maerz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"]
MONTH_ABBR = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def _produce_cards(items, m):
    if not items:
        return '<div class="empty show">In diesem Monat ist regional nichts dabei.</div>'
    out = []
    for d in items:
        lager = m not in d["f"] and m in d["l"]
        cls = "maybe" if lager else "yes"
        label = "aus dem Lager" if lager else "Freiland"
        out.append(
            f'    <div class="item {cls}"><span class="bar"></span><div>'
            f'<div class="en">{esc(d["name"])}</div><div class="nm">{label}</div></div></div>'
        )
    return "\n".join(out)


def build_saison_hub(meta, produce):
    compact = [{"name": p["name"], "type": p["type"], "f": p["f"], "l": p["l"]} for p in produce]
    js = SAISON_JS.replace("__DATA__", js_json(compact))
    month_btns = "\n".join(
        f'    <button type="button" data-m="{i+1}">{MONTH_ABBR[i]}</button>' for i in range(12)
    )
    month_links = "\n".join(
        f'    <a href="{url(SAISON_BASE + MONTH_SLUGS[i] + "/")}">{MONTHS[i]}<span class="arrow">→</span></a>'
        for i in range(12)
    )

    body = site_header("Saisonkalender") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Saisonkalender</nav>
<section class="hero">
  <div class="eyebrow">Regional und im richtigen Moment</div>
  <h1>Was hat gerade <span class="q">Saison?</span></h1>
  <p class="sub">Monat wählen und sehen, welches Obst und Gemüse regional gerade frisch vom Feld kommt oder aus dem Lager verfügbar ist.</p>
  <div class="months">
{month_btns}
  </div>
</section>

<section class="listsec">
  <h2 id="motitle">Saison</h2>
  <div class="subhead"><span class="swatch"></span>Gemüse</div>
  <div class="grid" id="gem"></div>
  <div class="subhead"><span class="swatch swatch--b"></span>Obst</div>
  <div class="grid" id="obs"></div>
  <div class="infobox">{esc(meta["disclaimer"])}</div>
</section>

<section class="section">
  <h2>Alle Monate</h2>
  <p class="lead">Jeder Monat hat seine eigene Saison-Seite mit allem, was frisch ist.</p>
  <div class="linklist linklist--grid">
{month_links}
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Vegan-Saisonkalender",
            "url": abs_url(SAISON_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Saisonkalender für regionales Obst und Gemüse in Deutschland, Monat für Monat, mit Freiland- und Lagerware.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Saisonkalender", "item": abs_url(SAISON_BASE)},
            ],
        },
    ]
    return page(
        "Vegan-Saisonkalender: was hat gerade Saison? | This Is Vegan",
        "Monat wählen und sehen, welches Obst und Gemüse regional gerade Saison hat, frisch vom Feld oder aus dem Lager. Kostenloser Saisonkalender für Deutschland.",
        SAISON_BASE,
        body,
        jsonld,
    )


def build_saison_month(idx, meta, produce):
    m = idx + 1
    month = MONTHS[idx]
    path = SAISON_BASE + MONTH_SLUGS[idx] + "/"
    in_season = [p for p in produce if m in p["f"] or m in p["l"]]
    gem = [p for p in in_season if p["type"] == "gemuese"]
    obs = [p for p in in_season if p["type"] == "obst"]

    prev_i, next_i = (idx - 1) % 12, (idx + 1) % 12
    names = ", ".join(p["name"] for p in in_season[:8])

    body = site_header("Saisonkalender") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(SAISON_BASE)}">Saisonkalender</a><span>›</span>{month}</nav>
<section class="hero left">
  <div class="eyebrow">Saisonkalender</div>
  <h1 class="detail">Saison im <span class="q">{month}</span></h1>
  <p class="sub">Diese {len(in_season)} Obst- und Gemüsesorten haben im {month} in Deutschland regional Saison, frisch vom Feld oder aus heimischer Lagerung.</p>
</section>

<section class="section">
  <div class="subhead"><span class="swatch"></span>Gemüse</div>
  <div class="grid">
{_produce_cards(gem, m)}
  </div>
</section>

<section class="section">
  <div class="subhead"><span class="swatch swatch--b"></span>Obst</div>
  <div class="grid">
{_produce_cards(obs, m)}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Anderer Monat?</h2>
    <p>Im interaktiven Kalender springst du mit einem Klick durch das ganze Jahr.</p>
  </div>
  <a class="btn" href="{url(SAISON_BASE)}">Zum Kalender →</a>
</div>

<section class="section">
  <h2>Weiter im Jahr</h2>
  <div class="linklist">
    <a href="{url(SAISON_BASE + MONTH_SLUGS[prev_i] + "/")}"><span class="arrow arrow--back">→</span>{MONTHS[prev_i]}</a>
    <a href="{url(SAISON_BASE + MONTH_SLUGS[next_i] + "/")}">{MONTHS[next_i]}<span class="arrow">→</span></a>
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False)

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Welches Obst und Gemüse hat im {month} Saison?",
                 "acceptedAnswer": {"@type": "Answer", "text": f"Im {month} haben unter anderem {names} regional Saison. Insgesamt sind es {len(in_season)} Sorten, frisch vom Feld oder aus dem Lager."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Saisonkalender", "item": abs_url(SAISON_BASE)},
                {"@type": "ListItem", "position": 3, "name": month, "item": abs_url(path)},
            ],
        },
    ]
    return page(
        f"Saisonkalender {month}: Obst und Gemüse mit Saison | This Is Vegan",
        f"Welches Obst und Gemüse hat im {month} Saison? {len(in_season)} regionale Sorten frisch vom Feld oder aus dem Lager, im veganen Saisonkalender von This Is Vegan.",
        path,
        body,
        jsonld,
        og_type="article",
    )


PFLANZ_BASE = "/pflanzendrink-vergleich/"
RATING_LABEL = {3: "top geeignet", 2: "gut geeignet", 1: "weniger geeignet"}


def build_drink_hub(meta, drinks, usecases):
    compact = [
        {"name": d["name"], "protein": d["protein"], "kcal": d["kcal"], "barista": d["barista"],
         "reason": d["reason"], "r": d["r"], "u": url(PFLANZ_BASE + d["slug"] + "/")}
        for d in drinks
    ]
    js = PFLANZ_JS.replace("__DATA__", js_json(compact))
    js = js.replace("__UC__", js_json(usecases))
    uc_btn_list = []
    for u in usecases:
        on = ' class="on"' if u["key"] == "kaffee" else ""
        uc_btn_list.append(f'    <button type="button" data-uc="{u["key"]}"{on}>{esc(u["label"])}</button>')
    uc_btns = "\n".join(uc_btn_list)
    detail_links = "\n".join(
        f'    <a href="{url(PFLANZ_BASE + d["slug"] + "/")}">{esc(d["name"])}<span class="arrow">→</span></a>'
        for d in sorted(drinks, key=lambda x: x["name"].lower())
    )

    body = site_header("Pflanzendrink-Vergleich") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Pflanzendrink-Vergleich</nav>
<section class="hero">
  <div class="eyebrow">Hafer, Soja, Mandel und Co.</div>
  <h1>Welcher Drink <span class="q">wofür?</span></h1>
  <p class="sub">Sag, wofür du den Pflanzendrink brauchst, und sieh, welcher am besten passt, mit Nährwerten und Klimabilanz.</p>
  <div class="months" role="group" aria-label="Einsatzzweck wählen">
{uc_btns}
  </div>
  <p class="sub sub--hint" id="uchint"></p>
</section>

<section class="listsec">
  <div class="subs" id="drinkout"></div>
  <div class="infobox">{esc(meta["disclaimer"])}</div>
</section>

<section class="section">
  <h2>Alle Drinks im Einzelporträt</h2>
  <div class="linklist linklist--grid">
{detail_links}
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Pflanzendrink-Vergleich",
            "url": abs_url(PFLANZ_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Vergleicht Hafer-, Soja-, Mandel- und weitere Pflanzendrinks nach Einsatzzweck, Nährwerten und Klimabilanz.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Welche Pflanzenmilch eignet sich am besten für Kaffee?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Haferdrink in der Barista-Variante schäumt am besten und gerinnt im Kaffee nicht. Auch Soja- und Erbsendrink mit Barista-Zusatz funktionieren gut."}},
                {"@type": "Question", "name": "Welcher Pflanzendrink hat am meisten Protein?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Sojadrink liegt mit rund 3,3 g pro 100 ml vorn, gefolgt von Erbsendrink mit etwa 2 g. Nuss- und Reisdrinks enthalten dagegen kaum Protein."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Pflanzendrink-Vergleich", "item": abs_url(PFLANZ_BASE)},
            ],
        },
    ]
    return page(
        "Pflanzendrink-Vergleich: welche Pflanzenmilch wofür? | This Is Vegan",
        "Hafer, Soja, Mandel und Co. im Vergleich: welcher Pflanzendrink für Kaffee, Backen, Protein oder Klima am besten passt. Mit Nährwerten. Kostenlos.",
        PFLANZ_BASE,
        body,
        jsonld,
    )


def build_drink_detail(d, meta, drinks, usecases):
    name = d["name"]
    s = d["slug"]
    path = PFLANZ_BASE + s + "/"
    rating_html = "\n".join(
        f'    <div class="usecard"><b>{esc(u["label"])}</b><span>{RATING_LABEL[d["r"][u["key"]]]}</span></div>'
        for u in usecases
    )
    related = [x for x in drinks if x["slug"] != s][:6]
    rel_html = "\n".join(
        f'    <a class="item" href="{url(PFLANZ_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{r["protein"]} g Protein · {r["kcal"]} kcal</div></div></a>'
        for r in related
    )
    barista = "Ja, in der Barista-Variante" if d["barista"] else "Eher nicht, schäumt schwach"

    body = site_header("Pflanzendrink-Vergleich") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(PFLANZ_BASE)}">Pflanzendrink-Vergleich</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">Im Pflanzendrink-Check</div>
  <h1 class="detail">{esc(name)} <span class="q">im Check</span></h1>
  <p class="sub">{esc(d["reason"])}</p>
</section>

<section class="section">
  <h2>Nährwerte pro 100 ml</h2>
  <div class="usecards">
    <div class="usecard"><b>{d["protein"]} g</b><span>Protein</span></div>
    <div class="usecard"><b>{d["kcal"]} kcal</b><span>Energie</span></div>
    <div class="usecard"><b>Kaffee</b><span>{esc(barista)}</span></div>
  </div>
</section>

<section class="section">
  <h2>Wofür eignet sich {esc(name)}?</h2>
  <div class="usecards">
{rating_html}
  </div>
</section>

<section class="section">
  <h2>Klima und Anbau</h2>
  <p class="prose">{esc(d["eco"])}</p>
</section>

<section class="section">
  <h2>{esc(name)} kaufen</h2>
  <p class="lead">Gibt es im Supermarkt, Bioladen und online. Ein paar Optionen:</p>
  <div class="afbox">{amazon_btn(name + " Pflanzendrink", name + " bei Amazon")}{(amazon_btn("Barista " + name, "Barista-Variante") if d.get("barista") else "")}</div>
  {AFFILIATE_DISCLOSURE}
</section>

<section class="section">
  <h2>Andere Drinks</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Den passenden Drink finden?</h2>
    <p>Im Vergleich siehst du je nach Einsatzzweck die beste Wahl.</p>
  </div>
  <a class="btn" href="{url(PFLANZ_BASE)}">Zum Vergleich →</a>
</div>
""" + site_footer(meta, full_disclaimer=False)

    best = max(usecases, key=lambda u: d["r"][u["key"]])
    answer = f"{d['reason']} Besonders gut eignet sich {name} {best['label'].lower()}. Pro 100 ml stecken rund {d['protein']} g Protein und {d['kcal']} kcal drin."
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Wofür eignet sich {name}?",
                 "acceptedAnswer": {"@type": "Answer", "text": answer}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Pflanzendrink-Vergleich", "item": abs_url(PFLANZ_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    return page(
        f"{name} im Check: Nährwerte, Eignung, Klima | This Is Vegan",
        f"{name} im Vergleich: Nährwerte, wofür er sich eignet und wie die Klimabilanz ist. {d['protein']} g Protein und {d['kcal']} kcal pro 100 ml.",
        path,
        body,
        jsonld,
        og_type="article",
    )


PROT_BASE = "/protein-tabelle/"


def _prot_num(p):
    return str(int(p)) if float(p) == int(p) else str(p)


def build_protein(meta, foods, categories):
    compact = [{"n": f["name"], "c": f["category"], "p": f["protein"]} for f in foods]
    js = PROT_JS.replace("__DATA__", js_json(compact))

    ranked = sorted(foods, key=lambda f: -f["protein"])
    top_names = {f["name"] for f in ranked[:3]}
    rows = "\n".join(
        f'    <div class="prow{" top" if f["name"] in top_names else ""}">'
        f'<div><div class="pname">{esc(f["name"])}</div><div class="pcat">{esc(f["category"])}</div></div>'
        f'<div class="pval">{_prot_num(f["protein"])}<small> g/100g</small></div></div>'
        for f in ranked
    )
    cat_chips = '    <button class="filt active" data-cat="all">Alle</button>\n' + "\n".join(
        f'    <button class="filt" data-cat="{esc(c)}">{esc(c)}</button>' for c in categories
    )

    body = site_header("Protein-Tabelle") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Protein-Tabelle</nav>
<section class="hero">
  <div class="eyebrow">Eiweiß ohne Tier</div>
  <h1>Wo steckt das <span class="q">Protein?</span></h1>
  <p class="sub">Die proteinreichsten pflanzlichen Lebensmittel auf einen Blick, durchsuchbar und sortierbar, mit Eiweiß pro 100 Gramm.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="pq" type="text" autocomplete="off" placeholder="z. B. Tofu, Linsen oder Haferflocken" aria-label="Lebensmittel suchen">
    </div>
  </div>

  <div class="psort">
    <div class="seg">
      <button type="button" data-sort="protein" class="on">Nach Protein</button>
      <button type="button" data-sort="name">A bis Z</button>
    </div>
  </div>
</section>

<section class="listsec">
  <div class="filters u-mb8" id="filters">
{cat_chips}
  </div>
  <div class="ptable" id="ptable">
{rows}
  </div>
  <div class="infobox">{esc(meta["disclaimer"])}</div>
</section>

<section class="section">
  <h2>Wie viel Protein brauchst du?</h2>
  <p class="prose">Je nach Aktivität rund 0,8 bis 1,6 g pro Kilo Körpergewicht. Wie viel genau für dich, rechnet dir der <a class="tl" href="{url(NAEHR_BASE + "protein/")}">Nährstoff-Rechner</a> aus. Tipp: Kombiniere über den Tag verschiedene Quellen, dann passt auch das Aminosäureprofil.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Vegane Protein-Tabelle",
            "url": abs_url(PROT_BASE),
            "applicationCategory": "HealthApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Durchsuchbare Tabelle der {len(foods)} proteinreichsten pflanzlichen Lebensmittel mit Eiweiß pro 100 Gramm.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Welche veganen Lebensmittel haben am meisten Protein?",
                 "acceptedAnswer": {"@type": "Answer", "text": f"Ganz vorn liegen {ranked[0]['name']}, {ranked[1]['name']} und {ranked[2]['name']}. Unter den Grundnahrungsmitteln sind Tofu, Tempeh, Hülsenfrüchte und Haferflocken die stärksten Proteinquellen."}},
                {"@type": "Question", "name": "Wie viel Protein hat Tofu?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Tofu natur liefert rund 12 g Protein pro 100 g, Räuchertofu etwa 16 g und Tempeh sogar rund 19 g."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Protein-Tabelle", "item": abs_url(PROT_BASE)},
            ],
        },
    ]
    return page(
        "Vegane Protein-Tabelle: die eiweißreichsten Lebensmittel | This Is Vegan",
        f"Die {len(foods)} proteinreichsten pflanzlichen Lebensmittel, durchsuchbar und sortierbar, mit Eiweiß pro 100 g. Von Tofu über Linsen bis Hanfsamen. Kostenlos.",
        PROT_BASE,
        body,
        jsonld,
    )


CO2_BASE = "/co2-fussabdruck/"


def build_co2(meta, foods):
    compact = [{"n": f["name"], "t": f["category"], "co2": f["co2"]} for f in foods]
    js = CO2_JS.replace("__DATA__", js_json(compact))
    ranked = sorted(foods, key=lambda f: -f["co2"])
    rows = "\n".join(
        f'    <div class="prow {"tier" if f["category"] == "Tierisch" else "pflanz"}">'
        f'<div><div class="pname">{esc(f["name"])}</div><div class="pcat">{esc(f["category"])}</div></div>'
        f'<div class="pval">{_prot_num(f["co2"])}<small> kg CO2</small></div></div>'
        for f in ranked
    )
    cat_chips = (
        '    <button class="filt active" data-cat="all">Alle</button>\n'
        '    <button class="filt" data-cat="Tierisch">Tierisch</button>\n'
        '    <button class="filt" data-cat="Pflanzlich">Pflanzlich</button>'
    )

    body = site_header("CO2-Fußabdruck") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>CO2-Fußabdruck</nav>
<section class="hero">
  <div class="eyebrow">Klimabilanz auf dem Teller</div>
  <h1>Wie viel CO2 steckt im <span class="q">Essen?</span></h1>
  <p class="sub">Der CO2-Fußabdruck von Lebensmitteln im direkten Vergleich. 1 kg Rindfleisch verursacht rund 99 kg CO2, so viel wie etwa 800 km mit dem Auto. 1 kg Linsen: unter 1 kg.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="pq" type="text" autocomplete="off" placeholder="z. B. Rindfleisch, Käse oder Tofu" aria-label="Lebensmittel suchen">
    </div>
  </div>

  <div class="psort">
    <div class="seg">
      <button type="button" data-sort="desc" class="on">Größter Fußabdruck</button>
      <button type="button" data-sort="asc">Kleinster Fußabdruck</button>
    </div>
  </div>
</section>

<section class="listsec">
  <div class="filters u-mb8" id="filters">
{cat_chips}
  </div>
  <div class="ptable" id="ptable">
{rows}
  </div>
  <div class="infobox"><b>So rechnen wir:</b> {esc(meta["methodik"])}</div>
</section>

<section class="section">
  <h2>Warum die Unterschiede so groß sind</h2>
  <p class="prose">Tierische Lebensmittel verursachen pro Kilo fast immer ein Vielfaches der Emissionen pflanzlicher. Der Grund: Tiere müssen erst mit Pflanzen gefüttert werden, dabei geht ein Großteil der Energie verloren, dazu kommen Methan aus der Verdauung und Flächen, die für Weide und Futteranbau gerodet werden. Pflanzen direkt zu essen spart diesen Umweg.</p>
  <p class="prose">Sieh dir auch den <a class="tl" href="{url(IMPACT_BASE)}">Impact-Rechner</a> an, der hochrechnet, was deine Ernährung übers Jahr spart.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "CO2-Fußabdruck von Lebensmitteln",
            "url": abs_url(CO2_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Vergleicht den CO2-Fußabdruck von {len(foods)} Lebensmitteln, tierisch und pflanzlich, in kg CO2 pro kg.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Welches Lebensmittel hat den größten CO2-Fußabdruck?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Rindfleisch liegt mit rund 99 kg CO2 pro kg klar an der Spitze, gefolgt von Lammfleisch und Käse. Pflanzliche Lebensmittel liegen fast alle unter 5 kg pro kg."}},
                {"@type": "Question", "name": "Wie viel CO2 spart eine pflanzliche Ernährung?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Pflanzliche Lebensmittel verursachen pro Kilo meist ein Vielfaches weniger als tierische. Studien zeigen für pflanzliche Alternativen zu Rindfleisch rund 77 Prozent weniger Klimalast."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "CO2-Fußabdruck", "item": abs_url(CO2_BASE)},
            ],
        },
    ]
    return page(
        "CO2-Fußabdruck von Lebensmitteln: die Klima-Tabelle | This Is Vegan",
        "Der CO2-Fußabdruck von Lebensmitteln im Vergleich, tierisch gegen pflanzlich, in kg CO2 pro kg. Durchsuchbar und sortierbar, auf Basis großer Ökobilanz-Daten.",
        CO2_BASE,
        body,
        jsonld,
    )


MEAL_BASE = "/protein-pro-mahlzeit/"


def build_meal(meta, foods):
    sorted_foods = sorted(foods, key=lambda f: f["name"].lower())
    compact = [{"n": f["name"], "p": f["protein"]} for f in sorted_foods]
    js = MEAL_JS.replace("__DATA__", js_json(compact))
    options = "\n".join(
        f'          <option value="{esc(f["name"])}">{esc(f["name"])} ({_prot_num(f["protein"])} g/100g)</option>'
        for f in sorted_foods
    )

    body = site_header("Protein pro Mahlzeit") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Protein pro Mahlzeit</nav>
<section class="hero">
  <div class="eyebrow">Eiweiß zusammenrechnen</div>
  <h1>Wie viel Protein hat deine <span class="q">Mahlzeit?</span></h1>
  <p class="sub">Stell deine Mahlzeit aus pflanzlichen Lebensmitteln zusammen und sieh sofort, wie viel Protein zusammenkommt.</p>

  <div class="calc">
    <div class="calc-grid">
      <div class="field">
        <label for="foodsel">Lebensmittel</label>
        <select id="foodsel" aria-label="Lebensmittel wählen">
{options}
        </select>
      </div>
      <div class="field">
        <label for="grams">Menge in Gramm</label>
        <input id="grams" type="number" value="100" min="1" max="2000" inputmode="numeric" aria-label="Menge in Gramm">
      </div>
    </div>
    <button type="button" class="addbtn" id="addbtn">Zur Mahlzeit hinzufügen</button>
    <div class="field u-mt4">
      <label for="target">Dein Tagesziel in Gramm</label>
      <input id="target" type="number" value="60" min="20" max="300" inputmode="numeric" aria-label="Tagesziel in Gramm Protein">
    </div>
  </div>

  <div class="mealsum">
    <div class="big" id="mealbig">0 g Protein</div>
    <div class="pct" id="mealpct"></div>
  </div>
  <div class="ptable u-mt14" id="mealitems"></div>
</section>

<section class="section">
  <h2>So holst du genug Protein raus</h2>
  <p class="prose">Kombiniere zu jeder Mahlzeit eine kräftige Eiweißquelle wie Tofu, Tempeh, Hülsenfrüchte oder Seitan mit Getreide. Wie viel du am Tag brauchst, rechnet dir der <a class="tl" href="{url(NAEHR_BASE + "protein/")}">Nährstoff-Rechner</a> aus, welche Lebensmittel am meisten liefern, zeigt die <a class="tl" href="{url(PROT_BASE)}">Protein-Tabelle</a>.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Protein-pro-Mahlzeit-Rechner",
            "url": abs_url(MEAL_BASE),
            "applicationCategory": "HealthApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Stellt eine Mahlzeit aus pflanzlichen Lebensmitteln zusammen und berechnet den Proteingehalt pro Portion.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Protein pro Mahlzeit", "item": abs_url(MEAL_BASE)},
            ],
        },
    ]
    return page(
        "Protein-Rechner: wie viel Eiweiß hat deine Mahlzeit? | This Is Vegan",
        "Stell deine vegane Mahlzeit zusammen und berechne den Proteingehalt pro Portion, mit Gramm-genauen Werten. Kostenlos, ohne Anmeldung.",
        MEAL_BASE,
        body,
        jsonld,
    )


CREATOR_BASE = "/creator/"
FONT_BASE = "/creator/schriftarten/"
CREATOR_META = {"lastUpdated": "2026-06-13"}


def build_creator_hub(meta):
    body = site_header("Für Creator", "Gratis · ohne Anmeldung") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Für Content Creator</nav>
<section class="hero left">
  <div class="eyebrow">Tools für vegane Accounts</div>
  <h1>Mehr Reichweite, <span class="q">weniger Reibung.</span></h1>
  <p class="sub">Kleine Helfer für vegane, Tierschutz- und Food-Accounts auf Instagram, TikTok und Co. Mehr Kreativität in Bio, Caption und Story, in Sekunden.</p>
</section>

<section class="section">
  <div class="toolcards">
    <a class="toolcard" href="{url(FONT_BASE)}">
      <h3>Schriftarten-Generator</h3>
      <p>Text eingeben und in 18 Stilen kopieren: fett, kursiv, Schreibschrift, durchgestrichen, kopfüber und mehr, plus vegane Deko und Trenner für Bio und Caption.</p>
      <span class="meta">Schrift stylen →</span>
    </a>
    <a class="toolcard" href="{url(FREI_BASE)}">
      <h3>Bild freistellen</h3>
      <p>Hintergrund automatisch entfernen, komplett im Browser und ohne Upload. Transparentes PNG für Posts, Sticker und Produktbilder, kostenlos und privat.</p>
      <span class="meta">Bild freistellen →</span>
    </a>
    <a class="toolcard" href="{url(HASH_BASE)}">
      <h3>Hashtag-Helfer</h3>
      <p>Kuratierte vegane Hashtag-Sets nach Thema, von Rezepten bis Tierschutz, auf Deutsch und Englisch. Auswählen, kopieren, mehr Reichweite.</p>
      <span class="meta">Hashtags finden →</span>
    </a>
    <div class="toolcard soon">
      <h3>Mehr Creator-Tools <span class="badge">In Arbeit</span></h3>
      <p>Caption-Ideen, Best-Time-Planer und mehr. Sag uns, was dir den Account-Alltag leichter machen würde.</p>
      <span class="meta">Bald verfügbar</span>
    </div>
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False)

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "Tools für vegane Content Creator",
            "description": "Kostenlose Tools für vegane, Tierschutz- und Food-Accounts auf Social Media.",
            "url": abs_url(CREATOR_BASE),
            "isPartOf": {"@type": "WebSite", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Für Content Creator", "item": abs_url(CREATOR_BASE)},
            ],
        },
    ]
    return page(
        "Tools für vegane Content Creator | This Is Vegan",
        "Kostenlose Tools für vegane, Tierschutz- und Food-Accounts auf Instagram und TikTok. Schriftarten, Deko und mehr Kreativität für Bio und Caption.",
        CREATOR_BASE,
        body,
        jsonld,
    )


def build_font_tool(meta):
    js = FONT_JS
    body = site_header("Schriftarten") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(CREATOR_BASE)}">Für Creator</a><span>›</span>Schriftarten</nav>
<section class="hero">
  <div class="eyebrow">Für Bio, Caption und Story</div>
  <h1>Schriftarten zum <span class="q">Kopieren.</span></h1>
  <p class="sub">Tipp deinen Text ein und kopier ihn in fett, kursiv, Schreibschrift, durchgestrichen, kopfüber und mehr. Funktioniert in Instagram, TikTok, WhatsApp und überall sonst.</p>
  <textarea id="ftext" class="fontinput" aria-label="Dein Text">vegan 🌱</textarea>
  <div class="fontlist" id="fontlist"></div>
</section>

<section class="section">
  <h2>Vegane Deko zum Einsetzen</h2>
  <p class="lead">Tipp ein Symbol an, es landet direkt in deinem Text. Ideal für die Bio.</p>
  <div class="decogrid" id="decogrid"></div>
</section>

<section class="section">
  <h2>Fertige Trenner</h2>
  <p class="lead">Hübsche Trennlinien für die Bio oder zwischen Caption-Absätzen.</p>
  <div class="fontlist" id="divlist"></div>
</section>

<section class="section">
  <h2>So nutzt du die Schriften richtig</h2>
  <p class="prose">Die Stile sind besondere Unicode-Zeichen, keine echten Schriftarten. Deshalb kannst du sie überall einfügen, wo du normal tippst, also in deine Instagram-Bio, in Captions, Stories, TikTok, WhatsApp oder die Twitch-Bio. Ein Hinweis aus der Praxis: Setz sie sparsam ein. Screenreader lesen verzierte Schrift oft nicht sauber vor, deshalb lieber nur einzelne Wörter hervorheben als ganze Sätze. Der durchgestrichene Stil ist übrigens perfekt, um pflanzliche Statements zu setzen.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Schriftarten-Generator",
            "url": abs_url(FONT_BASE),
            "applicationCategory": "DesignApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Wandelt Text in 18 kopierbare Schriftstile für Instagram, TikTok und Co., inklusive durchgestrichen, kursiv und kopfüber.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Wie bekomme ich andere Schriftarten in meine Instagram-Bio?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Tipp deinen Text in den Generator, kopier den gewünschten Stil und füg ihn in deine Bio oder Caption ein. Die Stile sind Unicode-Zeichen und funktionieren ohne App direkt in Instagram."}},
                {"@type": "Question", "name": "Funktionieren die Schriftarten auch bei TikTok und WhatsApp?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Ja. Da es sich um Unicode-Zeichen handelt, lassen sie sich überall einfügen, wo du Text eingeben kannst, also auch bei TikTok, WhatsApp, Threads oder Discord."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Für Creator", "item": abs_url(CREATOR_BASE)},
                {"@type": "ListItem", "position": 3, "name": "Schriftarten", "item": abs_url(FONT_BASE)},
            ],
        },
    ]
    return page(
        "Schriftarten-Generator für Instagram: Fonts zum Kopieren | This Is Vegan",
        "Text in coole Schriftarten umwandeln und kopieren, für Instagram, TikTok und Co. Fett, kursiv, Schreibschrift, durchgestrichen, kopfüber, plus vegane Deko. Kostenlos.",
        FONT_BASE,
        body,
        jsonld,
    )


FREI_BASE = "/creator/bild-freistellen/"


def build_bgremove(meta):
    js = BGR_JS
    body = site_header("Bild freistellen") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(CREATOR_BASE)}">Für Creator</a><span>›</span>Bild freistellen</nav>
<section class="hero">
  <div class="eyebrow">Hintergrund weg, in Sekunden</div>
  <h1>Bild <span class="q">freistellen.</span></h1>
  <p class="sub">Bild reinziehen und der Hintergrund verschwindet automatisch. Alles läuft direkt in deinem Browser, dein Bild wird nicht hochgeladen und landet auf keinem Server.</p>

  <div class="drop" id="drop">
    <div class="di">Bild hierher ziehen oder klicken</div>
    <div class="ds">JPG oder PNG, alles bleibt auf deinem Gerät</div>
    <input id="file" type="file" accept="image/*" hidden>
  </div>
  <label class="hdtoggle"><input type="checkbox" id="hd" checked> HD-Modus: stärkeres Modell für saubere Kanten, auf neueren Geräten</label>
  <div class="bgstatus" id="bgstatus"></div>
  <div class="bgbarwrap" id="bgbarwrap"><div class="bgbar" id="bgbar"></div></div>

  <div class="bgresult" id="bgresult">
    <div class="checker" id="checker"><img id="bgimg" alt="Freigestelltes Bild"></div>
    <div class="bgswatches">
      <button class="sw t on" data-bg="transparent" title="Transparent" aria-label="Transparenter Hintergrund"></button>
      <button class="sw sw-w" data-bg="#ffffff" title="Weiß" aria-label="Weißer Hintergrund"></button>
      <button class="sw sw-p" data-bg="#0a4a4a" title="Petrol" aria-label="Petrol Hintergrund"></button>
      <button class="sw sw-g" data-bg="#29a579" title="Grün" aria-label="Grüner Hintergrund"></button>
      <button class="sw sw-s" data-bg="#f8decd" title="Sand" aria-label="Sandfarbener Hintergrund"></button>
    </div>
    <a class="dlbtn" id="bgdl" download="freigestellt.png" href="#">Als PNG herunterladen</a>
  </div>
</section>

<section class="section">
  <h2>Warum hier nichts hochgeladen wird</h2>
  <p class="prose">Das Freistellen übernimmt ein KI-Modell, das einmalig in deinen Browser geladen wird und dann direkt auf deinem Gerät rechnet. Dein Bild verlässt deinen Rechner nie. Das ist nicht nur datenschutzfreundlich, es kostet auch keine Serverkapazität, deshalb bleibt das Tool dauerhaft kostenlos. Der erste Aufruf lädt das Modell einmal herunter, danach geht es auch offline und deutlich schneller.</p>
</section>

<section class="section">
  <h2>So holst du das beste Ergebnis raus</h2>
  <p class="prose">Am besten klappt es bei klarem Motiv und gutem Kontrast zum Hintergrund, also Produkt, Teller, Tier oder Person vor einer ruhigen Fläche. Der HD-Modus nutzt auf neueren Geräten ein stärkeres Modell, das Motiv und Hintergrund sauberer trennt, gerade bei kniffligen Bildern mit unruhigem Hintergrund. Klappt das auf deinem Gerät nicht, schaltet das Tool automatisch auf das Standardmodell um. Nach dem Freistellen kannst du den Hintergrund transparent lassen oder eine Farbe wählen, zum Beispiel das This-Is-Vegan-Petrol für einheitliche Posts. Das PNG lässt sich in jedem Tool weiterverwenden, von Canva bis Instagram.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f'\n<script type="module">{js}</script>'

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Bild freistellen",
            "url": abs_url(FREI_BASE),
            "applicationCategory": "DesignApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Entfernt den Hintergrund von Bildern komplett im Browser, ohne Upload und ohne Server, mit Download als transparentes PNG.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Wird mein Bild hochgeladen?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Nein. Das Freistellen läuft komplett in deinem Browser, dein Bild verlässt dein Gerät nicht und wird auf keinen Server geladen."}},
                {"@type": "Question", "name": "Ist das Freistellen kostenlos?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Ja, dauerhaft. Da die Berechnung auf deinem Gerät passiert und keine Serverkosten anfallen, bleibt das Tool kostenlos und ohne Anmeldung."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Für Creator", "item": abs_url(CREATOR_BASE)},
                {"@type": "ListItem", "position": 3, "name": "Bild freistellen", "item": abs_url(FREI_BASE)},
            ],
        },
    ]
    return page(
        "Bild freistellen: Hintergrund entfernen, ohne Upload | This Is Vegan",
        "Hintergrund von Bildern kostenlos entfernen, direkt im Browser und ohne Upload. Transparentes PNG herunterladen. Privat, schnell, ohne Anmeldung.",
        FREI_BASE,
        body,
        jsonld,
    )


HASH_BASE = "/creator/hashtags/"


def build_hashtags(meta, topics):
    js = HASH_JS.replace("__DATA__", js_json(topics))
    topic_btns = "\n".join(
        f'    <button class="filt{" active" if i == 0 else ""}" data-topic="{esc(t["key"])}">{esc(t["label"])}</button>'
        for i, t in enumerate(topics)
    )
    total = sum(len(t["tags"]) for t in topics)

    body = site_header("Hashtag-Helfer") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(CREATOR_BASE)}">Für Creator</a><span>›</span>Hashtags</nav>
<section class="hero">
  <div class="eyebrow">Mehr Reichweite für deine Posts</div>
  <h1>Vegane <span class="q">Hashtags.</span></h1>
  <p class="sub">Such dir ein Thema, wähl deine Hashtags und kopier sie als fertiges Set in deine Caption oder den ersten Kommentar.</p>

  <div class="filters u-mt24">
{topic_btns}
  </div>
  <div class="psort">
    <div class="seg">
      <button type="button" data-lang="mix" class="on">DE + EN</button>
      <button type="button" data-lang="de">Nur Deutsch</button>
      <button type="button" data-lang="en">Nur Englisch</button>
    </div>
  </div>

  <div class="htags" id="htags"></div>
  <div class="hcopybar"><button class="hcopy" id="hcopy">Auswahl kopieren</button></div>
</section>

<section class="section">
  <h2>So setzt du Hashtags richtig ein</h2>
  <p class="prose">Nutz eine Mischung aus großen und kleineren Hashtags. Die ganz großen bringen kurz Reichweite, in den kleineren bleibst du länger sichtbar. 10 bis 20 gut gewählte schlagen 30 beliebige. Tipp aus der Praxis: Variier deine Sets von Post zu Post, immer dieselben Hashtags wirken auf Instagram schnell wie Spam.</p>
  <p class="prose">Du kannst die Hashtags in die Caption packen oder in den ersten Kommentar, beides funktioniert. Tipp an einzelne Hashtags, um deine Auswahl anzupassen, dann auf Kopieren.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Vegane Hashtags",
            "url": abs_url(HASH_BASE),
            "applicationCategory": "UtilityApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Kuratierte vegane Hashtag-Sets nach Thema, {total} Hashtags auf Deutsch und Englisch zum Auswählen und Kopieren.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Wie viele Hashtags sollte ich auf Instagram nutzen?",
                 "acceptedAnswer": {"@type": "Answer", "text": "10 bis 20 gut gewählte Hashtags reichen meist aus und wirken natürlicher als 30 beliebige. Wichtiger als die Menge ist die Mischung aus großen und kleinen, themenpassenden Hashtags."}},
                {"@type": "Question", "name": "Welche Hashtags sind gut für vegane Accounts?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Eine Mischung passend zum Post: allgemeine wie vegan und govegan, dazu thematische wie veganrecipes, tierschutz oder veganfitness, und ein paar kleinere Nischen-Hashtags für längere Sichtbarkeit."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Für Creator", "item": abs_url(CREATOR_BASE)},
                {"@type": "ListItem", "position": 3, "name": "Hashtags", "item": abs_url(HASH_BASE)},
            ],
        },
    ]
    return page(
        "Vegane Hashtags für Instagram: fertige Sets zum Kopieren | This Is Vegan",
        "Kuratierte vegane Hashtag-Sets nach Thema, von Rezepten über Tierschutz bis Fitness. Auf Deutsch und Englisch auswählen und kopieren. Kostenlos, für mehr Reichweite.",
        HASH_BASE,
        body,
        jsonld,
    )


VEG_BASE = "/veganizer/"
VEG_POPULAR = [("Löwen", "löwen"), ("Protein", "protein"), ("Soja", "soja"), ("B12", "b12"), ("Bio-Fleisch", "bio"), ("Pflanzen-Gefühle", "pflanzen")]


def _veg_share_text(a):
    return '„' + a["title"] + '“\n\n' + a["konter"] + '\n\nWenn du mehr wissen willst, schau auf this-is-vegan.com vorbei 🌱'


def _veg_links_html(a):
    ls = a.get("links")
    if not ls:
        return ""
    out = []
    for label, href in ls:
        full = href if href.startswith("http") else url(href)
        ext = ' target="_blank" rel="noopener"' if href.startswith("http") else ''
        out.append(f'<a href="{esc(full)}"{ext}>{esc(label)} →</a>')
    return '<div class="klinks">' + "".join(out) + "</div>"


def _veg_konter_card(a):
    t = urllib.parse.quote(_veg_share_text(a), safe="")
    q = f'<span class="kq">{esc(a["quelle"])}</span>' if a.get("quelle") else ""
    st = a.get("studie")
    stu = f'<a class="kstudie" href="{esc(st[1])}" target="_blank" rel="noopener">Quelle: {esc(st[0])} →</a>' if st else ""
    subj = urllib.parse.quote("Kurz dazu", safe="")
    return (
        '<div class="kcard">'
        f'<div class="ktitle">„{esc(a["title"])}“</div>'
        f'<div class="kkonter">{esc(a["konter"])}</div>'
        f'<div class="kfakt"><b>Der Fakt dahinter:</b> {esc(a["fakt"])}{q}{stu}</div>'
        + _veg_links_html(a)
        + '<div class="sharebar">'
        f'<a class="sharebtn" target="_blank" rel="noopener" href="https://wa.me/?text={t}">Per WhatsApp</a>'
        f'<a class="sharebtn" href="mailto:?subject={subj}&body={t}">Per Mail</a>'
        f'<button class="sharebtn cp" data-t="{t}">Kopieren</button>'
        "</div>"
        f'<div class="ctaline">Wenn du mehr wissen willst, schau auf <a href="{MAIN_SITE}/" target="_blank" rel="noopener">this-is-vegan.com</a> vorbei.</div>'
        "</div>"
    )


VEG_COPY_JS = "document.querySelectorAll('.cp[data-t]').forEach(function(b){b.onclick=function(){var t=decodeURIComponent(b.dataset.t);if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t);}else{var ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');}catch(e){}ta.remove();}var o=b.textContent;b.textContent='Kopiert!';b.classList.add('done');setTimeout(function(){b.textContent=o;b.classList.remove('done');},1300);};});"


# Teilgrafiken (Veganizer, OG, Reise) rendert make_share_cards.py vorab aus HTML-Vorlagen
# (share-cards/, Chromium per Playwright). build.py kopiert die fertigen PNGs nur nach dist/.


def build_veganizer_hub(meta, args, quiz):
    compact = [
        {"title": a["title"], "aka": a["aka"], "konter": a["konter"], "fakt": a["fakt"],
         **({"quelle": a["quelle"]} if a.get("quelle") else {}),
         **({"studie": a["studie"]} if a.get("studie") else {}),
         **({"links": [[l[0], (l[1] if l[1].startswith("http") else url(l[1]))] for l in a["links"]]} if a.get("links") else {})}
        for a in args
    ]
    js = VEG_JS.replace("__ARGS__", js_json(compact))
    js = js.replace("__QUIZ__", js_json(quiz))
    chips = "\n".join(f'    <button class="chip" data-c="{esc(c)}">{esc(label)}</button>' for label, c in VEG_POPULAR)
    grid = "\n".join(
        f'    <a class="item" href="{url(VEG_BASE + a["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(a["title"])}</div>'
        f'<div class="nm">{esc(a["category"])}</div></div></a>'
        for a in args
    )

    body = site_header("Veganizer") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Veganizer</nav>
<section class="hero">
  <div class="eyebrow">Schlagfertig beim Familienfest</div>
  <h1>Kontere Onkel <span class="q">Bernd.</span></h1>
  <p class="sub">Die Sprüche, die du als Veganer am häufigsten hörst, mit ruhigen, fundierten Antworten. Such dir den passenden Konter oder trainier deine Schlagfertigkeit im Quiz.</p>
  <div class="psort">
    <div class="seg">
      <button type="button" data-tab="konter" class="on">Konter finden</button>
      <button type="button" data-tab="quiz">Quiz üben</button>
    </div>
  </div>
</section>

<div id="tab-konter">
  <section class="hero hero--tab">
    <div class="search-shell">
      <div class="search-box">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
        <input id="vq" type="text" autocomplete="off" placeholder="Spruch oder Stichwort, z. B. Löwen oder Protein" aria-label="Spruch oder Stichwort suchen">
        <button class="go" id="vgo">Kontern</button>
      </div>
    </div>
    <div class="chips">
      <span>Häufig gehört:</span>
{chips}
    </div>
    <div id="kresult" aria-live="polite"></div>
  </section>

  <section class="listsec">
    <div class="listhead"><div><h2>Alle Sprüche</h2><p>{len(args)} typische Aussagen mit passender Antwort. Tipp einen an für Details und zum Teilen.</p></div></div>
    <div class="grid">
{grid}
    </div>
  </section>
</div>

<div class="u-hide" id="tab-quiz">
  <section class="hero hero--tab">
    <div class="qbox" id="quizbox"></div>
  </section>
</div>

<section class="section">
  <h2>So nutzt du den Veganizer</h2>
  <p class="prose">Im Konter-Bereich tippst du den Spruch oder ein Stichwort ein und bekommst eine ruhige, sachliche Antwort, die du direkt per WhatsApp, Mail oder kopiert weitergeben kannst. Im Quiz übst du wie in der Fahrschule, welche Antwort wirklich überzeugt und welche das Gespräch eher abwürgt. Der beste Konter ist übrigens fast nie der lauteste, sondern der ruhige.</p>
</section>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}\n{VEG_COPY_JS}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Veganizer",
            "url": abs_url(VEG_BASE),
            "applicationCategory": "EducationalApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Schlagfertige, fundierte Antworten auf die {len(args)} häufigsten Sprüche gegen Veganer, plus Quiz zum Üben.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Veganizer", "item": abs_url(VEG_BASE)},
            ],
        },
    ]
    return page(
        "Veganizer: schlagfertige Antworten auf Anti-Vegan-Sprüche | This Is Vegan",
        f"Die {len(args)} häufigsten Sprüche gegen Veganer, mit ruhigen, fundierten Antworten zum Kontern und Teilen. Plus Quiz für mehr Schlagfertigkeit. Kostenlos.",
        VEG_BASE,
        body,
        jsonld,
    )


def build_veganizer_detail(a, meta, args):
    title = a["title"]
    s = a["slug"]
    path = VEG_BASE + s + "/"
    related = [x for x in args if x["category"] == a["category"] and x["slug"] != s][:4]
    if len(related) < 4:
        related += [x for x in args if x["slug"] != s and x not in related][: 4 - len(related)]
    rel_html = "\n".join(
        f'    <a class="item" href="{url(VEG_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["title"])}</div>'
        f'<div class="nm">{esc(r["category"])}</div></div></a>'
        for r in related
    )

    card_block = ""
    if a.get("motif"):
        gurl = url("/grafik/" + s + ".png")
        card_block = (
            '<section class="section"><h2>Zum Teilen</h2>'
            '<p class="lead">Speicher die Grafik und schick sie weiter, zum Beispiel in die Familiengruppe.</p>'
            f'<img class="vcardimg" src="{gurl}" alt="{esc(title)}, Infografik von This Is Vegan" loading="lazy" width="1080" height="1080">'
            f'<div class="u-mt14"><a class="dlbtn" href="{gurl}" download="{s}.png">Als Bild speichern</a></div>'
            "</section>"
        )

    body = site_header("Veganizer") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(VEG_BASE)}">Veganizer</a><span>›</span>{esc(a["category"])}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(a["category"])} · die beste Antwort</div>
  <h1 class="detail">{esc(title)}</h1>
</section>

<div class="u-mt6">
{_veg_konter_card(a)}
</div>

{card_block}

<section class="section">
  <h2>Ähnliche Sprüche kontern</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Noch einen Spruch kontern?</h2>
    <p>Der Veganizer kennt {len(args)} typische Aussagen und hat das Quiz zum Üben.</p>
  </div>
  <a class="btn" href="{url(VEG_BASE)}">Zum Veganizer →</a>
</div>
""" + site_footer(meta, full_disclaimer=False) + f'\n<script>{VEG_COPY_JS}</script>'

    answer_first = a["konter"].split(". ")[0] + "."
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": title,
                 "acceptedAnswer": {"@type": "Answer", "text": a["konter"] + " " + a["fakt"]}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Veganizer", "item": abs_url(VEG_BASE)},
                {"@type": "ListItem", "position": 3, "name": title, "item": abs_url(path)},
            ],
        },
    ]
    desc = f"{answer_first} Die ruhige, fundierte Antwort auf den Spruch und passende Studien, zum Kontern und Teilen."
    if len(desc) > 155:
        desc = answer_first
        if len(desc) > 155:
            desc = desc[:152].rstrip() + "..."
    return page(
        f'„{title}" - die schlagfertige Antwort | This Is Vegan',
        desc,
        path,
        body,
        jsonld,
        og_type="article",
    )


# ================================================================ Reise-Spickzettel
REISE_BASE = "/vegan-auf-reisen/"

REISE_CSS = (
    ".langbar{display:flex;flex-wrap:wrap;gap:8px;margin:24px 0 16px}"
    ".pb{display:grid;margin-top:8px;max-width:900px;border-top:1px solid var(--ink)}"
    ".pb .prow{display:grid;grid-template-columns:1fr 1.25fr;gap:16px;align-items:start;padding:16px 0;border-bottom:1px solid var(--line)}"
    ".pde{font:600 var(--t-s)/1.5 var(--text);color:var(--mute)}"
    ".pxwrap{display:flex;flex-direction:column;gap:8px;align-items:flex-start}"
    ".px{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:'opsz' 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3);color:var(--ink)}"
    ".pr{font-size:var(--t-s);color:var(--mute);font-style:italic;margin-top:-4px}"
    "@media(max-width:599px){.pb .prow{grid-template-columns:1fr;gap:8px}}"
)

REISE_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const D = __DATA__;
const box = document.getElementById('pb');
function rowHtml(lang){
  return D.phrases.map(function(p){
    var t = lang.t[p.key] || {x:''};
    var rom = t.r ? '<div class="pr">'+E(t.r)+'</div>' : '';
    var enc = encodeURIComponent(t.x);
    return '<div class="prow"><div class="pde">'+E(p.de)+'</div>'+
      '<div class="pxwrap"><div class="px">'+E(t.x)+'</div>'+rom+
      '<button class="sharebtn cp" data-t="'+enc+'">Kopieren</button></div></div>';
  }).join('');
}
function wire(){
  box.querySelectorAll('.cp[data-t]').forEach(function(b){
    b.onclick = function(){
      var text = decodeURIComponent(b.dataset.t);
      if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text);
      else { var ta=document.createElement('textarea'); ta.value=text; document.body.appendChild(ta); ta.select(); try{document.execCommand('copy');}catch(e){} ta.remove(); }
      var o=b.textContent; b.textContent='Kopiert!'; b.classList.add('done');
      setTimeout(function(){ b.textContent=o; b.classList.remove('done'); }, 1300);
    };
  });
}
function render(slug){
  var lang = D.langs.find(function(l){return l.slug===slug;}) || D.langs[0];
  document.querySelectorAll('.langbtn').forEach(function(b){ b.classList.toggle('active', b.dataset.s===lang.slug); });
  box.innerHTML = rowHtml(lang);
  wire();
}
document.querySelectorAll('.langbtn').forEach(function(b){ b.addEventListener('click', function(){ render(b.dataset.s); }); });
render(D.langs[0].slug);
""".strip()


def _reise_rows_static(lang, phrases):
    out = []
    for p in phrases:
        t = lang["t"].get(p["key"], {"x": ""})
        rom = f'<div class="pr">{esc(t["r"])}</div>' if t.get("r") else ""
        enc = urllib.parse.quote(t["x"])
        out.append(
            f'<div class="prow"><div class="pde">{esc(p["de"])}</div>'
            f'<div class="pxwrap"><div class="px">{esc(t["x"])}</div>{rom}'
            f'<button class="sharebtn cp" data-t="{enc}">Kopieren</button></div></div>'
        )
    return "\n".join(out)


def build_reise_hub(meta, data):
    phrases, langs = data["phrases"], data["languages"]
    compact = {"phrases": phrases, "langs": langs}
    js = REISE_JS.replace("__DATA__", js_json(compact))
    langbtns = "\n".join(
        f'    <button class="langbtn" data-s="{l["slug"]}">{esc(l["name"])}</button>'
        for l in langs
    )
    langlist = "\n".join(
        f'    <a href="{url(REISE_BASE + l["slug"] + "/")}">Ich bin vegan auf {esc(l["name"])}<span class="arrow">→</span></a>'
        for l in langs
    )
    body = site_header("Vegan auf Reisen") + f"""
<style>{REISE_CSS}</style>
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Vegan auf Reisen</nav>
<section class="hero left">
  <div class="eyebrow">Der Sprach-Spickzettel für unterwegs</div>
  <h1>Vegan auf <span class="q">Reisen.</span></h1>
  <p class="sub">Die wichtigsten Sätze in {len(langs)} Sprachen, um im Restaurant oder Laden klar zu sagen, dass du vegan isst. Sprache wählen, vorlesen oder einfach das Handy zeigen.</p>
  <div class="langbar">
{langbtns}
  </div>
  <div class="pb" id="pb"></div>
</section>

<section class="section">
  <h2>So nutzt du den Spickzettel</h2>
  <p class="prose">Am sichersten zeigst du die Sätze direkt vom Display, gerade dort, wo die Aussprache schwierig ist. Halte die Liste kurz und konkret: „kein Fleisch, kein Fisch, kein Ei, keine Milch“ versteht man fast überall. In Ländern mit anderer Schrift hilft die Lautschrift in Klammern beim Vorlesen.</p>
  <p class="prose">Denk dran, dass Brühe, Fischsauce, Butter und Ei oft versteckt mitkochen. Die Frage „Ist da Fleisch, Fisch, Ei oder Milch drin?“ klärt das meiste.</p>
</section>

<section class="section">
  <h2>Alle Sprachen einzeln</h2>
  <p class="lead">Für jede Sprache gibt es eine eigene Seite zum Speichern und Teilen.</p>
  <div class="linklist">
{langlist}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Vor der Reise schon planen?</h2>
    <p>Im This-Is-Vegan-Magazin findest du Reise-Guides und Restaurant-Tipps für vegane Trips.</p>
  </div>
  <a class="btn" href="{MAIN_SITE}/">Zum Magazin →</a>
</div>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Vegan auf Reisen: Sprach-Spickzettel",
            "url": abs_url(REISE_BASE),
            "applicationCategory": "TravelApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Die wichtigsten veganen Sätze in {len(langs)} Sprachen zum Vorlesen oder Zeigen.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Vegan auf Reisen", "item": abs_url(REISE_BASE)},
            ],
        },
    ]
    return page(
        f"Vegan auf Reisen: „Ich bin vegan“ in {len(langs)} Sprachen | This Is Vegan",
        f"Sag im Urlaub klar, dass du vegan isst. Die wichtigsten Sätze in {len(langs)} Sprachen zum Vorlesen oder Zeigen, von Englisch bis Indonesisch. Kostenlos.",
        REISE_BASE,
        body,
        jsonld,
        og_image="vegan-auf-reisen",
    )


def build_reise_detail(lang, meta, data):
    phrases, langs = data["phrases"], data["languages"]
    name, native = lang["name"], lang["native"]
    path = REISE_BASE + lang["slug"] + "/"
    rows = _reise_rows_static(lang, phrases)
    vegan_line = lang["t"]["bin_vegan"]["x"]
    others = [l for l in langs if l["slug"] != lang["slug"]]
    rel_html = "\n".join(
        f'    <a href="{url(REISE_BASE + l["slug"] + "/")}">{esc(l["name"])}<span class="arrow">→</span></a>'
        for l in others
    )
    body = site_header("Vegan auf Reisen") + f"""
<style>{REISE_CSS}</style>
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(REISE_BASE)}">Vegan auf Reisen</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(native)} · Vegan-Sätze</div>
  <h1 class="detail">Ich bin vegan auf <span class="q">{esc(name)}.</span></h1>
  <p class="sub">Die wichtigsten Sätze, um auf {esc(native)} klarzumachen, dass du vegan isst. Tipp aufs Kopieren oder zeig die Sätze direkt vom Display.</p>
</section>

<div class="pb u-mt24">
{rows}
</div>

<section class="section">
  <h2>Zum Speichern aufs Handy</h2>
  <p class="lead">Lad dir die Karte im Handyformat herunter und zeig sie offline im Restaurant, auch ohne Netz.</p>
  <img class="vcardimg vcardimg--sm" src="{url('/reise-grafik/' + lang['slug'] + '.png')}" alt="Vegane Sätze auf {esc(name)}, Karte zum Speichern von This Is Vegan" loading="lazy" width="1080" height="1920">
  <div class="u-mt14"><a class="dlbtn" href="{url('/reise-grafik/' + lang['slug'] + '.png')}" download="vegan-auf-reisen-{lang['slug']}.png">Als Bild speichern</a></div>
</section>

<section class="section">
  <h2>Worauf du achten solltest</h2>
  <p class="prose">Brühe, Butter, Fischsauce und Ei verstecken sich oft in Gerichten, die vegan aussehen. Die Frage „Ist da Fleisch, Fisch, Ei oder Milch drin?“ klärt das Meiste. Im Zweifel lieber einmal mehr nachfragen oder die Sätze zeigen.</p>
</section>

<section class="section">
  <h2>In anderen Sprachen</h2>
  <div class="linklist">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Mehr Sprachen?</h2>
    <p>Der Spickzettel hat die wichtigsten Sätze in {len(langs)} Sprachen, mit Sprachwähler.</p>
  </div>
  <a class="btn" href="{url(REISE_BASE)}">Zum Spickzettel →</a>
</div>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{VEG_COPY_JS}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Wie sagt man „Ich bin vegan“ auf {name}?",
                 "acceptedAnswer": {"@type": "Answer", "text": f"Auf {native} sagt man: {vegan_line}"}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Vegan auf Reisen", "item": abs_url(REISE_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    return page(
        f"Ich bin vegan auf {name}: die wichtigsten Sätze | This Is Vegan",
        f"Wie sagt man „Ich bin vegan“ auf {name}? Die wichtigsten Sätze für Restaurant und Einkauf auf {native}, zum Vorlesen oder Zeigen. Kostenlos.",
        path,
        body,
        jsonld,
        og_type="article",
        og_image="vegan-auf-reisen",
    )


# ================================================================ Versteckte tierische Zutaten
VZUT_BASE = "/versteckte-zutaten/"
VZUT_POPULAR = ["Gelatine", "Karmin", "Molke", "E471", "Honig", "Vitamin D3"]
VZUT_LABEL = {
    "yes": {"t": "Pflanzlich", "s": "kein tierischer Ursprung", "icon": "✓"},
    "maybe": {"t": "Kann tierisch sein", "s": "Herkunft hängt vom Hersteller ab", "icon": "?"},
    "no": {"t": "Tierisch", "s": "wird vom Tier gewonnen", "icon": "✕"},
}

VZUT_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const DATA = __DATA__;
const L = {
  yes:{t:"Pflanzlich", s:"kein tierischer Ursprung", i:"✓"},
  maybe:{t:"Kann tierisch sein", s:"Herkunft hängt vom Hersteller ab", i:"?"},
  no:{t:"Tierisch", s:"wird vom Tier gewonnen", i:"✕"}
};
const norm = s => s.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
function find(query){
  const q = norm(query);
  if(!q) return null;
  return DATA.find(d => norm(d.name) === q)
    || DATA.find(d => d.aka.some(a => norm(a) === q))
    || DATA.find(d => norm(d.name).startsWith(q))
    || DATA.find(d => norm(d.name).includes(q) || d.aka.some(a => norm(a).includes(q)))
    || null;
}
function render(item){
  const r = document.getElementById("result");
  if(!item){
    r.innerHTML = '<div class="miss"><h3>Dazu habe ich noch keinen Eintrag</h3>'+
      '<p>Versuch eine andere Zutat oder einen Teil des Namens. Die Liste wächst laufend.</p></div>';
    return;
  }
  const x = L[item.s];
  r.innerHTML =
    '<div class="card"><div class="verdict '+E(item.s)+'"><div class="mark">'+E(x.i)+'</div>'+
    '<div class="vtext">'+E(x.t)+'<small>'+E(x.s)+'</small></div></div>'+
    '<div class="card-body"><div class="enum">'+E(item.name)+'</div>'+
    '<span class="klasse">'+E(item.cat)+'</span><p class="info">'+E(item.info)+'</p>'+
    (item.note ? '<div class="note"><span>!</span><span><b>Achte drauf:</b> '+E(item.note)+'</span></div>' : '')+
    '<a class="detail-link" href="'+E(item.u)+'">Alle Details zu '+E(item.name)+' →</a></div></div>';
  document.dispatchEvent(new CustomEvent("tiv:used",{detail:{u:item.u}}));
}
function search(){
  const v = document.getElementById("q").value;
  if(!v.trim()){ document.getElementById("result").innerHTML=""; return; }
  const hit = find(v);
  render(hit);
  if(!hit) suggest(v);
}
// Kein Treffer: bis zu drei naheliegende Einträge als Vorschlag (gleicher Anfang oder kleiner Tippfehler)
function lev(a,b){const m=[];for(let i=0;i<=a.length;i++){m[i]=[i];}for(let j=1;j<=b.length;j++){m[0][j]=j;}
  for(let i=1;i<=a.length;i++){for(let j=1;j<=b.length;j++){m[i][j]=Math.min(m[i-1][j]+1,m[i][j-1]+1,m[i-1][j-1]+(a[i-1]===b[j-1]?0:1));}}return m[a.length][b.length];}
function suggest(v){
  const q=norm(v), box=document.querySelector("#result .miss"); if(!box||q.length<2) return;
  const hits=DATA.map(d=>{const n=norm(d.name), k=d.n?norm(d.n):"";
    let sc=99; if(n.startsWith(q.slice(0,3))) sc=1; else if(n.includes(q.slice(0,3))) sc=2;
    const dl=Math.min(lev(q,n.slice(0,q.length)), k?lev(q,k):9); if(dl<=2) sc=Math.min(sc,dl);
    return [sc,d];}).filter(x=>x[0]<99).sort((a,b)=>a[0]-b[0]).slice(0,3);
  if(!hits.length) return;
  const p=document.createElement("p"); p.className="sugg"; p.textContent="Meintest du:";
  hits.forEach(([_,d])=>{const b=document.createElement("button"); b.type="button"; b.className="chip";
    b.textContent=d.n?d.n+" "+d.name:d.name;
    b.addEventListener("click",()=>{document.getElementById("q").value=d.n||d.name; search(); document.getElementById("q").focus();});
    p.appendChild(b);});
  box.appendChild(p);
}

document.getElementById("go").addEventListener("click", search);
document.getElementById("q").addEventListener("keydown", e => { if(e.key==="Enter") search(); });
document.getElementById("q").addEventListener("input", e => {
  if(e.target.value.trim().length >= 2) search();
  else document.getElementById("result").innerHTML="";
});
document.querySelectorAll(".chip").forEach(c => c.addEventListener("click", () => {
  document.getElementById("q").value = c.dataset.c;
  search();
  document.getElementById("result").scrollIntoView({behavior:"smooth", block:"center"});
}));
document.querySelectorAll(".filt").forEach(f => f.addEventListener("click", () => {
  document.querySelectorAll(".filt").forEach(x=>x.classList.remove("active"));
  f.classList.add("active");
  const flt = f.dataset.f;
  let shown = 0;
  document.querySelectorAll("#grid .item").forEach(el => {
    const show = flt==="all" || el.classList.contains(flt);
    el.classList.toggle("hidden", !show);
    if(show) shown++;
  });
  document.querySelector("#grid .empty").style.display = shown ? "none" : "block";
}));
""".strip()


def build_versteckte_hub(meta, ings):
    order = {"no": 0, "maybe": 1, "yes": 2}
    sorted_ings = sorted(ings, key=lambda x: (order[x["status"]], x["name"].lower()))
    items = "\n".join(
        f'    <a class="item {i["status"]}" href="{url(VZUT_BASE + i["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(i["name"])}</div>'
        f'<div class="nm">{esc(i["category"])}</div></div><span class="st">{VZUT_LABEL[i["status"]]["t"]}</span></a>'
        for i in sorted_ings
    )
    compact = [
        {"name": i["name"], "aka": i.get("aka", []), "cat": i["category"], "s": i["status"],
         "info": i["info"], **({"note": i["note"]} if i.get("note") else {}),
         "u": url(VZUT_BASE + i["slug"] + "/")}
        for i in ings
    ]
    js = VZUT_JS.replace("__DATA__", js_json(compact))
    chips = "\n".join(f'    <button class="chip" data-c="{esc(c)}">{esc(c)}</button>' for c in VZUT_POPULAR)
    counts = {s: sum(1 for i in ings if i["status"] == s) for s in ("yes", "no", "maybe")}

    body = site_header("Versteckte tierische Zutaten") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Versteckte tierische Zutaten</nav>
<section class="hero">
  <div class="eyebrow">Was sich hinter Zutatennamen versteckt</div>
  <h1>Versteckte <span class="q">tierische Zutaten.</span></h1>
  <p class="sub">Zutat oder E-Nummer eingeben und sofort sehen, ob dahinter etwas Tierisches steckt, von Gelatine über Karmin bis zu Vitamin D3.</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="q" type="text" autocomplete="off" placeholder="z. B. Gelatine, E120 oder Molke" aria-label="Zutat suchen">
      <button class="go" id="go">Prüfen</button>
    </div>
  </div>

  <div class="chips">
    <span>Häufig gesucht:</span>
{chips}
  </div>

  <div id="result" aria-live="polite"></div>
</section>

<section class="listsec">
  <div class="listhead">
    <div>
      <h2>Alle Zutaten</h2>
      <p>{len(ings)} Einträge: {counts['no']} tierisch, {counts['maybe']} kann tierisch sein, {counts['yes']} klingt tierisch, ist aber pflanzlich.</p>
    </div>
    <div class="filters" id="filters">
      <button class="filt active" data-f="all">Alle</button>
      <button class="filt s-no" data-f="no"><span class="swatch"></span>Tierisch</button>
      <button class="filt s-maybe" data-f="maybe"><span class="swatch"></span>Kann tierisch sein</button>
      <button class="filt s-yes" data-f="yes"><span class="swatch"></span>Pflanzlich</button>
    </div>
  </div>
  <div class="grid" id="grid">
{items}
    <div class="empty">Keine Einträge in diesem Filter.</div>
  </div>
</section>
""" + site_footer(meta) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Versteckte tierische Zutaten: der Checker",
            "url": abs_url(VZUT_BASE),
            "applicationCategory": "UtilityApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": f"Checker für {len(ings)} Zutaten, die tierischen Ursprungs sein können, von Gelatine über Karmin bis Vitamin D3.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Versteckte tierische Zutaten", "item": abs_url(VZUT_BASE)},
            ],
        },
    ]
    return page(
        "Versteckte tierische Zutaten erkennen | This Is Vegan",
        f"Welche Zutaten sind heimlich tierisch? {len(ings)} Begriffe von Gelatine über Karmin (E120) bis Vitamin D3, mit Erklärung und pflanzlicher Alternative. Kostenlos.",
        VZUT_BASE,
        body,
        jsonld,
        og_image="versteckte-zutaten",
    )


def build_versteckte_detail(i, meta, ings):
    name = i["name"]
    s = i["slug"]
    status = i["status"]
    path = VZUT_BASE + s + "/"
    L = VZUT_LABEL[status]
    note_html = ""
    if i.get("note"):
        note_html = f'<div class="note"><span>!</span><span><b>Achte drauf:</b> {esc(i["note"])}</span></div>'

    related = [x for x in ings if x["category"] == i["category"] and x["slug"] != s][:6]
    if len(related) < 4:
        related += [x for x in ings if x["slug"] != s and x not in related][: 4 - len(related)]
    rel_html = "\n".join(
        f'    <a class="item {r["status"]}" href="{url(VZUT_BASE + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{esc(r["category"])}</div></div><span class="st">{VZUT_LABEL[r["status"]]["t"]}</span></a>'
        for r in related
    )

    verdict_long = {
        "yes": f"{name} ist pflanzlich. Der Name führt in die Irre, ein tierischer Ursprung steckt hier nicht dahinter. Du kannst also beruhigt sein, wenn du das auf der Zutatenliste liest.",
        "maybe": f"Ob {name} tierisch ist, hängt vom Hersteller ab. Es gibt pflanzliche und tierische Varianten, und die Herkunft steht selten auf der Packung. Im Zweifel hilft ein Vegan-Siegel oder eine kurze Nachfrage beim Hersteller.",
        "no": f"{name} wird vom Tier gewonnen und ist nicht vegan. Achte auf der Zutatenliste darauf und greif zu Produkten mit Vegan-Siegel oder einer klar pflanzlichen Alternative.",
    }[status]

    body = site_header("Versteckte tierische Zutaten") + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(VZUT_BASE)}">Versteckte tierische Zutaten</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(i["category"])} · Herkunfts-Check</div>
  <h1 class="detail">Ist {esc(name)} <span class="q">vegan?</span></h1>
</section>

<div class="result--static" id="result">
  <div class="card">
    <div class="verdict {status}">
      <div class="mark">{L["icon"]}</div>
      <div class="vtext">{L["t"]}<small>{L["s"]}</small></div>
    </div>
    <div class="card-body">
      <div class="enum">{esc(name)}</div>
      <span class="klasse">{esc(i["category"])}</span>
      <p class="info">{esc(i["info"])}</p>
      {note_html}
    </div>
  </div>
</div>

<section class="section">
  <h2>Was heißt das für dich?</h2>
  <p class="prose">{esc(verdict_long)}</p>
</section>

<section class="section">
  <h2>Ähnliche Zutaten</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Noch eine Zutat prüfen?</h2>
    <p>Der Checker kennt {len(ings)} Zutaten, die tierisch sein können, und zeigt dir sofort die Herkunft.</p>
  </div>
  <a class="btn" href="{url(VZUT_BASE)}">Zum Checker →</a>
</div>
""" + site_footer(meta)

    aka_txt = ""
    if i.get("aka"):
        aka_txt = " Auch bekannt als: " + ", ".join(i["aka"][:3]) + "."
    answer = f"{L['t']}: {i['info']}"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Ist {name} vegan?",
                 "acceptedAnswer": {"@type": "Answer", "text": answer}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Versteckte tierische Zutaten", "item": abs_url(VZUT_BASE)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    lead = {"yes": f"{name} ist trotz des Namens pflanzlich.", "maybe": f"{name} kann tierisch sein.", "no": f"{name} ist tierisch und nicht vegan."}[status]
    desc = f"{lead} {i['info']}"
    if len(desc) > 155:
        desc = desc[:152].rstrip() + "..."
    return page(f"Ist {name} vegan? Herkunft erklärt | This Is Vegan", desc, path, body, jsonld, og_type="article", og_image="versteckte-zutaten")


# ================================================================ Generischer Ampel-Checker
# Gemeinsames Muster (tierisch/kann-tierisch/vegan + Such-Lookup + Filter + Detailseiten),
# konfiguriert pro Tool. Inhalte (Texte, SEO) sind je Tool eigenstaendig.
_AMPEL_JS_BASE = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const DATA = __DATA__;
const L = __L__;
const norm = s => s.toLowerCase().replace(/\s+/g,"").replace(/[^a-z0-9äöüß]/g,"");
function find(query){
  const q = norm(query);
  if(!q) return null;
  return DATA.find(d => norm(d.name) === q)
    || DATA.find(d => d.aka.some(a => norm(a) === q))
    || DATA.find(d => norm(d.name).startsWith(q))
    || DATA.find(d => norm(d.name).includes(q) || d.aka.some(a => norm(a).includes(q)))
    || null;
}
function render(item){
  const r = document.getElementById("result");
  if(!item){
    r.innerHTML = '<div class="miss"><h3>Dazu habe ich noch keinen Eintrag</h3><p>__MB__</p></div>';
    return;
  }
  const x = L[item.s];
  r.innerHTML =
    '<div class="card"><div class="verdict '+E(item.s)+'"><div class="mark">'+E(x.i)+'</div>'+
    '<div class="vtext">'+E(x.t)+'<small>'+E(x.s)+'</small></div></div>'+
    '<div class="card-body"><div class="enum">'+E(item.name)+'</div>'+
    '<span class="klasse">'+E(item.cat)+'</span><p class="info">'+E(item.info)+'</p>'+
    (item.note ? '<div class="note"><span>!</span><span><b>Achte drauf:</b> '+E(item.note)+'</span></div>' : '')+
    '<a class="detail-link" href="'+E(item.u)+'">Alle Details zu '+E(item.name)+' →</a></div></div>';
  document.dispatchEvent(new CustomEvent("tiv:used",{detail:{u:item.u}}));
}
function search(){
  const v = document.getElementById("q").value;
  if(!v.trim()){ document.getElementById("result").innerHTML=""; return; }
  const hit = find(v);
  render(hit);
  if(!hit) suggest(v);
}
// Kein Treffer: bis zu drei naheliegende Einträge als Vorschlag (gleicher Anfang oder kleiner Tippfehler)
function lev(a,b){const m=[];for(let i=0;i<=a.length;i++){m[i]=[i];}for(let j=1;j<=b.length;j++){m[0][j]=j;}
  for(let i=1;i<=a.length;i++){for(let j=1;j<=b.length;j++){m[i][j]=Math.min(m[i-1][j]+1,m[i][j-1]+1,m[i-1][j-1]+(a[i-1]===b[j-1]?0:1));}}return m[a.length][b.length];}
function suggest(v){
  const q=norm(v), box=document.querySelector("#result .miss"); if(!box||q.length<2) return;
  const hits=DATA.map(d=>{const n=norm(d.name), k=d.n?norm(d.n):"";
    let sc=99; if(n.startsWith(q.slice(0,3))) sc=1; else if(n.includes(q.slice(0,3))) sc=2;
    const dl=Math.min(lev(q,n.slice(0,q.length)), k?lev(q,k):9); if(dl<=2) sc=Math.min(sc,dl);
    return [sc,d];}).filter(x=>x[0]<99).sort((a,b)=>a[0]-b[0]).slice(0,3);
  if(!hits.length) return;
  const p=document.createElement("p"); p.className="sugg"; p.textContent="Meintest du:";
  hits.forEach(([_,d])=>{const b=document.createElement("button"); b.type="button"; b.className="chip";
    b.textContent=d.n?d.n+" "+d.name:d.name;
    b.addEventListener("click",()=>{document.getElementById("q").value=d.n||d.name; search(); document.getElementById("q").focus();});
    p.appendChild(b);});
  box.appendChild(p);
}

document.getElementById("go").addEventListener("click", search);
document.getElementById("q").addEventListener("keydown", e => { if(e.key==="Enter") search(); });
document.getElementById("q").addEventListener("input", e => {
  if(e.target.value.trim().length >= 2) search();
  else document.getElementById("result").innerHTML="";
});
document.querySelectorAll(".chip").forEach(c => c.addEventListener("click", () => {
  document.getElementById("q").value = c.dataset.c;
  search();
  document.getElementById("result").scrollIntoView({behavior:"smooth", block:"center"});
}));
document.querySelectorAll(".filt").forEach(f => f.addEventListener("click", () => {
  document.querySelectorAll(".filt").forEach(x=>x.classList.remove("active"));
  f.classList.add("active");
  const flt = f.dataset.f;
  let shown = 0;
  document.querySelectorAll("#grid .item").forEach(el => {
    const show = flt==="all" || el.classList.contains(flt);
    el.classList.toggle("hidden", !show);
    if(show) shown++;
  });
  document.querySelector("#grid .empty").style.display = shown ? "none" : "block";
}));
""".strip()


def _ampel_js(labels, miss_body, compact):
    short = {k: {"t": v["t"], "s": v["s"], "i": v["icon"]} for k, v in labels.items()}
    return (_AMPEL_JS_BASE
            .replace("__L__", js_json(short))
            .replace("__MB__", esc(miss_body))
            .replace("__DATA__", js_json(compact)))


def build_ampel_hub(cfg, items):
    order = {"no": 0, "maybe": 1, "yes": 2}
    base = cfg["base"]
    sorted_items = sorted(items, key=lambda x: (order[x["status"]], x["name"].lower()))
    items_html = "\n".join(
        f'    <a class="item {i["status"]}" href="{url(base + i["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(i["name"])}</div>'
        f'<div class="nm">{esc(i["category"])}</div></div><span class="st">{esc(cfg["labels"][i["status"]]["t"])}</span></a>'
        for i in sorted_items
    )
    compact = [
        {"name": i["name"], "aka": i.get("aka", []), "cat": i["category"], "s": i["status"],
         "info": i["info"], **({"note": i["note"]} if i.get("note") else {}),
         "u": url(base + i["slug"] + "/")}
        for i in items
    ]
    js = _ampel_js(cfg["labels"], cfg["miss_body"], compact)
    chips = "\n".join(f'    <button class="chip" data-c="{esc(c)}">{esc(c)}</button>' for c in cfg["popular"])
    counts = {s: sum(1 for i in items if i["status"] == s) for s in ("yes", "no", "maybe")}
    filt_btns = "\n".join(
        f'      <button class="filt s-{k}" data-f="{k}"><span class="swatch"></span>{esc(lbl)}</button>'
        for k, lbl in cfg["filter_order"]
    )
    countline = cfg["countline"].format(total=len(items), yes=counts["yes"], no=counts["no"], maybe=counts["maybe"])

    body = site_header(cfg["header"]) + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>{esc(cfg["crumb"])}</nav>
<section class="hero">
  <div class="eyebrow">{esc(cfg["eyebrow"])}</div>
  <h1>{esc(cfg["h1a"])} <span class="q">{esc(cfg["h1b"])}</span></h1>
  <p class="sub">{esc(cfg["sub"])}</p>

  <div class="search-shell">
    <div class="search-box">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M21 21l-4.3-4.3"></path></svg>
      <input id="q" type="text" autocomplete="off" placeholder="{esc(cfg["placeholder"])}" aria-label="Suchen">
      <button class="go" id="go">Prüfen</button>
    </div>
  </div>

  <div class="chips">
    <span>Häufig gesucht:</span>
{chips}
  </div>

  <div id="result" aria-live="polite"></div>
</section>

<section class="listsec">
  <div class="listhead">
    <div>
      <h2>{esc(cfg["listh2"])}</h2>
      <p>{esc(countline)}</p>
    </div>
    <div class="filters" id="filters">
      <button class="filt active" data-f="all">Alle</button>
{filt_btns}
    </div>
  </div>
  <div class="grid" id="grid">
{items_html}
    <div class="empty">Keine Einträge in diesem Filter.</div>
  </div>
</section>
""" + site_footer(cfg["meta"]) + f"\n<script>{js}</script>"

    jsonld = [
        {
            "@context": "https://schema.org", "@type": "WebApplication",
            "name": cfg["schema_name"], "url": abs_url(base),
            "applicationCategory": "UtilityApplication", "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": cfg["schema_desc"].format(n=len(items)),
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": cfg["crumb"], "item": abs_url(base)},
            ],
        },
    ]
    return page(cfg["seo_title"], cfg["seo_desc"].format(n=len(items)), base, body, jsonld, og_image=cfg["og"])


def build_ampel_detail(cfg, item, items):
    name, s, status, base = item["name"], item["slug"], item["status"], cfg["base"]
    path = base + s + "/"
    L = cfg["labels"][status]
    note_html = ""
    if item.get("note"):
        note_html = f'<div class="note"><span>!</span><span><b>Achte drauf:</b> {esc(item["note"])}</span></div>'
    related = [x for x in items if x["category"] == item["category"] and x["slug"] != s][:6]
    if len(related) < 4:
        related += [x for x in items if x["slug"] != s and x not in related][: 4 - len(related)]
    rel_html = "\n".join(
        f'    <a class="item {r["status"]}" href="{url(base + r["slug"] + "/")}">'
        f'<span class="bar"></span><div><div class="en">{esc(r["name"])}</div>'
        f'<div class="nm">{esc(r["category"])}</div></div><span class="st">{esc(cfg["labels"][r["status"]]["t"])}</span></a>'
        for r in related
    )
    verdict_long = cfg["verdict_long"][status].format(name=name)
    af_block = ""
    if cfg.get("affiliate"):
        if status == "yes":
            term, h, lead = name, f"{esc(name)} kaufen", "Tierfrei und online erhältlich:"
        else:
            term, h, lead = "vegane Alternative " + name, "Vegane Alternative kaufen", f"Statt {esc(name)} gibt es gute vegane Alternativen:"
        af_block = (
            f'<section class="section"><h2>{h}</h2><p class="lead">{lead}</p>'
            '<div class="afbox">' + amazon_btn(term, "Bei Amazon ansehen") + '</div>'
            + AFFILIATE_DISCLOSURE + '</section>'
        )
    body = site_header(cfg["header"]) + f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span><a href="{url(base)}">{esc(cfg["crumb"])}</a><span>›</span>{esc(name)}</nav>
<section class="hero left">
  <div class="eyebrow">{esc(item["category"])} · {esc(cfg["detail_eyebrow"])}</div>
  <h1 class="detail">Ist {esc(name)} <span class="q">vegan?</span></h1>
</section>

<div class="result--static" id="result">
  <div class="card">
    <div class="verdict {status}">
      <div class="mark">{L["icon"]}</div>
      <div class="vtext">{L["t"]}<small>{L["s"]}</small></div>
    </div>
    <div class="card-body">
      <div class="enum">{esc(name)}</div>
      <span class="klasse">{esc(item["category"])}</span>
      <p class="info">{esc(item["info"])}</p>
      {note_html}
    </div>
  </div>
</div>

<section class="section">
  <h2>Was heißt das für dich?</h2>
  <p class="prose">{esc(verdict_long)}</p>
</section>

{af_block}

<section class="section">
  <h2>{esc(cfg["related_h2"])}</h2>
  <div class="related">
{rel_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>{esc(cfg["cta_h2"])}</h2>
    <p>{esc(cfg["cta_p"].format(n=len(items)))}</p>
  </div>
  <a class="btn" href="{url(base)}">{esc(cfg["cta_btn"])}</a>
</div>
""" + site_footer(cfg["meta"])

    answer = f"{L['t']}: {item['info']}"
    jsonld = [
        {
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f"Ist {name} vegan?",
                 "acceptedAnswer": {"@type": "Answer", "text": answer}},
            ],
        },
        {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": cfg["crumb"], "item": abs_url(base)},
                {"@type": "ListItem", "position": 3, "name": name, "item": abs_url(path)},
            ],
        },
    ]
    lead = cfg["detail_lead"][status].format(name=name)
    desc = f"{lead} {item['info']}"
    if len(desc) > 155:
        desc = desc[:152].rstrip() + "..."
    return page(cfg["detail_title"].format(name=name), desc, path, body, jsonld, og_type="article", og_image=cfg["og"])


MAT_BASE = "/vegane-materialien/"
GET_BASE = "/getraenke-vegan/"


def materialien_cfg(meta):
    return {
        "meta": meta, "base": MAT_BASE, "og": "vegane-materialien", "affiliate": True,
        "header": "Vegane Materialien", "crumb": "Vegane Materialien",
        "eyebrow": "Mode und Textilien ohne Tier",
        "h1a": "Vegane", "h1b": "Materialien.",
        "sub": "Material oder Stoff eingeben und sofort sehen, ob es tierisch ist, von Leder über Wolle und Seide bis zu Kork und Apfelleder.",
        "placeholder": "z. B. Leder, Wolle oder Kork",
        "popular": ["Leder", "Wolle", "Seide", "Daunen", "Kork", "Kunstleder"],
        "labels": {
            "yes": {"t": "Vegan", "s": "pflanzlich oder synthetisch", "icon": "✓"},
            "maybe": {"t": "Kommt drauf an", "s": "Mischung möglich", "icon": "?"},
            "no": {"t": "Tierisch", "s": "vom Tier gewonnen", "icon": "✕"},
        },
        "filter_order": [("no", "Tierisch"), ("maybe", "Kommt drauf an"), ("yes", "Vegan")],
        "listh2": "Alle Materialien",
        "countline": "{total} Materialien: {no} tierisch, {maybe} mit Vorsicht, {yes} vegan.",
        "detail_eyebrow": "Material-Check", "related_h2": "Ähnliche Materialien",
        "verdict_long": {
            "no": "{name} ist tierischen Ursprungs und damit nicht vegan. Die gute Nachricht: Für fast jedes Tiermaterial gibt es heute eine überzeugende pflanzliche oder recycelte Alternative.",
            "maybe": "Ob {name} vegan ist, hängt von der konkreten Zusammensetzung ab. Ein Blick auf das Pflegeetikett oder ein Vegan-Siegel schafft Klarheit.",
            "yes": "{name} ist tierfrei. Achte bei einem Kleidungsstück trotzdem auf Details wie Knöpfe, Futter oder Kleber, die vereinzelt tierisch sein können.",
        },
        "cta_h2": "Noch ein Material prüfen?",
        "cta_p": "Der Check kennt {n} Materialien und zeigt dir sofort, ob etwas tierisch ist.",
        "cta_btn": "Zum Material-Check →",
        "seo_title": "Vegane Materialien: ist der Stoff tierfrei? | This Is Vegan",
        "seo_desc": "Ist Leder, Wolle oder Seide vegan und was sind die besten Alternativen? {n} Materialien von Kork bis Apfelleder im Check. Kostenlos.",
        "schema_name": "Vegane Materialien: Stoff-Check",
        "schema_desc": "Check für {n} Materialien und Stoffe: sofort sehen, ob ein Material tierisch ist, und die beste vegane Alternative finden.",
        "detail_title": "Ist {name} vegan? Material erklärt | This Is Vegan",
        "detail_lead": {"no": "{name} ist tierisch und nicht vegan.", "maybe": "{name} ist nicht immer vegan.", "yes": "{name} ist vegan."},
        "miss_body": "Versuch ein anderes Material oder einen Teil des Namens. Die Liste wächst laufend.",
    }


def getraenke_cfg(meta):
    return {
        "meta": meta, "base": GET_BASE, "og": "getraenke-vegan",
        "header": "Getränke-Check", "crumb": "Ist mein Getränk vegan?",
        "eyebrow": "Wein, Bier und Co. im Check",
        "h1a": "Ist mein Getränk", "h1b": "vegan?",
        "sub": "Getränk eingeben und sofort sehen, ob es vegan ist, von Wein über Bier bis Likör. Mit den versteckten tierischen Klärhilfen.",
        "placeholder": "z. B. Rotwein, Bier oder Likör",
        "popular": ["Rotwein", "Bier", "Sekt", "Likör", "Gin", "Fruchtsaft"],
        "labels": {
            "yes": {"t": "Meist vegan", "s": "in der Regel ohne Tierisches", "icon": "✓"},
            "maybe": {"t": "Kommt drauf an", "s": "hängt vom Hersteller ab", "icon": "?"},
            "no": {"t": "Nicht vegan", "s": "enthält Tierisches", "icon": "✕"},
        },
        "filter_order": [("yes", "Meist vegan"), ("maybe", "Kommt drauf an"), ("no", "Nicht vegan")],
        "listh2": "Alle Getränke",
        "countline": "{total} Getränke: {yes} meist vegan, {maybe} herstellerabhängig, {no} nicht vegan.",
        "detail_eyebrow": "Getränke-Check", "related_h2": "Ähnliche Getränke",
        "verdict_long": {
            "yes": "{name} ist in der Regel vegan. Ein kurzer Blick auf ein Vegan-Siegel oder die Marke schadet bei verarbeiteten Produkten trotzdem nie.",
            "maybe": "Ob {name} vegan ist, hängt vom Klärverfahren des Herstellers ab. Tierische Klärhilfen bleiben nicht im Getränk und müssen nicht deklariert werden. Ein Vegan-Siegel oder ein Verzeichnis wie Barnivore hilft weiter.",
            "no": "{name} enthält tierische Zutaten und ist nicht vegan. Für viele Klassiker gibt es inzwischen rein pflanzliche Alternativen.",
        },
        "cta_h2": "Noch ein Getränk prüfen?",
        "cta_p": "Der Check kennt {n} Getränke und zeigt dir sofort, ob etwas vegan ist.",
        "cta_btn": "Zum Getränke-Check →",
        "seo_title": "Ist mein Getränk vegan? Wein, Bier und Co. | This Is Vegan",
        "seo_desc": "Ist Wein, Bier oder Sekt vegan? {n} Getränke im Check, mit den versteckten Klärhilfen wie Hausenblase und Gelatine. Kostenlos.",
        "schema_name": "Getränke-Check: ist das vegan?",
        "schema_desc": "Check für {n} Getränke: sofort sehen, ob Wein, Bier oder Spirituose vegan ist, inklusive der tierischen Klärhilfen.",
        "detail_title": "Ist {name} vegan? | This Is Vegan",
        "detail_lead": {"yes": "{name} ist meist vegan.", "maybe": "{name} ist nicht immer vegan.", "no": "{name} ist nicht vegan."},
        "miss_body": "Versuch ein anderes Getränk oder einen Teil des Namens. Die Liste wächst laufend.",
    }


# ================================================================ Vegane Einkaufsliste
EINK_BASE = "/vegane-einkaufsliste/"

EINK_CSS = (
    ".ebar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:24px 0 8px}"
    ".ecount{font:700 var(--t-m)/1.3 var(--text);color:var(--ink);margin-right:auto}"
    ".ecat{margin-top:32px;padding-top:24px;border-top:1px solid var(--line-strong)}"
    ".ecat h2{font-size:var(--d-s);margin-bottom:4px}"
    ".elist{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:0 var(--gutter);margin-top:12px;border-top:1px solid var(--line)}"
    ".erow{display:flex;gap:10px;align-items:center;border-bottom:1px solid var(--line)}"
    ".eitem{display:flex;flex:1;min-width:0;gap:12px;align-items:flex-start;min-height:56px;padding:13px 0;cursor:pointer}"
    ".ebuy{flex:0 0 auto;display:inline-flex;align-items:center;min-height:44px;font:600 var(--t-xs)/1.3 var(--text);color:var(--ink);text-underline-offset:3px}"
    ".eitem input{position:absolute;opacity:0;width:0;height:0}"
    ".ech{flex:0 0 22px;width:22px;height:22px;border:1.5px solid var(--ink);border-radius:2px;margin-top:2px;display:flex;align-items:center;justify-content:center;background:#fff}"
    ".ech::after{content:'';width:11px;height:6px;border-left:2.5px solid #fff;border-bottom:2.5px solid #fff;transform:rotate(-45deg) scale(0);margin-top:-2px}"
    ".eitem input:checked+.ech{background:var(--ink)}"
    ".eitem input:checked+.ech::after{transform:rotate(-45deg) scale(1)}"
    ".eitem input:focus-visible+.ech{outline:2px solid var(--teal);outline-offset:3px}"
    ".eitem input:checked~div b{text-decoration:line-through;color:var(--mute)}"
    ".eitem b{font:700 var(--t-m)/1.3 var(--text);color:var(--ink);display:block}"
    ".eitem small{font-size:var(--t-xs);color:var(--mute);display:block;margin-top:2px}"
    "@media print{.ebuy,.afdisc,.ebar,.cta,.eyebrow,.sub{display:none!important}.eitem{break-inside:avoid}}"
)

EINK_JS = r"""
(function(){
  var KEY='tiv-eink';
  var boxes=[].slice.call(document.querySelectorAll('.eitem input'));
  var saved={}; try{saved=JSON.parse(localStorage.getItem(KEY)||'{}');}catch(e){}
  function upd(){
    var done=boxes.filter(function(b){return b.checked;}).length;
    var el=document.getElementById('ecount'); if(el) el.textContent=done+' von '+boxes.length+' erledigt';
    var st={}; boxes.forEach(function(b){ if(b.checked) st[b.dataset.n]=1; });
    try{localStorage.setItem(KEY,JSON.stringify(st));}catch(e){}
  }
  boxes.forEach(function(b){ if(saved[b.dataset.n]) b.checked=true; b.addEventListener('change',upd); });
  upd();
  var reset=document.getElementById('ereset');
  if(reset) reset.onclick=function(){ boxes.forEach(function(b){b.checked=false;}); upd(); };
  var copy=document.getElementById('ecopy');
  if(copy) copy.onclick=function(){
    var out=['Meine vegane Einkaufsliste',''];
    document.querySelectorAll('.ecat').forEach(function(c){
      out.push(c.querySelector('h2').textContent.trim()+':');
      c.querySelectorAll('.eitem').forEach(function(it){ out.push('- '+it.querySelector('b').textContent.trim()); });
      out.push('');
    });
    out.push('Mehr auf this-is-vegan.com');
    var t=out.join('\n');
    if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(t);
    else { var ta=document.createElement('textarea'); ta.value=t; document.body.appendChild(ta); ta.select(); try{document.execCommand('copy');}catch(e){} ta.remove(); }
    var o=copy.textContent; copy.textContent='Kopiert!'; copy.classList.add('done'); setTimeout(function(){copy.textContent=o; copy.classList.remove('done');},1300);
  };
  var pr=document.getElementById('eprint'); if(pr) pr.onclick=function(){ window.print(); };
})();
""".strip()


def eink_buy(it):
    """Werbelink je Produkt: Nutri+ ueber /go/, sonst Amazon-Suche. Frische Ware bleibt ohne Link."""
    if it.get("nutri"):
        u, l = f'https://this-is-vegan.com/go/{it["nutri"]}/', "Nutri+"
    elif it.get("amzn"):
        u, l = amazon_url(it["amzn"]), "Amazon"
    else:
        return ""
    return (f'<a class="ebuy" href="{esc(u)}" target="_blank" rel="sponsored nofollow noopener" '
            f'aria-label="{esc(it["n"])} bei {l} ansehen (Werbelink)">{l}*</a>')


EINK_DISC = ('<p class="afdisc">* Anzeige: Werbelinks zu Nutri+ und Amazon. Kaufst du darüber, bekommen wir eine '
             'Provision, dein Preis bleibt gleich. Als Amazon-Partner verdienen wir an qualifizierten Verkäufen. Amazon '
             'zeigt eine Suche, dort können auch andere Produkte stehen. Schau vor dem Kauf kurz auf die Zutaten.</p>')


def build_einkaufsliste(meta, data):
    cats = data["categories"]
    total = sum(len(c["items"]) for c in cats)
    cats_html = ""
    for c in cats:
        rows = []
        for it in c["items"]:
            note = f'<small>{esc(it["note"])}</small>' if it.get("note") else ""
            rows.append(
                f'      <div class="erow"><label class="eitem"><input type="checkbox" data-n="{esc(it["n"])}"><span class="ech"></span>'
                f'<div><b>{esc(it["n"])}</b>{note}</div></label>{eink_buy(it)}</div>'
            )
        items = "\n".join(rows)
        cats_html += (
            f'\n<section class="ecat">\n  <h2>{esc(c["label"])}</h2>\n  <div class="elist">\n{items}\n  </div>\n</section>'
        )

    body = site_header("Vegane Einkaufsliste") + f"""
<style>{EINK_CSS}</style>
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Vegane Einkaufsliste</nav>
<section class="hero left">
  <div class="eyebrow">Die Starter-Küche zum Abhaken</div>
  <h1 class="detail">Vegane <span class="q">Einkaufsliste.</span></h1>
  <p class="sub">Alles, was eine vegane Küche zum Start braucht, nach Kategorien sortiert. Hak ab, was du schon hast, der Rest ist dein Einkaufszettel. Wird im Browser gespeichert.</p>
</section>

<div class="ebar">
  <span class="ecount" id="ecount"></span>
  <button class="sharebtn cp" id="ecopy">Liste kopieren</button>
  <button class="sharebtn" id="eprint">Drucken</button>
  <button class="sharebtn" id="ereset">Zurücksetzen</button>
</div>
{EINK_DISC}
{cats_html}

<section class="section">
  <h2>So kommst du gut durch den Start</h2>
  <p class="prose">Du musst nicht alles auf einmal kaufen. Ein paar Basics, eine Hülsenfrucht, ein Milchersatz und etwas Gemüse reichen für die erste Woche. Tofu, Linsen und Haferflocken bringen dich überraschend weit.</p>
  <p class="prose">Das einzige Supplement, das bei veganer Ernährung wirklich Pflicht ist, ist Vitamin B12. Den Rest passt du nach Bedarf an. Welche pflanzlichen Lebensmittel am meisten Eiweiß liefern, zeigt dir die <a href="{url(PROT_BASE)}">Protein-Tabelle</a>, und was du wie ersetzt, der <a href="{url(ERSATZ_BASE)}">Vegan-Ersatz-Finder</a>.</p>
</section>

<div class="cta">
  <div>
    <h2>Beim Einkaufen unsicher?</h2>
    <p>Ob ein Produkt vegan ist, klärt der Lebensmittel-Checker, versteckte Zutaten der Zutaten-Check.</p>
  </div>
  <a class="btn" href="{url(FOOD_BASE)}">Lebensmittel prüfen →</a>
</div>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{VEG_COPY_JS}\n{EINK_JS}</script>"

    faq_answer = "Basics wie Haferflocken, Reis und Nudeln, dazu Hülsenfrüchte und Tofu für Eiweiß, ein Milchersatz wie Hafer- oder Sojadrink, viel Obst und Gemüse, Nüsse und Samen, ein paar Würzmittel und Vitamin B12 als Supplement."
    jsonld = [
        {
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Was gehört auf eine vegane Einkaufsliste?",
                 "acceptedAnswer": {"@type": "Answer", "text": faq_answer}},
                {"@type": "Question", "name": "Welche Supplemente brauche ich vegan?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Vitamin B12 ist bei veganer Ernährung Pflicht. Bei Jod empfiehlt die DGE meist zusätzlich ein Supplement, weil Jodsalz allein nicht reicht. Vitamin D3 (aus Flechten) und Omega-3 aus Algenöl sind je nach Bedarf sinnvoll."}},
            ],
        },
        {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Vegane Einkaufsliste", "item": abs_url(EINK_BASE)},
            ],
        },
    ]
    return page(
        "Vegane Einkaufsliste: die Starter-Küche zum Abhaken | This Is Vegan",
        f"Die komplette vegane Einkaufsliste für den Start: {total} Lebensmittel und Basics nach Kategorien, zum Abhaken, Kopieren und Drucken. Kostenlos.",
        EINK_BASE,
        body,
        jsonld,
        og_image="vegane-einkaufsliste",
    )


# ================================================================ Vegan-Vokabeln
VOK_BASE = "/vegan-vokabeln/"
VOK_CAT = {"grund": "Grundbegriff", "ethik": "Ethik & Haltung", "essen": "Essen & Trinken", "kleidung": "Kleidung & Material", "lifestyle": "Lifestyle"}

VOK_CSS = (
    ".vokbar{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}"
    ".vokwrap{max-width:680px}"
    ".flash{position:relative;background:#fff;border:1px solid var(--line-strong);border-radius:var(--r);padding:44px 26px 48px;min-height:280px;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;text-align:left;cursor:pointer;margin-top:16px}"
    ".flash:hover{border-color:var(--ink)}"
    ".flash .fcat{font:600 var(--t-cap)/1.3 var(--text);letter-spacing:var(--tr-caps);text-transform:uppercase;color:var(--mute);margin-bottom:16px}"
    ".flash .fterm{font:800 var(--d-l2)/1.05 var(--display);font-variation-settings:'opsz' 72;letter-spacing:var(--tr-d1);word-spacing:var(--ws-d1);color:var(--ink);overflow-wrap:anywhere}"
    ".flash .ftrans{font:800 var(--d-num)/1.05 var(--display);font-variation-settings:'opsz' 72;letter-spacing:var(--tr-d1);word-spacing:var(--ws-d1);color:var(--ink);overflow-wrap:anywhere}"
    ".flash .frfrom{font-style:italic;color:var(--mute);margin-top:8px;font-size:var(--t-m)}"
    ".flash .fdef{font-size:var(--t-s);color:var(--ink-2);margin-top:16px;max-width:46ch;line-height:1.5}"
    ".flash .fhint{position:absolute;bottom:14px;left:26px;font:600 var(--t-cap-s)/1.3 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute)}"
    ".fnav{display:flex;align-items:center;gap:8px;margin-top:16px}"
    ".fbtn{width:48px;height:48px;border-radius:var(--r);border:1px solid var(--line-strong);color:var(--ink);font-size:var(--t-l);cursor:pointer;display:flex;align-items:center;justify-content:center}"
    ".fbtn:hover{background:var(--ink);border-color:var(--ink);color:var(--paper)}"
    ".fprog{font:700 var(--t-s)/1 var(--text);color:var(--ink);min-width:64px;text-align:center}"
    ".gloss{display:grid;margin-top:16px;max-width:900px;border-top:1px solid var(--ink)}"
    ".gcard{padding:18px 0;border-bottom:1px solid var(--line)}"
    ".gcard .gde{font:800 var(--d-s)/1.15 var(--display);font-variation-settings:'opsz' 40;letter-spacing:var(--tr-d3);word-spacing:var(--ws-d3);color:var(--ink);display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}"
    ".gcard .gcat{font:600 var(--t-cap-s)/1 var(--text);letter-spacing:var(--tr-caps-s);text-transform:uppercase;color:var(--mute)}"
    ".gcard .gdef{font-size:var(--t-s);color:var(--ink-2);margin-top:8px;max-width:52ch}"
    ".gtr{margin-top:12px;display:flex;flex-wrap:wrap;gap:6px 18px;font-size:var(--t-s);color:var(--mute)}"
    ".gtr b{color:var(--ink);font-weight:600}"
    ".gtr i{font:700 var(--t-cap-s)/1 var(--text);font-style:normal;letter-spacing:var(--tr-caps-s);color:var(--mute);margin-right:5px}"
)

VOK_JS = r"""
const E = s => String(s == null ? "" : s).replace(/"([^"]+)"/g, "„$1“").replace(/(\d) (?=(?:µg|mg|kg|g|ml|l|L|kcal|km|m²|%|€)(?![\wäöü]))/g, "$1 ").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const VD = __DATA__;
const T = VD.terms, LG = VD.langs;
const CAT = {grund:"Grundbegriff",ethik:"Ethik & Haltung",essen:"Essen & Trinken",kleidung:"Kleidung & Material",lifestyle:"Lifestyle"};
let lang="en", idx=0, flipped=false, order=T.map(function(_,i){return i;});
function shuffle(a){for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=a[i];a[i]=a[j];a[j]=t;}return a;}
function langName(c){var l=LG.find(function(x){return x.code===c;});return l?l.name:c;}
const box=document.getElementById("flash"), prog=document.getElementById("fprog");
function renderCard(){
  var t=T[order[idx]];
  if(!flipped){
    box.innerHTML='<span class="fcat">'+E(CAT[t.cat])+'</span><div class="fterm">'+E(t.de)+'</div><div class="fhint">Tippen zum Umdrehen</div>';
  }else{
    var x=t.t[lang]||{x:"(keine Übersetzung)"};
    box.innerHTML='<span class="fcat">'+E(langName(lang))+'</span><div class="ftrans">'+E(x.x)+'</div>'+(x.r?'<div class="frfrom">'+E(x.r)+'</div>':'')+'<div class="fdef">'+E(t.def)+'</div><div class="fhint">Tippen zum Umdrehen</div>';
  }
  prog.textContent=(idx+1)+" / "+T.length;
}
box.addEventListener("click",function(){flipped=!flipped;renderCard();});
box.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();flipped=!flipped;renderCard();}});
document.getElementById("fnext").onclick=function(){idx=(idx+1)%T.length;flipped=false;renderCard();};
document.getElementById("fprev").onclick=function(){idx=(idx-1+T.length)%T.length;flipped=false;renderCard();};
document.getElementById("fshuffle").onclick=function(){shuffle(order);idx=0;flipped=false;renderCard();};
document.querySelectorAll(".langbtn").forEach(function(b){b.addEventListener("click",function(){lang=b.dataset.l;document.querySelectorAll(".langbtn").forEach(function(x){x.classList.toggle("on",x.dataset.l===lang);});if(flipped)renderCard();});});
renderCard();
// Quiz
var QN=8, qi=0, qscore=0, qset=[];
var qlangs=["en","es","fr","it","pt","nl"];
function buildQuiz(){
  qset=[];var pool=shuffle(T.slice());var n=0;
  for(var k=0;k<pool.length && qset.length<QN;k++){
    var term=pool[k];var ql=qlangs[Math.floor(Math.random()*qlangs.length)];
    var correct=(term.t[ql]||{}).x;if(!correct)continue;
    var opts=[correct];var others=shuffle(T.filter(function(x){return x!==term && x.t[ql];}));
    for(var o=0;o<others.length && opts.length<4;o++){var v=others[o].t[ql].x;if(opts.indexOf(v)<0)opts.push(v);}
    shuffle(opts);
    qset.push({q:'Wie heißt „'+term.de+'“ auf '+langName(ql)+'?',c:correct,opts:opts});
  }
}
function renderQ(){
  var box2=document.getElementById("vquiz");var q=qset[qi];
  box2.innerHTML='<div class="qprog">Frage '+(qi+1)+' von '+qset.length+' · '+qscore+' richtig</div>'+
    '<div class="qfrage">'+E(q.q)+'</div>'+
    '<div class="qopts">'+q.opts.map(function(o){return '<button class="qopt" data-o="'+encodeURIComponent(o)+'">'+E(o)+'</button>';}).join('')+'</div>'+
    '<div class="qfb" id="qfb"></div><div id="qnext"></div>';
  box2.querySelectorAll(".qopt").forEach(function(b){b.onclick=function(){answerQ(decodeURIComponent(b.dataset.o),b);};});
}
function answerQ(val,btn){
  var q=qset[qi];var correct=val===q.c;
  document.querySelectorAll(".qopt").forEach(function(b){b.disabled=true;var v=decodeURIComponent(b.dataset.o);if(v===q.c)b.classList.add("good");else if(b===btn)b.classList.add("bad");else b.classList.add("dim");});
  if(correct)qscore++;
  document.getElementById("qfb").textContent=correct?"Richtig!":"Die richtige Antwort: "+q.c;
  var nx=document.getElementById("qnext");
  if(qi<qset.length-1){nx.innerHTML='<button class="btn" id="qnb">Weiter →</button>';document.getElementById("qnb").onclick=function(){qi++;renderQ();};}
  else{nx.innerHTML='<div class="qdone">'+qscore+' von '+qset.length+' richtig.<button class="btn" id="qrb">Nochmal</button></div>';document.getElementById("qrb").onclick=startQuiz;}
}
function startQuiz(){qi=0;qscore=0;buildQuiz();renderQ();}
var qs=document.getElementById("vqstart");if(qs)qs.onclick=startQuiz;
""".strip()


def build_vokabeln(meta, data):
    terms, langs = data["terms"], data["languages"]
    compact = {"terms": [{"de": t["de"], "cat": t["cat"], "def": t["def"], "t": t["t"]} for t in terms],
               "langs": langs}
    js = VOK_JS.replace("__DATA__", js_json(compact))
    langbtns = "\n".join(
        f'    <button class="langbtn{" on" if l["code"] == "en" else ""}" data-l="{l["code"]}">{esc(l["name"])}</button>'
        for l in langs
    )
    # Glossar (server-gerendert, alle Übersetzungen pro Begriff)
    gcards = []
    for t in terms:
        trs = " ".join(
            f'<span><i>{esc(l["code"].upper())}</i><b>{esc(t["t"][l["code"]]["x"])}</b>{(" (" + esc(t["t"][l["code"]]["r"]) + ")") if t["t"][l["code"]].get("r") else ""}</span>'
            for l in langs if l["code"] in t["t"]
        )
        gcards.append(
            f'<div class="gcard"><div class="gde">{esc(t["de"])} <span class="gcat">{esc(VOK_CAT[t["cat"]])}</span></div>'
            f'<p class="gdef">{esc(t["def"])}</p><div class="gtr">{trs}</div></div>'
        )
    gloss_html = "\n".join(gcards)

    body = site_header("Vegan-Vokabeln") + f"""
<style>{VOK_CSS}</style>
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Vegan-Vokabeln</nav>
<section class="hero">
  <div class="eyebrow">Tierschutz lernen, in vielen Sprachen</div>
  <h1>Vegan-<span class="q">Vokabeln.</span></h1>
  <p class="sub">Die wichtigsten Begriffe rund um Veganismus und Tierschutz in {len(langs)} Sprachen, mit Erklärung. Per Karteikarte üben, im Quiz testen oder im Glossar nachschlagen.</p>
  <div class="vokbar">
{langbtns}
  </div>
  <div class="vokwrap">
    <div class="flash" id="flash" role="button" tabindex="0" aria-label="Karteikarte umdrehen" aria-live="polite"></div>
    <div class="fnav">
      <button class="fbtn" id="fprev" aria-label="Zurück">‹</button>
      <span class="fprog" id="fprog"></span>
      <button class="fbtn" id="fnext" aria-label="Weiter">›</button>
      <button class="fbtn" id="fshuffle" aria-label="Mischen">⤮</button>
    </div>
  </div>
</section>

<section class="section">
  <h2>Teste dich im Quiz</h2>
  <p class="lead">Acht Fragen, zufällig aus den Begriffen und Sprachen. Mal sehen, wie viele du schon kannst.</p>
  <div class="u-mt18" id="vquiz"></div>
  <div class="u-mt16"><button class="btn" id="vqstart">Quiz starten</button></div>
</section>

<section class="section">
  <h2>Das ganze Glossar</h2>
  <p class="lead">{len(terms)} Begriffe rund um Tierschutz und Veganismus, je mit kurzer Erklärung und den Übersetzungen in {len(langs)} Sprachen.</p>
  <div class="gloss">
{gloss_html}
  </div>
</section>

<div class="cta">
  <div>
    <h2>Unterwegs vegan bestellen?</h2>
    <p>Die wichtigsten Sätze zum Vorlesen oder Zeigen findest du im Reise-Spickzettel.</p>
  </div>
  <a class="btn" href="{url(REISE_BASE)}">Zum Reise-Spickzettel →</a>
</div>
""" + site_footer(meta, full_disclaimer=False) + f"\n<script>{js}</script>"

    faqs = []
    for t in terms[:6]:
        en = t["t"].get("en", {}).get("x")
        if en:
            faqs.append({"@type": "Question", "name": f"Was heißt {t['de']} auf Englisch?",
                         "acceptedAnswer": {"@type": "Answer", "text": f"{t['de']} heißt auf Englisch „{en}“. {t['def']}"}})
    jsonld = [
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faqs},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
            {"@type": "ListItem", "position": 2, "name": "Vegan-Vokabeln", "item": abs_url(VOK_BASE)},
        ]},
    ]
    return page(
        f"Vegan- & Tierschutz-Vokabeln in {len(langs)} Sprachen lernen | This Is Vegan",
        f"Die wichtigsten Begriffe zu Veganismus und Tierschutz in {len(langs)} Sprachen, mit Erklärung. Karteikarten, Quiz und Glossar. Kostenlos, ohne Anmeldung.",
        VOK_BASE,
        body,
        jsonld,
        og_image="vegan-vokabeln",
    )


# ---------------------------------------------------------------- Weihnachtsbrief-Generator
# Augenzwinkernder Weihnachtsbrief (Brief, PDF, Druck, E-Mail). Skript und Styles liegen in
# weihnachtsbrief/ (app.js, app.css) und werden inline eingesetzt (Hash in der CSP). Die drei
# Bibliotheken fürs PDF (html2canvas, jsPDF) und den QR-Code kommen vom eigenen Ursprung (/lib/).
# Freischalten ohne Logo: Newsletter-Anmeldung (Mailchimp, Double-Opt-in), gemerkt im localStorage.
WB_BASE = "/weihnachtsbrief/"
WB_META = {"lastUpdated": "2026-12-15"}
WB_DIR = ROOT / "weihnachtsbrief"
WB_BOOK = MAIN_SITE + "/vegane-weihnachten-rezeptbuch/"

WB_SPRITE = ('<svg class="sprite" aria-hidden="true" focusable="false">'
             '<symbol id="wbi-mix" viewBox="0 0 24 24"><path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/></symbol>'
             '<symbol id="wbi-undo" viewBox="0 0 24 24"><path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></symbol>'
             '<symbol id="wbi-down" viewBox="0 0 24 24"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></symbol>'
             '<symbol id="wbi-print" viewBox="0 0 24 24"><path d="M6 9V3h12v6M6 18H4v-7h16v7h-2M8 14h8v7H8z"/></symbol>'
             '</svg>')


def _wb_ic(name):
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><use href="#wbi-{name}"/></svg>'


def build_weihnachtsbrief(meta):
    css = (WB_DIR / "app.css").read_text(encoding="utf-8")
    css = css.replace("url(/fonts/", "url(" + url("/fonts/x.woff2")[:-len("x.woff2")])
    cfg = {"logo": url("/logo-mark.svg"), "h2c": url("/lib/html2canvas.min.js"),
           "jspdf": url("/lib/jspdf.umd.min.js"), "self": abs_url(WB_BASE)}
    js = "var WBC=" + js_json(cfg) + ";\n" + (WB_DIR / "app.js").read_text(encoding="utf-8")
    follow = "".join(
        f'<a href="{href}" target="_blank" rel="noopener" aria-label="{esc(label)}">{icon(key)}</a>'
        for key, label, href in NL_SOCIALS
    )
    ig, tt = "https://www.instagram.com/thisisvegan.magazin/", "https://www.tiktok.com/@this_is_vegan"
    body = site_header("Weihnachtsbrief") + f"""<style>{css}</style>
{WB_SPRITE}
<nav class="crumbs" aria-label="Breadcrumb"><a href="{url('/')}">Tools</a><span>›</span>Weihnachtsbrief</nav>
<section class="hero">
  <div class="eyebrow">Weihnachts-Special</div>
  <h1>Post vom alten <span class="q">Freund.</span></h1>
  <p class="sub">Ein Weihnachtsbrief mit Augenzwinkern: Er klingt wie ein Gruß unter alten Bekannten, bis klar wird, wer da eigentlich schreibt. Am Ende steht die Einladung zum veganen Festessen.</p>
</section>

<div class="wb" id="wb">
<div class="wb-tool">
 <div class="wb-ctrls">
  <section class="wb-panel">
   <h2 class="nodot">Für wen?</h2>
   <div class="wb-seg" id="wb-presets">
    <button type="button" data-preset="oma">Oma &amp; Opa</button><button type="button" data-preset="eltern">Eltern</button><button type="button" data-preset="jung">Geschwister &amp; Freunde</button><button type="button" data-preset="familie">Ganze Familie</button><button type="button" data-preset="formell">Förmlich mit Sie</button>
   </div>
   <label class="wb-fl"><span>Name in der Anrede</span><input type="text" id="wb-name" placeholder="Oma Gerda" autocomplete="off"></label>
   <div class="wb-lbl">Anrede</div>
   <div class="wb-seg" data-k="gen"><button type="button" data-v="m">Lieber …</button><button type="button" data-v="w">Liebe …</button><button type="button" data-v="g">Liebe … (mehrere)</button></div>
   <div class="wb-lbl">Ansprache</div>
   <div class="wb-seg" data-k="mode"><button type="button" data-v="du">du</button><button type="button" data-v="Sie">Sie</button><button type="button" data-v="ihr">ihr</button></div>
   <div class="wb-lbl">Tonfall</div>
   <div class="wb-seg" data-k="age"><button type="button" data-v="jung">Jung &amp; locker</button><button type="button" data-v="mittel">Herzlich</button><button type="button" data-v="alt">Klassisch</button></div>
   <div class="wb-lbl">Humor</div>
   <div class="wb-seg" data-k="humor"><button type="button" data-v="sanft">Sanft</button><button type="button" data-v="frech">Frech</button></div>
   <p class="wb-fair"><b>Fair bleiben:</b> Der Brief ist für Menschen, die gern mitlachen. Wer gerade allein ist, trauert oder krank ist, freut sich mehr über den ehrlichen Brief von „Ich selbst“ oder über einen Anruf.</p>
  </section>

  <section class="wb-panel">
   <h2 class="nodot">Wer schreibt wirklich?</h2>
   <div class="wb-seg" data-k="snd">
    <button type="button" data-v="gans">Die Gans</button><button type="button" data-v="ente">Die Ente</button><button type="button" data-v="karpfen">Der Karpfen</button><button type="button" data-v="wuerstchen">Das Würstchen</button><button type="button" data-v="truthahn">Der Truthahn</button><button type="button" data-v="reh">Das Reh</button><button type="button" data-v="ich">Ich selbst</button>
   </div>
   <label class="wb-fl" id="wb-tnameL"><span>Name des Tiers (optional)</span><input type="text" id="wb-tname" placeholder="Gerda" autocomplete="off"></label>
   <label class="wb-fl"><span>Dein Name fürs PS</span><input type="text" id="wb-abs" placeholder="Jana" autocomplete="off"></label>
   <p class="wb-hint">Im PS löst du auf, dass der Brief von dir kommt. So bleibt es ein Spaß unter Leuten, die sich kennen.</p>
   <label class="wb-fl"><span>Ort für die Datumszeile (optional)</span><input type="text" id="wb-ort" placeholder="Leipzig" autocomplete="off"></label>
  </section>

  <section class="wb-panel">
   <h2 class="nodot">Menü &amp; Rezepte</h2>
   <label class="wb-fl"><span>Was es geben wird</span><textarea id="wb-menu" rows="3"></textarea></label>
   <p class="wb-hint">Leer lassen, wenn das Menü eine Überraschung bleiben soll.</p>
   <label class="wb-chk"><input type="checkbox" id="wb-qr"><span>QR-Code zum veganen Weihnachts-Rezeptbuch abdrucken</span></label>
  </section>

  <section class="wb-panel">
   <h2 class="nodot">Textbausteine</h2>
   <p class="wb-hint">Der Pfeil gibt einem Baustein eine andere Formulierung. Im Brief kannst du jeden Absatz anklicken und frei umschreiben.</p>
   <div class="wb-blocks" id="wb-blocks"></div>
   <div class="wb-row">
    <button class="btn btn--line" id="wb-mix" type="button">{_wb_ic("mix")}Alles neu mischen</button>
    <button class="btn btn--line" id="wb-undo" type="button">{_wb_ic("undo")}Rückgängig</button>
   </div>
  </section>

  <section class="wb-panel">
   <h2 class="nodot">Aussehen</h2>
   <label class="wb-chk"><input type="checkbox" id="wb-xmas"><span>Weihnachtsdesign</span></label>
   <div class="wb-lbl">Schrift</div>
   <div class="wb-seg" data-k="hand"><button type="button" data-v="0">Gedruckt, Unterschrift von Hand</button><button type="button" data-v="1">Alles in Schreibschrift</button></div>
   <div class="wb-lbl">Handschrift</div>
   <div class="wb-seg" data-k="font"><button type="button" class="f-caveat" data-v="caveat">Locker</button><button type="button" class="f-dancing" data-v="dancing">Geschwungen</button><button type="button" class="f-apple" data-v="apple">Füller</button></div>
   <div class="wb-lbl">Tinte</div>
   <div class="wb-seg" data-k="ink"><button type="button" data-v="blau">Königsblau</button><button type="button" data-v="schwarz">Schwarz</button></div>
  </section>
 </div>

 <section class="wb-view" aria-label="Vorschau">
  <div class="wb-tabs" role="tablist">
   <button type="button" role="tab" id="wb-t-brief" aria-controls="wb-p-brief">Brief</button>
   <button type="button" role="tab" id="wb-t-mail" aria-controls="wb-p-mail">E-Mail</button>
   <button type="button" role="tab" id="wb-t-film" aria-controls="wb-p-film">Zum Filmen</button>
  </div>

  <div id="wb-p-brief" role="tabpanel" aria-labelledby="wb-t-brief">
   <div class="wb-desk"><div class="wb-stage" id="wb-stage"><div class="wb-paper" id="wb-paper"></div></div></div>
   <div class="wb-bar">
    <div class="wb-row">
     <button class="btn" id="wb-pdf" type="button">{_wb_ic("down")}<span>PDF herunterladen</span></button>
     <button class="btn btn--line" id="wb-print" type="button">{_wb_ic("print")}<span>Drucken</span></button>
    </div>
    <p class="wb-free" id="wb-free"></p>
   </div>
   <p class="wb-warn" id="wb-over" hidden>Der Text ist lang und wird klein gesetzt. Schalte einen Baustein ab oder kürze einen Absatz.</p>
  </div>

  <div id="wb-p-mail" role="tabpanel" aria-labelledby="wb-t-mail" hidden>
   <div class="wb-mail">
    <div class="hd">
     <div><span>An</span><input type="email" id="wb-to" placeholder="oma@beispiel.de" autocomplete="off"></div>
     <div><span>Betreff</span><strong id="wb-subj"></strong><button class="wb-ico" id="wb-subjMix" type="button" title="Anderer Betreff" aria-label="Anderer Betreff">{_wb_ic("mix")}</button></div>
    </div>
    <div class="band" id="wb-mband"></div><div class="txt" id="wb-mtxt"></div>
   </div>
   <div class="wb-row mt">
    <button class="btn" id="wb-cpHtml" type="button">Mit Design kopieren</button>
    <button class="btn btn--line" id="wb-cpTxt" type="button">Nur Text kopieren</button>
    <button class="btn btn--line" id="wb-cpSubj" type="button">Betreff kopieren</button>
    <a class="btn btn--line" id="wb-mailto" href="mailto:">Im Mailprogramm öffnen</a>
   </div>
   <p class="wb-hint mt">„Mit Design kopieren“ und in Gmail, Outlook oder Apple Mail einfügen. Öffnet sich kein Mailprogramm, Betreff und Text kopieren und selbst einfügen.</p>
  </div>

  <div id="wb-p-film" role="tabpanel" aria-labelledby="wb-t-film" hidden>
   <div class="wb-film">
    <h2 class="nodot">So wird die Reaktion filmreif</h2>
    <ol>
     <li><div><b>Nur mit den Richtigen</b>Am besten mit Menschen, die Spaß verstehen und dich gut kennen. Nicht mit jemandem, der gerade einsam ist oder eine schwere Zeit hat.</div></li>
     <li><div><b>Kamera vorher aufstellen</b>Handy auf Brusthöhe gegenüber dem Platz, an dem gelesen wird. Hochkant für Reels und TikTok, quer für YouTube.</div></li>
     <li><div><b>Echt aussehen lassen</b>In Schreibschrift ausdrucken, falten, in einen Umschlag mit Briefmarke stecken.</div></li>
     <li><div><b>Laut vorlesen lassen</b>„Da ist Post für dich, liest du mal vor?“ Bei der Enthüllung nicht dazwischenreden.</div></li>
     <li><div><b>Gleich auflösen</b>Direkt danach in den Arm nehmen, den QR-Code zeigen und zusammen ein Rezept aussuchen.</div></li>
     <li><div><b>Vor dem Posten fragen</b>Erst veröffentlichen, wenn die gefilmte Person einverstanden ist.</div></li>
    </ol>
    <div class="wb-tag">
     <p><b>Reaktion im Kasten?</b> Tagg uns, wenn du sie postest. Dann lachen wir mit und teilen die schönsten Momente (natürlich nur mit Einverständnis).</p>
     <div class="wb-row"><a class="btn btn--sm" href="{ig}" target="_blank" rel="noopener">{icon("instagram")}@thisisvegan.magazin</a><a class="btn btn--sm btn--line" href="{tt}" target="_blank" rel="noopener">{icon("tiktok")}@this_is_vegan</a></div>
    </div>
   </div>
  </div>
 </section>
</div>

<div class="wbscrim" id="wbscrim" hidden></div>
<aside class="wbsheet" id="wbsheet" hidden role="dialog" aria-modal="true" aria-labelledby="wbsheet-h">
 <button class="nlx" type="button" id="wbsheet-x" aria-label="Schließen">×</button>
 <div id="wbstep1">
  <h2 class="nodot" id="wbsheet-h">Ohne Logo gefällig?</h2>
  <p class="nlsub">Trag dich in unseren Newsletter ein, dann bekommst du den Brief ohne Logo und Wasserzeichen. Einmal pro Woche Rezepte, Recherchen und Deals, kostenlos.</p>
  <form class="nlform" id="wbsheet-form" action="{NL_ACTION}" method="post" target="_blank">
   <label class="nlsr" for="wbsheet-mail">E-Mail-Adresse</label>
   <input type="email" name="EMAIL" id="wbsheet-mail" placeholder="deine@email.de" required autocomplete="email" inputmode="email">
   <div class="nlhp" aria-hidden="true"><input type="text" name="{NL_HONEYPOT}" tabindex="-1" value="" autocomplete="off"></div>
   <button type="submit" name="subscribe">Anmelden</button>
   <label class="nlconsent" for="wbsheet-ok"><input type="checkbox" name="consent" id="wbsheet-ok" value="1" required><span>Ja, schickt mir den Newsletter mit Artikeln, Rezepten und Angeboten von uns und unseren Partnern. Die <a href="{NL_PRIVACY}" target="_blank" rel="noopener">Datenschutzerklärung</a> habe ich gelesen, abmelden kann ich mich jederzeit.</span></label>
  </form>
  <p class="nllegal">Versand über Mailchimp (Intuit Inc., USA). Du bekommst zuerst eine Mail mit Bestätigungslink, eingetragen bist du erst danach.</p>
  <div class="wb-skip"><button type="button" id="wbsheet-skip">Mit kleinem Logo weiter</button><span>Kein Problem, der Brief bleibt gratis.</span></div>
 </div>
 <div class="wb-thanks" id="wbstep2" hidden>
  <h2 class="nodot">Danke dir!</h2>
  <p>Bestätige die Anmeldung gleich in deinem Postfach. Dein Brief kommt ab jetzt ohne Logo.</p>
  <button class="btn" type="button" id="wbsheet-go">Weiter</button>
 </div>
 <div class="nlfollow"><span class="nlflabel">Und folg uns gern</span><div class="nlicons">{follow}</div></div>
</aside>
<div class="wb-toast" id="wb-toast" role="status" aria-live="polite"></div>
</div>

<section class="section">
  <h2>So funktioniert’s</h2>
  <div class="wb-steps">
    <div><h3>Empfänger wählen</h3><p>Oma, Eltern, Geschwister oder die ganze Familie: Ein Klick stellt Anrede, du oder Sie und den Tonfall ein, von locker bis klassisch.</p></div>
    <div><h3>Absender verraten</h3><p>Gans, Karpfen, Würstchen oder Reh schreiben „in alter Freundschaft“. Oder du schreibst ganz ehrlich als du selbst.</p></div>
    <div><h3>Ausdrucken oder mailen</h3><p>Als PDF oder direkt drucken, mit oder ohne Weihnachtsdesign, in Druckschrift oder komplett in Schreibschrift. Oder als E-Mail kopieren.</p></div>
  </div>
</section>

<section class="section">
  <h2>Warum wir den Brief gebaut haben</h2>
  <p class="prose">Über vegane Weihnachten wird an vielen Familientischen gestritten, bevor überhaupt jemand probiert hat. Ein Brief, über den alle lachen, öffnet mehr Türen als jede Diskussion. Er sagt freundlich, worum es geht: Für ein Fest der Liebe muss kein Tier sterben, und satt wird trotzdem jeder. Das PS löst auf, wer wirklich dahintersteckt, und mit dem QR-Code landen alle direkt bei den Rezepten.</p>
  <p class="prose">Wichtig ist uns, dass der Spaß fair bleibt. Die Texte machen niemandem Vorwürfe und spielen nicht mit Gefühlen von Menschen, die sich über Post von einem alten Freund wirklich freuen würden. Für alle, die keinen Streich wollen, gibt es die ehrliche Variante „Ich selbst“.</p>
  <div class="btnrow"><a class="btn" href="{WB_BOOK}">Zum veganen Weihnachts-Rezeptbuch →</a></div>
</section>
""" + site_footer(meta, full_disclaimer=False) + f'\n<script src="{url("/lib/qrcode.js")}"></script>\n<script>{js}</script>'

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Weihnachtsbrief-Generator",
            "url": abs_url(WB_BASE),
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "description": "Erstellt einen augenzwinkernden Weihnachtsbrief, der wie Post von einem alten Freund beginnt und zum veganen Festessen einlädt. Als PDF, zum Drucken oder als E-Mail.",
            "publisher": {"@type": "Organization", "name": "This Is Vegan", "url": MAIN_SITE},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": "Kostet der Weihnachtsbrief etwas?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Nein. Der Brief ist kostenlos und trägt dann ein kleines This-Is-Vegan-Logo. Wer sich für den Newsletter anmeldet, bekommt ihn ohne Logo und Wasserzeichen."}},
                {"@type": "Question", "name": "Werden meine Texte gespeichert?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Nur in deinem Browser, damit du später weitermachen kannst. Der Brief wird auf deinem Gerät erstellt und an keinen Server geschickt."}},
                {"@type": "Question", "name": "Kann ich den Brief auch ohne Streich schreiben?",
                 "acceptedAnswer": {"@type": "Answer", "text": "Ja. Mit dem Absender „Ich selbst“ wird daraus ein ehrlicher, herzlicher Brief, der das vegane Weihnachtsmenü ankündigt."}},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Tools", "item": abs_url("/")},
                {"@type": "ListItem", "position": 2, "name": "Weihnachtsbrief", "item": abs_url(WB_BASE)},
            ],
        },
    ]
    return page(
        "Weihnachtsbrief-Generator: Post vom Festtagsbraten | This Is Vegan",
        "Weihnachtsbrief mit Augenzwinkern: Er beginnt wie Post vom alten Freund und lädt zum veganen Festessen ein. Als PDF, zum Drucken oder als E-Mail. Kostenlos.",
        WB_BASE,
        body,
        jsonld,
    )


def build_404(meta):
    body = site_header("Tools") + f"""
<section class="hero">
  <div class="eyebrow">404</div>
  <h1>Hier wächst <span class="q">nichts.</span></h1>
  <p class="sub">Die Seite gibt es nicht (mehr). Vielleicht hilft dir der E-Nummern-Checker weiter, oder du startest auf der Tool-Übersicht.</p>
  <div class="btnrow">
    <a class="btn" href="{url('/e-nummern/')}">Zum E-Nummern-Checker</a>
    <a class="btn" href="{url('/')}">Alle Tools</a>
  </div>
</section>
""" + site_footer(meta, full_disclaimer=False)
    return page("Seite nicht gefunden | This Is Vegan Tools", "Diese Seite gibt es nicht. Zurück zur Tool-Übersicht von This Is Vegan.", "/404.html", body)


# ---------------------------------------------------------------- build


def main():
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    meta, adds = data["meta"], data["additives"]

    ersatz_data = json.loads((ROOT / "data" / "ersatz-data.json").read_text(encoding="utf-8"))
    ersatz_meta, ings = ersatz_data["meta"], ersatz_data["ingredients"]

    naehr_data = json.loads((ROOT / "data" / "naehrstoffe-data.json").read_text(encoding="utf-8"))
    naehr_meta, nutrients = naehr_data["meta"], naehr_data["nutrients"]

    impact_full = json.loads((ROOT / "data" / "impact-data.json").read_text(encoding="utf-8"))
    impact_cfg = {
        "lastUpdated": impact_full["meta"]["lastUpdated"],
        "werte": impact_full["werte"],
        "methodik": impact_full["methodik"],
    }

    food_data = json.loads((ROOT / "data" / "lebensmittel-data.json").read_text(encoding="utf-8"))
    food_meta, foods = food_data["meta"], food_data["foods"]

    saison_data = json.loads((ROOT / "data" / "saison-data.json").read_text(encoding="utf-8"))
    saison_meta, produce = saison_data["meta"], saison_data["produce"]

    drink_data = json.loads((ROOT / "data" / "pflanzendrinks-data.json").read_text(encoding="utf-8"))
    drink_meta, drinks, usecases = drink_data["meta"], drink_data["drinks"], drink_data["usecases"]

    protein_data = json.loads((ROOT / "data" / "protein-data.json").read_text(encoding="utf-8"))
    protein_meta, protein_foods, protein_cats = protein_data["meta"], protein_data["foods"], protein_data["categories"]

    co2_data = json.loads((ROOT / "data" / "co2-data.json").read_text(encoding="utf-8"))
    co2_meta, co2_foods = co2_data["meta"], co2_data["foods"]

    veg_data = json.loads((ROOT / "data" / "veganizer-data.json").read_text(encoding="utf-8"))
    veg_meta, veg_args, veg_quiz = veg_data["meta"], veg_data["arguments"], veg_data["quiz"]

    reise_data = json.loads((ROOT / "data" / "reise-data.json").read_text(encoding="utf-8"))
    reise_meta = reise_data["meta"]

    vzut_data = json.loads((ROOT / "data" / "versteckte-zutaten-data.json").read_text(encoding="utf-8"))
    vzut_meta, vzut_ings = vzut_data["meta"], vzut_data["ingredients"]

    mat_data = json.loads((ROOT / "data" / "materialien-data.json").read_text(encoding="utf-8"))
    mat_cfg, mat_items = materialien_cfg(mat_data["meta"]), mat_data["materials"]

    get_data = json.loads((ROOT / "data" / "getraenke-data.json").read_text(encoding="utf-8"))
    get_cfg, get_items = getraenke_cfg(get_data["meta"]), get_data["drinks"]

    eink_data = json.loads((ROOT / "data" / "einkaufsliste-data.json").read_text(encoding="utf-8"))

    vok_data = json.loads((ROOT / "data" / "vokabeln-data.json").read_text(encoding="utf-8"))

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # static assets
    shutil.copytree(ROOT / "assets" / "fonts", DIST / "fonts")
    shutil.copytree(ROOT / "partner-ads", DIST / "partner")
    shutil.copytree(ROOT / "weihnachtsbrief" / "lib", DIST / "lib")
    for f in (ROOT / "static").glob("*"):
        shutil.copy(f, DIST / f.name)

    # slim additive dataset for the WebMCP check_e_number tool (webmcp.js)
    (DIST / "enummern.json").write_text(json.dumps({
        "additives": [{k: a[k] for k in ("code", "name", "class", "status", "info")} for a in adds]
    }, ensure_ascii=False), encoding="utf-8")

    pages = {}  # path -> html
    pages["/"] = build_hub(meta, adds, ings, nutrients)
    pages["/e-nummern/"] = build_checker(meta, adds)
    for a in adds:
        pages[f"/e-nummern/{slug(a['code'])}/"] = build_detail(a, meta, adds)

    # Vegan-Ersatz-Finder
    pages[ERSATZ_BASE] = build_ersatz_hub(ersatz_meta, ings)
    for i in ings:
        pages[ERSATZ_BASE + i["slug"] + "/"] = build_ersatz_detail(i, ersatz_meta, ings)

    # Nährstoff-Rechner
    pages[NAEHR_BASE] = build_naehrstoff_hub(naehr_meta, nutrients)
    for nt in nutrients:
        pages[NAEHR_BASE + nt["slug"] + "/"] = build_naehrstoff_detail(nt, naehr_meta, nutrients)

    # Impact-Rechner
    pages[IMPACT_BASE] = build_impact(impact_cfg)

    # Ist das vegan? Lebensmittel-Checker
    pages[FOOD_BASE] = build_food_hub(food_meta, foods)
    for f in foods:
        pages[FOOD_BASE + f["slug"] + "/"] = build_food_detail(f, food_meta, foods)

    # Saisonkalender
    pages[SAISON_BASE] = build_saison_hub(saison_meta, produce)
    for i in range(12):
        pages[SAISON_BASE + MONTH_SLUGS[i] + "/"] = build_saison_month(i, saison_meta, produce)

    # Pflanzendrink-Vergleich
    pages[PFLANZ_BASE] = build_drink_hub(drink_meta, drinks, usecases)
    for d in drinks:
        pages[PFLANZ_BASE + d["slug"] + "/"] = build_drink_detail(d, drink_meta, drinks, usecases)

    # Protein-Tabelle
    pages[PROT_BASE] = build_protein(protein_meta, protein_foods, protein_cats)

    # CO2-Fußabdruck
    pages[CO2_BASE] = build_co2(co2_meta, co2_foods)

    # Protein-pro-Mahlzeit-Rechner
    pages[MEAL_BASE] = build_meal(protein_meta, protein_foods)

    # Veganizer
    pages[VEG_BASE] = build_veganizer_hub(veg_meta, veg_args, veg_quiz)
    for a in veg_args:
        pages[VEG_BASE + a["slug"] + "/"] = build_veganizer_detail(a, veg_meta, veg_args)

    # Vegan auf Reisen
    pages[REISE_BASE] = build_reise_hub(reise_meta, reise_data)
    for lang in reise_data["languages"]:
        pages[REISE_BASE + lang["slug"] + "/"] = build_reise_detail(lang, reise_meta, reise_data)

    # Versteckte tierische Zutaten
    pages[VZUT_BASE] = build_versteckte_hub(vzut_meta, vzut_ings)
    for ing in vzut_ings:
        pages[VZUT_BASE + ing["slug"] + "/"] = build_versteckte_detail(ing, vzut_meta, vzut_ings)

    # Vegane Materialien (Mode/Textil)
    pages[MAT_BASE] = build_ampel_hub(mat_cfg, mat_items)
    for m in mat_items:
        pages[MAT_BASE + m["slug"] + "/"] = build_ampel_detail(mat_cfg, m, mat_items)

    # Ist mein Getränk vegan?
    pages[GET_BASE] = build_ampel_hub(get_cfg, get_items)
    for dr in get_items:
        pages[GET_BASE + dr["slug"] + "/"] = build_ampel_detail(get_cfg, dr, get_items)

    # Vegane Einkaufsliste
    pages[EINK_BASE] = build_einkaufsliste(eink_data["meta"], eink_data)

    # Vegan-Vokabeln
    pages[VOK_BASE] = build_vokabeln(vok_data["meta"], vok_data)

    # Weihnachtsbrief-Generator
    pages[WB_BASE] = build_weihnachtsbrief(WB_META)

    # Creator-Bereich
    pages[CREATOR_BASE] = build_creator_hub(CREATOR_META)
    pages[FONT_BASE] = build_font_tool(CREATOR_META)
    pages[FREI_BASE] = build_bgremove(CREATOR_META)
    pages[HASH_BASE] = build_hashtags(CREATOR_META, json.loads((ROOT / "data" / "hashtags-data.json").read_text(encoding="utf-8"))["topics"])

    for path, content in pages.items():
        out = DIST / path.lstrip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding="utf-8")

    # Veganizer-Teilgrafiken: Typo-Karten im CD 2026 (make_share_cards.py), committet in grafik-cards/.
    graf_dir = DIST / "grafik"
    graf_dir.mkdir(parents=True, exist_ok=True)
    cards_src = ROOT / "grafik-cards"
    for a in veg_args:
        if a.get("motif"):
            src = cards_src / (a["slug"] + ".png")
            if src.exists():
                shutil.copy2(src, graf_dir / (a["slug"] + ".png"))

    # OG-/Share-Karten pro Tool (1200x630, make_share_cards.py), committet in og-cards/.
    og_dir = DIST / "og"
    og_dir.mkdir(parents=True, exist_ok=True)
    og_src = ROOT / "og-cards"
    if og_src.exists():
        for f in sorted(og_src.glob("*.png")):
            shutil.copy2(f, og_dir / f.name)

    # Reise-Sprachkarten (1080x1920, zum Download/Speichern aufs Handy), committet
    # in reise-cards/ -> dist/reise-grafik/<slug>.png.
    reise_dir = DIST / "reise-grafik"
    reise_dir.mkdir(parents=True, exist_ok=True)
    reise_src = ROOT / "reise-cards"
    if reise_src.exists():
        for f in sorted(reise_src.glob("*.png")):
            shutil.copy2(f, reise_dir / f.name)

    # Hero-Emblem-Illustrationen je Tool (rundes Bild im Hero), committet in site-illu/.
    illu_dir = DIST / "illu"
    illu_dir.mkdir(parents=True, exist_ok=True)
    illu_src = ROOT / "site-illu"
    if illu_src.exists():
        for f in sorted(illu_src.glob("*.png")):
            shutil.copy2(f, illu_dir / f.name)

    # Assets der Link-in-Bio-Seite (~/this-is-vegan/links-page). Die HTML liegt
    # unter this-is-vegan.com/links/, Bilder und Schrift werden von hier
    # ausgeliefert (GitHub Pages sendet Access-Control-Allow-Origin: *).
    lib_src = ROOT / "linkinbio"
    if lib_src.exists():
        lib_dir = DIST / "linkinbio"
        lib_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted(lib_src.rglob("*")):
            if f.is_file():
                target = lib_dir / f.relative_to(lib_src)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)
        # Ausweich-Adresse tools.this-is-vegan.com/links/: der Kinsta-Bot-Schutz
        # sperrt manche Safari-Besucher (403), GitHub Pages nicht. Canonical bleibt
        # die Hauptdomain, alle URLs in page.html sind absolut.
        if (lib_src / "page.html").exists():
            (DIST / "links").mkdir(parents=True, exist_ok=True)
            shutil.copy2(lib_src / "page.html", DIST / "links" / "index.html")

    # Einzelne unlisted Kampagnenseiten (nicht in `pages`, also nicht in der
    # Sitemap; jede Seite traegt zusaetzlich <meta name="robots" content="noindex">).
    # Committet als eigener Ordner mit index.html, hier nur 1:1 nach dist/ kopiert.
    for unlisted_dir in ("vlabel-gewinnspiel",):
        src = ROOT / unlisted_dir
        if src.exists():
            target_dir = DIST / unlisted_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            for f in sorted(src.rglob("*")):
                if f.is_file():
                    target = target_dir / f.relative_to(src)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, target)

    (DIST / "404.html").write_text(build_404(meta), encoding="utf-8")

    # sitemap
    today = date.today().isoformat()
    urls = "\n".join(
        f"  <url><loc>{abs_url(p)}</loc><lastmod>{today}</lastmod></url>" for p in pages
    )
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n",
        encoding="utf-8",
    )

    (DIST / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {abs_url('/sitemap.xml')}\n", encoding="utf-8"
    )

    # Web-App-Manifest: Lesezeichen bzw. Startbildschirm. Liegt beim Asset-Ursprung; start_url und
    # scope muessen zum Ursprung der Seiten gehoeren, deshalb dort absolut.
    home = (BASE_URL + PREFIX + "/") if ASSET_ORIGIN else (PREFIX + "/")
    (DIST / "manifest.webmanifest").write_text(json.dumps({
        "name": "This Is Vegan Tools", "short_name": "Vegan Tools", "lang": "de", "dir": "ltr",
        "description": "Checker, Rechner und Helfer für den veganen Alltag. Kostenlos, ohne Anmeldung.",
        "id": home, "start_url": home, "scope": home, "display": "minimal-ui",
        "background_color": "#FBF6EE", "theme_color": "#F3EBE3",
        "icons": [
            {"src": url("/android-chrome-192x192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": url("/android-chrome-512x512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
        ],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    (DIST / "_headers").write_text(
        "/fonts/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "/favicon.svg\n"
        "  Cache-Control: public, max-age=604800\n"
        "/og-image.png\n"
        "  Cache-Control: public, max-age=604800\n"
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n",
        encoding="utf-8",
    )

    n = len(pages) + 1
    print(f"OK: {n} Seiten nach {DIST} gebaut ({len(adds)} Zusatzstoffe, {len(ings)} Ersatz-Zutaten, {len(nutrients)} Nährstoffe, {len(foods)} Lebensmittel, Saisonkalender).")


if __name__ == "__main__":
    main()

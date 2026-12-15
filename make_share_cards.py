#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Teilgrafiken im Corporate Design 2026 neu rendern (HTML-Vorlage + Chromium statt Pillow,
damit Schrift und Abstände exakt der Website entsprechen).

  og-cards/<slug>.png        1200 x 630   Link-Vorschau je Tool (og:image)
  grafik-cards/<slug>.png    1080 x 1080  Veganizer-Karten zum Teilen
  reise-cards/<slug>.png     1080 x 1920  Sprachkarten fürs Handy

Aufruf:   python3 make_share_cards.py            alle Serien
          python3 make_share_cards.py og reise   nur einzelne Serien
          python3 make_share_cards.py --sheets DIR   zusätzlich Kontaktbögen nach DIR

Braucht Node mit Playwright (Chromium). Pfade über die Umgebungsvariablen NODE und
PLAYWRIGHT, Standard ist die lokale Installation unter ~/.local/node. Pillow ist optional
(verkleinert die PNGs und baut die Kontaktbögen). Griechisch und Japanisch laufen über
Systemschriften von macOS (Georgia, Hiragino Sans), weil Fraunces diese Schriften nicht
abdeckt. Auf anderen Systemen die Familien in share-cards/card.css anpassen.

Texte kommen unverändert aus data/ (Veganizer, Reise) bzw. aus OG_TEXT unten.
Dateinamen bleiben stabil, sie sind verlinkt und als og:image gesetzt.
"""
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent
GEN = ROOT / "share-cards"
FONTS = ROOT / "assets" / "fonts"
NODE = os.environ.get("NODE", str(Path.home() / ".local/node/bin/node"))

# slug -> (Top-Info, Headline, Unterzeile). Slugs = OG_MAP in build.py.
OG_TEXT = {
    "hub": ("Vegane Tools", "Kostenlose vegane Tools", "Schnelle Helfer für Einkauf, Küche und Alltag. Ohne Anmeldung, direkt im Browser."),
    "e-nummern": ("Tool · Zusatzstoffe", "E-Nummern-Checker", "Ist der Zusatzstoff vegan? 113 E-Nummern mit klarer Einordnung."),
    "vegan-ersetzen": ("Tool · Ersetzen", "Vegan-Ersatz-Finder", "Ei, Butter, Käse, Gelatine: die beste pflanzliche Alternative mit Menge."),
    "naehrstoffrechner": ("Tool · Nährstoffe", "Nährstoff-Rechner", "Protein, B12, Eisen, Omega-3 und Calcium für deinen Bedarf."),
    "ist-das-vegan": ("Tool · Check", "Ist das vegan?", "Lebensmittel eingeben und die versteckten tierischen Fallen sofort sehen."),
    "impact-rechner": ("Tool · Impact", "Impact-Rechner", "Was vegane Ernährung rechnerisch bedeutet: Klima, Landtiere und Agrarfläche."),
    "saisonkalender": ("Tool · Saison", "Saisonkalender", "Welches Obst und Gemüse gerade regional Saison hat, Monat für Monat."),
    "pflanzendrink-vergleich": ("Tool · Vergleich", "Pflanzendrink-Vergleich", "Hafer, Soja, Mandel und Co. für Kaffee, Backen, Protein und Klima."),
    "protein-tabelle": ("Tool · Protein", "Protein-Tabelle", "Die proteinreichsten pflanzlichen Lebensmittel, durchsuchbar pro 100 g."),
    "co2-fussabdruck": ("Tool · Klima", "CO2-Fußabdruck", "Der Klima-Fußabdruck von Lebensmitteln im Vergleich, tierisch gegen pflanzlich."),
    "protein-pro-mahlzeit": ("Tool · Protein", "Protein pro Mahlzeit", "Mahlzeit zusammenstellen und das Eiweiß sofort summieren."),
    "veganizer": ("Tool · Argumente", "Veganizer", "Schlagfertige, fundierte Antworten auf die häufigsten Anti-Vegan-Sprüche."),
    "creator": ("Für Content Creator", "Creator-Tools", "Schrift, Hashtags und Bildtools für deinen veganen Account."),
    "schriftarten": ("Creator · Schrift", "Schriftarten-Generator", "Text in 18 Stilen kopieren, plus vegane Deko und Trenner."),
    "bild-freistellen": ("Creator · Bild", "Bild freistellen", "Hintergrund automatisch entfernen, komplett im Browser. Ohne Upload."),
    "hashtags": ("Creator · Hashtags", "Hashtag-Helfer", "Kuratierte vegane Hashtag-Sets nach Thema, auf Deutsch und Englisch."),
    "vegan-auf-reisen": ("Tool · Reisen", "Vegan auf Reisen", "„Ich bin vegan“ und die wichtigsten Sätze in 12 Sprachen, zum Zeigen."),
    "versteckte-zutaten": ("Tool · Check", "Versteckte tierische Zutaten", "Gelatine, Karmin, Molke: was heimlich tierisch ist und wo es sich versteckt."),
    "vegane-materialien": ("Tool · Mode", "Vegane Materialien", "Leder, Wolle, Seide oder doch Kork und Apfelleder? Was tierfrei ist und was nicht."),
    "getraenke-vegan": ("Tool · Check", "Ist mein Getränk vegan?", "Wein, Bier, Sekt und Likör im Check, samt versteckter tierischer Klärhilfen."),
    "vegane-einkaufsliste": ("Tool · Start", "Vegane Einkaufsliste", "Die komplette Starter-Küche zum Abhaken, Kopieren und Drucken. Für den Einstieg."),
    "vegan-vokabeln": ("Tool · Lernen", "Vegan-Vokabeln", "Begriffe zu Tierschutz und Veganismus in 12 Sprachen, mit Karteikarten und Quiz."),
    "weihnachtsbrief": ("Weihnachts-Special", "Post vom Festtagsbraten", "Ein Brief wie vom alten Freund, der zum veganen Festessen einlädt. Als PDF, Ausdruck oder Mail."),
}

# Veganizer: das eine Wort hinter dem gelben Marker (Gestaltung, kein Inhalt). Fehlt ein Slug,
# bekommt das letzte Wort der Frage den Marker.
VZ_MARK = {
    "warum-keine-second-hand-leder-pelz": "Second-Hand-Leder",
}

# Reise: diese sechs Sätze stehen auf der Karte (der erste groß), wie bisher.
REISE_KEYS = ["bin_vegan", "no_animal", "contains", "no_cheese", "recommend_polite", "thanks"]
SYS_CLASS = {"griechisch": "sys-el", "japanisch": "sys-ja"}
# Sprachcode je Karte: steuert Versalien (Griechisch, Türkisch) und Umbrüche (Japanisch)
LANG = {"englisch": "en", "spanisch": "es", "franzoesisch": "fr", "italienisch": "it", "portugiesisch": "pt",
        "niederlaendisch": "nl", "polnisch": "pl", "kroatisch": "hr", "griechisch": "el", "tuerkisch": "tr",
        "japanisch": "ja", "indonesisch": "id"}
SYS_FONTS = {   # zum Prüfen der Zeichenabdeckung (nur wenn fontTools da ist)
    "sys-el": "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "sys-ja": "/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc",
}


def e(s):
    return html.escape(str(s), quote=True)


def glue(text):
    """Escaped einen Fließtext und hält kurze Bindestrich-Paare zusammen (E-Nummern, Omega-3, 100 g),
    damit der Umbruch nicht mitten im Begriff landet."""
    import re
    out = e(text)
    out = re.sub(r"(?<![\w-])(\w-\w+|\w+-\d+|\d+ (?:g|kg|ml|µg|mg|%))(?![\w-])", r'<span class="nb">\1</span>', out)
    return out


def head_html(text, mark=None, auto_dot=True):
    """Headline: Punkt am Ende wird zum grünen Punkt, der am letzten Wort klebt.
    Nach ? und ! gibt es keinen Punkt. `mark` setzt den gelben Marker hinter genau ein Wort,
    das Satzzeichen bleibt dahinter."""
    text = text.strip()
    dot = ""
    if text.endswith(".") or text.endswith("。"):
        if text.endswith("."):
            text = text[:-1]
            dot = '<i class="dot"></i>'
    elif auto_dot and text[-1] not in "?!…":
        dot = '<i class="dot"></i>'
    words = text.split(" ")
    out = []
    for i, w in enumerate(words):
        core, tail = w, ""
        while core and core[-1] in "?!.,;:":
            core, tail = core[:-1], core[-1] + tail
        piece = e(core)
        if mark and core == mark:
            piece = f"<mark>{piece}</mark>"
        piece += e(tail)
        if i == len(words) - 1:
            piece = f'<span class="nb">{piece}{dot}</span>'
        elif mark and core == mark and tail:
            piece = f'<span class="nb">{piece}</span>'
        out.append(piece)
    return " ".join(out)


def shorten(text, limit=150):
    """Kürzt nur durch Weglassen: erst auf den ersten Satz, dann auf den Teil vor dem Doppelpunkt.
    Es kommt nichts hinzu. Eine Karte, die im Feed nicht in zwei Sekunden lesbar ist, ist zu voll."""
    text = text.strip()
    if len(text) <= limit:
        return text
    first = text.split(". ")[0].rstrip(".") + "."
    if len(first) > limit and ": " in first:
        first = first.split(": ")[0].rstrip(".") + "."
    return first


def shell(cls, body):
    css = (GEN / "card.css").read_text(encoding="utf-8").replace("__FONTS__", FONTS.as_uri()).replace("__GEN__", GEN.as_uri())
    return f'<!doctype html><html lang="de"><head><meta charset="utf-8"><style>{css}</style></head><body><div class="card {cls}">{body}</div></body></html>'


def logo(variant, h):
    src = (ROOT / "static" / "logo-dark-kompakt.svg") if variant == "dark" else (GEN / "logo-light-kompakt.svg")
    w = round(h * 437.10 / 72.14)
    return f'<img src="{src.as_uri()}" width="{w}" height="{h}" alt="">'


def og_card(slug):
    top, head, sub = OG_TEXT[slug]
    return shell("light og", f"""
<div class="top">{e(top)}</div><span class="sticker">Kostenlos</span>
<div class="main"><h1>{head_html(head)}</h1><p class="sub">{glue(sub)}</p></div>
<div class="foot">{logo("dark", 40)}<span>this-is-vegan.com/tools</span></div>""")


def vz_card(a):
    mark = VZ_MARK.get(a["slug"]) or a["title"].rstrip("?!. ").split(" ")[-1]
    src = f'<p class="src">Quelle: {e(a["quelle"])}</p>' if a.get("quelle") else ""
    return shell("green vz", f"""
<div class="top">Veganizer · {e(a["category"])}</div>
<div class="main"><h1>{head_html(a["title"], mark)}</h1>
<div class="fact"><p class="kicker">Der Fakt dahinter</p><p>{glue(shorten(a["fakt"]))}</p>{src}</div></div>
<div class="foot"><span>this-is-vegan.com</span>{logo("light", 40)}<span>@thisisvegan.magazin</span></div>""")


def reise_card(lang, phrases):
    pm = {p["key"]: p for p in phrases}
    t = lang["t"]
    lc = LANG.get(lang["slug"], "")
    first = t[REISE_KEYS[0]]
    rom = f'<p class="rom">{e(first["r"])}</p>' if first.get("r") else ""
    rows = ""
    keys = REISE_KEYS[1:]
    if any(v.get("r") for v in t.values()):
        # Mit Umschrift braucht jede Zeile mehr Platz: einen Satz weglassen statt alles zu verkleinern
        keys = [k for k in keys if k != "recommend_polite"]
    for k in keys:
        if k not in t:
            continue
        r = f'<p class="rom">{e(t[k]["r"])}</p>' if t[k].get("r") else ""
        rows += f'<div class="row"><p class="de">{e(pm[k]["de"])}</p><p class="x" lang="{lc}">{e(t[k]["x"])}</p>{r}</div>'
    return shell("light rs " + SYS_CLASS.get(lang["slug"], ""), f"""
<div class="top">Vegan auf Reisen</div><span class="sticker">Zum Zeigen</span>
<div class="main"><p class="kicker">{e(lang["name"])} · <span lang="{lc}">{e(lang["native"])}</span></p>
<h1 lang="{lc}">{head_html(first["x"], auto_dot=False)}</h1>{rom}<p class="de">{e(pm[REISE_KEYS[0]]["de"])}</p>
<div class="rows">{rows}</div></div>
<div class="foot"><span>this-is-vegan.com</span>{logo("dark", 42)}<span>@thisisvegan.magazin</span></div>""")


def check_coverage(langs):
    try:
        from fontTools.ttLib import TTFont, TTCollection
    except ImportError:
        print("Hinweis: fontTools fehlt, Zeichenabdeckung nicht geprüft.")
        return
    fr = set(TTFont(str(FONTS / "fraunces-var.woff2")).getBestCmap())
    for l in langs:
        chars = {c for k in REISE_KEYS if k in l["t"] for c in l["t"][k]["x"] if not c.isspace()}
        cls = SYS_CLASS.get(l["slug"])
        if not cls:
            miss = sorted(c for c in chars if ord(c) not in fr)
            assert not miss, f'{l["slug"]}: Fraunces fehlen {"".join(miss)}, Sprache in SYS_CLASS eintragen'
            continue
        f = SYS_FONTS[cls]
        if not Path(f).exists():
            print(f"Hinweis: {f} nicht gefunden, Abdeckung für {l['slug']} nicht geprüft.")
            continue
        cm = set()
        fonts = TTCollection(f).fonts if f.endswith(".ttc") else [TTFont(f)]
        cm = set(fonts[0].getBestCmap())
        miss = sorted(c for c in chars if ord(c) not in cm)
        assert not miss, f'{l["slug"]}: Systemschrift deckt {"".join(miss)} nicht ab'
        print(f'Abdeckung {l["slug"]}: {len(chars)} Zeichen in {Path(f).name} vorhanden')


def optimize(png):
    try:
        from PIL import Image
    except ImportError:
        return
    im = Image.open(png).convert("RGB")
    before = png.stat().st_size
    # Flächige Typo-Karten vertragen eine 256er Palette ohne sichtbaren Verlust
    q = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q.save(png, optimize=True)
    if png.stat().st_size > before:
        im.save(png, optimize=True)


def sheet(files, out, cols, scale):
    from PIL import Image
    ims = [Image.open(f).convert("RGB") for f in files]
    ims = [i.resize((round(i.width * scale), round(i.height * scale)), Image.LANCZOS) for i in ims]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w + (cols + 1) * 12, rows * h + (rows + 1) * 12), "#777777")
    for i, im in enumerate(ims):
        canvas.paste(im, (12 + (i % cols) * (w + 12), 12 + (i // cols) * (h + 12)))
    canvas.save(out)


def main():
    args = [a for a in sys.argv[1:]]
    sheets = None
    if "--sheets" in args:
        i = args.index("--sheets")
        sheets = Path(args[i + 1]); del args[i:i + 2]
    series = args or ["og", "veganizer", "reise"]
    veg = json.loads((ROOT / "data" / "veganizer-data.json").read_text(encoding="utf-8"))
    reise = json.loads((ROOT / "data" / "reise-data.json").read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp(prefix="tiv-cards-"))
    jobs = []

    def add(kind, name, doc, out, w, h, fit):
        f = tmp / f"{kind}-{name}.html"
        f.write_text(doc, encoding="utf-8")
        jobs.append({"name": f"{kind}/{name}", "html": str(f), "out": str(out), "w": w, "h": h, "fit": fit})

    if "og" in series:
        for slug in OG_TEXT:
            add("og", slug, og_card(slug), ROOT / "og-cards" / f"{slug}.png", 1200, 630,
                [{"sel": "h1", "max": 112, "min": 60, "step": 2}])
    if "veganizer" in series:
        for a in veg["arguments"]:
            if a.get("motif"):
                add("veganizer", a["slug"], vz_card(a), ROOT / "grafik-cards" / f'{a["slug"]}.png', 1080, 1080,
                    [{"sel": "h1", "max": 92, "min": 64, "step": 2}, {"sel": ".fact p:not(.kicker):not(.src)", "max": 44, "min": 36, "step": 1}])
    if "reise" in series:
        check_coverage(reise["languages"])
        for l in reise["languages"]:
            add("reise", l["slug"], reise_card(l, reise["phrases"]), ROOT / "reise-cards" / f'{l["slug"]}.png', 1080, 1920,
                [{"sel": ".x", "max": 66, "min": 52, "step": 1}, {"sel": "h1", "max": 150, "min": 84, "step": 2}, {"sel": ".x", "max": 52, "min": 44, "step": 1}])
    jf = tmp / "jobs.json"
    jf.write_text(json.dumps(jobs), encoding="utf-8")
    res = subprocess.run([NODE, str(GEN / "render.mjs"), str(jf)], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("Rendern fehlgeschlagen:\n" + res.stderr[-2000:])
    report = json.loads(res.stdout.strip().splitlines()[-1])
    bad = 0
    for j, r in zip(jobs, report):
        optimize(Path(j["out"]))
        kb = Path(j["out"]).stat().st_size / 1024
        flags = []
        if r["overflow"]:
            flags.append("ÜBERLAUF")
        if r["lines"] > 1 and r["lastLineWords"] == 1:
            flags.append("ein Wort in der letzten Headline-Zeile")
        if r["minEdge"] < 60:
            flags.append(f'Rand {r["minEdge"]} px')
        bad += bool(flags)
        print(f'{r["name"]:<52} {kb:6.0f} KB  H1 {r["sizes"].get("h1", 0):>3}px  {r["lines"]} Zeilen  ' + ("! " + ", ".join(flags) if flags else "ok"))
    if sheets:
        sheets.mkdir(parents=True, exist_ok=True)
        by = {}
        for j in jobs:
            by.setdefault(j["name"].split("/")[0], []).append(j["out"])
        cfg = {"og": (3, 0.5), "veganizer": (4, 0.45), "reise": (6, 0.3)}
        for kind, files in by.items():
            sheet(files, sheets / f"kontaktbogen_{kind}.png", *cfg[kind])
            # Handy-Probe: jede Karte so breit, wie sie im Feed bzw. in der Link-Vorschau erscheint (360 px)
            w = {"og": 1200, "veganizer": 1080, "reise": 1080}[kind]
            sheet(files, sheets / f"handy_{kind}.png", 4, 360 / w)
            print("Kontaktbogen:", sheets / f"kontaktbogen_{kind}.png", "und", sheets / f"handy_{kind}.png")
    print(f"{len(jobs)} Karten gerendert, {bad} mit Hinweis.")


if __name__ == "__main__":
    main()

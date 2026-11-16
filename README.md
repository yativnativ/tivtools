# This Is Vegan – Tools (tools.this-is-vegan.com)

Statische Tool-Sammlung für Cloudflare Pages. Kein Framework, kein Node:
`build.py` (Python 3, nur Standardbibliothek) generiert aus `data/` fertige
HTML-Seiten nach `dist/`.

## Bauen

```bash
python3 build.py
```

Ergebnis: 116 Seiten in `dist/` (Hub, Checker, 113 Detailseiten, 404)
plus `sitemap.xml`, `robots.txt`, `_headers`, Fonts, Favicon, OG-Image.

## Deploy: GitHub + Cloudflare Pages (empfohlen, einmalig einrichten)

Quelle der Wahrheit ist dieses Git-Repo. `dist/` wird NICHT eingecheckt
(steht in `.gitignore`), Cloudflare baut es bei jedem Push neu.

Einmalige Einrichtung:
1. Repo zu GitHub pushen (privat reicht).
2. https://dash.cloudflare.com → **Workers & Pages** → **Create** → Tab **Pages**
   → **Connect to Git** → dieses Repo wählen.
3. Build-Einstellungen:
   - **Framework preset:** None
   - **Build command:** `python3 build.py`
   - **Build output directory:** `dist`
   (Das Build-Image hat `python3` ab Werk. `build.py` nutzt nur die
   Standardbibliothek, keine Dependencies, kein `requirements.txt` nötig.)
4. Deploy. Läuft unter `tiv-tools.pages.dev`.
5. Custom Domain: Pages-Projekt → **Custom domains** → `tools.this-is-vegan.com`.

Danach ist **jeder Deploy nur noch `git push`** — Cloudflare baut und
veröffentlicht automatisch. Jeder Branch bekommt zusätzlich eine Preview-URL,
zum Testen bevor es live geht.

## Deploy: Direct Upload (Fallback ohne Git, ~3 Minuten)

1. https://dash.cloudflare.com → **Workers & Pages** → **Create** → Tab **Pages**
2. **Upload assets** → Projektname `tiv-tools` → Inhalt von `dist/` reinziehen
   (vorher `python3 build.py` laufen lassen)
3. Deploy → `tiv-tools.pages.dev`, dann Custom Domain wie oben.

## Wichtig nach dem ersten Deploy

- In der Google Search Console `tools.this-is-vegan.com` als Property anlegen
  und `https://tools.this-is-vegan.com/sitemap.xml` einreichen.
- Von der Hauptseite (WordPress) auf die Tools verlinken, z. B. Menüpunkt
  "Tools" + ein kurzer Magazin-Beitrag. Ohne interne Links von der starken
  Domain dauert das Ranking deutlich länger.

## Neues Tool hinzufügen (das Muster)

1. Datenquelle als JSON nach `data/` legen.
2. In `build.py` eine `build_<tool>()`-Funktion ergänzen (Seitenshell via
   `page()` + `site_header()` + `site_footer()`, CI-Styles sind schon da).
3. Auf der Hub-Seite (`build_hub`) eine neue `toolcard` ergänzen und den
   Eintrag in der `ItemList` im JSON-LD ergänzen.
4. `python3 build.py` → neu deployen. Sitemap und interne Links entstehen
   automatisch, solange die Seiten über `pages[...]` registriert werden.

## Architektur-Entscheidungen

- **Subdomain statt Subdirectory** (Option 2 aus HANDOFF.md): 80 % des
  SEO-Nutzens, kein Reverse-Proxy nötig. Wechsel auf
  `this-is-vegan.com/tools/...` später möglich: in `build.py` nur
  `BASE_URL` und `PREFIX` ändern und neu bauen.
- **Design = Theme „TIV Wissen“ der Hauptseite** (seit 11/2026): Tokens, Kopf, Fuß und
  Navigation folgen `~/this-is-vegan/theme/tiv-wissen/`. Ändert sich dort etwas Grundlegendes
  (Farben, Menüpunkte, Footer-Links), hier in `build.py` nachziehen: `CSS` (`:root`),
  `NAV_MAIN`, `render_header()`, `render_footer()`.
- **Fonts self-hosted** (`assets/fonts/`): Fraunces variabel (Display) und Inter 400/400i/600/700
  aus dem Theme-Ordner, zusammen rund 175 KB. Vorgeladen werden nur Fraunces, Inter 400 und 600.
- **CSS inline pro Seite, in Modulen**: `CSS` ist die Basis, `CSS_MODULES` hängt nur an, was die
  Seite braucht (Marker = Klassenname im Markup). Kein Render-blocking Request.
- **Keine `style`-Attribute, keine Inline-Handler**: Die Content-Security-Policy kommt ohne
  `'unsafe-inline'` aus, der Build bricht ab, sobald `style="…"` im Markup steht. Details und
  der Vorschlag für den Proxy-Worker stehen in `SECURITY.md`.
- **Typo-Skala als Tokens** (`:root` in `CSS`): Text 13/15/17/20, Versalien 11 und 13, Display 22 und
  vier fluide Stufen. Laufweite Display -.028/-.02/-.012em, dazu Wortabstand +.1/+.07/+.04em (Fraunces Black
  hat einen schmalen Wortzwischenraum, ohne den Ausgleich laufen Wörter zusammen). Versalien .08em (13 px)
  und .1em (11 px).
  Zeilenhöhen 1 / 1.05 / 1.15 / 1.3 / 1.5 / 1.6. Senkrechte Abstände 2/4/8/12/16/24/32/48 px.
  Fließtext 52ch breit. Neue Regeln bitte aus dieser Skala bedienen, keine Einzelwerte.
- **Deutsche Typografie beim Bauen**: `typo_html()` setzt im sichtbaren Text „ “ und geschützte
  Leerzeichen vor Einheiten, `E()` in den Tool-Skripten macht dasselbe für per Skript gerenderte
  Texte. Title, Description und JSON-LD bleiben unberührt.
- **Bindung ohne Konto** (alles in `localStorage`, nichts geht an einen Server): „Zuletzt genutzt“
  auf dem Hub, Merkliste in den Nachschlage-Tools (`SAVE_TOOLS`), abweisbarer Startbildschirm-Hinweis
  nach der ersten erfolgreichen Nutzung (`A2HS_TOOLS`), ein Angebot je Seite (`OFFERS`), ein nächster
  Schritt am Ende jeder Detailseite (`NEXT_STEP`), Web-App-Manifest (`manifest.webmanifest`).
- **JS nur, wo es gebraucht wird**: ein kleines Seitenskript (Menü, Suche, Teilen, Newsletter),
  dazu das Tool-Skript der jeweiligen Seite. Detailseiten haben kein Tool-Skript.
- **SEO pro Detailseite**: FAQPage- + BreadcrumbList-Schema, Canonical,
  OG/Twitter-Tags, interne Verlinkung (ähnliche Zusatzstoffe + 2 rotierende
  Magazin-Links), Meta-Description mit Verdict im ersten Satz.
- **Faktenqualität**: `data/enummern-data.json` ist die Single Source of
  Truth. Regeln und Quellen stehen in `HANDOFF.md`. Bei Erweiterungen immer
  2 unabhängige Quellen gegenchecken, Disclaimer bleibt auf jeder Seite.

## Teilgrafiken (OG, Veganizer, Reise)

`python3 make_share_cards.py` rendert alle vorgefertigten PNGs neu: `og-cards/` (1200 x 630),
`grafik-cards/` (1080 x 1080) und `reise-cards/` (1080 x 1920). Vorlage ist HTML mit denselben
Schriften wie die Website (`share-cards/card.css`), gerendert mit Chromium über Playwright
(`share-cards/render.mjs`, Node-Pfad über `NODE`, Playwright-Modul über `PLAYWRIGHT`).
`--sheets DIR` legt zusätzlich Kontaktbögen und eine Handy-Probe (360 px je Karte) ab. Das Skript
meldet Überlauf, zu knappe Ränder und ein einzelnes Wort in der letzten Headline-Zeile.

Texte kommen aus `data/` (Veganizer: `title`, `fakt`, `quelle`; Reise: sechs Sätze, bei Sprachen mit
Umschrift fünf) bzw. aus `OG_TEXT` im Skript. Ist der Fakt länger als 150 Zeichen, kürzt `shorten()`
nur durch Weglassen. Griechisch und Japanisch laufen über macOS-Systemschriften (Georgia, Hiragino
Sans), die Abdeckung prüft das Skript vor dem Rendern. Dateinamen nie ändern, sie sind verlinkt und
als `og:image` gesetzt. `grafik-src/`, `og-assets/` und `site-illu/` (Illustrationen der alten
Karten) werden von den neuen Karten nicht mehr benutzt.

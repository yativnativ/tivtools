# Sicherheit der Tool-Sammlung

Stand: 16. November 2026 (Branch `cd-2026`). Die Seiten sind statisch, es gibt kein Backend,
keine Logins und keine Cookies. Angriffsfläche sind damit vor allem eingeschleuste Skripte
(XSS), fremde Ursprünge und Links nach außen.

## Content-Security-Policy

GitHub Pages kann keine Antwort-Header setzen. Deshalb schreibt `build.py` die Richtlinie als
`<meta http-equiv="Content-Security-Policy">` in jede Seite (`build_csp()`), gleich nach dem
`charset`. Sie wird pro Seite berechnet:

```
default-src 'none';
script-src 'self' 'sha256-…' ['sha256-…'];
style-src 'sha256-…';
img-src 'self' data:;
font-src 'self';
connect-src 'self';
form-action https://this-is-vegan.us19.list-manage.com https://this-is-vegan.com;
base-uri 'none'
```

- **Kein `'unsafe-inline'`**, weder für Skripte noch für Styles. Jedes Inline-Skript (das eine
  Seitenskript `SITE_JS` und das jeweilige Tool-Skript) und das eine `<style>` stehen mit ihrem
  SHA-256 in der Richtlinie. JSON-LD ist ein Datenblock und braucht keine Freigabe.
- **Keine `style`-Attribute mehr im Markup.** `page()` bricht den Build mit einem `assert` ab,
  sobald irgendwo wieder `style="…"` auftaucht. Dafür gibt es die Hilfsklassen (`.u-mt14` usw.).
  Skripte dürfen weiter `element.style.x = …` setzen, das blockiert die CSP nicht.
- **`form-action`** erlaubt nur das Mailchimp-Formular (Newsletter) und die Magazin-Suche.
- **Fassung für `this-is-vegan.com/tools/`**: Dort kommen Schriften, Logos, Bilder und
  `webmcp.js` von `https://tools.this-is-vegan.com` (`TIV_TOOLS_ASSET_ORIGIN`). `build_csp()`
  nimmt diesen Ursprung automatisch in `script-src`, `img-src`, `font-src` und `connect-src` auf.

- **`manifest-src`** erlaubt das Web-App-Manifest vom eigenen Ursprung (bzw. vom Asset-Ursprung).

### Was ein `<meta>` nicht kann

`frame-ancestors`, `report-uri`/`report-to` und `sandbox` wirken nur als echter Header. Schutz
gegen Einbetten in fremde Seiten (Clickjacking) gibt es deshalb erst über den Proxy-Worker.

### Vorschlag für den Proxy-Worker (`tools-proxy/worker.js`, nicht umgesetzt)

Die Skript- und Style-Hashes unterscheiden sich je Seite, sie bleiben deshalb im `<meta>`. Der
Worker ergänzt nur, was ein `<meta>` nicht kann. Mehrere Richtlinien gelten gemeinsam, die
strengere gewinnt, es wird also nichts gelockert:

```js
const headers = new Headers(upstream.headers);
headers.delete("x-frame-options");
if ((headers.get("content-type") || "").includes("text/html")) {
  headers.set("Content-Security-Policy",
    "default-src 'none'; " +
    "script-src 'self' https://tools.this-is-vegan.com https://cdn.jsdelivr.net 'unsafe-inline' 'unsafe-eval' blob:; " +
    "style-src 'unsafe-inline'; " +
    "img-src 'self' https://tools.this-is-vegan.com data: blob:; " +
    "font-src 'self' https://tools.this-is-vegan.com; " +
    "connect-src 'self' https://tools.this-is-vegan.com https://cdn.jsdelivr.net https://staticimgly.com https://huggingface.co https://*.huggingface.co https://*.hf.co blob: data:; " +
    "worker-src blob:; " +
    "form-action https://this-is-vegan.us19.list-manage.com https://this-is-vegan.com; " +
    "base-uri 'none'; frame-ancestors 'self'");
  headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()");
  headers.set("Cross-Origin-Opener-Policy", "same-origin-allow-popups");
}
```

Der Header ist bewusst die weite Obergrenze für alle Seiten (er muss auch die Freistell-Seite
abdecken, deshalb `'unsafe-inline'` und `'unsafe-eval'`). Eng wird es durch das `<meta>` der
jeweiligen Seite: Wo dort Hashes stehen, zählt `'unsafe-inline'` aus dem Header nicht, weil ein
Skript beide Richtlinien bestehen muss. Wer es strenger will, setzt den Header je Pfad (alles
außer `/tools/creator/bild-freistellen/` ohne jsDelivr, `'unsafe-eval'`, `blob:` und die
Modell-Hosts). Der Worker streicht heute `X-Frame-Options`; mit `frame-ancestors 'self'` ist
das Einbetten wieder geregelt.

## Fremde Ursprünge

| Ursprung | Wo | Wofür | Beim Seitenaufruf? |
|---|---|---|---|
| `cdn.jsdelivr.net` | nur `/creator/bild-freistellen/` | `@imgly/background-removal@1.5.8`, `@huggingface/transformers@3.5.1`, onnxruntime-web (WASM) | ja, das Modul wird beim Laden importiert |
| `staticimgly.com` | nur Bild freistellen | Modell und WASM des Standardmodells | erst wenn ein Bild gewählt wird |
| `huggingface.co` und dessen Download-Hosts | nur Bild freistellen, HD-Modus | Modell `onnx-community/BiRefNet_lite` | erst im HD-Modus |
| `this-is-vegan.us19.list-manage.com` | Newsletter-Kasten und -Sheet | Ziel des Anmeldeformulars (neuer Tab) | nein, erst beim Absenden |
| `this-is-vegan.com` | Kopf, Fuß, Suche | Links und Suchformular | nein |
| `amazon.de`, `awin1.com` | Affiliate-Links | nur Links, `rel="sponsored nofollow noopener"` | nein |
| `wa.me`, `facebook.com`, Social-Profile | Teilen und Folgen | nur Links, `rel="noopener"` | nein |

Alle anderen Seiten laden beim Aufruf ausschließlich vom eigenen Ursprung (bzw. in der
`/tools/`-Fassung zusätzlich von `tools.this-is-vegan.com`). Partner-Banner liegen lokal in
`partner-ads/`, Flaggen und Icons sind Text bzw. Inline-SVG, Schriften liegen in `assets/fonts/`.

### Bild freistellen: kein SRI, kein lokales Hosting

- **Subresource Integrity geht hier nicht.** Die Bibliotheken werden als ES-Module importiert
  (`import … from "https://cdn.jsdelivr.net/npm/…/+esm"`). `integrity` gibt es nur am
  `<script>`-Tag der Einstiegsdatei, nicht für die Module, WASM-Dateien und Modelle, die das
  Bündel danach selbst nachlädt. Außerdem erzeugt jsDelivr die `+esm`-Bündel beim Abruf, der
  Inhalt ist damit nicht garantiert bytegleich.
- **Lokal hosten wäre möglich, aber groß:** Bibliothek, onnxruntime-WASM und das Standardmodell
  kommen zusammen auf mehrere zehn Megabyte, das HD-Modell noch einmal deutlich mehr. Das
  gehört nicht ins Git-Repo dieser Seite. Wer es will: Dateien per Git LFS oder in einen
  eigenen Bucket legen und in `BGR_JS` `publicPath` (imgly) bzw. `env.remoteHost`
  (transformers.js) umstellen, dann fallen jsDelivr, staticimgly und Hugging Face aus der CSP.
- **Abgesichert ist es so:** Die Versionen sind fest angepinnt (`@1.5.8`, `@3.5.1`). Die
  gelockerte Richtlinie (`'unsafe-eval'`, `'wasm-unsafe-eval'`, `blob:`, die drei Hosts) gilt
  **nur** auf dieser einen Seite (`CSP_EXTRA` in `build.py`). `'unsafe-eval'` braucht die
  imgly-Bibliothek selbst, ohne bricht das Freistellen mit einem `EvalError` ab. Auf der Seite
  gibt es keine Formulare und keine Nutzerdaten außer dem Bild, das das Gerät nicht verlässt.

## Nutzereingaben im DOM (Audit)

Geprüft wurden alle Stellen mit `innerHTML`, `insertAdjacentHTML`, `document.write` sowie alle
Zugriffe auf URL-Parameter, Hash und `localStorage`.

| Stelle | Vorher | Nachher |
|---|---|---|
| `FONT_JS`, `render()` und Trenner-Liste (Schriftarten-Generator) | Eingabe aus dem Textfeld ging über `innerHTML` ins DOM, entschärft nur durch ein eigenes `escH()` (ohne Anführungszeichen) und `encodeURIComponent` im `data`-Attribut | DOM wird mit `createElement` und `textContent` gebaut, der Kopier-Text hängt als Closure am Button, kein `innerHTML` mehr |
| `CHECKER_JS`, `ERSATZ_JS`, `FOOD_JS`, `VZUT_JS`, `_AMPEL_JS_BASE`: `render()` | Sucheingabe selbst landete nie im DOM (sie wählt nur einen Datensatz), aber alle Datenfelder wurden unescaped per `innerHTML` zusammengesetzt | jedes Feld läuft durch `E()` (escaped `& < > " '`), auch Link-Ziele |
| `NAEHR_JS`, `SAISON_JS`, `PFLANZ_JS`, `PROT_JS`, `CO2_JS`, `MEAL_JS`, `HASH_JS`, `REISE_JS`, `VOK_JS`, `VEG_JS` | wie oben: Daten unescaped in `innerHTML` | Textfelder durch `E()`, Zahlen bleiben Zahlen |
| `_veg_links_html()`, `_veg_konter_card()` (Server) | `href` aus den Daten unescaped im Attribut | `esc()` |
| `page()`, eingebettetes JSON | `json.dumps` direkt im `<script>` | `js_json()` entschärft zusätzlich `</` |
| `EINK_JS` (`localStorage` `tiv-eink`) | Inhalt wird nur als Wahr/Falsch je Listeneintrag gelesen | unverändert, unkritisch |
| Newsletter-Zähler (`localStorage`) | `parseInt`, nur Zahl | unverändert, unkritisch |
| URL-Parameter und Hash | werden von keinem Tool gelesen | unverändert |
| `tiv_tools_recent` (Hub, „Zuletzt genutzt“) | neu | gespeichert werden nur Pfade. Der Hub zeigt einen Eintrag nur, wenn eine Tool-Karte genau diesen Pfad als `href` hat, Linktext und Ziel kommen von der Karte (`textContent`), nie aus dem Speicher |
| `tiv_tools_saved` (Merkliste) | neu | wie oben: nur Pfade, angezeigt wird eine Kopie der Listenzeile, die die Seite selbst unter diesem Pfad führt |
| `tiv_tools_used`, `tiv_tools_a2hs` | neu | reine Schalter (`'1'` bzw. `'0'`) |
| Tippfehler-Vorschläge (`suggest()`) | neu | Vorschläge sind Einträge aus den eigenen Daten, gerendert per `createElement` und `textContent` |
| `make_redirect_stubs.py` | hängt `location.search + location.hash` an ein festes Ziel und ruft `location.replace` auf, kein DOM | unverändert, kein offener Redirect (Ziel-Host ist fest) |

Ergebnis: Eine ausnutzbare Lücke gab es nicht, die Tools waren aber nur so lange sicher, wie in
`data/*.json` nie ein `<` steht. Das ist jetzt unabhängig vom Dateninhalt, und die CSP fängt
ab, was trotzdem durchrutscht.

## Links nach außen

- Jeder Link mit `target="_blank"` trägt `rel="noopener"`.
- Affiliate-Links (Amazon, Awin) tragen `rel="sponsored nofollow noopener"`.
- `<meta name="referrer" content="strict-origin-when-cross-origin">` steht in jeder Seite.

## Nach jedem Deploy kurz prüfen

1. `https://this-is-vegan.com/tools/` in Chrome öffnen, Konsole ansehen: keine CSP-Meldungen.
   Cloudflare kann je nach Zonen-Einstellung eigene Skripte in HTML einfügen (Rocket Loader,
   JavaScript Detections, E-Mail-Verschleierung). Am 16.11.2026 kam die Seite ohne solche
   Skripte an. Wird eines aktiviert, blockt die Hash-Richtlinie es und es steht in der Konsole.
2. `/tools/creator/bild-freistellen/` mit einem Foto testen, einmal mit und einmal ohne
   HD-Modus.

## Weihnachtsbrief (`/weihnachtsbrief/`)

- PDF entsteht im Browser mit html2canvas 1.4.1 und jsPDF 2.5.1, der QR-Code mit
  qrcode-generator 1.4.4 (alle MIT). Die Dateien liegen in `weihnachtsbrief/lib/` und werden
  nach `/lib/` ausgeliefert, also vom eigenen Ursprung. Keine CSP-Ausnahme nötig.
- html2canvas baut die `<style>`-Blöcke im geklonten Dokument neu auf. Deren Inhalt passt nicht
  mehr zum Hash, die CSP blockiert sie. `app.js` gibt dem Klon die Regeln deshalb per CSSOM
  (`adoptedStyleSheets`), das prüft die CSP nicht. Es bleibt bei Hashes, kein `'unsafe-inline'`.
- Das Freischalten ohne Logo ist eine Gefälligkeit, keine Prüfung: Wer das Newsletter-Formular
  abschickt, bekommt `tiv_tools_nl_done = 1` im localStorage. Die Anmeldung selbst läuft wie
  überall per Double-Opt-in bei Mailchimp (Formular öffnet in neuem Tab).

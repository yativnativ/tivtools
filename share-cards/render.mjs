// Rendert die Karten-HTML-Dateien mit Chromium (Playwright) zu PNG.
// Aufruf über make_share_cards.py:  node render.mjs <jobs.json>
// jobs.json: [{html, out, w, h, fit:[{sel,min,max,step}], ...}]
import fs from 'fs';
const pw = process.env.PLAYWRIGHT || '/Users/yannick/.local/node/lib/node_modules/playwright/index.mjs';
const { chromium } = await import(pw);
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const browser = await chromium.launch();
const report = [];
for (const j of jobs) {
  const page = await browser.newPage({ viewport: { width: j.w, height: j.h }, deviceScaleFactor: 1 });
  await page.goto('file://' + j.html);
  await page.evaluate(() => document.fonts.ready);
  const info = await page.evaluate(async (fit) => {
    const main = document.querySelector('.main');
    const h = document.querySelector('h1');
    const over = () => main.scrollHeight > main.clientHeight + 1 || main.scrollWidth > main.clientWidth + 1 || h.scrollWidth > main.clientWidth + 1 || [...h.querySelectorAll('.nb,mark')].some(n => n.getBoundingClientRect().right > main.getBoundingClientRect().right + 1);
    const sizes = {};
    // Größen nacheinander verkleinern, bis alles in die Fläche passt (erst Headline, dann Rest)
    for (const f of fit) {
      const els = [...document.querySelectorAll(f.sel)];
      if (!els.length) continue;
      let s = f.max;
      if (sizes[f.sel] !== undefined) { if (!over()) continue; s = Math.min(s, sizes[f.sel]); }
      els.forEach(e => e.style.fontSize = s + 'px');
      while (s > f.min && over()) { s -= f.step || 2; els.forEach(e => e.style.fontSize = s + 'px'); }
      sizes[f.sel] = s;
    }
    await document.fonts.ready;
    // Umbruch der Headline: Zeilen und Wörter in der letzten Zeile
    const h1 = document.querySelector('h1');
    const wrapInfo = () => {
      const tops = [], words = [];
      const walker = document.createTreeWalker(h1, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const n = walker.currentNode;
        for (const m of n.textContent.matchAll(/\S+/g)) {
          const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
          tops.push(Math.round(r.getBoundingClientRect().top / 8)); words.push(m[0]);
        }
      }
      const lastTop = tops[tops.length - 1], last = tops.filter(t => t === lastTop).length;
      return { lines: new Set(tops).size, last, first: words[tops.indexOf(lastTop)] || '', n: words.length };
    };
    // Ein einzelnes Wort in der letzten Zeile: Headline bis zu 15 % kleiner setzen, wenn das den
    // Umbruch heilt. Klammerzusätze wie „(vegana)“ dürfen allein stehen.
    let w = wrapInfo();
    // Lieber eine Zeile weniger als eine etwas größere Headline: bis zu 12 % kleiner, wenn das eine Zeile spart
    if (w.lines > 1 && sizes.h1) {
      const start = sizes.h1; let s = start, better = false;
      while (s > start * 0.88) { s -= 2; h1.style.fontSize = s + 'px'; const t = wrapInfo(); if (t.lines < w.lines && !over()) { better = true; w = t; break; } }
      if (better) sizes.h1 = s; else { h1.style.fontSize = start + 'px'; w = wrapInfo(); }
    }
    const lone = x => x.lines > 1 && x.last === 1 && x.n > 2 && !x.first.startsWith('(');
    if (lone(w) && sizes.h1) {
      const start = sizes.h1; let s = start, healed = false;
      while (s > start * 0.85) { s -= 2; h1.style.fontSize = s + 'px'; const t = wrapInfo(); if (!lone(t) && !over()) { healed = true; w = t; break; } }
      if (healed) sizes.h1 = s; else { h1.style.fontSize = start + 'px'; w = wrapInfo(); }
    }
    const lines = w.lines, last = w.last;
    const card = document.querySelector('.card').getBoundingClientRect();
    let edge = 9999;
    for (const el of document.querySelectorAll('h1,.sub,.fact p,.src,.x,.de,.rom,.top,.kicker,.foot span,.foot img')) {
      const r = el.getBoundingClientRect(); if (!r.width) continue;
      edge = Math.min(edge, r.left - card.left, card.right - r.right, r.top - card.top, card.bottom - r.bottom);
    }
    return { sizes, overflow: over(), lines, lastLineWords: last, minEdge: Math.round(edge) };
  }, j.fit || []);
  await page.screenshot({ path: j.out, type: 'png' });
  report.push({ name: j.name, ...info });
  await page.close();
}
await browser.close();
console.log(JSON.stringify(report));

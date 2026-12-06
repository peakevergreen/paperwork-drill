// Render each made-up record to a 300 DPI letter-size PNG and record where the graded fields sit.
// usage: node render.js <build dir>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const build = path.resolve(process.argv[2] || 'build');
  const htmlDir = path.join(build, 'html');
  const outDir = path.join(build, 'pages');
  fs.mkdirSync(outDir, { recursive: true });
  const scale = 3.125; // 816 css px * 3.125 = 2550 px = 8.5 in at 300 DPI
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 816, height: 1056 }, deviceScaleFactor: scale });
  const boxes = {};
  for (const file of fs.readdirSync(htmlDir).filter((f) => f.endsWith('.html')).sort()) {
    const id = file.replace('.html', '');
    const page = await ctx.newPage();
    await page.goto('file://' + path.join(htmlDir, file));
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(150);
    boxes[id] = await page.evaluate((s) => {
      const out = {};
      for (const el of document.querySelectorAll('[data-f]')) {
        const r = el.getBoundingClientRect();
        out[el.getAttribute('data-f')] = [r.left * s, r.top * s, r.right * s, r.bottom * s].map((v) => Math.round(v));
      }
      return out;
    }, scale);
    await page.screenshot({ path: path.join(outDir, id + '.png'), fullPage: false });
    await page.pdf({ path: path.join(outDir, id + '.pdf'), width: '8.5in', height: '11in', printBackground: true });
    await page.close();
    console.log(id, Object.keys(boxes[id]).join(','));
  }
  fs.writeFileSync(path.join(build, 'boxes.json'), JSON.stringify(boxes, null, 1));
  await browser.close();
})();

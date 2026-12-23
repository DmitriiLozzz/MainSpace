// node render.js W H in1.svg out1.png [in2.svg out2.png ...]
const fs = require('fs');
const {chromium} = require('playwright');

(async () => {
  const [w, h, ...files] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: +w, height: +h}, deviceScaleFactor: 1});
  for (let i = 0; i < files.length; i += 2) {
    const svg = fs.readFileSync(files[i], 'utf8');
    await page.setContent(`<style>*{margin:0}svg{display:block}</style>${svg}`);
    await page.screenshot({path: files[i + 1], omitBackground: true});
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });

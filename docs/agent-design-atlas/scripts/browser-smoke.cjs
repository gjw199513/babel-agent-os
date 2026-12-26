/* Meaningful offline browser acceptance: source navigation, reading, design output and responsive layouts. */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const root = path.resolve(__dirname, '..');
const report = {status:'running', checks:[], browserErrors:[], remoteRequests:[]};
const out = path.join(root, 'validation');
const note = (name, details) => report.checks.push({name,...details});
(async () => {
  fs.mkdirSync(out, {recursive:true});
  const executablePath = process.env.ATLAS_CHROME || (process.platform === 'darwin' ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : undefined);
  const browser = await chromium.launch({headless:true, ...(executablePath ? {executablePath} : {})});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1100}, reducedMotion:'reduce'});
    page.on('pageerror', error => report.browserErrors.push(error.message));
    page.on('request', request => { if (/^https?:/.test(request.url())) report.remoteRequests.push(request.url()); });
    const url = pathToFileURL(path.join(root,'index.html')).href;
    await page.goto(url);
    await page.waitForSelector('.matrix-node');
    const data = await page.evaluate(() => window.ATLAS_DATA);
    const go = async patch => {
      const hash = new URLSearchParams({view:'matrix',...patch}).toString();
      await page.evaluate(h => {location.hash = h;}, hash);
      await page.waitForFunction(h => location.hash.slice(1) === h, hash);
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    };
    assert.equal(await page.locator('.matrix-table tbody tr').count(),7);
    assert.equal(await page.locator('.matrix-table .matrix-node').count(),26);
    await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true});
    note('Seven by six matrix', {patterns:25, variant:1});
    await page.locator('.matrix-table [data-pattern="p23"]').click();
    await page.waitForSelector('#detail-dialog[open]');
    assert.match(await page.locator('#detail-title').innerText(), /规划|执行/);
    await page.screenshot({path:path.join(out,'detail.png')});
    await page.keyboard.press('Escape');
    await page.waitForSelector('#detail-dialog[open]',{state:'hidden'});
    assert.equal(await page.evaluate(() => document.activeElement.dataset.pattern),'p23');
    note('Keyboard Escape returns focus to the selected pattern');
    for (const p of data.patterns) {
      await go({pattern:p.id});
      assert.equal(await page.locator('#detail-title').innerText(),p.name);
      assert.equal(await page.locator('.evidence-card').count(),data.links.filter(e => e.pattern === p.id).length);
    }
    note('Every backbone chapter opens with its evidence', {chapters:data.patterns.length});
    for (const e of data.links) {
      await go({pattern:e.pattern,read:e.source,line:String(e.line)});
      const hit = await page.locator('#markdown-body .source-highlight').evaluateAll(nodes => nodes.map(n => ({text:n.textContent,start:Number(n.dataset.line),end:Number(n.dataset.endLine)})));
      assert.equal(hit.length,1,`Highlight missing: ${e.id}`);
      assert(hit[0].start <= e.line && hit[0].end >= e.line,`Wrong line: ${e.id}`);
      // Markdown may remove emphasis syntax from the exact source anchor.
      const normalized = value => value.replace(/[*_`#]/g,'').replace(/\s+/g,'');
      assert(normalized(hit[0].text).includes(normalized(e.anchor)),`Wrong text: ${e.id}`);
    }
    note('All curated paragraph jumps reach the exact original anchor', {relationships:data.links.length});
    for (const p of data.patterns.filter(p => p.coordinateLine)) {
      await go({read:p.coordinateSource || p.source,line:String(p.coordinateLine)});
      assert(await page.locator('#markdown-body .source-highlight').count(),`Coordinate missing: ${p.id}`);
    }
    note('All primary topology coordinates have readable source evidence');
    await go({pattern:'p23',read:'production-08',line:'90'});
    await page.screenshot({path:path.join(out,'reader.png')});
    await go({view:'library'});
    assert.equal(await page.locator('.source-row').count(),data.sources.length);
    await page.locator('#course-filter').selectOption('production');
    await page.waitForFunction(n => document.querySelectorAll('.source-row').length === n,data.sources.filter(s => s.course === 'production').length);
    await page.locator('#search').fill('不可能存在的检索词zzquux');
    await page.waitForSelector('.empty-state');
    await page.locator('[data-action="reset"]').click();
    await page.waitForFunction(n => document.querySelectorAll('.source-row').length === n,data.sources.length);
    await page.locator('#search').fill('幂等');
    await page.waitForFunction(n => document.querySelectorAll('.source-row').length > 0 && document.querySelectorAll('.source-row').length < n,data.sources.length);
    note('Course filtering, full text search, empty state and reset work');
    await go({pattern:'p13'});
    await page.locator('#detail-dialog [data-source="interview-18"]').first().click();
    await page.waitForSelector('#reader-dialog[open]');
    await page.goBack();
    await page.waitForSelector('#reader-dialog[open]',{state:'hidden'});
    assert(await page.locator('#detail-dialog').evaluate(d => d.open));
    note('Browser Back returns from the article to its pattern');
    await go({view:'guides',route:'long-task'});
    await page.screenshot({path:path.join(out,'guides.png'),fullPage:true});
    assert.equal(await page.locator('.route-tab').count(),6);
    await page.locator('[data-add-route]').click();
    await page.waitForSelector('#draft-form');
    const goal = '恢复退款任务：禁止重复执行付款';
    await page.locator('[name="goal"]').fill(goal);
    await page.locator('[name="success"]').fill('从中断点恢复且副作用只执行一次');
    await page.locator('[name="constraints"]').fill('跨权限动作先人工审批');
    await page.locator('[name="notes"]').fill('<img src=x onerror=alert(1)> 先验证恢复路径');
    await page.locator('[name="strength-memory"]').selectOption('Heavy');
    const savedCount = await page.locator('.draft-patterns article').count();
    assert(savedCount > 1);
    await page.reload();
    await page.waitForSelector('#draft-form');
    assert.equal(await page.locator('[name="goal"]').inputValue(),goal);
    assert.equal(await page.locator('[name="strength-memory"]').inputValue(),'Heavy');
    assert.equal(await page.locator('.draft-patterns article').count(),savedCount);
    assert.equal(await page.locator('.draft-fields img').count(),0);
    const downloadEvent = page.waitForEvent('download');
    await page.locator('[data-action="export"]').click();
    const download = await downloadEvent;
    const exportPath = path.join(out,'design-card-example.md');
    await download.saveAs(exportPath);
    const card = fs.readFileSync(exportPath,'utf8');
    assert(card.includes(goal) && card.includes('babel-agent-os-api/docs') && card.includes('验证：'));
    await page.locator('[data-remove]').first().click();
    assert.equal(await page.locator('.draft-patterns article').count(),savedCount-1);
    note('Design card persists, removes patterns, escapes input and exports source-linked Markdown');
    const widths = [320,375,414,768,1280,1440,1920];
    for (const width of widths) {
      await page.setViewportSize({width,height:900});
      for (const view of ['matrix','learning','guides','library','draft']) {
        await go({view});
        const box = await page.evaluate(() => ({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}));
        assert(box.scroll <= box.client,`Page horizontal overflow: ${width} ${view}: ${JSON.stringify(box)}`);
      }
      for (const patch of [{pattern:'p23'},{pattern:'p13',read:'interview-18',line:'100'}]) {
        await go(patch);
        const dialog = page.locator(patch.read ? '#reader-dialog' : '#detail-dialog');
        const box = await dialog.evaluate(d => ({scroll:d.scrollWidth,client:d.clientWidth,left:d.getBoundingClientRect().left,right:d.getBoundingClientRect().right}));
        assert(box.scroll <= box.client && box.left >= 0 && box.right <= width,`Dialog overflow: ${width} ${JSON.stringify(box)}`);
      }
      if (width === 375) {
        await page.screenshot({path:path.join(out,'mobile-reader.png')});
        await go({});
        await page.screenshot({path:path.join(out,'mobile.png'),fullPage:true});
        await page.locator('#menu-toggle').click();
        assert.equal(await page.locator('#menu-toggle').getAttribute('aria-expanded'),'true');
        await page.locator('#primary-nav a').nth(1).click();
        await page.waitForFunction(() => document.querySelector('#menu-toggle').getAttribute('aria-expanded') === 'false');
        assert.equal(await page.locator('#menu-toggle').getAttribute('aria-expanded'),'false');
      }
    }
    note('Responsive pages, dialogs and mobile navigation', {widths});
    assert.deepEqual(report.browserErrors,[]);
    assert.deepEqual(report.remoteRequests,[]);
    note('Offline file opening requires no remote requests and raises no browser exceptions');
    report.status = 'pass';
  } catch(error) {
    report.status = 'fail'; report.error = error.stack; process.exitCode = 1;
  } finally {
    await browser.close();
    fs.writeFileSync(path.join(out,'browser-report.json'),JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify(report,null,2));
  }
})();

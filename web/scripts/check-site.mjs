// Exercise the built, read-only site at its GitHub Pages subpath, without a provider or network.
import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { preview } from 'vite';

const capture = process.argv.includes('--screenshots');
const asset = (filename) => fileURLToPath(new URL('../../docs/assets/site/' + filename, import.meta.url));
if (capture) await mkdir(asset(''), { recursive: true });
const server = await preview({
  base: '/remis-aventine/', logLevel: 'error', preview: { host: '127.0.0.1', port: 4191, open: false },
});
const base = server.resolvedUrls.local[0];
const origin = new URL(base).origin;
const errors = [];
let browser;

async function pageFor(width, height, lang = 'en', options = {}) {
  const phone = width < 550;
  const page = await browser.newPage({
    viewport: { width, height }, deviceScaleFactor: 1, locale: lang === 'en' ? 'en-US' : 'zh-CN',
    isMobile: phone, hasTouch: phone, ...options,
  });
  page.setDefaultTimeout(6000);
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('response', (r) => { if (r.status() >= 400) errors.push(r.status() + ' ' + r.url()); });
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url());
    if (url.origin === origin || url.protocol === 'data:') return route.continue();
    errors.push('External request ' + url.href);
    return route.abort();
  });
  return page;
}

async function visit(page, query = 'lang=en') {
  await page.goto(base + '?' + query);
  await page.locator('main h1').first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  await fits(page);
}

async function fits(page) {
  const dimensions = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  assert.equal(dimensions[0], dimensions[1], 'page width at ' + page.url());
}

async function shot(page, name) {
  if (!capture) return;
  await page.mouse.move(0, 0);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: asset(name + '.png'), animations: 'disabled' });
}

async function readBoard(page) {
  return page.locator('tbody[data-model]').evaluateAll((items) => items.map((item) => ({
    id: item.dataset.model,
    rank: Number(item.querySelector('.col-rank').textContent),
    score: item.querySelector('.col-score strong').textContent,
    cost: item.querySelector('.col-cost .money > span')?.textContent ?? null,
  })));
}

async function assertRankings(page, raw, direction) {
  const board = await readBoard(page);
  const values = raw.map((profile) => ({
    id: profile.model_id,
    value: direction ? profile.directions[direction].score : profile.zh_en_score,
    cost: profile.telemetry.cost_rank_eligible ? '$' + profile.telemetry.cost_usd.toFixed(3) : null,
  })).sort((a, b) => b.value - a.value);
  assert.deepEqual(board, values.map(({ id, value, cost }, index) => ({ id, score: value.toFixed(2), cost, rank: index + 1 })));
}

async function finishMotion(page) {
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => {}))));
}

async function firstScreen(page, lang, rows) {
  const intro = page.locator('.board-intro');
  assert.equal(await intro.locator('h1').textContent(), lang === 'en'
    ? 'Toward a world without language barriers.' : '迈向一个没有语言壁垒的世界。');
  const originLink = intro.getByRole('link', { name: /Remis/ });
  assert.equal(await originLink.getAttribute('href'), 'https://drlinglong.github.io/Remis/');
  assert.ok(await originLink.isVisible());
  assert.equal(await intro.locator('h1').evaluate((heading) => Math.round(
    heading.getBoundingClientRect().height / parseFloat(getComputedStyle(heading).lineHeight))), 2);
  const visible = await page.locator('.entry').evaluateAll((items) => items.filter((item) =>
    item.getBoundingClientRect().top >= 0 && item.getBoundingClientRect().bottom <= innerHeight && ['.col-name', '.col-cost', '.col-score'].every(
      (key) => item.querySelector(key).getBoundingClientRect().width > 0)).length);
  assert.ok(visible >= rows, lang + ' at ' + page.viewportSize().width + 'px has ' + visible + ' full rows');
}

async function leaderboard(page, original, catalog) {
  await visit(page);
  const defaults = await readBoard(page);
  assert.equal(defaults.length, 23);
  assert.equal(defaults[0].id, 'openai/gpt-5.6-sol-pro');
  await assertRankings(page, catalog.filter((p) => defaults.some((row) => row.id === p.model_id)));
  await firstScreen(page, 'en', 5);
  await shot(page, 'leaderboard');
  const readout = page.locator('.board-intro .strip-reading');
  assert.equal(await readout.locator('b').textContent(), defaults[11].score);
  await page.locator('.entry-toggle').first().focus();
  assert.equal(await readout.locator('b').textContent(), defaults[0].score);
  await page.setViewportSize({ width: 1280, height: 720 });
  await firstScreen(page, 'en', 3);
  await page.setViewportSize({ width: 1440, height: 950 });
  await visit(page, 'lang=zh-CN');
  await firstScreen(page, 'zh-CN', 5);
  await shot(page, 'leaderboard-zh');
  await page.setViewportSize({ width: 1280, height: 720 });
  await firstScreen(page, 'zh-CN', 3);
  await page.setViewportSize({ width: 1440, height: 950 });
  await visit(page);
  console.log('PASS original bilingual headline, Remis link, score readout and visible laptop rankings');
  await page.locator('.filter').click();
  const releases = await page.locator('.select-actions option:not(:disabled)').allTextContents();
  assert.deepEqual(releases, ['2026-08-30', '2026-09-25', '2026-10-01', '2026-10-09', '2026-11-25']);
  await page.getByRole('button', { name: 'Select all' }).click();
  await page.locator('.apply').click();
  await finishMotion(page);
  await assertRankings(page, catalog);
  await page.reload();
  await page.locator('.entry').first().waitFor();
  await assertRankings(page, catalog);
  for (const [i, dir] of [[1, 'zh-CN->en'], [2, 'en->zh-CN'], [0, null]]) {
    await page.locator('.segmented button').nth(i).click();
    const moved = await page.evaluate(() => document.getAnimations().some((a) => a.effect.target.tagName === 'TBODY'));
    assert.ok(moved, 'rows animate after direction changes');
    await assertRankings(page, catalog, dir);
    await finishMotion(page);
  }
  for (const col of ['soft', 'hard', 'coverage', 'time', 'tokens', 'cost', 'score']) {
    const control = page.locator('thead .col-' + col + ' button');
    for (const turn of [0, 1]) {
      await control.click();
      const ascending = ['time', 'tokens', 'cost'].includes(col) !== Boolean(turn);
      assert.equal(await control.locator('..').getAttribute('aria-sort'), ascending ? 'ascending' : 'descending');
      const order = await readBoard(page);
      const ranked = new Map(catalog.map((p, index) => [p.model_id, index + 1]));
      const values = order.map(({ id, rank }) => {
        assert.equal(rank, ranked.get(id));
        const p = catalog[rank - 1];
        const [a, b] = Object.values(p.directions);
        return { score: p.zh_en_score, cost: p.telemetry.cost_usd, time: p.telemetry.elapsed_seconds,
          tokens: p.telemetry.total_tokens, soft: a.soft.score + b.soft.score, hard: a.hard.score + b.hard.score,
          coverage: (a.soft.resolved + b.soft.resolved) / (a.soft.total + b.soft.total) }[col];
      });
      const measured = values.filter((v) => v !== null);
      assert.deepEqual(measured, measured.slice().sort((a, b) => ascending ? a - b : b - a));
      if (col === 'cost') assert.deepEqual(values.slice(-2), [null, null]);
    }
  }
  await finishMotion(page);
  const search = page.locator('.search-control input');
  await search.fill('terra');
  assert.equal((await readBoard(page)).length, 2);
  await search.fill('no-match-xxx');
  assert.equal((await readBoard(page)).length, 0);
  await search.fill('');
  await page.locator('.filter').click();
  await page.getByRole('button', { name: 'Reset to default' }).click();
  await page.locator('.apply').click();
  await finishMotion(page);
  const row = page.locator('[data-model="openai/gpt-6.2-sol"]');
  await row.locator('.entry-toggle').press('Enter');
  assert.equal(await row.locator('.entry-toggle').getAttribute('aria-expanded'), 'true');
  assert.match(await row.locator('.row-details').innerText(), /19\/30/);
  assert.match(await row.locator('.row-links a[download]').getAttribute('href'), /20261125.json/);
  await row.locator('.row-links a').first().click();
  await page.locator('.evidence-model').waitFor();
  assert.match(page.url(), /score_version=v0.3-zh-en-anchors-20261125-v1/);
  assert.match(await page.locator('main').innerText(), /95415abf/);
  await page.locator('.evidence-back').click();
  await page.locator('.pick').first().press('Space');
  await page.locator('.pick').nth(1).press('Enter');
  const dialog = page.getByRole('dialog');
  await dialog.waitFor();
  assert.match(await dialog.innerText(), /0.25/);
  const tracks = await dialog.locator('.pair-metrics td > span[aria-hidden]').evaluateAll(
    (bars) => bars.map((bar) => bar.getBoundingClientRect().width));
  assert.ok(tracks.length === 10 && Math.max(...tracks) - Math.min(...tracks) < 1, 'common scale for paired scores');
  await shot(page, 'compare');
  await dialog.locator('select').nth(1).selectOption('openai/gpt-6.1-terra');
  assert.match(await dialog.innerText(), /90.75/);
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { value: undefined }));
  await dialog.locator('.pair-foot button').click();
  const share = await dialog.locator('input[readonly]').inputValue();
  assert.ok(share.startsWith(base + '?'));
  await page.keyboard.press('Escape');
  assert.equal(await dialog.count(), 0);
  await page.goto(share);
  await dialog.waitFor();
  assert.match(await dialog.innerText(), /90.75/);
  await page.keyboard.press('Escape');
  await page.locator('.edition select').selectOption('history');
  await page.waitForURL(/view=history/);
  await page.locator('.entry').first().waitFor();
  await assertRankings(page, original);
  await page.locator('.mast-links a').nth(1).click();
  await page.locator('.analysis-page').waitFor();
  assert.match(page.url(), /cohort=history/);
  assert.equal(await page.locator('#efficiency-frontier .analysis-dot').count(), 17);
  console.log('PASS 23 defaults, 28 × 3 placements, seven two-way sorts, selection, details, comparison, history');
}

// Check the on-screen layer separately from the hidden, downloadable SVG.
async function assertFrontier(figure, count) {
  const labels = await figure.locator('.analysis-labels .frontier-label').evaluateAll((items) =>
    items.map((item) => ({ name: item.textContent, box: item.querySelector('rect').getBoundingClientRect().toJSON() })));
  const dots = await figure.locator('.analysis-dot').evaluateAll((items) => items.map((dot) => {
    const box = dot.getBoundingClientRect();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2, name: dot.getAttribute('aria-label'), frontier: dot.hasAttribute('data-frontier') };
  }));
  assert.equal(labels.length, count);
  assert.equal(dots.filter((dot) => dot.frontier).length, count);
  for (const [i, { name, box }] of labels.entries()) {
    assert.match(name, /.+ \(.+\)$/);
    assert.ok(dots.some((dot) => dot.frontier && dot.name.includes(name)), name);
    assert.ok(box.width > 0 && box.height > 0);
    for (const { box: other } of labels.slice(i + 1)) {
      assert.ok(box.right <= other.left || other.right <= box.left || box.bottom <= other.top || other.bottom <= box.top, name);
    }
    for (const dot of dots) {
      const dx = Math.max(0, box.left - dot.x, dot.x - box.right);
      const dy = Math.max(0, box.top - dot.y, dot.y - box.bottom);
      assert.ok(Math.hypot(dx, dy) > 6, name + ' covers ' + dot.name);
    }
  }
  return labels.map(({ name }) => name).sort();
}

async function figures(page) {
  await visit(page, 'view=analysis&lang=en');
  const figure = page.locator('#efficiency-frontier');
  await figure.waitFor();
  const transient = figure.locator('.analysis-labels .inspection-label');
  assert.equal(await transient.count(), 0);
  await shot(page, 'analysis');
  const fixed = await assertFrontier(figure, 7);
  assert.ok(fixed.includes('GPT-6.2 Sol (medium)') && fixed.includes('Solar Pro 4 (default)'));
  const other = figure.locator('.analysis-dot[aria-label*="Qwen 3.8 Max"]').first();
  await other.hover();
  assert.equal(await transient.textContent(), 'Qwen 3.8 Max (high)');
  assert.deepEqual(await assertFrontier(figure, 7), fixed);
  await page.mouse.move(0, 0);
  assert.equal(await transient.count(), 0);
  await other.focus();
  assert.equal(await transient.textContent(), 'Qwen 3.8 Max (high)');
  await page.keyboard.press('Tab');
  assert.equal(await transient.count(), 0);
  for (const [i, key, n] of [[0, 'cost', 21], [1, 'latency', 23], [2, 'tokens', 23]]) {
    await figure.locator('.analysis-switch button').nth(i).click();
    await finishMotion(page);
    assert.equal(await figure.locator('.analysis-dot').count(), n);
    const names = await assertFrontier(figure, [7, 3, 4][i]);
    const waiting = page.waitForEvent('download');
    await figure.locator('.analysis-download').click();
    const download = await waiting;
    assert.equal(download.suggestedFilename(), 'aventine-v03-' + key + '-en.svg');
    const svg = await readFile(await download.path(), 'utf8');
    assert.match(svg, /drlinglong.github.io\/remis-aventine/);
    assert.equal(await page.evaluate((s) => new DOMParser().parseFromString(s, 'image/svg+xml')
      .querySelectorAll('circle title').length, svg), n);
    const exported = await page.evaluate((s) => Array.from(new DOMParser().parseFromString(s, 'image/svg+xml')
      .querySelectorAll('.frontier-label'), (label) => label.textContent).sort(), svg);
    assert.deepEqual(exported, names);
    if (capture && key === 'cost') await download.saveAs(asset('cost-frontier.svg'));
  }
  await figure.locator('.analysis-dot').nth(1).press('Enter');
  assert.match(await figure.locator('.analysis-inspector h3').innerText(), /GPT-6.2 Sol/);
  await page.locator('.analysis-show-all').click();
  assert.equal(await page.locator('.analysis-direction-list li').count(), 23);
  await page.locator('.filter').click();
  await page.locator('.select-actions select').selectOption('v0.3-zh-en-anchors-local-20261001-v1');
  await page.locator('.apply').click();
  await figure.locator('.analysis-switch button').first().click();
  assert.equal(await figure.locator('.analysis-dot').count(), 0);
  assert.equal(await figure.locator('.analysis-empty').count(), 1);
  await figure.locator('.analysis-switch button').nth(1).click();
  assert.equal(await figure.locator('.analysis-dot').count(), 2);
  await finishMotion(page);
  await assertFrontier(figure, 1);
  console.log('PASS persistent model and effort labels, hover, scatter controls, keyboard inspection, three SVG exports, local-only missing cost');
}

async function narrow() {
  const phone = await pageFor(390, 844, 'zh-CN', { reducedMotion: 'reduce', deviceScaleFactor: 2 });
  await visit(phone, 'lang=zh-CN');
  await firstScreen(phone, 'zh-CN', 4);
  await shot(phone, 'mobile-zh');
  await phone.locator('.mobile-chart').tap();
  assert.equal(await phone.locator('dialog .strip i').count(), 23);
  await phone.getByRole('button', { name: '关闭', exact: true }).tap();
  await phone.locator('.segmented button').nth(1).tap();
  assert.equal(await phone.evaluate(() => document.getAnimations().length), 0);
  await phone.locator('.compact-sort select').selectOption('hard-desc');
  assert.ok(await phone.locator('.sort-observation').first().isVisible());
  await phone.locator('.entry-toggle').first().tap();
  assert.ok(await phone.locator('.row-details').isVisible());
  await fits(phone);
  await phone.locator('.entry-toggle').first().tap();
  await phone.locator('.pick').first().tap();
  await phone.locator('.pick').nth(1).tap();
  await phone.locator('dialog .pair-metrics').waitFor();
  await fits(phone);
  assert.equal(await phone.evaluate(() => document.getAnimations().length), 0);
  await phone.keyboard.press('Escape');
  await phone.locator('.icon.lang').tap();
  assert.equal(await phone.locator('html').getAttribute('lang'), 'en');
  await firstScreen(phone, 'en', 4);
  await phone.getByLabel('Toggle theme').tap();
  assert.equal(await phone.locator('html').getAttribute('data-theme'), 'dark');
  await phone.locator('.menu-trigger').tap();
  await phone.locator('.menu-links a').nth(1).tap();
  await phone.locator('.analysis-page').waitFor();
  const efficiency = phone.locator('#efficiency-frontier');
  await assertFrontier(efficiency, 7);
  await efficiency.locator('.analysis-dot[aria-label*="Qwen 3.8 Max"]').first().tap();
  assert.equal(await efficiency.locator('.inspection-label').textContent(), 'Qwen 3.8 Max (high)');
  await phone.locator('.analysis-switch').first().locator('button').nth(2).tap();
  await assertFrontier(efficiency, 4);
  assert.equal(await phone.evaluate(() => document.getAnimations().length), 0);
  await fits(phone);
  await phone.close();
  const tiny = await pageFor(320, 690);
  for (const lang of ['en', 'zh-CN']) {
    for (const query of ['', 'view=analysis', 'view=methodology', 'view=arena', 'view=changelog',
      'model=xiaomi%2Fmimo-v2.6-distill-qwen-9b-q4_k_s', 'model=openai%2Fgpt-5.6-luna']) {
      await visit(tiny, 'lang=' + lang + '&' + query);
      if (query === '') {
        await firstScreen(tiny, lang, 2);
        await tiny.locator('tbody[data-model*="distill"] .entry-toggle').tap();
        await fits(tiny);
      }
      if (query === 'view=analysis') {
        await tiny.locator('.analysis-page').waitFor();
        await assertFrontier(tiny.locator('#efficiency-frontier'), 7);
        await fits(tiny);
      }
      if (query === 'view=arena') assert.equal(await tiny.locator('.archive-matrix-cell:enabled').count(), 30);
      if (query === 'view=methodology') assert.equal(await tiny.locator('#sources a[download]').count(), 5);
    }
  }
  await tiny.locator('.evidence-versions a').last().tap();
  await tiny.locator('.evidence-version').waitFor();
  assert.match(await tiny.locator('.evidence-version').innerText(), /anchors-20260925/);
  await tiny.close();
  console.log('PASS 390px touch, reduced motion, dark mode, 320px routes in both languages, recheck switch');
}

try {
  browser = await chromium.launch({ headless: true });
  const names = ['results', 'anchors-20260925', 'anchors-local-20261001', 'anchors-20261009', 'anchors-20261125'];
  const batches = await Promise.all(names.map(async (key) => {
    const path = 'data/v03-zh-en-' + key + '.json';
    const raw = await readFile(new URL('../public/' + path, import.meta.url), 'utf8');
    assert.equal(await (await fetch(base + path)).text(), raw);
    return JSON.parse(raw).profiles;
  }));
  const first = new Map();
  for (const profile of batches.flat()) if (!first.has(profile.model_id)) first.set(profile.model_id, profile);
  const catalog = [...first.values()].sort((a, b) => b.zh_en_score - a.zh_en_score);
  const desktop = await pageFor(1440, 950);
  await leaderboard(desktop, batches[0], catalog);
  await desktop.close();
  const analysis = await pageFor(1360, 1080);
  await figures(analysis);
  await analysis.close();
  await narrow();
  const partial = await pageFor(1280, 800);
  await partial.route('**/v03-zh-en-results.json', (route) => route.fulfill({ status: 200, contentType: 'text/html', body: 'Not found' }));
  await visit(partial);
  assert.equal(await partial.locator('.entry').count(), 0);
  assert.match(await partial.locator('[role=alert]').innerText(), /v03-zh-en-results.json/);
  assert.deepEqual(errors, []);
  console.log('PASS Pages subpath, missing-source guard, no browser errors or external requests');
} finally {
  await browser?.close();
  await server.close();
}

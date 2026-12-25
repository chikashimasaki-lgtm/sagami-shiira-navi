const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { ROOT, loadPage, ok, ng, jstDate } = require('./page');

// 公開中の model.json をそのまま使う（毎週の自動更新で形が崩れたらここで落ちる）
const model = JSON.parse(fs.readFileSync(path.join(ROOT, 'model.json'), 'utf8'));
const days = Array.from({ length: 19 }, (_, i) => jstDate(i - 8));
const times = days.flatMap((d) => Array.from({ length: 24 }, (_, h) => `${d}T${String(h).padStart(2, '0')}:00`));
const api = (waveOf, m = model) => (url) => {
  if (url.includes('model.json')) return ok(m);
  if (url.includes('marine-api')) {
    return ok({
      hourly: { time: times, sea_surface_temperature: times.map(() => 27) },
      daily: { time: days, wave_height_max: days.map((d, i) => waveOf(i - 8)) },
    });
  }
  return ok({ daily: { time: days, wind_speed_10m_max: days.map(() => 10), weather_code: days.map(() => 0) } });
};

test('今日から10日分が表示される', async () => {
  const { els } = await loadPage(api(() => 0.5));
  const html = els.content.innerHTML;
  assert.strictEqual(html.match(/class="day /g).length, 10);
  assert.strictEqual(html.match(/class="top"/g).length, 3);
  assert.doesNotMatch(html, /NaN|undefined|Infinity/);
});

test('波1.5m以上は注意、2.2m以上は荒天級で、TOP3に入れない', async () => {
  const { els } = await loadPage(api((o) => (o === 0 ? 1.5 : o === 1 ? 2.2 : 0.5)));
  const html = els.content.innerHTML;
  assert.strictEqual(html.match(/波予報 やや高い/g).length, 1);
  assert.strictEqual(html.match(/波予報 荒天級/g).length, 1);
  const top = html.slice(html.indexOf('class="top3"'), html.indexOf('10日先ランキング'));
  for (const o of [0, 1]) assert.ok(!top.includes(jstDate(o).slice(5).replace('-', '/')));
});

test('穏やかな日が無ければTOP3は出さない', async () => {
  const { els } = await loadPage(api(() => 3));
  assert.match(els.content.innerHTML, /波予報が穏やかな日がありません/);
});

test('model.json の文字列はHTMLとして解釈しない', async () => {
  const { els } = await loadPage(api(() => 0.5, { ...model, insights: ['<img src=x>'] }));
  assert.ok(!els.content.innerHTML.includes('<img'));
});

test('取得に失敗したら原因を表示する', async () => {
  const { els } = await loadPage(() => ng(503));
  assert.match(els.content.innerHTML, /取得失敗: 釣果モデルが応答しません（HTTP 503）/);
});

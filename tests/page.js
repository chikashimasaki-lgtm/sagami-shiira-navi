// index.html のスクリプトを、画面と通信を差し替えて動かす（外部へは接続しない）
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');

async function loadPage(fetchImpl, values = {}) {
  const els = {};
  const el = (id) => (els[id] ||= { id, innerHTML: '', textContent: '', value: values[id] || '' });
  const sandbox = { document: { getElementById: el }, fetch: fetchImpl, console };
  vm.createContext(sandbox);
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  vm.runInContext(script, sandbox, { filename: 'index.html' });
  await new Promise((r) => setTimeout(r, 20));
  return { els, run: (code) => vm.runInContext(code, sandbox) };
}

const ok = (body) => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
const ng = (status) => Promise.resolve({ ok: false, status, json: () => Promise.resolve({}) });
const jstDate = (offset) => new Date(Date.now() + offset * 86400000).toLocaleDateString('en-CA', { timeZone: 'Asia/Tokyo' });

module.exports = { ROOT, loadPage, ok, ng, jstDate };

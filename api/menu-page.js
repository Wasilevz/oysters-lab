// Главная (/) с меню прямо в HTML: поисковики видят блюда и устриц без JS.
// Шаблон — menu.html. Его же клиентский скрипт рисует разметку (тот же код, что в браузере,
// поэтому серверная и клиентская разметка совпадают), а данные вкладываются JSON-ом,
// чтобы браузер не запрашивал их повторно. Любая ошибка или таймаут Supabase —
// отдаём menu.html как есть, и меню грузится в браузере, как раньше.
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import vm from 'node:vm';

const TEMPLATE = path.join(process.cwd(), 'menu.html');
const TIMEOUT_MS = 3000;
let templatePromise = null;

// Пустые контейнеры в шаблоне, которые клиент заполняет через $(id).innerHTML.
const SLOTS = ['food-tabs', 'food-cards-container', 'tabs', 'cards-container'];

async function fetchData(html) {
  const url = html.match(/SUPABASE_URL = '([^']+)'/)[1];
  const key = html.match(/SUPABASE_ANON_KEY = '([^']+)'/)[1];
  const signal = AbortSignal.timeout(TIMEOUT_MS);
  // Те же запросы, что делает страница (loadData в menu.html).
  const get = async p => {
    const r = await fetch(`${url}/rest/v1/${p}`, { headers: { apikey: key, Authorization: `Bearer ${key}` }, signal });
    if (!r.ok) throw new Error(`HTTP ${r.status} for ${p}`);
    return r.json();
  };
  const [oysters, categories, items] = await Promise.all([
    get('oysters?select=*'),
    get('food_categories?select=*&order=sort_order.asc'),
    get('food_items?select=*&order=sort_order.asc')
  ]);
  if (!Array.isArray(oysters) || !Array.isArray(categories) || !Array.isArray(items)) throw new Error('bad data');
  return { oysters, categories, items };
}

// Выполняем клиентский скрипт страницы в песочнице с минимальной заглушкой DOM
// и забираем innerHTML, который он записывает в контейнеры (RU, как и разметка шаблона).
export function renderMenu(html, data, origin) {
  const start = html.lastIndexOf('<script>');
  const end = html.indexOf('</script>', start);
  const script = html.slice(start + '<script>'.length, end);
  const els = {};
  const noop = () => {};
  const el = () => ({ innerHTML: '', setAttribute: noop, parentElement: null, classList: { add: noop, remove: noop, toggle: noop } });
  const u = new URL(origin);
  const sandbox = {
    __data: data, __out: null, URL, console,
    location: { protocol: u.protocol, hostname: u.hostname, href: u.href, hash: '' },
    navigator: { languages: ['ru'] },
    window: { addEventListener: noop },
    document: { getElementById: id => (els[id] ||= el()), querySelector: () => null, querySelectorAll: () => [], addEventListener: noop }
  };
  vm.runInNewContext(`${script}
;currentLang = 'ru';
applyData(__data.oysters, __data.categories, __data.items);
renderTabs(); renderCards(); renderFoodTabs(); renderFoodCards();`, sandbox, { timeout: 1000 });

  let out = html;
  for (const id of SLOTS) {
    const re = new RegExp(`(<div [^>]*id="${id}"[^>]*>)(</div>)`);
    if (!re.test(out) || !els[id]?.innerHTML) throw new Error(`slot ${id} not rendered`);
    out = out.replace(re, (m, open, close) => open + els[id].innerHTML + close);
  }
  // Данные для клиента; "<" экранируем, чтобы текст из базы не закрыл тег </script>.
  const json = JSON.stringify(data).replace(/</g, '\\u003c');
  const at = out.lastIndexOf('<script>');
  return `${out.slice(0, at)}<script type="application/json" id="menu-data">${json}</script>\n${out.slice(at)}`;
}

export default async function handler(req, res) {
  const html = await (templatePromise ||= readFile(TEMPLATE, 'utf8').catch(e => { templatePromise = null; throw e; }));
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  try {
    const proto = String(req.headers['x-forwarded-proto'] || 'https').split(',')[0];
    const data = await fetchData(html);
    const page = renderMenu(html, data, `${proto}://${req.headers.host}/`);
    // CDN держит страницу 5 минут (правки из админки видны через ~5 мин), браузер всегда спрашивает CDN.
    res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=300, stale-while-revalidate=86400');
    return res.status(200).send(page);
  } catch (e) {
    console.error('[menu-page] fallback to client-side menu:', e && e.message);
    res.setHeader('Cache-Control', 'public, max-age=0, must-revalidate');
    return res.status(200).send(html);
  }
}

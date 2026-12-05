// Страницы о морепродуктах (/moreprodukty-kishinev, /krevetki-kishinev, ... и их RO/EN версии).
// Текст — в content/seafood/*.html, цены — только из админки: метки [[p:item:<id>]] и [[p:oyster:<id>]]
// заменяются ценой из Supabase (при сбое — из снимка data/menu.json, как на главной).
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { loadTemplate, sbGet } from './menu-page.js';

export const PAGES = {
  'moreprodukty-kishinev': 'ru', 'krevetki-kishinev': 'ru', 'midii-kishinev': 'ru', 'plato-moreproduktov': 'ru',
  'ro/fructe-de-mare-chisinau': 'ro', 'ro/creveti-chisinau': 'ro', 'ro/midii-chisinau': 'ro', 'ro/platou-fructe-de-mare-chisinau': 'ro',
  'en/seafood-chisinau': 'en', 'en/shrimp-chisinau': 'en', 'en/mussels-chisinau': 'en', 'en/seafood-platter-chisinau': 'en'
};
const NO_PRICE = { ru: 'см. меню', ro: 'vezi meniul', en: 'see the menu' };

export function fillPrices(html, { oysters = [], items = [] }, lang) {
  return html.replace(/\[\[p:(item|oyster):([\w-]+)\]\]/g, (m, kind, id) => {
    const row = (kind === 'oyster' ? oysters : items).find(x => String(x.id) === id);
    const n = Number(row?.price);
    if (!row || row.price == null || !Number.isFinite(n)) {
      console.error('[seafood-page] no price for', kind, id);
      return NO_PRICE[lang];
    }
    return `${n} MDL`;
  });
}

export default async function handler(req, res) {
  const p = String(req.query?.p || '');
  const lang = Object.hasOwn(PAGES, p) ? PAGES[p] : null;
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  if (!lang) {
    res.setHeader('Cache-Control', 'no-store');
    return res.status(404).send('Not found');
  }
  const html = await readFile(path.join(process.cwd(), 'content', 'seafood', `${p.replace('/', '__')}.html`), 'utf8');
  let data = {};
  try {
    const tpl = await loadTemplate();
    const [oysters, items] = await Promise.all([sbGet(tpl, 'oysters?select=id,price'), sbGet(tpl, 'food_items?select=id,price')]);
    data = { oysters: Array.isArray(oysters) ? oysters : [], items: Array.isArray(items) ? items : [] };
  } catch (e) {
    console.error('[seafood-page]', e && e.message);
  }
  // CDN держит 5 минут, как главную и страницы устриц: новая цена из админки появится максимум через 5 минут.
  res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=300, stale-while-revalidate=86400');
  return res.status(200).send(fillPrices(html, data, lang));
}

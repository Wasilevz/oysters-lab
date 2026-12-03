// /ro/about и /en/about (rewrite в vercel.json -> ?lang=): about.html, переведённый на сервере словарём T из её же скрипта.
// Тот же приём, что в menu-page.js: в HTML сразу нужный язык, title, canonical и hreflang — для поисковиков и без JS.
// /about (RU) отдаётся как статический about.html.
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import vm from 'node:vm';

const SITE = 'https://www.oysters-lab.com';
const LOCALE = { ru: 'ru_RU', ro: 'ro_RO', en: 'en_US' };
let cache = null;

const escAttr = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

async function load() {
  return (cache ||= readFile(path.join(process.cwd(), 'about.html'), 'utf8').then(html => {
    const src = html.match(/\nconst T = (\{[\s\S]*?\n\});/)[1];
    return { html, T: vm.runInNewContext(`(${src})`, {}, { timeout: 1000 }) };
  }).catch(e => { cache = null; throw e; }));
}

export function renderAbout(html, T, lang) {
  const t = T[lang];
  const url = `${SITE}/${lang}/about`;
  return html
    .replace('<html lang="ru">', `<html lang="${lang}">`)
    .replace(/<title>[^<]*<\/title>/, `<title>${escAttr(t.title)}</title>`)
    .replace(/(<meta (?:name="description"|property="og:description") content=")[^"]*"/g, (m, a) => `${a}${escAttr(t.meta_desc)}"`)
    .replace(/(<meta property="og:title" content=")[^"]*"/, (m, a) => `${a}${escAttr(t.title)}"`)
    .replace(/(<link rel="canonical" href=")[^"]*"/, (m, a) => `${a}${url}"`)
    .replace(/(<meta property="og:url" content=")[^"]*"/, (m, a) => `${a}${url}"`)
    .replace(/(<meta property="og:locale(?::alternate)?" content=")(\w+)"/g, (m, a, l) => `${a}${l === LOCALE[lang] ? 'ru_RU' : l === 'ru_RU' ? LOCALE[lang] : l}"`)
    // Тексты: значения T — HTML из самой страницы (как innerHTML в setLang), не из базы.
    .replace(/<(\w+)([^>]*) data-t="(\w+)"([^>]*)>[\s\S]*?<\/\1>/g, (m, tag, a, k, b) => t[k] == null ? m : `<${tag}${a} data-t="${k}"${b}>${t[k]}</${tag}>`)
    .replace(/aria-label="[^"]*"( data-t-aria="(\w+)")/g, (m, rest, k) => t[k] == null ? m : `aria-label="${escAttr(t[k])}"${rest}`)
    .replace(/(data-lang="(\w+)" aria-pressed=")\w+"/g, (m, a, l) => `${a}${l === lang}"`)
    .replace(/(wa-link" href="https:\/\/wa\.me\/37376870870\?text=)[^"]*"/g, (m, a) => `${a}${escAttr(encodeURIComponent(t.wa_text))}"`)
    // Внутренние ссылки — на страницы того же языка.
    .replace(/href="\/(about[^"]*)?"/g, (m, p) => `href="/${lang}${p ? '/' + p : ''}"`);
}

export default async function handler(req, res) {
  const lang = req.query?.lang === 'ro' || req.query?.lang === 'en' ? req.query.lang : null;
  if (!lang) return res.redirect(308, '/about');
  const { html, T } = await load();
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=3600, stale-while-revalidate=86400');
  return res.status(200).send(renderAbout(html, T, lang));
}

# Smoke-тесты

`tests/smoke.py` — только чтение: никаких логинов в админку, только GET-запросы. Код выхода 0 = все проверки прошли.
Нужны Python 3 с пакетом `playwright` и установленный Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`, путь в константе `CHROME`).

```bash
# продакшн
python -I tests/smoke.py --base https://www.oysters-lab.com

# preview-деплой Vercel (любая ветка кроме main)
python -I tests/smoke.py --base https://oysterslab-git-<ветка>-<команда>.vercel.app

# локально: встроенный сервер с cleanUrls (/about -> about.html); / отдаётся через api/menu-page.js (нужен node)
python -I tests/smoke.py --local
```

Флаг `--headed` открывает видимое окно браузера.

Что проверяется: серверная отрисовка `/` (в сыром HTML есть все видимые блюда и устрицы, JSON для гидратации,
без второго запроса к Supabase, без дублей карточек; при отказе Supabase функция отдаёт обычный `menu.html` —
проверяется через `tests/render-menu.mjs --fail`), страницы и /admin (форма входа без отправки), меню на 390x844 и 1366x900 против данных Supabase
(учитывается `hidden`), вкладка устриц и листалка, переключение RU/RO/EN на `/` и `/about`, ссылки (телефон, Instagram,
/about, #delivery), canonical на www, og:image, JSON-LD Restaurant и H1 на `/`, `/favicon.ico`, мобильная панель действий
(5 ссылок на 390px, скрыта на 1366px, не перекрывает футер), ошибки консоли и неудачные запросы, горизонтальный скролл на 320 и 390px, картинки через `/_vercel/image`,
same-origin `/api/*`, если страницы их вызывают. В конце печатается JSON с SEO-фактами и FCP/LCP/CLS при троттлинге
(150 мс, ~1.6 Мбит/с, CPU 4x, худший из 3 прогонов): CLS < 0.1 на `/` и `/about` проверяется всегда, LCP на `/` ≤ 3000 мс —
только не локально (локальный сервер на каждый запрос запускает node и ходит в Supabase, без CDN и оптимизатора картинок).

Замечания:
- Preview-деплои могут быть закрыты Vercel Deployment Protection (страница входа Vercel вместо сайта, тесты упадут уже на
  проверке 1). Нужен bypass-токен (Protection Bypass for Automation); тесты сейчас его не передают — добавить заголовок
  `x-vercel-protection-bypass` в `new_page()`/`get()`, когда токен будет.
- Локально нет `/_vercel/image`: сайт сам отдаёт оригиналы картинок, поэтому проверка 8 не требует оптимизатора.
- `/_vercel/insights/script.js` (Vercel Web Analytics) отдаёт 404 локально и пока аналитика не включена в панели Vercel — выводится как known issue, тест не падает.

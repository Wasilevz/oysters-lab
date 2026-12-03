# Oyster's LAB — гастрономический гид

Меню ресторана Oyster's LAB: устрицы с вкусовыми профилями и происхождением, блюда по категориям. Три языка: русский, румынский, английский.

## Структура
- `menu.html` — главная страница с меню (HTML/CSS/JS без сборки). Данные читает из Supabase по anon-ключу.
  Файл называется не `index.html`, чтобы `/` шёл через `api/menu-page.js` (на Vercel статический файл важнее rewrite).
- `api/menu-page.js` — отдаёт `/`: берёт `menu.html` как шаблон, вставляет меню и устриц (RU) прямо в HTML
  и данные JSON-ом — поисковики видят меню без JS, браузер не делает второй запрос. Кэш на CDN 5 минут
  (правки из админки видны через ~5 мин). Если Supabase недоступен дольше 3 с — отдаёт `menu.html` как есть.
  `/ro` и `/en` — та же функция с `?lang=` (rewrite в `vercel.json`): меню, заголовки и canonical на своём языке, hreflang.
- `api/oyster-page.js` — страницы устриц `/oysters/<id>`, `/ro/oysters/<id>` и `/en/oysters/<id>` (данные из таблицы `oysters`, 404 для неизвестных).
  Длинный текст внизу — `content/oysters/<id>.<ru|ro|en>.md` (`## Заголовок`, абзацы, списки `- `, `**жирный**`, внутренние ссылки);
  раздел без текста не выводится. Новая устрица без файла получает страницу без длинного текста. Добавили устрицу — добавьте её в `sitemap.xml`.
- `blog/*.html` — статьи (RU), их переводы — `ro/blog/*.html` и `en/blog/*.html` (свои slug-и, hreflang между тремя версиями).
  `page.css` — общие стили страниц устриц и статей.
- `about.html` — страница «О нас» (RU). `/ro/about` и `/en/about` отдаёт `api/about-page.js`: тот же `about.html`,
  переведённый на сервере словарём `T` из скрипта страницы. Новый текст с `data-t` — добавьте перевод в `T.ro` и `T.en`.
- `admin.html` — админ-панель: устрицы, категории, блюда, фото, отметка «нет в наличии».
- `api/` — serverless-функции Vercel: админка (вход по паролю → JWT, CRUD, загрузка фото).
  - `api/_lib.js` — общая проверка токена, белые списки полей и валидация.
- `vercel.json` — заголовки безопасности (CSP, запрет фреймов и т. п.).

## Возможности сайта
- Меню с липкой навигацией по категориям и автоподсветкой текущей категории.
- Карточка блюда открывается шторкой (свайп вниз / Esc закрывает).
- Карточки устриц: шкала вкуса, происхождение, факты, листалка «Назад/Далее».
  Ссылка вида `/#gillardeau` открывает нужную устрицу.
- Язык запоминается, при первом визите берётся из настроек браузера.
- Меню кэшируется в браузере: повторное открытие (например, по QR-коду) — мгновенное, обновление в фоне.

## Переменные окружения (Vercel)
| Переменная | Назначение |
|---|---|
| `ADMIN_PASSWORD` | пароль админки (длинный, случайный) |
| `JWT_SECRET` | секрет подписи токенов (≥ 32 случайных символов) |
| `SUPABASE_URL` | URL проекта Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | service-role ключ (только на сервере!) |

## Обязательно в Supabase: Row Level Security
Anon-ключ виден всем в `menu.html`, поэтому таблицы должны быть **только для чтения** для анонимов:

```sql
alter table public.oysters         enable row level security;
alter table public.food_categories enable row level security;
alter table public.food_items      enable row level security;

create policy "public read" on public.oysters         for select to anon using (true);
create policy "public read" on public.food_categories for select to anon using (true);
create policy "public read" on public.food_items      for select to anon using (true);
-- политик на insert/update/delete для anon быть НЕ должно
```
Запись идёт только через `api/*` с service-role ключом. Бакет `images` — public на чтение, без политик записи для anon.

## Лицензия
MIT

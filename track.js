// Считает нажатия на звонок и мессенджеры: строка в Supabase (таблица contact_clicks, анониму только insert).
(function () {
  var URL_ = 'https://lgtgzazoqzenedgzbzmf.supabase.co/rest/v1/contact_clicks';
  var KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImxndGd6YXpvcXplbmVkZ3piem1mIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODg2OTYyMjksImV4cCI6MjEwNDI3MjIyOX0.9eH14E5PbaM2PTkW9o7m2f9pCzFYdVF0NXVxZ-X57AQ';
  // Откуда пришёл посетитель: ?utm_source=gbp из Google-профиля, иначе домен-реферер. Запоминаем на визит.
  var src = '';
  try {
    src = sessionStorage.getItem('src') || new URLSearchParams(location.search).get('utm_source') ||
      (document.referrer && new URL(document.referrer).hostname !== location.hostname ? new URL(document.referrer).hostname : '') || 'direct';
    sessionStorage.setItem('src', src);
  } catch (e) {}
  function kind(h) {
    if (h.indexOf('tel:') === 0) return 'call';
    if (h.indexOf('wa.me') > -1 || h.indexOf('whatsapp') > -1) return 'whatsapp';
    if (h.indexOf('t.me') > -1 || h.indexOf('telegram') > -1) return 'telegram';
    if (h.indexOf('viber:') === 0) return 'viber';
    if (h.indexOf('instagram.com') > -1) return 'instagram';
    return '';
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    var k = a && kind(a.getAttribute('href'));
    if (!k || /^(localhost|127\.)/.test(location.hostname)) return;
    try {
      fetch(URL_, {
        method: 'POST', keepalive: true,
        headers: { apikey: KEY, Authorization: 'Bearer ' + KEY, 'Content-Type': 'application/json', Prefer: 'return=minimal' },
        body: JSON.stringify({ kind: k, path: location.pathname.slice(0, 200), source: String(src).slice(0, 60) })
      }).catch(function () {});
    } catch (e) {}
  }, true);
})();

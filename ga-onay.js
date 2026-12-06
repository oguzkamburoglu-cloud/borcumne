/* Google Analytics 4 — onaya bağlı ziyaret ölçümü (KVKK m.5 açık rıza).
   Kullanım: <script src="/ga-onay.js" data-ga="G-XXXXXXX" defer></script>
   - v2 (6 Ara 2026, Oguz "çerezsiz sayaç" kararı): karar verilmemişse ziyaret ÇEREZSİZ sayılır
     (client_storage:'none', her sayfa yüklemesinde rastgele kimlik; çerez ya da yerel depolama yazılmaz).
     "Kabul et" denirse bir sonraki sayfadan itibaren çerezli ölçüm. "Reddet" ya da GPC: hiç istek gitmez.
   - Tarayıcı Global Privacy Control gönderiyorsa hiç sorulmaz, ret sayılır.
   - Karar localStorage'da (ga_onay = kabul | ret). Tercihi değiştirmek: window.gaOnayDegistir()
     ya da sayfada data-ga-tercih özniteliği taşıyan bir bağlantı.
   - Reklam kişiselleştirme ve Google sinyalleri kapalı; yalnızca ziyaret ölçümü. */
(function () {
  'use strict';
  var s = document.currentScript || document.querySelector('script[data-ga]');
  var ID = s && s.getAttribute('data-ga');
  if (!ID || !/^G-[A-Z0-9]{6,14}$/.test(ID)) return;
  var ANAHTAR = 'ga_onay';
  var GIZLILIK = (s && s.getAttribute('data-gizlilik')) || '';
  function oku() { try { return localStorage.getItem(ANAHTAR); } catch (e) { return null; } }
  function yaz(v) { try { localStorage.setItem(ANAHTAR, v); } catch (e) {} }
  var gpc = navigator.globalPrivacyControl === true;

  function yukle() {
    if (window.__gaOnayYuklendi) return;
    window.__gaOnayYuklendi = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
    var g = document.createElement('script');
    g.async = true;
    g.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(ID);
    document.head.appendChild(g);
    window.gtag('js', new Date());
    window.gtag('config', ID, { allow_google_signals: false, allow_ad_personalization_signals: false });
  }

  function yukleCerezsiz() {
    if (window.__gaOnayYuklendi) return;
    window.__gaOnayYuklendi = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
    var g = document.createElement('script');
    g.async = true;
    g.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(ID);
    document.head.appendChild(g);
    var rid = String(Math.floor(Math.random() * 2147483647)) + '.' + String(Math.floor(Date.now() / 1000));
    window.gtag('js', new Date());
    window.gtag('config', ID, { client_storage: 'none', client_id: rid, allow_google_signals: false, allow_ad_personalization_signals: false });
  }

  var METIN = {
    tr: ['Ziyaretleri çerez yazmadan, kimliksiz sayıyoruz. Ziyaretlerinizi daha doğru ölçebilmemiz için Google Analytics çerezlerine izin verebilirsiniz. Reklam için kullanılmaz.', 'Kabul et', 'Reddet', 'Gizlilik'],
    en: ['We count visits without cookies or identifiers. You can allow Google Analytics cookies so we can measure visits more accurately. Not used for ads.', 'Accept', 'Decline', 'Privacy'],
    de: ['Wir möchten Google-Analytics-Cookies verwenden, um Besuche zu zählen. Keine Werbung.', 'Akzeptieren', 'Ablehnen', 'Datenschutz'],
    es: ['Queremos usar cookies de Google Analytics para contar visitas. No se usan para anuncios.', 'Aceptar', 'Rechazar', 'Privacidad'],
    fr: ['Nous souhaitons utiliser des cookies Google Analytics pour compter les visites. Pas de publicité.', 'Accepter', 'Refuser', 'Confidentialité'],
    it: ['Vorremmo usare i cookie di Google Analytics per contare le visite. Non per la pubblicità.', 'Accetta', 'Rifiuta', 'Privacy'],
    pt: ['Queremos usar cookies do Google Analytics para contar visitas. Não são usados para anúncios.', 'Aceitar', 'Recusar', 'Privacidade'],
    ru: ['Мы хотим использовать файлы cookie Google Analytics для подсчёта посещений. Не для рекламы.', 'Принять', 'Отклонить', 'Конфиденциальность'],
    ar: ['نود استخدام ملفات تعريف الارتباط من Google Analytics لعدّ الزيارات فقط، وليس للإعلانات.', 'قبول', 'رفض', 'الخصوصية']
  };

  function serit() {
    if (document.getElementById('ga-onay')) return;
    var dil = (document.documentElement.lang || 'en').slice(0, 2).toLowerCase();
    var m = METIN[dil] || METIN.en;
    var k = document.createElement('div');
    k.id = 'ga-onay';
    k.setAttribute('role', 'region');
    k.setAttribute('aria-label', 'Çerez / cookie');
    k.style.cssText = 'position:fixed;left:12px;right:12px;bottom:12px;z-index:2147483000;max-width:640px;margin:0 auto;' +
      'background:#1f2328;color:#fff;border-radius:12px;padding:12px 14px;font:14px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;' +
      'box-shadow:0 6px 24px rgba(0,0,0,.25);display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center';
    var p = document.createElement('span');
    p.style.cssText = 'flex:1 1 260px';
    p.textContent = m[0] + ' ';
    if (GIZLILIK) {
      var a = document.createElement('a');
      a.href = GIZLILIK; a.textContent = m[3];
      a.style.cssText = 'color:#9ecbff;text-decoration:underline';
      p.appendChild(a);
    }
    function dugme(yazi, ana) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = yazi;
      b.style.cssText = 'border:0;border-radius:8px;padding:8px 14px;font:inherit;cursor:pointer;' +
        (ana ? 'background:#fff;color:#1f2328;font-weight:600' : 'background:transparent;color:#fff;border:1px solid #6e7681');
      return b;
    }
    var ret = dugme(m[2], false), kabul = dugme(m[1], true);
    ret.onclick = function () { yaz('ret'); k.remove(); };
    kabul.onclick = function () { yaz('kabul'); k.remove(); yukle(); };
    k.appendChild(p); k.appendChild(ret); k.appendChild(kabul);
    document.body.appendChild(k);
  }

  window.gaOnayDegistir = function () {
    try { localStorage.removeItem(ANAHTAR); } catch (e) {}
    if (window.__gaOnayYuklendi) { location.reload(); return; }
    serit();
  };
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest && e.target.closest('[data-ga-tercih]');
    if (t) { e.preventDefault(); window.gaOnayDegistir(); }
  });

  if (gpc) return;
  var d = oku();
  if (d === 'kabul') { yukle(); return; }
  if (d === 'ret') return;
  yukleCerezsiz();
  if (document.body) serit(); else document.addEventListener('DOMContentLoaded', serit);
})();

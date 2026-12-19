/* Yılbaşı teması (19 Ara 2026 – 7 Oca 2027). Tek dosya, kendi kendine kapanır.
   Ekler: üstte ışık zinciri, hafif kar, birkaç saniye görünen "Mutlu yıllar" rozeti.
   Sayfaya dokunmaz: hepsi pointer-events:none katmanlar (rozet hariç). Bitiş tarihinden sonra hiçbir şey yapmaz.
   Kaldırmak: <script src="/yilbasi.js"> etiketini silmek ya da bu dosyayı boşaltmak yeter. */
(function () {
  'use strict';
  var BITIS = new Date(2027, 0, 8, 0, 0, 0); // 8 Ocak 00:00 yerel saat
  var simdi = new Date();
  if (simdi >= BITIS || window.__yilbasi) return;
  window.__yilbasi = true;
  var d = document;
  // data-haric="/g/,/odeme": bu yollarla başlayan sayfalarda tema çalışmaz (ör. işlem ve hediye açma ekranları).
  var etiket = d.currentScript || d.querySelector('script[src*="yilbasi.js"]');
  var haric = ((etiket && etiket.getAttribute('data-haric')) || '').split(',');
  for (var h = 0; h < haric.length; h++) { var y = haric[h].trim(); if (y && location.pathname.indexOf(y) === 0) return; }
  var az = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var ANAHTAR = 'yilbasi_kapali';
  function kapaliMi() { try { return sessionStorage.getItem(ANAHTAR) === '1'; } catch (e) { return false; } }
  function kapat() { try { sessionStorage.setItem(ANAHTAR, '1'); } catch (e) {} }

  var dil = ((d.documentElement.getAttribute('lang') || 'tr') + '').toLowerCase().slice(0, 2);
  var YAZI = {
    tr: 'Mutlu yıllar!', en: 'Happy New Year!', de: 'Frohes neues Jahr!', es: '¡Feliz Año Nuevo!',
    fr: 'Bonne année !', it: 'Buon anno!', pt: 'Feliz Ano Novo!', ru: 'С Новым годом!',
    ar: 'سنة سعيدة!', zh: '新年快乐！', hi: 'नया साल मुबारक!', bn: 'শুভ নববর্ষ!', ur: 'نیا سال مبارک!',
    el: 'Καλή χρονιά!', ja: 'あけましておめでとう！', ko: '새해 복 많이 받으세요!', nl: 'Gelukkig nieuwjaar!',
    pl: 'Szczęśliwego Nowego Roku!', id: 'Selamat Tahun Baru!', fa: 'سال نو مبارک!'
  };
  var KAPAT = { tr: 'Kapat', de: 'Schließen', es: 'Cerrar', fr: 'Fermer', it: 'Chiudi', pt: 'Fechar', ru: 'Закрыть', ar: 'إغلاق' };
  var metin = (YAZI[dil] || YAZI.en) + ' ' + (simdi.getMonth() === 0 ? '2027' : '2027 ✨');

  var css = '' +
    '.yb-zincir{position:fixed;top:0;left:0;right:0;height:22px;z-index:2147483000;pointer-events:none;overflow:hidden}' +
    '.yb-zincir svg{display:block;width:100%;height:22px}' +
    '.yb-amp{animation:yb-yan 2.4s ease-in-out infinite}' +
    '.yb-amp:nth-child(3n){animation-delay:.8s}.yb-amp:nth-child(3n+1){animation-delay:1.6s}' +
    '@keyframes yb-yan{0%,100%{opacity:1}50%{opacity:.45}}' +
    '.yb-kar{position:fixed;inset:0;width:100%;height:100%;z-index:2147482999;pointer-events:none}' +
    '.yb-rozet{position:fixed;bottom:24px;left:24px;transform:translateY(8px);z-index:2147483001;display:flex;align-items:center;gap:8px;' +
    'padding:7px 8px 7px 14px;border-radius:999px;background:#b3123a;color:#fff;font:600 14px/1.2 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;' +
    'box-shadow:0 6px 20px rgba(120,10,40,.28);opacity:0;transition:opacity .4s,transform .4s;max-width:calc(100vw - 24px)}' +
    '.yb-rozet.yb-acik{opacity:1;transform:none}' +
    '@media (max-width:640px){.yb-rozet{bottom:auto;top:84px;left:12px}}' +
    '.yb-rozet button{all:unset;cursor:pointer;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;background:rgba(255,255,255,.18);font-size:14px;line-height:1}' +
    '.yb-rozet button:focus-visible{outline:2px solid #fff;outline-offset:2px}' +
    '@media print{.yb-zincir,.yb-kar,.yb-rozet{display:none!important}}' +
    (az ? '.yb-amp{animation:none}' : '');

  function zincir() {
    var g = Math.max(320, window.innerWidth), n = Math.ceil(g / 46), renk = ['#e63946', '#f4c430', '#2a9d8f', '#4cc9f0', '#f77f00'];
    var s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + g + ' 22" preserveAspectRatio="none" aria-hidden="true">';
    var yol = 'M0 3';
    for (var i = 0; i < n; i++) { var x = i * 46; yol += ' Q' + (x + 23) + ' 11 ' + (x + 46) + ' 3'; }
    s += '<path d="' + yol + '" fill="none" stroke="#3b3b3b" stroke-opacity=".55" stroke-width="1.4"/>';
    for (var j = 0; j < n; j++) {
      var cx = j * 46 + 23, r = renk[j % renk.length];
      s += '<g class="yb-amp"><rect x="' + (cx - 2.5) + '" y="6" width="5" height="3" rx="1" fill="#555"/>' +
        '<ellipse cx="' + cx + '" cy="13.5" rx="4" ry="5.5" fill="' + r + '"/>' +
        '<ellipse cx="' + (cx - 1.3) + '" cy="11.5" rx="1.2" ry="1.8" fill="#fff" fill-opacity=".6"/></g>';
    }
    return s + '</svg>';
  }

  function kar() {
    if (az) return null;
    var c = d.createElement('canvas'); c.className = 'yb-kar'; c.setAttribute('aria-hidden', 'true');
    var ctx = c.getContext('2d'); if (!ctx) return null;
    var dpr = Math.min(window.devicePixelRatio || 1, 2), W = 0, H = 0, tanes = [], calisiyor = true, son = 0;
    function boyut() {
      W = window.innerWidth; H = window.innerHeight;
      c.width = W * dpr; c.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var hedef = Math.min(70, Math.round(W * H / 22000));
      while (tanes.length < hedef) tanes.push(yeni(true));
      tanes.length = hedef;
    }
    function yeni(ilk) {
      return { x: Math.random() * W, y: ilk ? Math.random() * H : -8, r: 1.4 + Math.random() * 2.6,
        v: 0.35 + Math.random() * 0.8, s: Math.random() * 6.28, a: 0.55 + Math.random() * 0.4 };
    }
    function ciz(t) {
      if (!calisiyor) return;
      var dt = son ? Math.min(50, t - son) / 16.7 : 1; son = t;
      ctx.clearRect(0, 0, W, H);
      for (var i = 0; i < tanes.length; i++) {
        var p = tanes[i];
        p.y += p.v * dt; p.s += 0.012 * dt; p.x += Math.sin(p.s) * 0.35 * dt;
        if (p.y > H + 8 || p.x < -10 || p.x > W + 10) { tanes[i] = yeni(false); continue; }
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.283);
        ctx.fillStyle = 'rgba(255,255,255,' + p.a + ')'; ctx.fill();
        ctx.lineWidth = 0.8; ctx.strokeStyle = 'rgba(120,160,205,' + (p.a * 0.55) + ')'; ctx.stroke();
      }
      requestAnimationFrame(ciz);
    }
    boyut();
    window.addEventListener('resize', boyut, { passive: true });
    d.addEventListener('visibilitychange', function () {
      if (d.hidden) { calisiyor = false; } else if (c.isConnected && !calisiyor) { calisiyor = true; son = 0; requestAnimationFrame(ciz); }
    });
    c.durdur = function () { calisiyor = false; c.remove(); };
    requestAnimationFrame(ciz);
    return c;
  }

  function basla() {
    if (!d.body) return;
    var st = d.createElement('style'); st.textContent = css; d.head.appendChild(st);
    var z = d.createElement('div'); z.className = 'yb-zincir'; z.innerHTML = zincir(); d.body.appendChild(z);
    if (kapaliMi()) return;
    var k = kar(); if (k) d.body.appendChild(k);
    try { if (sessionStorage.getItem('yilbasi_rozet') === '1') return; sessionStorage.setItem('yilbasi_rozet', '1'); } catch (e) {}
    var r = d.createElement('div'); r.className = 'yb-rozet'; r.setAttribute('role', 'status');
    if (dil === 'ar' || dil === 'ur' || dil === 'fa') r.dir = 'rtl';
    var sp = d.createElement('span'); sp.textContent = '🎄 ' + metin; r.appendChild(sp);
    var b = d.createElement('button'); b.type = 'button'; b.textContent = '×';
    b.setAttribute('aria-label', KAPAT[dil] || 'Close');
    b.addEventListener('click', function () { kapat(); r.remove(); if (k && k.durdur) k.durdur(); });
    r.appendChild(b); d.body.appendChild(r);
    setTimeout(function () { r.classList.add('yb-acik'); }, 900);
    setTimeout(function () { r.classList.remove('yb-acik'); setTimeout(function () { r.remove(); }, 500); }, 9000);
  }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', basla); else basla();
})();

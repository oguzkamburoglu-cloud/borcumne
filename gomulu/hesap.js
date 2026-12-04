/* BorcumNe · borç bitiş hesaplayıcısı
   Tarayıcıda çalışır; girilen rakamlar hiçbir yere gönderilmez, kaydedilmez.
   Model: her ay kalan borca aylık faiz (isteğe bağlı %15 KKDF + %15 BSMV) işler,
   ardından sabit aylık ödeme düşülür. Gerçek ekstre hesabı gün sayısına ve
   bankanın uygulamasına göre küçük farklar gösterebilir. */
(function () {
  "use strict";
  var AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
               "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
  var VERGI = 0.30;          // KKDF %15 + BSMV %15, faiz tutarı üzerinden
  var SINIR_AY = 600;        // 50 yıl: bunun ötesi "bitmiyor" sayılır

  function sayi(metin) {
    var s = String(metin || "").replace(/[\s₺TL%]/gi, "");
    if (s.indexOf(",") >= 0) s = s.replace(/\./g, "").replace(",", ".");
    else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "");
    var n = parseFloat(s);
    return isFinite(n) && n >= 0 ? n : NaN;
  }
  function tl(n) {
    return Math.round(n).toLocaleString("tr-TR") + " TL";
  }
  function sure(ay) {
    var y = Math.floor(ay / 12), a = ay % 12;
    if (!y) return ay + " ay";
    return y + " yıl" + (a ? " " + a + " ay" : "");
  }
  function bitisAyi(ay) {
    var d = new Date();
    d.setDate(1);
    d.setMonth(d.getMonth() + ay);
    return AYLAR[d.getMonth()] + " " + d.getFullYear();
  }

  /* Saf hesap: test edilebilsin diye DOM'dan ayrı. */
  function hesapla(borc, aylikFaizYuzde, odeme, vergili) {
    var r = aylikFaizYuzde / 100 * (vergili ? 1 + VERGI : 1);
    var kalan = borc, ay = 0, faizToplam = 0, odenen = 0;
    if (!(borc > 0) || !(odeme > 0)) return null;
    if (odeme <= borc * r) return { bitmez: true, ilkFaiz: borc * r };
    while (kalan > 0.005 && ay < SINIR_AY) {
      var faiz = kalan * r;
      var bu = Math.min(odeme, kalan + faiz);
      faizToplam += faiz;
      odenen += bu;
      kalan = kalan + faiz - bu;
      ay++;
    }
    if (ay >= SINIR_AY && kalan > 0.005) return { bitmez: true, ilkFaiz: borc * r };
    return { ay: ay, faiz: faizToplam, odenen: odenen };
  }
  window.BorcumNeHesap = { hesapla: hesapla, sayi: sayi };

  function kur(kok) {
    var g = function (ad) { return kok.querySelector('[data-bn="' + ad + '"]'); };
    var alanlar = ["borc", "faiz", "odeme"].map(g);
    var vergi = g("vergi");
    function guncelle() {
      var borc = sayi(alanlar[0].value), faiz = sayi(alanlar[1].value), odeme = sayi(alanlar[2].value);
      var s = g("sonuc"), k = g("kiyas");
      if (!(borc > 0) || !(odeme > 0) || isNaN(faiz)) {
        s.innerHTML = '<p class="bn-uyari">Borç, faiz ve aylık ödeme alanlarını doldurun.</p>';
        k.textContent = ""; olc(); return;
      }
      var v = hesapla(borc, faiz, odeme, vergi.checked);
      if (v.bitmez) {
        s.innerHTML = '<p class="bn-kirmizi"><b>Bu ödemeyle borç bitmiyor.</b> İlk ayın faizi ' +
          (vergi.checked ? "ve vergisi " : "") + "yaklaşık " + tl(v.ilkFaiz) +
          "; ödeme bunun altında kaldığı için borç her ay büyür.</p>";
        k.textContent = ""; olc(); return;
      }
      s.innerHTML =
        '<div class="bn-kutu"><span>Borç biter</span><b>' + sure(v.ay) + '</b><small>' + bitisAyi(v.ay) + ' civarı</small></div>' +
        '<div class="bn-kutu"><span>Toplam faiz' + (vergi.checked ? " + vergi" : "") + '</span><b>' + tl(v.faiz) + '</b><small>Toplam ödeme ' + tl(v.odenen) + '</small></div>';
      var fazla = Math.max(100, Math.ceil(odeme * 0.2 / 100) * 100);
      var w = hesapla(borc, faiz, odeme + fazla, vergi.checked);
      if (w && !w.bitmez && w.ay < v.ay) {
        k.innerHTML = "Ayda <b>" + tl(fazla) + "</b> fazla öderseniz borç <b>" + sure(v.ay - w.ay) +
          "</b> erken biter, <b>" + tl(v.faiz - w.faiz) + "</b> daha az faiz ödersiniz.";
      } else k.textContent = "";
      olc();
    }
    function olc() {
      if (window.parent === window) return;
      try { window.parent.postMessage({ borcumneYukseklik: document.documentElement.scrollHeight }, "*"); } catch (e) {}
    }
    alanlar.concat([vergi]).forEach(function (el) {
      el.addEventListener("input", guncelle);
      el.addEventListener("change", guncelle);
    });
    window.addEventListener("resize", olc);
    guncelle();
  }
  function basla() {
    var kokler = document.querySelectorAll("[data-bn-hesap]");
    for (var i = 0; i < kokler.length; i++) kur(kokler[i]);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", basla);
  else basla();
})();

#!/usr/bin/env python3
"""BorcumNe · Günlük veriler sayfasını TCMB'nin resmi yayınlarından üretir.

Kaynaklar (hepsi TCMB, ücretsiz, anahtar istemez):
  1. Gösterge niteliğindeki döviz kurları  : https://www.tcmb.gov.tr/kurlar/today.xml
     (geçmiş günler: /kurlar/YYYYAA/GGAAYYYY.xml)
  2. Politika faizi (1 hafta vadeli repo)  : TCMB "1 Hafta Repo" sayfası
  3. Gecelik (O/N) borç alma / borç verme  : TCMB "Faiz Oranları (%) Gecelik" sayfası
  4. Kredi kartı azami faiz oranları       : TCMB "Kredi Kartı İşlemlerinde Uygulanacak
                                              Azami Faiz Oranları" sayfası

Kullanım:
  python3 gunluk_veriler.py --site <gh-pages klasörü>
  python3 gunluk_veriler.py --site <klasör> --fixtures <klasör>   (çevrimdışı deneme)

Sayfa yalnız HTML + satır içi SVG'dir; JavaScript, çerez veya dış istek yoktur.
Bir kaynak okunamazsa son başarılı değer, kendi tarihiyle birlikte gösterilmeye devam eder.
Veriler değişmediyse dosyalar yeniden yazılmaz (gereksiz commit olmaz).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Istanbul")
UA = "Mozilla/5.0 (compatible; BorcumNe-gunluk-veriler/1.0; +https://borcumne.com.tr/gunluk-veriler/)"

TCMB = "https://www.tcmb.gov.tr"
URL_KUR_BUGUN = TCMB + "/kurlar/today.xml"
URL_KUR_ARSIV = TCMB + "/kurlar/{y}{m}/{d}{m}{y}.xml"
URL_KUR_SAYFA = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Doviz+Kurlari/Gosterge+Niteligindeki+Merkez+Bankasi+Kurlari"
URL_REPO = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/1+Hafta+Repo"
URL_ON = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/faiz-oranlari"
URL_KART = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Bankacilik+Verileri/Kredi_Karti_Islemlerinde_Uygulanacak_Azami_Faiz_Oranlari"

ANA_KURLAR = ["USD", "EUR", "GBP", "CHF"]
TR_ADLAR = {
    "USD": "ABD doları", "AUD": "Avustralya doları", "DKK": "Danimarka kronu", "EUR": "Euro",
    "GBP": "İngiliz sterlini", "CHF": "İsviçre frangı", "SEK": "İsveç kronu", "CAD": "Kanada doları",
    "KWD": "Kuveyt dinarı", "NOK": "Norveç kronu", "SAR": "Suudi Arabistan riyali", "JPY": "Japon yeni",
    "RON": "Rumen leyi", "RUB": "Rus rublesi", "CNY": "Çin yuanı", "PKR": "Pakistan rupisi",
    "QAR": "Katar riyali", "KRW": "Güney Kore wonu", "AZN": "Azerbaycan manatı",
    "AED": "BAE dirhemi", "KZT": "Kazakistan tengesi", "BGN": "Bulgar levası", "IRR": "İran riyali",
}


def tr_ad(kod: str, isim: str) -> str:
    if kod in TR_ADLAR:
        return TR_ADLAR[kod]
    k = isim.strip().replace("I", "ı").replace("İ", "i").lower()
    return k[:1].replace("i", "İ").upper() + k[1:]


KUR_ADI = {"USD": "ABD doları", "EUR": "Euro", "GBP": "İngiliz sterlini", "CHF": "İsviçre frangı"}
GECMIS_GUN = 90          # kaç iş günü kur geçmişi saklanır
GRAFIK_GUN = 30          # mini grafikte kaç iş günü gösterilir
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


# ----------------------------------------------------------------- okuma
class Kaynak:
    """Canlı ağdan ya da --fixtures klasöründen okur."""

    def __init__(self, fixtures: Path | None):
        self.fixtures = fixtures

    def al(self, url: str) -> str:
        if self.fixtures:
            ad = re.sub(r"[^A-Za-z0-9]+", "_", url.split("tcmb.gov.tr")[-1]).strip("_")
            p = self.fixtures / ad
            if not p.exists():
                raise FileNotFoundError(ad)
            return p.read_text(encoding="utf-8")
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", errors="replace")


def sayi(s: str | None) -> float | None:
    if s is None:
        return None
    s = s.strip()
    if not s or s == "-":
        return None
    return float(s.replace(",", "."))


def kur_xml_coz(metin: str) -> dict:
    kok = ET.fromstring(metin.encode("utf-8"))
    tarih = dt.datetime.strptime(kok.attrib["Tarih"], "%d.%m.%Y").date()
    kurlar = []
    for c in kok.findall("Currency"):
        kod = c.attrib.get("Kod") or c.attrib.get("CurrencyCode")
        kurlar.append({
            "kod": kod,
            "isim": (c.findtext("Isim") or "").strip(),
            "birim": int((c.findtext("Unit") or "1").strip() or 1),
            "doviz_alis": sayi(c.findtext("ForexBuying")),
            "doviz_satis": sayi(c.findtext("ForexSelling")),
            "efektif_alis": sayi(c.findtext("BanknoteBuying")),
            "efektif_satis": sayi(c.findtext("BanknoteSelling")),
        })
    return {"tarih": tarih.isoformat(), "bulten": kok.attrib.get("Bulten_No", ""), "kurlar": kurlar}


def duz_metin(h: str) -> str:
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h).replace("\xa0", " "))


def repo_coz(h: str) -> list[list]:
    """[[tarih ISO, oran], ...] eskiden yeniye."""
    t = duz_metin(h)
    satir = []
    for d, _alma, verme in re.findall(r"(\d\d\.\d\d\.\d{4})\s+(-|\d+[.,]\d+)\s+(\d+[.,]\d+)", t):
        satir.append([dt.datetime.strptime(d, "%d.%m.%Y").date().isoformat(), sayi(verme)])
    satir.sort()
    if not satir:
        raise ValueError("1 hafta repo tablosu bulunamadı")
    return satir


def on_coz(h: str) -> list[list]:
    """[[tarih ISO, borç alma, borç verme], ...] eskiden yeniye. Tarih GG.AA.YY biçiminde."""
    t = duz_metin(h)
    satir = []
    for d, alma, verme in re.findall(r"(\d\d\.\d\d\.\d\d(?:\d\d)?)\s+(\d+[.,]\d+)\s+(\d+[.,]\d+)", t):
        bic = "%d.%m.%Y" if len(d) == 10 else "%d.%m.%y"
        satir.append([dt.datetime.strptime(d, bic).date().isoformat(), sayi(alma), sayi(verme)])
    satir.sort()
    if not satir:
        raise ValueError("gecelik faiz tablosu bulunamadı")
    return satir


KART_ALANLARI = ["referans", "akdi_1", "gecikme_1", "akdi_2", "gecikme_2", "akdi_3", "gecikme_3",
                 "nakit_akdi", "nakit_gecikme", "yp_akdi", "yp_gecikme"]


def kart_coz(h: str) -> list[dict]:
    """Her geçerlilik tarihi için 11 oran; yeniden eskiye değil, eskiden yeniye döner."""
    t = duz_metin(h)
    satir = []
    for d, nums in re.findall(r"(\d{1,2}/\d{1,2}/20\d\d)((?:\s+\d+,\d+){11})", t):
        g, a, y = (int(x) for x in d.split("/"))
        degerler = [sayi(x) for x in nums.split()]
        satir.append({"gecerlilik": dt.date(y, a, g).isoformat(), **dict(zip(KART_ALANLARI, degerler))})
    satir.sort(key=lambda r: r["gecerlilik"])
    if not satir:
        raise ValueError("kredi kartı azami faiz tablosu bulunamadı")
    # Kademe sınırları tablonun başlığından okunur; değişirse fark edilsin diye kaydedilir.
    m = re.search(r"([\d.]+)\s*TL altında\s+([\d.]+)\s*-\s*([\d.]+)\s*TL arasında\s+([\d.]+)\s*TL üzerinde", t)
    kademeler = [m.group(1), m.group(2) + "–" + m.group(3), m.group(4)] if m else None
    return satir, kademeler


# ----------------------------------------------------------------- veri
def veri_oku(p: Path) -> dict:
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def guncelle(veri: dict, kaynak: Kaynak, bugun: dt.date, log) -> tuple[dict, list[str]]:
    hatalar: list[str] = []
    veri.setdefault("kur_gecmisi", {})      # tarih -> {kod: [alış, satış]}
    durum = veri.setdefault("kaynak_durumu", {})   # yalnız okunamayan kaynaklar: {anahtar: {"hata_basladi": tarih}}

    def ok(anahtar):
        durum.pop(anahtar, None)

    def hata(anahtar, mesaj):
        hatalar.append(mesaj)
        durum.setdefault(anahtar, {"hata_basladi": bugun.isoformat()})

    # 1) Bugünkü kur bülteni
    try:
        b = kur_xml_coz(kaynak.al(URL_KUR_BUGUN))
        veri["kur_bulteni"] = b
        veri["kur_gecmisi"][b["tarih"]] = {k["kod"]: [k["doviz_alis"], k["doviz_satis"]]
                                           for k in b["kurlar"] if k["kod"] in ANA_KURLAR}
        ok("kur")
        log(f"kur: {b['tarih']} bülten {b['bulten']}")
    except Exception as e:  # noqa: BLE001
        hata("kur", f"kur: {e}")

    # 2) Geçmiş eksikse arşivden tamamla (ilk çalıştırmada ~45 gün)
    if len(veri["kur_gecmisi"]) < GRAFIK_GUN:
        for i in range(1, 46):
            g = bugun - dt.timedelta(days=i)
            if g.weekday() >= 5 or g.isoformat() in veri["kur_gecmisi"]:
                continue
            url = URL_KUR_ARSIV.format(y=g.year, m=f"{g.month:02d}", d=f"{g.day:02d}")
            try:
                b = kur_xml_coz(kaynak.al(url))
                veri["kur_gecmisi"][b["tarih"]] = {k["kod"]: [k["doviz_alis"], k["doviz_satis"]]
                                                   for k in b["kurlar"] if k["kod"] in ANA_KURLAR}
            except Exception:  # noqa: BLE001  (tatil günleri 404 döner)
                pass
        log(f"kur geçmişi: {len(veri['kur_gecmisi'])} gün")
    for eski in sorted(veri["kur_gecmisi"])[:-GECMIS_GUN]:
        del veri["kur_gecmisi"][eski]

    # 3) Politika faizi
    try:
        veri["politika_faizi"] = repo_coz(kaynak.al(URL_REPO))
        ok("repo")
        log(f"politika faizi: {veri['politika_faizi'][-1]}")
    except Exception as e:  # noqa: BLE001
        hata("repo", f"politika faizi: {e}")

    # 4) Gecelik faizler
    try:
        veri["gecelik"] = on_coz(kaynak.al(URL_ON))[-40:]
        ok("gecelik")
        log(f"gecelik: {veri['gecelik'][-1]}")
    except Exception as e:  # noqa: BLE001
        hata("gecelik", f"gecelik: {e}")

    # 5) Kredi kartı azami faiz oranları
    try:
        satir, kademeler = kart_coz(kaynak.al(URL_KART))
        veri["kart_azami"] = satir[-14:]
        if kademeler:
            veri["kart_kademeleri"] = kademeler
        ok("kart")
        log(f"kart azami: {satir[-1]['gecerlilik']} akdi {satir[-1]['akdi_1']}")
    except Exception as e:  # noqa: BLE001
        hata("kart", f"kart azami: {e}")

    return veri, hatalar


# ----------------------------------------------------------------- biçim
def tl(x: float | None, basamak: int = 4) -> str:
    if x is None:
        return "–"
    if basamak == 4 and abs(x) < 1:
        basamak = 5   # RUB, KRW gibi küçük kurlarda TCMB 5 basamak yayımlar
    s = f"{x:,.{basamak}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def yuzde(x: float | None) -> str:
    return "–" if x is None else "%" + tl(x, 2)


def tarih_uzun(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}"


def e(s: str) -> str:
    return html.escape(s, quote=True)


def mini_grafik(degerler: list[float], kod: str) -> str:
    if len(degerler) < 2:
        return ""
    w, h, p = 240, 56, 4
    lo, hi = min(degerler), max(degerler)
    aral = (hi - lo) or 1
    pts = []
    for i, v in enumerate(degerler):
        x = p + (w - 2 * p) * i / (len(degerler) - 1)
        y = h - p - (h - 2 * p) * (v - lo) / aral
        pts.append(f"{x:.1f},{y:.1f}")
    alan = f"M{pts[0]} L" + " L".join(pts[1:]) + f" L{w - p},{h} L{p},{h} Z"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" role="img" aria-label="{e(KUR_ADI[kod])} son '
            f'{len(degerler)} iş günü döviz satış kuru" xmlns="http://www.w3.org/2000/svg">'
            f'<path d="{alan}" fill="#E9B44C" fill-opacity=".14"/>'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#B9852A" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{pts[-1].split(",")[0]}" cy="{pts[-1].split(",")[1]}" r="3.5" fill="#13203F"/></svg>')


def faiz_grafigi(seri: list[list], bugun: dt.date) -> str:
    """Politika faizinin son ~3 yılını basamaklı çizgiyle gösterir."""
    bas = dt.date(bugun.year - 3, 1, 1)
    once = [r for r in seri if dt.date.fromisoformat(r[0]) <= bas]
    noktalar = ([[bas.isoformat(), once[-1][1]]] if once else []) + \
        [r for r in seri if dt.date.fromisoformat(r[0]) > bas]
    if len(noktalar) < 2:
        return ""
    W, H, L, R, T, B = 640, 300, 50, 16, 24, 38
    x0, x1 = bas.toordinal(), bugun.toordinal()
    vmax = max(r[1] for r in noktalar)
    ust = (int(vmax / 10) + 1) * 10

    def X(iso):
        return L + (W - L - R) * (dt.date.fromisoformat(iso).toordinal() - x0) / (x1 - x0)

    def Y(v):
        return T + (H - T - B) * (1 - v / ust)

    d = f"M{X(noktalar[0][0]):.1f},{Y(noktalar[0][1]):.1f}"
    for onc, r in zip(noktalar, noktalar[1:]):
        d += f" H{X(r[0]):.1f} V{Y(r[1]):.1f}"
    d += f" H{X(bugun.isoformat()):.1f}"
    parca = []
    for v in range(0, ust + 1, 10):
        parca.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#E6DFCF"/>'
                     f'<text x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="15" fill="#55607A">%{v}</text>')
    for yil in range(bas.year, bugun.year + 1):
        xx = X(dt.date(yil, 1, 1).isoformat())
        parca.append(f'<text x="{xx + 4:.1f}" y="{H - 12}" font-size="15" fill="#55607A">{yil}</text>'
                     f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{T}" y2="{H - B}" stroke="#E6DFCF" stroke-dasharray="3 4"/>')
    son = noktalar[-1]
    parca.append(f'<path d="{d}" fill="none" stroke="#B9852A" stroke-width="3" stroke-linejoin="round"/>')
    parca.append(f'<circle cx="{X(bugun.isoformat()):.1f}" cy="{Y(son[1]):.1f}" r="5" fill="#13203F"/>')
    parca.append(f'<text x="{X(bugun.isoformat()) - 8:.1f}" y="{Y(son[1]) - 12:.1f}" text-anchor="end" '
                 f'font-size="18" font-weight="600" fill="#13203F">{yuzde(son[1])}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="TCMB politika faizi, {bas.year} başından bugüne" '
            f'xmlns="http://www.w3.org/2000/svg">{"".join(parca)}</svg>')


# ----------------------------------------------------------------- sayfa
CSS = """
.gv-wrap{max-width:980px;margin:0 auto;padding:56px 24px 20px}
.gv-sec{margin:0 0 64px}
.gv-sec h2{font-size:31px;color:var(--paper-ink);margin:0 0 8px}
.gv-sec .gv-alt{color:var(--paper-muted);margin:0 0 26px;font-size:16.5px;max-width:46em}
.gv-kartlar{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.gv-kart{background:#fff;border:1px solid var(--paper-hair);border-radius:20px;padding:20px 20px 14px;box-shadow:0 30px 60px -44px rgba(19,32,63,.35)}
.gv-kart .k{font:600 12.5px/1 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--gold-deep)}
.gv-kart .n{font-size:14px;color:var(--paper-muted);margin:4px 0 10px}
.gv-kart .v{font:600 30px/1.1 var(--serif);color:var(--paper-ink)}
.gv-kart .d{font-size:14px;margin:6px 0 10px;color:var(--paper-muted)}
.gv-kart .d b.up{color:#A33A2B}.gv-kart .d b.dn{color:#2C7A52}
.gv-kart .spark{width:100%;height:auto}
.gv-kart .alis{font-size:13px;color:var(--paper-muted);margin-top:8px}
.gv-oranlar{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:22px}
.gv-oran{background:#0B1736;color:var(--text);border-radius:20px;padding:22px 22px 18px}
.gv-oran .k{font-size:14px;color:var(--muted)}
.gv-oran .v{font:600 38px/1.1 var(--serif);color:var(--gold);margin:6px 0 6px}
.gv-oran .t{font-size:13.5px;color:var(--faint)}
.gv-tablo{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--paper-hair);border-radius:18px;overflow:hidden;font-size:15.5px}
.gv-tablo th,.gv-tablo td{padding:11px 14px;text-align:right;border-bottom:1px solid var(--paper-hair);white-space:nowrap}
.gv-tablo th:first-child,.gv-tablo td:first-child{text-align:left;white-space:normal}
.gv-tablo thead th{background:#F2EDE1;font-size:13px;letter-spacing:.04em;color:var(--paper-muted);font-weight:600}
.gv-tablo tr:last-child td{border-bottom:0}
.gv-tablo td.ad span{display:block;font-size:13px;color:var(--paper-muted)}
.gv-tablo .onc{display:block;font-size:12.5px;color:var(--paper-muted)}
.gv-kaydir{overflow-x:auto;-webkit-overflow-scrolling:touch;border-radius:18px}
.gv-not{font-size:14px;color:var(--paper-muted);margin:14px 0 0}
.gv-kaynak{font-size:15px;color:var(--paper-muted)}
.gv-kaynak li{margin:0 0 8px}
.gv-uyari{background:#FFF6E3;border:1px solid #F0D9A6;border-radius:14px;padding:12px 16px;font-size:14.5px;margin:0 0 22px;color:#6B4A10}
@media (max-width:980px){.gv-kartlar{grid-template-columns:repeat(2,1fr)}}
@media (max-width:720px){.gv-kartlar{grid-template-columns:1fr}.gv-oranlar{grid-template-columns:1fr;gap:10px}.gv-oran{padding:16px 18px 14px}.gv-oran .v{font-size:30px;margin:2px 0}.gv-tablo{font-size:14.5px}.gv-tablo th,.gv-tablo td{padding:10px 10px}.gv-tablo thead th{white-space:normal}.gv-wrap{padding:40px 18px 10px}.gv-sec h2{font-size:26px}.gv-kart .v{font-size:27px}}
"""

NAV = ('<nav class="links" aria-label="Site"><a href="/#ozellikler">Özellikler</a>'
       '<a href="/rehber/" class="keep">Rehber</a><a href="/gunluk-veriler/" aria-current="page">Günlük veriler</a>'
       '<a href="/#paketler">Paketler</a><a href="/destek/">Destek</a><a class="cta" href="/#indir">Yakında</a></nav>')


def sayfa(veri: dict, guncellendi: str) -> str:
    b = veri.get("kur_bulteni")
    gecmis = veri.get("kur_gecmisi", {})
    gunler = sorted(gecmis)
    simdi_gun = dt.datetime.now(TZ).date()
    # Grafikler son veri değişikliği gününe göre çizilir; veri değişmeyen günlerde sayfa da değişmez.
    bugun = dt.date.fromisoformat(veri["degisti"]) if veri.get("degisti") else simdi_gun
    parcalar = []

    # --- kur kartları
    if b:
        kartlar = []
        bk = {k["kod"]: k for k in b["kurlar"]}
        onceki_gunler = [g for g in gunler if g < b["tarih"]]
        onceki = gecmis.get(onceki_gunler[-1]) if onceki_gunler else None
        for kod in ANA_KURLAR:
            k = bk.get(kod)
            if not k:
                continue
            fark = ""
            if onceki and onceki.get(kod) and onceki[kod][1]:
                o = onceki[kod][1]
                yz = (k["doviz_satis"] - o) / o * 100
                sinif = "up" if yz > 0 else "dn" if yz < 0 else ""
                ok = "▲" if yz > 0 else "▼" if yz < 0 else "•"
                fark = (f'<p class="d"><b class="{sinif}">{ok} %{tl(abs(yz), 2)}</b> önceki bültene göre '
                        f'({tarih_uzun(onceki_gunler[-1])})</p>')
            seri = [gecmis[g][kod][1] for g in gunler[-GRAFIK_GUN:] if gecmis[g].get(kod) and gecmis[g][kod][1]]
            kartlar.append(
                f'<div class="gv-kart"><p class="k">{kod}/TRY</p><p class="n" style="margin-top:6px">{e(KUR_ADI[kod])}</p>'
                f'<p class="v">{tl(k["doviz_satis"])} <small style="font:500 15px var(--sans);color:var(--paper-muted)">TL</small></p>'
                f'{fark}{mini_grafik(seri, kod)}'
                f'<p class="alis">Döviz alış {tl(k["doviz_alis"])} · son {len(seri)} iş günü</p></div>')
        parcalar.append(
            '<section class="gv-sec" id="kurlar"><h2>Döviz kurları</h2>'
            f'<p class="gv-alt">TCMB\'nin {tarih_uzun(b["tarih"])} tarihli gösterge niteliğindeki kurları '
            f'(bülten {e(b["bulten"])}). Büyük rakam döviz satış kurudur. TCMB bu kurları her iş günü saat 15.30 '
            'civarında yayımlar; bankaların ve döviz bürolarının uyguladığı kurlar farklıdır.</p>'
            f'<div class="gv-kartlar">{"".join(kartlar)}</div></section>')

    # --- faizler
    pf = veri.get("politika_faizi")
    on = veri.get("gecelik")
    if pf:
        son = pf[-1]
        degisim = ""
        if len(pf) > 1:
            fark = son[1] - pf[-2][1]
            yon = "indirdi" if fark < 0 else "artırdı"
            degisim = (f'{tarih_uzun(son[0])} tarihinde %{tl(pf[-2][1], 2)} seviyesinden '
                       f'{yuzde(son[1])} seviyesine {yon} ({tl(abs(fark), 2)} puan).')
        kutular = [f'<div class="gv-oran"><p class="k">Politika faizi (1 hafta vadeli repo)</p>'
                   f'<p class="v">{yuzde(son[1])}</p><p class="t">{tarih_uzun(son[0])} tarihinden beri</p></div>']
        if on:
            s = on[-1]
            kutular.append(f'<div class="gv-oran"><p class="k">Gecelik borç verme (üst bant)</p>'
                           f'<p class="v">{yuzde(s[2])}</p><p class="t">{tarih_uzun(s[0])} tarihinden beri</p></div>')
            kutular.append(f'<div class="gv-oran"><p class="k">Gecelik borç alma (alt bant)</p>'
                           f'<p class="v">{yuzde(s[1])}</p><p class="t">{tarih_uzun(s[0])} tarihinden beri</p></div>')
        grafik = faiz_grafigi(pf, bugun)
        parcalar.append(
            '<section class="gv-sec" id="faiz"><h2>TCMB faiz oranları</h2>'
            f'<p class="gv-alt">Politika faizi, TCMB\'nin para politikasında kullandığı ana orandır ve kredi, '
            f'mevduat ve kart faizlerinin yönünü etkiler. TCMB son olarak politika faizini {degisim}</p>'
            f'<div class="gv-oranlar">{"".join(kutular)}</div>'
            + (f'<figure class="viz" style="margin:0"><p class="vt">Politika faizi</p>'
               f'<p class="vh">{bugun.year - 3} başından bugüne, yıllık %</p>{grafik}'
               '<figcaption>Kaynak: TCMB, 1 hafta vadeli repo ihale faiz oranı. Basamaklar Para Politikası '
               'Kurulu kararlarının yürürlüğe girdiği tarihleri gösterir.</figcaption></figure>' if grafik else '')
            + '</section>')

    # --- kart azami faiz
    ka = veri.get("kart_azami")
    if ka:
        g, o = ka[-1], (ka[-2] if len(ka) > 1 else None)
        kad = veri.get("kart_kademeleri") or ["30.000", "30.000–180.000", "180.000"]

        def hucre(alan):
            v = g[alan]
            if o and o[alan] != v:
                return f'{yuzde(v)} <span class="onc">önce {yuzde(o[alan])}</span>'
            return yuzde(v)

        satirlar = [
            (f"{kad[0]} TL altı", "akdi_1", "gecikme_1"),
            (f"{kad[1]} TL", "akdi_2", "gecikme_2"),
            (f"{kad[2]} TL üstü", "akdi_3", "gecikme_3"),
            ("Nakit avans ve KMH", "nakit_akdi", "nakit_gecikme"),
        ]
        govde = "".join(f'<tr><td class="ad">{e(a)}</td><td>{hucre(x)}</td><td>{hucre(y)}</td></tr>'
                        for a, x, y in satirlar)
        onceki_not = (f' Küçük yazılan oranlar bir önceki dönemin ({tarih_uzun(o["gecerlilik"])}) '
                      'tavanlarıdır.' if o and any(o[k] != g[k] for k in KART_ALANLARI) else '')
        gec = dt.date.fromisoformat(g["gecerlilik"])
        parcalar.append(
            '<section class="gv-sec" id="kart"><h2>Kredi kartı azami faiz oranları</h2>'
            f'<p class="gv-alt">TCMB\'nin {tarih_uzun(g["gecerlilik"])} tarihinden itibaren geçerli tavanları '
            f'({AYLAR[gec.month - 1]} {gec.year}). Oranlar <strong>aylıktır</strong>; bankalar bu tavanların altında '
            f'kalmak zorundadır.{onceki_not}</p>'
            '<div class="gv-kaydir"><table class="gv-tablo"><thead><tr><th>Dönem borcu (TL)</th>'
            '<th>Azami akdi faiz</th><th>Azami gecikme faizi</th></tr></thead>'
            f'<tbody>{govde}</tbody></table></div>'
            f'<p class="gv-not">Referans oran: {yuzde(g["referans"])}. Kademeler dönem borcuna göredir; kurumsal '
            'kartlarda en üst kademe uygulanır. Kart faizinin nasıl işlediğini '
            '<a href="/rehber/kredi-karti-faizi-nasil-hesaplanir/">bu yazıda</a>, akdi ve gecikme faizi farkını '
            '<a href="/rehber/akdi-faiz-ve-gecikme-faizi/">şu yazıda</a> anlattık.</p></section>')

    # --- tüm kurlar tablosu
    if b:
        satir = []
        for k in b["kurlar"]:
            if k["kod"] == "XDR":
                continue
            birim = f' <span>{k["birim"]} birim</span>' if k["birim"] != 1 else ""
            satir.append(f'<tr><td class="ad"><b>{e(k["kod"])}</b> {e(tr_ad(k["kod"], k["isim"]))}{birim}</td>'
                         f'<td>{tl(k["doviz_alis"])}</td><td>{tl(k["doviz_satis"])}</td>'
                         f'<td>{tl(k["efektif_alis"])}</td><td>{tl(k["efektif_satis"])}</td></tr>')
        parcalar.append(
            '<section class="gv-sec" id="tum-kurlar"><h2>Tüm kurlar</h2>'
            f'<p class="gv-alt">{tarih_uzun(b["tarih"])} tarihli TCMB bülteninin tamamı, TL karşılığı.</p>'
            '<div class="gv-kaydir"><table class="gv-tablo"><thead><tr><th>Para birimi</th><th>Döviz alış</th>'
            '<th>Döviz satış</th><th>Efektif alış</th><th>Efektif satış</th></tr></thead>'
            f'<tbody>{"".join(satir)}</tbody></table></div></section>')

    # --- uyarı: eski veri
    uyari = ""
    durum = veri.get("kaynak_durumu", {})
    eski = []
    for anahtar, ad in [("kur", "döviz kurları"), ("repo", "politika faizi"), ("gecelik", "gecelik faizler"),
                        ("kart", "kart faiz tavanları")]:
        hb = durum.get(anahtar, {}).get("hata_basladi")
        if hb and (simdi_gun - dt.date.fromisoformat(hb)).days >= 3:
            eski.append(f"{ad} ({tarih_uzun(hb)} tarihinden beri)")
    if eski:
        uyari = ('<p class="gv-uyari">Şu veriler son birkaç gündür TCMB\'den okunamadı, son başarılı okuma '
                 'gösteriliyor: ' + ", ".join(eski) + '.</p>')

    kaynaklar = (
        '<section class="gv-sec" id="kaynak"><h2>Kaynaklar ve güncelleme</h2>'
        '<p class="gv-alt">Bu sayfa her iş günü TCMB\'nin yayınlarından otomatik olarak yeniden oluşturulur. '
        'Rakamları biz yazmıyoruz; TCMB\'nin yayımladığı değerleri aynen aktarıyoruz.</p><ul class="gv-kaynak">'
        f'<li>Döviz kurları: <a href="{URL_KUR_BUGUN}">TCMB gösterge niteliğindeki kurlar (today.xml)</a></li>'
        f'<li>Politika faizi: <a href="{URL_REPO}">TCMB · 1 Hafta Repo</a></li>'
        f'<li>Gecelik faizler: <a href="{URL_ON}">TCMB · Faiz Oranları (%) Gecelik</a></li>'
        f'<li>Kart tavanları: <a href="{URL_KART}">TCMB · Kredi Kartı İşlemlerinde Uygulanacak Azami Faiz Oranları</a></li>'
        f'</ul><p class="gv-not">Son güncelleme: {e(guncellendi)} (Türkiye saati).</p></section>')

    gov = "".join(parcalar)
    baslik = "Günlük veriler: döviz kurları, TCMB faizi ve kart faiz tavanları"
    aciklama = ("Güncel TCMB döviz kurları, politika faizi, gecelik faizler ve kredi kartı azami faiz oranları. "
                "Her iş günü TCMB'den otomatik güncellenir.")
    if b and pf:
        usd = next((k for k in b["kurlar"] if k["kod"] == "USD"), None)
        if usd:
            aciklama = (f"{tarih_uzun(b['tarih'])} TCMB kurları (dolar {tl(usd['doviz_satis'])} TL), politika "
                        f"faizi {yuzde(pf[-1][1])} ve kredi kartı azami faiz oranları. Her iş günü otomatik güncellenir.")
    ld = {
        "@context": "https://schema.org", "@type": "WebPage", "name": baslik, "description": aciklama,
        "inLanguage": "tr-TR", "url": "https://borcumne.com.tr/gunluk-veriler/",
        "dateModified": veri.get("degisti", bugun.isoformat()),
        "isBasedOn": [URL_KUR_BUGUN, URL_REPO, URL_ON, URL_KART],
        "publisher": {"@type": "Organization", "name": "BorcumNe", "url": "https://borcumne.com.tr/"},
    }
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(baslik)} · BorcumNe</title>
<meta name="description" content="{e(aciklama)}">
<link rel="canonical" href="https://borcumne.com.tr/gunluk-veriler/">
<meta property="og:type" content="website">
<meta property="og:locale" content="tr_TR">
<meta property="og:site_name" content="BorcumNe">
<meta property="og:title" content="{e(baslik)} · BorcumNe">
<meta property="og:description" content="{e(aciklama)}">
<meta property="og:url" content="https://borcumne.com.tr/gunluk-veriler/">
<meta property="og:image" content="https://borcumne.com.tr/img/simge-512.png">
<meta name="theme-color" content="#060E24">
<link rel="icon" type="image/png" href="/img/favicon-32.png">
<link rel="apple-touch-icon" href="/img/apple-touch-icon.png">
<link rel="preload" href="/fonts/fraunces-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/inter-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/stil.css">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body class="paper">
<a class="skip" href="#icerik">İçeriğe geç</a>
<header class="top"><div class="wrap">
<a class="brand" href="/"><img src="/img/simge-512.png" alt="" width="32" height="32"><span>Borcum<b>Ne</b></span></a>
{NAV}
</div></header>
<main id="icerik">
<div class="arthead"><div class="wrap">
<p class="crumbs"><a href="/">Ana sayfa</a> · Günlük veriler</p>
<h1>Günlük veriler</h1>
<p class="dek">Döviz kurları, TCMB politika faizi ve kredi kartı faiz tavanları tek sayfada. Rakamlar her iş günü TCMB'den otomatik alınır.</p>
<p class="byline"><span>Kaynak: Türkiye Cumhuriyet Merkez Bankası</span><span>Son güncelleme: {e(guncellendi)}</span></p>
</div></div>
<div class="gv-wrap">
{uyari}{gov}{kaynaklar}
</div>
<div class="disclaimer"><p>Bu sayfa genel bilgilendirme amaçlıdır, yatırım veya finansal danışmanlık değildir. Veriler TCMB'nin yayımladığı haliyle aktarılır; TCMB'nin kendi sayfası esastır. Bankanızın uyguladığı kur ve faiz oranları farklı olabilir.</p></div>
<div class="appcta"><div class="in"><img src="/img/simge-512.png" alt="" width="64" height="64"><div><h3>Faiz sizin borcunuza ne yapıyor?</h3><p>BorcumNe kart, kredi ve KMH borçlarınızın ne zaman biteceğini telefonunuzda hesaplar. Banka şifresi istemez. <a href="/#indir">Yakında App Store'da</a></p></div></div></div>
</main>
<footer><div class="wrap">
<div class="fine"><span>© {bugun.year} BorcumNe</span><span>BorcumNe finansal danışmanlık hizmeti vermez. Veriler TCMB kaynaklıdır, bilgi amaçlıdır.</span><span><a href="/gizlilik/">Gizlilik</a> · <a href="/kosullar/">Koşullar</a> · <a href="/rehber/">Rehber</a></span></div>
</div></footer>
</body>
</html>
"""


def sitemap_guncelle(site: Path, lastmod: str) -> bool:
    p = site / "sitemap.xml"
    if not p.exists():
        return False
    s = p.read_text(encoding="utf-8")
    satir = f"  <url><loc>https://borcumne.com.tr/gunluk-veriler/</loc><lastmod>{lastmod}</lastmod></url>"
    if "/gunluk-veriler/" in s:
        yeni = re.sub(r"  <url><loc>https://borcumne\.com\.tr/gunluk-veriler/</loc><lastmod>[^<]*</lastmod></url>",
                      satir, s)
    else:
        yeni = s.replace("</urlset>", satir + "\n</urlset>")
    if yeni != s:
        p.write_text(yeni, encoding="utf-8")
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--fixtures", type=Path)
    a = ap.parse_args()

    klasor = a.site / "gunluk-veriler"
    klasor.mkdir(parents=True, exist_ok=True)
    vp = klasor / "veri.json"
    veri = veri_oku(vp)
    def ozet(v):
        return json.dumps({k: x for k, x in v.items() if k not in ("kaynak_durumu", "degisti", "guncellendi")},
                          sort_keys=True, ensure_ascii=False)

    eski_ozet = ozet(veri)
    simdi = dt.datetime.now(TZ)
    veri, hatalar = guncelle(veri, Kaynak(a.fixtures), simdi.date(), print)
    for h in hatalar:
        print("UYARI", h, file=sys.stderr)
    yeni_ozet = ozet(veri)
    sayfa_yolu = klasor / "index.html"
    if yeni_ozet != eski_ozet or not sayfa_yolu.exists():
        veri["degisti"] = simdi.date().isoformat()
        veri["guncellendi"] = f"{simdi.day} {AYLAR[simdi.month - 1]} {simdi.year}, {simdi:%H.%M}"
        sayfa_yolu.write_text(sayfa(veri, veri["guncellendi"]), encoding="utf-8")
        vp.write_text(json.dumps(veri, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        sitemap_guncelle(a.site, veri["degisti"])
        print("sayfa yenilendi")
    else:
        # Veri aynı. Yalnız bir kaynağın okunamama durumu değiştiyse dosyalar yazılır,
        # böylece her gün boş commit oluşmaz.
        vp.write_text(json.dumps(veri, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        yeni = sayfa(veri, veri.get("guncellendi", ""))
        if sayfa_yolu.read_text(encoding="utf-8") != yeni:
            sayfa_yolu.write_text(yeni, encoding="utf-8")
        print("veri değişmedi")
    # Hiçbir kaynak okunamadıysa iş akışı başarısız görünsün (e-posta bildirimi gelir).
    return 1 if len(hatalar) >= 4 else 0


if __name__ == "__main__":
    sys.exit(main())

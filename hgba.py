# -*- coding: utf-8 -*-
"""
HER GÜN BİR AYET — bulut sürümü (GitHub Actions + Telegram)

Komutlar (GitHub Actions bunları zamanı gelince kendisi çalıştırır):
  python hgba.py hazirla          -> Gelecek 7 günün 14 paylaşımını hazırlar, Telegram'a onaya gönderir
  python hgba.py telegram         -> Telegram'daki onay düğmelerini ve gönderdiğiniz ayetleri işler
  python hgba.py paylas sabah     -> Bugünün sabah paylaşımını (onaylıysa) Instagram + Facebook'a gönderir
  python hgba.py paylas aksam     -> Akşam paylaşımı
  python hgba.py kuran_indir      -> Arapça metni ve meali bir kez indirip doğrular (otomatik de yapılır)
  python hgba.py test             -> Tüm bağlantıları dener ve sonucu Telegram'a yazar
"""
import base64
import datetime as dt
import difflib
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid

KOK = os.path.dirname(os.path.abspath(__file__))
AYARLAR = os.path.join(KOK, "ayarlar.json")
DURUM = os.path.join(KOK, "durum.json")
AYET_LISTESI = os.path.join(KOK, "ayetler.txt")
DUA_LISTESI = os.path.join(KOK, "dualar.txt")
OZEL_GUNLER = os.path.join(KOK, "ozel_gunler.json")
KUYRUK = os.path.join(KOK, "kuyruk")
FONTLAR = os.path.join(KOK, "fontlar")
KURAN_DIR = os.path.join(KOK, "kuran")
LOG = os.path.join(KOK, "kayit.log")
GRAPH = "https://graph.facebook.com/v27.0"
TR_SAATI = dt.timezone(dt.timedelta(hours=3))  # Türkiye: UTC+3, yaz saati yok

SURELER = [
    "Fâtiha", "Bakara", "Âl-i İmrân", "Nisâ", "Mâide", "En'âm", "A'râf", "Enfâl", "Tevbe", "Yûnus",
    "Hûd", "Yûsuf", "Ra'd", "İbrâhîm", "Hicr", "Nahl", "İsrâ", "Kehf", "Meryem", "Tâhâ",
    "Enbiyâ", "Hac", "Mü'minûn", "Nûr", "Furkân", "Şuarâ", "Neml", "Kasas", "Ankebût", "Rûm",
    "Lokmân", "Secde", "Ahzâb", "Sebe'", "Fâtır", "Yâsîn", "Sâffât", "Sâd", "Zümer", "Mü'min",
    "Fussılet", "Şûrâ", "Zuhruf", "Duhân", "Câsiye", "Ahkâf", "Muhammed", "Fetih", "Hucurât", "Kâf",
    "Zâriyât", "Tûr", "Necm", "Kamer", "Rahmân", "Vâkıa", "Hadîd", "Mücâdele", "Haşr", "Mümtehine",
    "Saf", "Cuma", "Münâfikûn", "Teğâbün", "Talâk", "Tahrîm", "Mülk", "Kalem", "Hâkka", "Meâric",
    "Nûh", "Cin", "Müzzemmil", "Müddessir", "Kıyâme", "İnsân", "Mürselât", "Nebe'", "Nâziât", "Abese",
    "Tekvîr", "İnfitâr", "Mutaffifîn", "İnşikâk", "Bürûc", "Târık", "A'lâ", "Gâşiye", "Fecr", "Beled",
    "Şems", "Leyl", "Duhâ", "İnşirâh", "Tîn", "Alak", "Kadir", "Beyyine", "Zilzâl", "Âdiyât",
    "Kâria", "Tekâsür", "Asr", "Hümeze", "Fîl", "Kureyş", "Mâûn", "Kevser", "Kâfirûn", "Nasr",
    "Tebbet", "İhlâs", "Felak", "Nâs",
]
# Mushaf'taki surelerin ayet sayıları (toplam 6236) — indirilen dosyalar bununla doğrulanır
AYET_SAYILARI = [7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135, 112,
                 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37,
                 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11, 11, 18, 12, 12, 30, 52, 52, 44,
                 28, 28, 20, 56, 40, 31, 50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8,
                 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6]
assert len(SURELER) == 114 and sum(AYET_SAYILARI) == 6236
SURE_TAKMA = {"aliimran": 3, "alimran": 3, "imran": 3, "elemnesrah": 94, "serh": 94, "insirah": 94,
              "yasin": 36, "gafir": 40, "mumin": 40, "mesed": 111, "leheb": 111, "tebbet": 111, "kadr": 97,
              "ihlas": 112, "fatiha": 1, "nebe": 78, "amme": 78, "isra": 17, "beni israil": 17, "duha": 93}

MEAL_ADLARI = {"tr.diyanet": "Diyanet İşleri", "tr.vakfi": "Diyanet Vakfı", "tr.yazir": "Elmalılı Hamdi Yazır",
               "tr.ates": "Süleyman Ateş", "tr.yildirim": "Suat Yıldırım"}
VAKITLER = ["sabah", "ogle", "aksam"]
VAKIT_AD = {"sabah": "Sabah", "ogle": "Öğle", "aksam": "Akşam"}
VAKIT_SAAT = {"sabah": "08:30", "ogle": "12:30", "aksam": "20:00"}
VAKIT_IKON = {"sabah": "☀️", "ogle": "🎬", "aksam": "🌙"}
GUN_AD = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AY_AD = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
         "Aralık"]
TEMALAR = {  # (arka plan üst, arka plan alt, süs rengi, yazı rengi)
    "ayet": ("#0d2620", "#173f34", "#c9a85c", "#f3ead8"),
    "benim": ("#0d2620", "#173f34", "#c9a85c", "#f3ead8"),
    "dua": ("#0e1a31", "#1c2f55", "#d4b26a", "#f2ecdf"),
    "ozel": ("#2a0f22", "#4a1b3a", "#d9b66e", "#f6ece0"),
}
FONT_URLLERI = {
    "Amiri-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Regular.ttf",
    "Lora.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/lora/Lora%5Bwght%5D.ttf",
}


# =================================================================== temel yardımcılar
def simdi():
    return dt.datetime.now(TR_SAATI)


def bugun():
    return simdi().date()


def log(msg):
    satir = f"[{simdi():%Y-%m-%d %H:%M:%S}] {temizle(str(msg))}"
    print(satir, flush=True)
    eski = []
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8") as f:
            eski = f.readlines()[-3000:]
    with open(LOG, "w", encoding="utf-8") as f:
        f.writelines(eski + [satir + "\n"])


def temizle(metin):
    """Kayıtlara ve mesajlara gizli anahtar sızmasın."""
    for ad in ("META_TOKEN", "IMGBB_KEY", "TG_TOKEN"):
        v = os.environ.get(ad)
        if v and len(v) > 6:
            metin = metin.replace(v, "***")
    return metin


def oku_json(yol, varsayilan):
    if not os.path.exists(yol):
        return varsayilan
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def yaz_json(yol, veri):
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(gecici, yol)


def ayarlar():
    return oku_json(AYARLAR, {})


def durum():
    d = oku_json(DURUM, {})
    for k, v in (("gunler", {}), ("gecmis", {}), ("benim", []), ("imlec", {}), ("tg", {})):
        d.setdefault(k, v)
    d["tg"].setdefault("mesaj", {})
    return d


def gizli(ad):
    v = os.environ.get(ad, "").strip()
    if not v:
        raise RuntimeError(f"GitHub Secrets içinde {ad} tanımlı değil")
    return v


def _multipart(alanlar, dosyalar):
    sinir = uuid.uuid4().hex
    govde = bytearray()
    for k, v in alanlar.items():
        govde += f'--{sinir}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, (ad, veri, tur) in dosyalar.items():
        govde += (f'--{sinir}\r\nContent-Disposition: form-data; name="{k}"; filename="{ad}"\r\n'
                  f'Content-Type: {tur}\r\n\r\n').encode() + veri + b"\r\n"
    govde += f"--{sinir}--\r\n".encode()
    return bytes(govde), f"multipart/form-data; boundary={sinir}"


def http(url, veri=None, zaman=60, dosyalar=None):
    basliklar = {"User-Agent": "HerGunBirAyet/2.0"}
    govde = None
    if dosyalar:
        govde, tur = _multipart({k: str(v) for k, v in (veri or {}).items()}, dosyalar)
        basliklar["Content-Type"] = tur
    elif veri is not None:
        govde = urllib.parse.urlencode(veri).encode()
    req = urllib.request.Request(url, data=govde, headers=basliklar)
    try:
        with urllib.request.urlopen(req, timeout=zaman) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(temizle(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")) from None


def tr_kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def normal(s):
    s = tr_kucuk(s).replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", "", s.replace("suresi", " ")).replace(" ", "")


# =================================================================== yerel Kur'an dosyaları
_KURAN = {}


def kuran_indir(surum):
    os.makedirs(KURAN_DIR, exist_ok=True)
    log(f"Kur'an dosyası indiriliyor: {surum}")
    r = http(f"https://api.alquran.cloud/v1/quran/{surum}", zaman=300)
    sureler = r["data"]["surahs"]
    if len(sureler) != 114:
        raise RuntimeError(f"{surum}: 114 sure bekleniyordu, {len(sureler)} geldi")
    ayetler = {}
    for s_ in sureler:
        no = s_["number"]
        if len(s_["ayahs"]) != AYET_SAYILARI[no - 1]:
            raise RuntimeError(f"{surum}: {no}. surede ayet sayısı tutmuyor")
        for a_ in s_["ayahs"]:
            metin = a_["text"].replace("﻿", "").strip()
            if not metin:
                raise RuntimeError(f"{surum}: {no}:{a_['numberInSurah']} boş")
            ayetler[f"{no}:{a_['numberInSurah']}"] = metin
    if len(ayetler) != 6236:
        raise RuntimeError(f"{surum}: 6236 ayet bekleniyordu, {len(ayetler)} geldi")
    ozet = hashlib.sha256(json.dumps(ayetler, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    paket = {"surum": surum, "ad": r["data"].get("edition", {}).get("name", surum),
             "kaynak": "Tanzil.net metinleri, api.alquran.cloud üzerinden", "indirilme": simdi().isoformat(),
             "sha256": ozet, "ayetler": ayetler}
    yaz_json(os.path.join(KURAN_DIR, f"{surum}.json"), paket)
    log(f"Kur'an dosyası hazır: {surum} — 114 sure, 6236 ayet doğrulandı (sha256 {ozet[:12]}…)")
    return paket


def kuran(surum):
    if surum in _KURAN:
        return _KURAN[surum]
    yol = os.path.join(KURAN_DIR, f"{surum}.json")
    if os.path.exists(yol):
        paket = oku_json(yol, {})
        ozet = hashlib.sha256(json.dumps(paket["ayetler"], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if ozet != paket.get("sha256") or len(paket["ayetler"]) != 6236:
            raise RuntimeError(f"{yol} bozulmuş ya da değiştirilmiş (doğrulama tutmuyor). Paylaşım durduruldu.")
    else:
        paket = kuran_indir(surum)
    _KURAN[surum] = paket
    return paket


def ref_coz(ref):
    """'13:28' veya '103:1-3' -> (13, 28, 28) / (103, 1, 3); hatalıysa ValueError"""
    m = re.fullmatch(r"\s*(\d{1,3})\s*:\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*", ref)
    if not m:
        raise ValueError(f"Geçersiz ayet: {ref}")
    s, a1 = int(m.group(1)), int(m.group(2))
    a2 = int(m.group(3) or a1)
    if not (1 <= s <= 114 and 1 <= a1 <= a2 <= AYET_SAYILARI[s - 1]):
        raise ValueError(f"Geçersiz ayet: {ref}")
    return s, a1, a2


def ref_metni(s, a1, a2):
    return f"{s}:{a1}" if a1 == a2 else f"{s}:{a1}-{a2}"


def ref_etiket(ref):
    s, a1, a2 = ref_coz(ref)
    return f"{SURELER[s - 1]} Suresi, {a1}. Ayet" if a1 == a2 else f"{SURELER[s - 1]} Suresi, {a1}-{a2}. Ayetler"


def ayet_kumesi(ref):
    s, a1, a2 = ref_coz(ref)
    return {f"{s}:{a}" for a in range(a1, a2 + 1)}


def parcalar_getir(ref, meal_kodu):
    s, a1, a2 = ref_coz(ref)
    arap, meal = kuran("quran-uthmani")["ayetler"], kuran(meal_kodu)["ayetler"]
    sonuc = []
    for a in range(a1, a2 + 1):
        metin = arap[f"{s}:{a}"]
        if s not in (1, 9) and a == 1 and metin.startswith("بِسْمِ"):
            metin = " ".join(metin.split()[4:])  # sure başındaki besmele ayete dahil değil
        sonuc.append({"no": a, "arapca": metin, "meal": " ".join(meal[f"{s}:{a}"].split())})
    return sonuc


# =================================================================== listeler ve seçim
def liste_oku(yol):
    refs = []
    if not os.path.exists(yol):
        return refs
    with open(yol, encoding="utf-8") as f:
        for s in f:
            s = s.split("#")[0].strip()
            if not s:
                continue
            try:
                s_, a1, a2 = ref_coz(s)
                refs.append(ref_metni(s_, a1, a2))
            except ValueError:
                log(f"{os.path.basename(yol)}: geçersiz satır atlandı: {s}")
    return refs


def ozel_gun(tarih, vakit):
    for g in oku_json(OZEL_GUNLER, {}).get("gunler", []):
        if g["tarih"] == tarih.isoformat() and g.get("vakit", "aksam") == vakit:
            return g
    return None


def plan_kumesi(d, haric=None):
    k = set()
    for anahtar, g in d["gunler"].items():
        if anahtar != haric and not g.get("iptal") and not g.get("paylasildi") and g.get("ref"):
            k |= ayet_kumesi(g["ref"])
    return k


def son_paylasim(d, kume):
    tarihler = [d["gecmis"][a] for a in kume if a in d["gecmis"]]
    return max(tarihler) if tarihler else None


def uygun(d, ref, gun, planda, referans_tarih):
    kume = ayet_kumesi(ref)
    if kume & planda:
        return False
    son = son_paylasim(d, kume)
    return not son or (referans_tarih - dt.date.fromisoformat(son)).days >= gun


def meal_uzunlugu(ref, meal_kodu):
    return sum(len(p["meal"]) for p in parcalar_getir(ref, meal_kodu))


def meal_saglam_mi(ref, meal_kodu):
    """Bazı meal verilerinde birkaç ayetin meali tek seferde verilip her ayete kopyalanmıştır.
    Böyle bir ayet tek başına paylaşılırsa anlam bozulur; bu yüzden komşusuyla aynı/iç içe olanları ele."""
    s, a1, a2 = ref_coz(ref)
    meal = kuran(meal_kodu)["ayetler"]
    for a in range(a1, a2 + 1):
        m = meal[f"{s}:{a}"].strip()
        for k in (a - 1, a + 1):
            if 1 <= k <= AYET_SAYILARI[s - 1]:
                n = meal[f"{s}:{k}"].strip()
                if m == n or (len(n) > 40 and n in m) or (len(m) > 40 and m in n):
                    return False
    return True


def listeden_sec(d, ad, refs, gun, planda, tarih, meal_kodu, haric=()):
    if not refs:
        return None
    bas = d["imlec"].get(ad, 0) % len(refs)
    maks = int(ayarlar().get("maks_meal_karakter", 1500))
    for adim in range(len(refs)):
        i = (bas + adim) % len(refs)
        ref = refs[i]
        if ref in haric or not uygun(d, ref, gun, planda, tarih) or meal_uzunlugu(ref, meal_kodu) > maks:
            continue
        if not meal_saglam_mi(ref, meal_kodu):
            log(f"{ref}: meal verisinde komşu ayetle birleşik metin var, atlandı")
            continue
        d["imlec"][ad] = i + 1
        return ref
    return None


def gonderi_sec(d, tarih, vakit, haric=(), benimsiz=False):
    """Bir vakit için ne paylaşılacağını seçer: özel gün > cuma duası > sizin ayetleriniz > ayet listesi."""
    ay = ayarlar()
    meal_kodu = ay.get("meal", "tr.vakfi")
    anahtar = f"{tarih.isoformat()}-{vakit}"
    planda = plan_kumesi(d, haric=anahtar)
    if vakit == "ogle":
        return video_sec(d, tarih, planda, haric)
    # 1) özel gün
    og = ozel_gun(tarih, vakit)
    if og:
        for ref in og.get("ayetler", []):
            if ref not in haric and uygun(d, ref, 30, planda, tarih):
                return {"tur": "ozel", "ref": ref, "ozel_ad": og["ad"], "baslik": og.get("baslik", og["ad"]),
                        "tebrik": og.get("tebrik", "")}
    # 2) cuma sabahı: Kur'an'dan bir dua
    if tarih.weekday() == 4 and vakit == "sabah":
        ref = listeden_sec(d, "dua", liste_oku(DUA_LISTESI), int(ay.get("dua_tekrar_gun", 300)), planda, tarih,
                           meal_kodu, haric) or listeden_sec(d, "dua", liste_oku(DUA_LISTESI), 0, planda, tarih,
                                                              meal_kodu, haric)
        if ref:
            return {"tur": "dua", "ref": ref}
    # 3) sizin gönderdiğiniz ayetler (öncelikli, 200 gün tekrar yok)
    if not benimsiz:
        sinir = int(ay.get("benim_tekrar_gun", 200))
        adaylar = []
        for b in d["benim"]:
            if b["id"] in haric:
                continue
            if b.get("son") and (tarih - dt.date.fromisoformat(b["son"])).days < sinir:
                continue
            if any(g.get("benim_id") == b["id"] and not g.get("iptal") and not g.get("paylasildi")
                   for k, g in d["gunler"].items() if k != anahtar):
                continue
            if b.get("ref") and ayet_kumesi(b["ref"]) & planda:
                continue
            adaylar.append(b)
        if adaylar:
            b = sorted(adaylar, key=lambda x: (x.get("son") or "", x["eklendi"]))[0]
            return {"tur": "benim", "ref": b.get("ref"), "benim_id": b["id"], "ozel_metin": b["metin"]}
    # 4) ayet listesi (90 gün tekrar yok)
    refs = liste_oku(AYET_LISTESI)
    ref = listeden_sec(d, "ayet", refs, int(ay.get("ayet_tekrar_gun", 90)), planda, tarih, meal_kodu, haric)
    if not ref:  # her şey kullanılmışsa en eski paylaşılanı seç
        ref = sorted(refs, key=lambda r: son_paylasim(d, ayet_kumesi(r)) or "")[0]
    return {"tur": "ayet", "ref": ref}


# =================================================================== görsel
def font_hazirla():
    os.makedirs(FONTLAR, exist_ok=True)
    for ad, url in FONT_URLLERI.items():
        yol = os.path.join(FONTLAR, ad)
        if not os.path.exists(yol) and not os.environ.get(f"FONT_{ad.split('.')[0].split('-')[0].upper()}"):
            log(f"Font indiriliyor: {ad}")
            urllib.request.urlretrieve(url, yol)


def tarayici_yolu():
    for y in [os.environ.get("AYET_TARAYICI", ""), "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
              "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if y and os.path.exists(y):
            return y
    raise RuntimeError("Chrome bulunamadı")


def _url(yol):
    return "file://" + os.path.abspath(yol)


ARAP_RAKAM = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def slaytlara_bol(gonderi, parcalar):
    """Her slayt: {'arapca': str|None, 'meal_html': str, 'meal_uz': int}"""
    ay = ayarlar()
    arap_sinir = int(ay.get("arapca_maks_karakter", 260))
    if gonderi["tur"] == "benim":
        metin = gonderi["ozel_metin"].strip()
        parcalar_metin = [metin] if len(metin) <= 560 else _cumlelere_bol(metin, 460)
        arapca = " ".join(f"{p['arapca']} ({str(p['no']).translate(ARAP_RAKAM)})" if len(parcalar) > 1 else
                          p["arapca"] for p in parcalar) if parcalar else ""
        return [{"arapca": arapca if (i == 0 and arapca and len(arapca) <= arap_sinir) else None,
                 "meal_html": html.escape(m), "meal_uz": len(m)} for i, m in enumerate(parcalar_metin)]
    gruplar, cur = [], []
    for p in parcalar:
        if cur and (sum(len(x["meal"]) for x in cur) + len(p["meal"]) > 400 or len(cur) >= 4):
            gruplar.append(cur)
            cur = []
        cur.append(p)
    gruplar.append(cur)
    cok = len(parcalar) > 1
    slaytlar = []
    for g in gruplar:
        arapca = " ".join(f"{p['arapca']} ({str(p['no']).translate(ARAP_RAKAM)})" if cok else p["arapca"] for p in g)
        meal = " ".join((f'<sup>{p["no"]}</sup>' if cok else "") + html.escape(p["meal"]) for p in g)
        slaytlar.append({"arapca": arapca if len(arapca) <= arap_sinir + (60 if cok else 0) else None,
                         "meal_html": meal, "meal_uz": sum(len(p["meal"]) for p in g)})
    return slaytlar


def _cumlelere_bol(metin, sinir):
    cumleler = re.split(r"(?<=[.!?…])\s+", metin)
    parca, cur = [], ""
    for c in cumleler:
        if cur and len(cur) + len(c) + 1 > sinir:
            parca.append(cur)
            cur = c
        else:
            cur = f"{cur} {c}".strip()
    if cur:
        parca.append(cur)
    return parca


def slayt_ciz(slayt, gonderi, sira, toplam, cikti):
    from PIL import Image
    ay = ayarlar()
    r1, r2, altin, krem = TEMALAR.get(gonderi["tur"], TEMALAR["ayet"])
    arap_font = os.environ.get("FONT_AMIRI") or os.path.join(FONTLAR, "Amiri-Regular.ttf")
    tr_font = os.environ.get("FONT_LORA") or os.path.join(FONTLAR, "Lora.ttf")
    if gonderi["tur"] == "dua":
        baslik = ay.get("dua_basligi", "KUR'AN'DAN BİR DUA")
    elif gonderi["tur"] == "ozel":
        baslik = gonderi.get("baslik", ay.get("baslik"))
    else:
        baslik = ay.get("baslik", "HER GÜN BİR AYET")
    alt = html.escape(ref_etiket(gonderi["ref"])) if gonderi.get("ref") else ""
    sayac = f'<div class="sayac">{sira} / {toplam}</div>' if toplam > 1 else ""
    arap_blok = (f'<div id="arap">{html.escape(slayt["arapca"])}</div><div class="ayrac"></div>'
                 if slayt["arapca"] else '<div id="arap" style="display:none"></div>')
    devam = "…" if sira < toplam else "”"
    bas = "“" if sira == 1 else "…"
    m_bas = 60 if slayt["arapca"] else 66
    sayfa = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Arap;src:url("{_url(arap_font)}")}}
@font-face{{font-family:Tr;src:url("{_url(tr_font)}")}}
html,body{{margin:0;width:1080px;height:1350px;overflow:hidden}}
body{{background:linear-gradient(180deg,{r1},{r2});color:{krem};position:relative;font-family:Tr,Georgia,serif}}
.c1{{position:absolute;inset:40px;border:3px solid {altin}}}.c2{{position:absolute;inset:54px;border:1px solid {altin}}}
.k{{position:absolute;width:20px;height:20px;background:{altin};transform:rotate(45deg)}}
.ust{{position:absolute;top:95px;left:0;right:0;text-align:center}}
.baslik{{color:{altin};font-weight:700;font-size:34px;letter-spacing:12px;padding-left:12px}}
.ayrac{{margin:28px auto;width:260px;height:2px;background:{altin};position:relative}}
.ayrac.kucuk{{width:200px;margin:30px auto 0}}
.ayrac::after{{content:"";position:absolute;left:50%;top:50%;width:13px;height:13px;background:{altin};transform:translate(-50%,-50%) rotate(45deg)}}
#govde{{position:absolute;left:125px;right:125px;top:250px;bottom:235px;display:flex;flex-direction:column;justify-content:center;text-align:center}}
#arap{{font-family:Arap,serif;direction:rtl;font-size:54px;line-height:1.8;opacity:.92}}
#meal{{font-family:Tr,Georgia,serif;font-weight:500;font-size:{m_bas}px;line-height:1.42}}
#meal sup{{color:{altin};font-size:.5em;font-weight:700;margin:0 .15em}}
.alt{{position:absolute;bottom:150px;left:0;right:0;text-align:center;color:{altin};font-weight:700;font-size:34px}}
.hesap{{position:absolute;bottom:95px;left:0;right:0;text-align:center;font-size:26px}}
.sayac{{position:absolute;top:70px;right:80px;color:{altin};font-size:24px;font-weight:700}}
</style></head><body>
<div class="c1"></div><div class="c2"></div>
<div class="k" style="left:30px;top:30px"></div><div class="k" style="right:30px;top:30px"></div>
<div class="k" style="left:30px;bottom:30px"></div><div class="k" style="right:30px;bottom:30px"></div>{sayac}
<div class="ust"><div class="baslik">{html.escape(baslik)}</div><div class="ayrac kucuk"></div></div>
<div id="govde">{arap_blok}<div id="meal">{bas}{slayt['meal_html']}{devam}</div></div>
<div class="alt">{alt}</div><div class="hesap">{html.escape(ay.get('hesap_adi', ''))}</div>
<script>
function sigdir(){{var g=document.getElementById('govde'),a=document.getElementById('arap'),m=document.getElementById('meal');
 var var_a=a.style.display!=='none',A=54,M={m_bas};
 function sig(){{return a.scrollHeight+m.scrollHeight+(var_a?90:0)<=g.clientHeight}}
 function uy(){{a.style.fontSize=A+'px';m.style.fontSize=M+'px'}}
 uy();while(!sig()&&A>44){{A-=2;uy()}}while(!sig()&&M>32){{M-=2;uy()}}while(!sig()&&A>32){{A-=2;uy()}}}}
document.fonts.ready.then(sigdir);sigdir();
</script></body></html>"""
    with tempfile.TemporaryDirectory() as td:
        h, png = os.path.join(td, "s.html"), os.path.join(td, "s.png")
        with open(h, "w", encoding="utf-8") as f:
            f.write(sayfa)
        komut = [tarayici_yolu(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                 "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-notifications",
                 "--disable-component-update", "--mute-audio",
                 "--disable-features=Translate,MediaRouter,OptimizationHints,DownloadBubble",
                 "--force-device-scale-factor=1", "--window-size=1080,1350", "--virtual-time-budget=8000",
                 "--allow-file-access-from-files", f"--user-data-dir={os.path.join(td, 'profil')}",
                 f"--screenshot={png}", _url(h)]
        img = None
        for _ in range(4):
            if os.path.exists(png):
                os.remove(png)
            subprocess.run(komut, capture_output=True, timeout=120)
            if not os.path.exists(png):
                continue
            img = Image.open(png).convert("RGB").crop((0, 0, 1080, 1350))
            p = img.load()
            if all(sum(p[x, y]) < 600 for x in range(760, 1020, 8) for y in range(1262, 1340, 6)):
                break
        if img is None:
            raise RuntimeError("Görsel çizilemedi (Chrome çıktı vermedi)")
        img.save(cikti, "JPEG", quality=93, subsampling=0)


def gonderi_hazirla(d, anahtar, secim):
    """Seçilen ayet/dua için görselleri ve açıklamayı üretir, durum'a yazar."""
    ay = ayarlar()
    meal_kodu = ay.get("meal", "tr.vakfi")
    font_hazirla()
    if secim["tur"] == "video":
        return video_gonderi_hazirla(d, anahtar, secim)
    parcalar = parcalar_getir(secim["ref"], meal_kodu) if secim.get("ref") else []
    slaytlar = slaytlara_bol(secim, parcalar)
    os.makedirs(KUYRUK, exist_ok=True)
    for eski in d["gunler"].get(anahtar, {}).get("gorseller", []):
        if os.path.exists(os.path.join(KUYRUK, eski)):
            os.remove(os.path.join(KUYRUK, eski))
    damga = int(time.time())
    gorseller = []
    for i, sl in enumerate(slaytlar, 1):
        ad = f"{anahtar}-{damga}-{i}.jpg"
        slayt_ciz(sl, secim, i, len(slaytlar), os.path.join(KUYRUK, ad))
        gorseller.append(ad)
    g = dict(secim)
    g.update({"onay": True, "iptal": False, "paylasildi": False, "gorseller": gorseller,
              "aciklama": aciklama_uret(secim, parcalar), "hazirlanma": simdi().isoformat(timespec="seconds")})
    d["gunler"][anahtar] = g
    log(f"{anahtar}: hazırlandı — {g['tur']} {g.get('ref') or ''} ({len(gorseller)} görsel)")
    return g


def aciklama_uret(secim, parcalar):
    ay = ayarlar()
    meal_adi = MEAL_ADLARI.get(ay.get("meal", "tr.vakfi"), ay.get("meal"))
    if secim["tur"] == "benim":
        govde = f"“{secim['ozel_metin'].strip()}”"
    elif len(parcalar) > 1:
        govde = "“" + " ".join(f"({p['no']}) {p['meal']}" for p in parcalar) + "”"
    else:
        govde = f"“{parcalar[0]['meal']}”"
    satirlar = []
    if secim["tur"] == "dua":
        satirlar += ["🤲 Kur'an'dan Bir Dua", ""]
    if secim["tur"] == "ozel" and secim.get("tebrik"):
        satirlar += [f"🌙 {secim['tebrik']}", ""]
    satirlar.append(govde)
    if secim.get("ref"):
        satirlar += ["", f"📖 {ref_etiket(secim['ref'])}"]
    if secim["tur"] != "benim":
        satirlar.append(f"Meal: {meal_adi}")
    etiket = ay.get("etiketler", "")
    if secim["tur"] == "dua":
        etiket += " " + ay.get("dua_etiketleri", "#dua #kurandandualar #cumamubarekolsun")
    satirlar += ["", etiket.strip()]
    metin = "\n".join(satirlar).strip()
    return metin if len(metin) <= 2150 else metin[:2140] + "…"


# =================================================================== Telegram
def tg(metod, dosyalar=None, **params):
    url = f"https://api.telegram.org/bot{gizli('TG_TOKEN')}/{metod}"
    veri = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
            for k, v in params.items() if v is not None}
    r = http(url, veri, zaman=120, dosyalar=dosyalar)
    if not r.get("ok"):
        raise RuntimeError(f"Telegram {metod}: {r}")
    return r["result"]


def tg_guvenli(metod, **params):
    try:
        return tg(metod, **params)
    except Exception as e:
        log(f"Telegram {metod} hata: {e}")
        return None


def tg_yaz(d, metin, **ek):
    if d["tg"].get("chat_id"):
        return tg_guvenli("sendMessage", chat_id=d["tg"]["chat_id"], text=metin[:4000], **ek)


def etiket(anahtar):
    gun, vakit = anahtar[:10], anahtar[11:]
    t = dt.date.fromisoformat(gun)
    saat = ayarlar().get("paylasim_saatleri", {}).get(vakit, VAKIT_SAAT[vakit])
    return f"{VAKIT_IKON[vakit]} {GUN_AD[t.weekday()]} {t.day} {AY_AD[t.month]} · {VAKIT_AD[vakit]} {saat}"


TUR_AD = {"ayet": "Ayet", "video": "🎬 Reels videosu", "dua": "🤲 Kur'an'dan Bir Dua", "benim": "⭐ Sizin ayetiniz", "ozel": "🌙 Özel gün"}


def durum_satiri(g):
    if g.get("paylasildi"):
        return "📤 Paylaşıldı"
    if g.get("iptal"):
        return "✕ Atlanacak"
    return "✔ Paylaşılacak" if g.get("onay") else "⏳ Onay bekliyor"


def dugmeler(anahtar, g):
    if g.get("paylasildi"):
        return {"inline_keyboard": []}
    ek = [[{"text": "🎞 Arka planı değiştir", "callback_data": f"v|{anahtar}"}]] if g.get("video") else []
    if g.get("iptal"):
        return {"inline_keyboard": [[{"text": "↩ Geri al (paylaşılsın)", "callback_data": f"g|{anahtar}"},
                                     {"text": "↻ Değiştir", "callback_data": f"d|{anahtar}"}]] + ek}
    if g.get("onay"):  # paylaşımlar varsayılan olarak onaylı; yalnızca istenmeyen atlanır ya da değiştirilir
        return {"inline_keyboard": [[{"text": "↻ Değiştir", "callback_data": f"d|{anahtar}"},
                                     {"text": "✕ Atla", "callback_data": f"a|{anahtar}"}]] + ek}
    return {"inline_keyboard": [[{"text": "✔ Onayla", "callback_data": f"o|{anahtar}"},
                                 {"text": "↻ Değiştir", "callback_data": f"d|{anahtar}"},
                                 {"text": "✕ Atla", "callback_data": f"a|{anahtar}"}]] + ek}


def kart_metni(anahtar, g):
    ust = f"{etiket(anahtar)}\n{TUR_AD.get(g['tur'], '')}"
    if g["tur"] == "ozel":
        ust += f" — {g.get('ozel_ad', '')}"
    if g.get("ref"):
        ust += f"\n📖 {ref_etiket(g['ref'])}"
    if g.get("video"):
        kanca = g.get("kanca") or video_kancalari().get(g.get("ref", ""), "")
        if kanca:
            ust += f"\n🪝 Açılış yazısı: {kanca}"
    gov = g["aciklama"]
    if len(gov) > 700:
        gov = gov[:690] + "…"
    return f"{ust}\n\n{gov}\n\n{durum_satiri(g)}"


def tg_kart_gonder(d, anahtar):
    g = d["gunler"][anahtar]
    sohbet = d["tg"].get("chat_id")
    if not sohbet:
        return
    eski = d["tg"]["mesaj"].pop(anahtar, None)
    if eski:
        for mid in eski.get("medya", []) + [eski.get("dugme")]:
            if mid:
                tg_guvenli("deleteMessage", chat_id=sohbet, message_id=mid)
    metin = kart_metni(anahtar, g)
    if g.get("video"):
        with open(os.path.join(KUYRUK, g["video"]), "rb") as f:
            r = tg("sendVideo", dosyalar={"video": ("reels.mp4", f.read(), "video/mp4")}, chat_id=sohbet,
                   caption=metin[:1020], width=1080, height=1920, supports_streaming=True,
                   reply_markup=dugmeler(anahtar, g))
        d["tg"]["mesaj"][anahtar] = {"dugme": r["message_id"], "medya": [], "tip": "foto"}
        return
    yollar = [os.path.join(KUYRUK, a) for a in g["gorseller"]]
    if len(yollar) == 1 and len(metin) <= 1000:
        with open(yollar[0], "rb") as f:
            r = tg("sendPhoto", dosyalar={"photo": ("ayet.jpg", f.read(), "image/jpeg")}, chat_id=sohbet,
                   caption=metin, reply_markup=dugmeler(anahtar, g))
        d["tg"]["mesaj"][anahtar] = {"dugme": r["message_id"], "medya": [], "tip": "foto"}
        return
    medya, dosya = [], {}
    for i, y in enumerate(yollar[:10]):
        with open(y, "rb") as f:
            dosya[f"f{i}"] = (f"{i}.jpg", f.read(), "image/jpeg")
        medya.append({"type": "photo", "media": f"attach://f{i}"})
    r = tg("sendMediaGroup", dosyalar=dosya, chat_id=sohbet, media=medya)
    m = tg("sendMessage", chat_id=sohbet, text=metin, reply_markup=dugmeler(anahtar, g))
    d["tg"]["mesaj"][anahtar] = {"dugme": m["message_id"], "medya": [x["message_id"] for x in r], "tip": "metin"}


def tg_kart_guncelle(d, anahtar):
    g, kayit = d["gunler"].get(anahtar), d["tg"]["mesaj"].get(anahtar)
    if not g or not kayit:
        return
    metod = "editMessageCaption" if kayit["tip"] == "foto" else "editMessageText"
    alan = "caption" if kayit["tip"] == "foto" else "text"
    tg_guvenli(metod, chat_id=d["tg"]["chat_id"], message_id=kayit["dugme"], reply_markup=dugmeler(anahtar, g),
               **{alan: kart_metni(anahtar, g)[:1020] if alan == "caption" else kart_metni(anahtar, g)})


def sure_bul(ad):
    n = normal(ad)
    if not n:
        return None
    if n in SURE_TAKMA:
        return SURE_TAKMA[n]
    adlar = {normal(s): i + 1 for i, s in enumerate(SURELER)}
    if n in adlar:
        return adlar[n]
    yakin = difflib.get_close_matches(n, list(adlar) + list(SURE_TAKMA), n=1, cutoff=0.75)
    if yakin:
        return adlar.get(yakin[0]) or SURE_TAKMA.get(yakin[0])
    return None


def benim_coz(metin):
    """'Bakara 153: metin', 'Bakara 153-157 metin', '2:153 metin' -> (ref, metin) ; ref bulunamazsa (None, hata)"""
    t = metin.strip()
    m = re.match(r"^\s*(\d{1,3})\s*[:/]\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?[\s.:\-–]*(.*)$", t, re.S)
    if m:
        s, a1, a2, gov = int(m.group(1)), int(m.group(2)), int(m.group(3) or m.group(2)), m.group(4)
    else:
        m = re.match(r"^\s*([^\d\n]{2,40}?)\s*(?:suresi|sûresi|sur\.)?\s*,?\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?"
                     r"\s*\.?\s*(?:ayet(?:ler)?(?:i)?|âyet(?:ler)?)?\s*[:\-–.]?\s*(.*)$", t, re.S | re.I)
        if not m:
            return None, "Ayetin yerini anlayamadım."
        s = sure_bul(m.group(1))
        if not s:
            return None, f"'{m.group(1).strip()}' diye bir sure bulamadım."
        a1, a2, gov = int(m.group(2)), int(m.group(3) or m.group(2)), m.group(4)
    try:
        s_, a1, a2 = ref_coz(f"{s}:{a1}-{a2}")
    except ValueError:
        return None, f"{SURELER[s - 1]} suresinde {a1}{'-' + str(a2) if a2 != a1 else ''}. ayet yok " \
                     f"(bu sure {AYET_SAYILARI[s - 1]} ayet)."
    return ref_metni(s_, a1, a2), gov.strip()


YARDIM = ("📖 Her Gün Bir Ayet botu\n\n"
          "• Ayet eklemek için bana yazın, örneğin:\n"
          "  Bakara 153: Ey iman edenler! Sabır ve namazla yardım isteyin...\n"
          "  Asr 1-3: (kendi meal metniniz)\n"
          "  Ra'd 28   ← yalnızca yer yazarsanız Diyanet meali kullanılır\n"
          "• Yazdığınız metin olduğu gibi görselleştirilir, haftalık plana öncelikli girer, "
          "200 gün içinde tekrar paylaşılmaz.\n"
          "• Gönderdiğiniz ayetler her akşam 23:00'te işlenir.\n\n"
          "Komutlar:\n/durum — bu haftanın planı\n/listem — eklediğiniz ayetler\n/sil N — N numaralı ayeti siler\n"
          "/yardim — bu mesaj")


def tg_mesaj_isle(d, mesaj):
    metin = (mesaj.get("text") or "").strip()
    if not metin:
        return
    if metin.startswith("/yardim") or metin == "/start":
        tg_yaz(d, YARDIM)
        return
    if metin.startswith("/durum"):
        satir = [f"{etiket(k)} — {d['gunler'][k].get('ref') and ref_etiket(d['gunler'][k]['ref']) or 'Sizin metniniz'}"
                 f" — {durum_satiri(d['gunler'][k])}"
                 for k in sorted(d["gunler"], key=lambda x: (x[:10], VAKITLER.index(x[11:])))
                 if k[:10] >= bugun().isoformat()]
        tg_yaz(d, "Plan:\n" + ("\n".join(satir) if satir else "Henüz hazırlanmış paylaşım yok."))
        return
    if metin.startswith("/listem"):
        if not d["benim"]:
            tg_yaz(d, "Henüz ayet eklemediniz.")
            return
        satir = [f"#{b['id']} — {b.get('ref') and ref_etiket(b['ref']) or 'yer belirtilmemiş'} — "
                 f"{'son paylaşım ' + b['son'] if b.get('son') else 'henüz paylaşılmadı'}" for b in d["benim"]]
        tg_yaz(d, "Eklediğiniz ayetler:\n" + "\n".join(satir))
        return
    if metin.startswith("/sil"):
        m = re.search(r"(\d+)", metin)
        once = len(d["benim"])
        if m:
            d["benim"] = [b for b in d["benim"] if b["id"] != int(m.group(1))]
        tg_yaz(d, "Silindi ✔" if len(d["benim"]) < once else "O numarada bir ayet bulamadım. /listem ile bakın.")
        return
    if metin.startswith("/"):
        tg_yaz(d, "Bu komutu tanımıyorum.\n\n" + YARDIM)
        return
    ref, gov = benim_coz(metin)
    if not ref:
        tg_yaz(d, f"⚠️ {gov}\n\nŞöyle yazabilirsiniz:\nBakara 153: Ey iman edenler! Sabır ve namazla yardım isteyin...")
        return
    meal_kodu = ayarlar().get("meal", "tr.vakfi")
    if not gov:
        gov = " ".join(p["meal"] for p in parcalar_getir(ref, meal_kodu))
    yeni_id = max([b["id"] for b in d["benim"]] + [0]) + 1
    d["benim"].append({"id": yeni_id, "ref": ref, "metin": gov, "eklendi": simdi().isoformat(timespec="seconds"),
                       "son": None})
    log(f"Sizin ayetiniz eklendi: #{yeni_id} {ref}")
    # önizleme
    try:
        secim = {"tur": "benim", "ref": ref, "benim_id": yeni_id, "ozel_metin": gov}
        parcalar = parcalar_getir(ref, meal_kodu)
        slaytlar = slaytlara_bol(secim, parcalar)
        font_hazirla()
        with tempfile.TemporaryDirectory() as td:
            y = os.path.join(td, "o.jpg")
            slayt_ciz(slaytlar[0], secim, 1, len(slaytlar), y)
            with open(y, "rb") as f:
                tg("sendPhoto", dosyalar={"photo": ("o.jpg", f.read(), "image/jpeg")}, chat_id=d["tg"]["chat_id"],
                   caption=f"✔ Eklendi (#{yeni_id}) — {ref_etiket(ref)}\n"
                           f"Önümüzdeki haftanın planına öncelikli olarak girecek."
                           + (f"\n({len(slaytlar)} sayfalık kaydırmalı gönderi olacak)" if len(slaytlar) > 1 else ""))
    except Exception as e:
        log(f"Önizleme gönderilemedi: {e}")
        tg_yaz(d, f"✔ Eklendi (#{yeni_id}) — {ref_etiket(ref)}. Önümüzdeki haftanın planına öncelikli girecek.")


def tg_dugme_isle(d, sorgu):
    veri = sorgu.get("data", "")
    tg_guvenli("answerCallbackQuery", callback_query_id=sorgu["id"])
    islem, _, anahtar = veri.partition("|")
    if islem == "t":
        n = 0
        for k, g in d["gunler"].items():
            if not g.get("paylasildi") and not g.get("iptal") and not g.get("onay") and k[:10] >= bugun().isoformat():
                g["onay"] = True
                n += 1
                tg_kart_guncelle(d, k)
        tg_yaz(d, f"✔ {n} paylaşım onaylandı.")
        return
    g = d["gunler"].get(anahtar)
    if not g:
        return
    if g.get("paylasildi"):
        tg_yaz(d, f"{etiket(anahtar)} zaten paylaşıldı.")
        return
    if islem == "o":
        g["onay"], g["iptal"] = True, False
    elif islem == "a":
        g["onay"], g["iptal"] = False, True
    elif islem == "g":
        g["onay"], g["iptal"] = True, False
    elif islem == "v" and g.get("video"):
        g["arka_haric"] = (g.get("arka_haric", []) + [g.get("arka")])[-20:]
        video_gonderi_hazirla(d, anahtar, g, arka_haric=g["arka_haric"])
        tg_kart_gonder(d, anahtar)
        return
    elif islem == "d":
        haric = tuple(x for x in (g.get("ref"), g.get("benim_id")) if x) + tuple(g.get("degisenler", []))
        tarih, vakit = dt.date.fromisoformat(anahtar[:10]), anahtar[11:]
        secim = gonderi_sec(d, tarih, vakit, haric=haric, benimsiz=(g["tur"] == "benim"))
        degisenler = g.get("degisenler", []) + [x for x in (g.get("ref"),) if x]
        yeni = gonderi_hazirla(d, anahtar, secim)
        yeni["degisenler"] = degisenler[-20:]
        tg_kart_gonder(d, anahtar)
        return
    tg_kart_guncelle(d, anahtar)
    log(f"Telegram: {anahtar} -> {durum_satiri(g)}")


def k_telegram(args=None, d=None):
    kaydet = d is None
    d = d or durum()
    # Offset göndermeden okunur: Telegram güncelleme numaralarını zaman zaman sıfırlar/atlar ve kayıtlı offset
    # yeni numaralardan büyük kalırsa, offset'li her okuma yeni düğme basışlarını okunmadan siler.
    try:
        tum = tg("getUpdates", timeout=0, limit=100, allowed_updates=["message", "callback_query"])
    except Exception as e:
        log(f"Telegram okunamadı: {e}")
        return d
    eski_offset = int(d["tg"].get("offset", 0) or 0)
    # bir önceki çalışmada işlenmiş ama henüz Telegram'a onaylanmamış olanları atla
    guncel = [u for u in tum if not (eski_offset - 500 <= u["update_id"] < eski_offset)]
    log(f"Telegram: {len(tum)} bekleyen, {len(guncel)} yeni güncelleme"
        + (f" (numaralar {tum[0]['update_id']}..{tum[-1]['update_id']}, kayıtlı {eski_offset})" if tum else ""))
    if tum:
        d["tg"]["offset"] = tum[-1]["update_id"] + 1
    kod = str(ayarlar().get("telegram_kurulum_kodu", "")).strip()
    # aynı düğmeye art arda basıldıysa yalnızca sonuncusunu işle (bekleme sırasında tekrar tekrar basılabiliyor)
    son_basis = {}
    for u in guncel:
        if "callback_query" in u:
            son_basis[u["callback_query"].get("data")] = u["update_id"]
    for u in guncel:
        d["tg"]["offset"] = u["update_id"] + 1
        if "callback_query" in u and son_basis.get(u["callback_query"].get("data")) != u["update_id"]:
            continue
        mesaj = u.get("message") or (u.get("callback_query") or {}).get("message") or {}
        kimden = (u.get("message") or u.get("callback_query") or {}).get("from", {}).get("id")
        sohbet = mesaj.get("chat", {}).get("id")
        try:
            if not d["tg"].get("chat_id"):
                metin = (u.get("message") or {}).get("text", "").strip()
                if kod and metin == f"/start {kod}":
                    d["tg"].update({"chat_id": sohbet, "kullanici": kimden})
                    log("Telegram bağlandı")
                    tg_yaz(d, "✅ Bağlantı kuruldu! Bundan sonra yalnızca size cevap vereceğim.\n\n" + YARDIM)
                continue
            if kimden != d["tg"].get("kullanici") or sohbet != d["tg"]["chat_id"]:
                continue  # başkasından gelen her şeyi yok say
            if "callback_query" in u:
                tg_dugme_isle(d, u["callback_query"])
            else:
                tg_mesaj_isle(d, u["message"])
        except Exception as e:
            log(f"Telegram güncellemesi işlenemedi: {e}")
            tg_yaz(d, f"⚠️ Bir hata oluştu: {temizle(str(e))[:300]}")
    if tum:
        d["tg"]["offset"] = tum[-1]["update_id"] + 1
        try:  # işlenenleri Telegram'a "okundu" bildir
            tg("getUpdates", offset=d["tg"]["offset"], limit=1, timeout=0,
               allowed_updates=["message", "callback_query"])
        except Exception as e:
            log(f"Telegram onay bildirimi gönderilemedi: {e}")
    if kaydet:
        yaz_json(DURUM, d)
    return d


# =================================================================== haftalık hazırlık
def vakit_var_mi(tarih, vakit):
    if vakit != "ogle":
        return True
    ay = ayarlar()
    return bool(ay.get("video_aktif", True)) and tarih.weekday() in ay.get("video_gunleri", [0, 1, 2, 3, 4])


def k_hazirla(args=None):
    d = durum()
    k_telegram(d=d)
    try:
        kutuphane_guncelle(sessiz=True)
    except Exception as e:
        log(f"Kütüphane güncellenemedi: {e}")
    ay = ayarlar()
    video_modu = bool(args) and args[0] == "video"  # cuma akşamı: gelecek haftanın öğle videoları
    gun_sayisi = 7 if video_modu else int(ay.get("hafta_gun_sayisi", 7))
    vakitler = ["ogle"] if video_modu else [v for v in VAKITLER if v != "ogle"]
    yeni = []
    saatler = ay.get("paylasim_saatleri", {})
    for i in range(0, gun_sayisi + 1):
        tarih = bugun() + dt.timedelta(days=i)
        for vakit in vakitler:
            anahtar = f"{tarih.isoformat()}-{vakit}"
            if anahtar in d["gunler"] or not vakit_var_mi(tarih, vakit):
                continue
            if i == 0:  # bugün: yalnızca saatine en az 45 dk olan paylaşımlar
                s, dk = map(int, saatler.get(vakit, VAKIT_SAAT[vakit]).split(":"))
                if simdi().replace(tzinfo=None) >= dt.datetime.combine(tarih, dt.time(s, dk)) - dt.timedelta(minutes=45):
                    continue
            gonderi_hazirla(d, anahtar, gonderi_sec(d, tarih, vakit))
            yeni.append(anahtar)
            yaz_json(DURUM, d)
    temizlik(d)
    yaz_json(DURUM, d)
    log(f"Hazırlık bitti: {len(yeni)} yeni paylaşım")
    if d["tg"].get("chat_id") and yeni:
        baslik = (f"🎬 Gelecek haftanın {len(yeni)} öğle videosu" if video_modu
                  else f"📅 Gelecek haftanın {len(yeni)} ayeti")
        tg_yaz(d, f"{baslik} aşağıda. Hepsi onaylı olarak hazırlandı ve kendi saatinde paylaşılacak; sizin bir "
                  f"şey yapmanız gerekmiyor. İstemediğiniz bir paylaşım olursa kartındaki \"✕ Atla\" ya da "
                  f"\"↻ Değiştir\" düğmesine basın.")
        for a in yeni:
            tg_kart_gonder(d, a)
            yaz_json(DURUM, d)
        tg_yaz(d, "Haftanın paylaşımları bu kadar. Hepsi onaylı; uygun değilse kartındaki \"✕ Atla\" ya da "
                  "\"↻ Değiştir\" düğmesine basmanız yeterli.\n\nDüğmeler her 15 dakikada bir işlenir (gece "
                  "01:00'e kadar), sonrasında her paylaşımdan hemen önce ve her akşam 23:00'te.")
    yaz_json(DURUM, d)


def temizlik(d):
    sinir = (bugun() - dt.timedelta(days=21)).isoformat()
    for k in list(d["gunler"]):
        if k[:10] < sinir:
            for a in d["gunler"][k].get("gorseller", []) + [x for x in [d["gunler"][k].get("video")] if x]:
                y = os.path.join(KUYRUK, a)
                if os.path.exists(y):
                    os.remove(y)
            del d["gunler"][k]
            d["tg"]["mesaj"].pop(k, None)


# =================================================================== paylaşım
def gorsel_yukle(yol):
    with open(yol, "rb") as f:
        ham = f.read()
    try:
        r = http(f"https://api.imgbb.com/1/upload?expiration=86400&key={gizli('IMGBB_KEY')}",
                 {"image": base64.b64encode(ham).decode()}, zaman=120)
        return r["data"]["url"]
    except Exception as e:
        log(f"imgbb kullanılamadı ({temizle(str(e))[:80]}), görsel Facebook üzerinden barındırılıyor")
    # yedek yol: görseli sayfaya yayınlanmamış fotoğraf olarak yükle, Facebook'un verdiği adresi kullan
    sayfa, tok = gizli("FB_PAGE_ID"), gizli("META_TOKEN")
    fid = http(f"{GRAPH}/{sayfa}/photos", {"published": "false", "access_token": tok},
               zaman=120, dosyalar={"source": (os.path.basename(yol), ham, "image/jpeg")})["id"]
    resimler = http(f"{GRAPH}/{fid}?fields=images&access_token={tok}").get("images") or []
    if not resimler:
        raise RuntimeError("Facebook görsel adresi alınamadı")
    return max(resimler, key=lambda x: x.get("width", 0))["source"]


def ig_bekle(cid, tok, deneme=40):
    for _ in range(deneme):
        s = http(f"{GRAPH}/{cid}?fields=status_code&access_token={tok}")
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram görseli işleyemedi: {s}")
        time.sleep(3)
    raise RuntimeError("Instagram görsel işleme zaman aşımı")


def instagram_paylas(urller, aciklama):
    ig, tok = gizli("IG_ID"), gizli("META_TOKEN")
    if len(urller) == 1:
        cid = http(f"{GRAPH}/{ig}/media", {"image_url": urller[0], "caption": aciklama, "access_token": tok})["id"]
    else:
        cocuklar = []
        for u in urller:
            c = http(f"{GRAPH}/{ig}/media", {"image_url": u, "is_carousel_item": "true", "access_token": tok})["id"]
            ig_bekle(c, tok)
            cocuklar.append(c)
        cid = http(f"{GRAPH}/{ig}/media", {"media_type": "CAROUSEL", "children": ",".join(cocuklar),
                                            "caption": aciklama, "access_token": tok})["id"]
    ig_bekle(cid, tok)
    mid = http(f"{GRAPH}/{ig}/media_publish", {"creation_id": cid, "access_token": tok})["id"]
    try:
        bag = http(f"{GRAPH}/{mid}?fields=permalink&access_token={tok}").get("permalink")
    except Exception:
        bag = None
    return mid, bag


def facebook_paylas(urller, aciklama):
    sayfa, tok = gizli("FB_PAGE_ID"), gizli("META_TOKEN")
    if len(urller) == 1:
        r = http(f"{GRAPH}/{sayfa}/photos", {"url": urller[0], "message": aciklama, "published": "true",
                                             "access_token": tok})
        return r.get("post_id") or r.get("id")
    ekler = {}
    for i, u in enumerate(urller):
        fid = http(f"{GRAPH}/{sayfa}/photos", {"url": u, "published": "false", "access_token": tok})["id"]
        ekler[f"attached_media[{i}]"] = json.dumps({"media_fbid": fid})
    r = http(f"{GRAPH}/{sayfa}/feed", {"message": aciklama, "access_token": tok, **ekler})
    return r.get("id")


def k_paylas(args):
    vakit = args[0] if args and args[0] in VAKITLER else ("sabah" if simdi().hour < 11 else "ogle" if simdi().hour < 15 else "aksam")
    d = k_telegram(d=durum())  # önce son onayları işle
    anahtar = f"{bugun().isoformat()}-{vakit}"
    g = d["gunler"].get(anahtar)
    if not g:
        log(f"{anahtar}: hazırlanmış paylaşım yok")
        tg_yaz(d, f"⚠️ {etiket(anahtar)} için hazırlanmış paylaşım yok.")
        yaz_json(DURUM, d)
        return
    if g.get("paylasildi") or g.get("iptal"):
        eksik = g.get("paylasildi") and (not g.get("hikaye_ig") or
                                         (ayarlar().get("facebook_paylas", True) and not g.get("hikaye_fb")))
        if eksik and g.get("hikaye_deneme", 0) < 3:
            log(f"{anahtar}: paylaşılmış, eksik hikâye yeniden deneniyor")
            hikaye_paylas(d, anahtar, g)
        else:
            log(f"{anahtar}: paylaşılmış ya da atlanmış, işlem yok")
        yaz_json(DURUM, d)
        return
    if not g.get("onay"):
        log(f"{anahtar}: onaylanmadığı için paylaşılmadı")
        tg_yaz(d, f"⏳ {etiket(anahtar)} paylaşımı onaylanmadığı için yapılmadı.")
        yaz_json(DURUM, d)
        return
    ay = ayarlar()
    hedefler = ["instagram"] + (["facebook"] if ay.get("facebook_paylas", True) else [])
    son_hata = None
    for deneme in range(4):
        try:
            if g.get("video"):
                yol = os.path.join(KUYRUK, g["video"])
                if "instagram" in hedefler and not g.get("instagram_id"):
                    g["instagram_id"], g["instagram_link"] = instagram_reels(yol, g["aciklama"])
                    yaz_json(DURUM, d)
                    log(f"{anahtar}: INSTAGRAM Reels paylaşıldı ({g['instagram_id']})")
                if "facebook" in hedefler and not g.get("facebook_id"):
                    g["facebook_id"] = facebook_reels(yol, g["aciklama"])
                    yaz_json(DURUM, d)
                    log(f"{anahtar}: FACEBOOK Reels paylaşıldı ({g['facebook_id']})")
                if g.get("arka"):
                    d.setdefault("arka_gecmis", {})[str(g["arka"])] = bugun().isoformat()
                urller = []
            else:
                urller = [gorsel_yukle(os.path.join(KUYRUK, a)) for a in g["gorseller"]]
            if "instagram" in hedefler and not g.get("instagram_id"):
                g["instagram_id"], g["instagram_link"] = instagram_paylas(urller, g["aciklama"])
                yaz_json(DURUM, d)
                log(f"{anahtar}: INSTAGRAM paylaşıldı ({g['instagram_id']})")
            if "facebook" in hedefler and not g.get("facebook_id"):
                g["facebook_id"] = facebook_paylas(urller, g["aciklama"])
                yaz_json(DURUM, d)
                log(f"{anahtar}: FACEBOOK paylaşıldı ({g['facebook_id']})")
            g["paylasildi"] = True
            g["zaman"] = simdi().isoformat(timespec="seconds")
            if g.get("ref"):
                for a in ayet_kumesi(g["ref"]):
                    d["gecmis"][a] = bugun().isoformat()
            for b in d["benim"]:
                if b["id"] == g.get("benim_id"):
                    b["son"] = bugun().isoformat()
            yaz_json(DURUM, d)
            tg_kart_guncelle(d, anahtar)
            tg_yaz(d, f"📤 Paylaşıldı: {etiket(anahtar)}\n" + (g.get("ref") and f"📖 {ref_etiket(g['ref'])}\n" or "")
                   + (g.get("instagram_link") or ""), link_preview_options={"is_disabled": True})
            hikaye_paylas(d, anahtar, g)
            yaz_json(DURUM, d)
            return
        except Exception as e:
            son_hata = e
            log(f"Deneme {deneme + 1} başarısız: {e}")
            time.sleep(45)
    yaz_json(DURUM, d)
    tg_yaz(d, f"❌ {etiket(anahtar)} paylaşılamadı.\nHata: {temizle(str(son_hata))[:500]}\n\n"
              f"GitHub'da Actions → Her Gün Bir Ayet → Run workflow ile 'paylas {vakit}' seçerek tekrar deneyebilirsiniz.")
    raise SystemExit(1)


# =================================================================== kurulum / test
def k_kuran_indir(args):
    meal = ayarlar().get("meal", "tr.vakfi")
    for surum in ("quran-uthmani", meal):
        yol = os.path.join(KURAN_DIR, f"{surum}.json")
        if os.path.exists(yol) and "--yeniden" not in args:
            kuran(surum)
            log(f"{surum}: mevcut ve sağlam")
        else:
            kuran_indir(surum)


def k_test(args):
    sonuc = []
    d = durum()
    for ad, fonk in [
        ("Kur'an dosyaları", lambda: (k_kuran_indir([]), "114 sure / 6236 ayet doğrulandı")[1]),
        ("Instagram", lambda: "@" + http(f"{GRAPH}/{gizli('IG_ID')}?fields=username&access_token="
                                           f"{gizli('META_TOKEN')}")["username"]),
        ("Facebook sayfası", lambda: http(f"{GRAPH}/{gizli('FB_PAGE_ID')}?fields=name&access_token="
                                           f"{gizli('META_TOKEN')}")["name"]),
        ("imgbb", lambda: "anahtar tanımlı" if gizli("IMGBB_KEY") else ""),
        ("Telegram botu", lambda: "@" + tg("getMe")["username"]),
        ("Görsel çizimi (Chrome)", lambda: (font_hazirla(), tarayici_yolu())[1]),
    ]:
        try:
            sonuc.append(f"✅ {ad}: {fonk()}")
        except Exception as e:
            sonuc.append(f"❌ {ad}: {temizle(str(e))[:200]}")
    rapor = "Bağlantı testi\n\n" + "\n".join(sonuc)
    log(rapor)
    if d["tg"].get("chat_id"):
        tg_yaz(d, rapor)
    else:
        log(f"Telegram henüz bağlanmadı: bota '/start {ayarlar().get('telegram_kurulum_kodu')}' yazın")
    if any(s.startswith("❌") for s in sonuc):
        raise SystemExit(1)


# =================================================================== video: hafız dinletisi
HAFIZLAR = [  # (görünen ad, everyayah klasör adayları)
    ("Ali el-Huzeyfi", ["Hudhaify_128kbps", "Hudhaify_64kbps", "Hudhaify_32kbps"]),
    ("Muhammed Eyyub", ["Muhammad_Ayyoub_128kbps", "Muhammad_Ayyoub_64kbps", "Muhammad_Ayyoub_32kbps"]),
    ("İbrahim el-Ahdar", ["Ibrahim_Akhdar_32kbps", "Ibrahim_Akhdar_64kbps"]),
    ("Mişari Raşid el-Afasi", ["Alafasy_128kbps", "Alafasy_64kbps"]),
    ("Abdulbasit Abdussamed (murattal)", ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps"]),
    ("Muhammed Sıddık el-Minşavi (murattal)", ["Minshawy_Murattal_128kbps"]),
    ("Mahmud Halil el-Husari", ["Husary_128kbps", "Husary_64kbps"]),
    ("Abdurrahman es-Sudeys", ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"]),
    ("Mahir el-Muaykıli", ["MaherAlMuaiqly128kbps", "Maher_AlMuaiqly_64kbps"]),
]


def ham_indir(url, zaman=60):
    req = urllib.request.Request(url, headers={"User-Agent": "HerGunBirAyet/2.0"})
    with urllib.request.urlopen(req, timeout=zaman) as r:
        return r.read()


def tilavet_indir(klasorler, ref, hedef):
    """ref ('94:5-6') ayetlerini tek mp3'te birleştirir; başarılı klasör adını döndürür."""
    import subprocess, tempfile
    s, a1, a2 = ref_coz(ref)
    parcalar = [f"{s:03d}{a:03d}.mp3" for a in range(a1, a2 + 1)]
    for k in klasorler:
        try:
            with tempfile.TemporaryDirectory() as td:
                yollar = []
                for p in parcalar:
                    veri = ham_indir(f"https://everyayah.com/data/{k}/{p}")
                    if len(veri) < 2000:
                        raise RuntimeError("boş dosya")
                    y = os.path.join(td, p)
                    open(y, "wb").write(veri)
                    yollar.append(y)
                liste = os.path.join(td, "liste.txt")
                open(liste, "w").write("".join(f"file '{y}'\n" for y in yollar))
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", liste,
                                "-ac", "2", "-ar", "44100", "-b:a", "128k", hedef], check=True)
            return k
        except Exception as e:
            log(f"{k}: alınamadı ({temizle(str(e))[:80]})")
    return None


def k_ornek_ses(args):
    d = durum()
    ref = args[0] if args else "94:5-6"
    chat = d["tg"].get("chat_id")
    if not chat:
        log("Telegram bağlı değil")
        return
    tg_yaz(d, f"🎧 Hafız dinletisi — {ref_etiket(ref)}\nKayıtları dinleyip beğendiğinizin numarasını not edin.")
    import tempfile
    gecici = tempfile.mkdtemp()
    n = 0
    for ad, klasorler in HAFIZLAR:
        hedef = os.path.join(gecici, f"ornek{n + 1}.mp3")
        k = tilavet_indir(klasorler, ref, hedef)
        if not k:
            continue
        n += 1
        try:
            tg("sendAudio", chat_id=chat, title=f"{n}) {ad}", performer="Her Gün Bir Ayet",
               caption=f"{n}) {ad}", dosyalar={"audio": (f"ornek{n}.mp3", open(hedef, "rb").read(), "audio/mpeg")})
            log(f"{n}) {ad} [{k}] gönderildi")
        except Exception as e:
            log(f"{ad}: Telegram'a gönderilemedi ({e})")
    log(f"Toplam {n} dinleti gönderildi")


def k_video_ornekleri(args):
    """video/adaylar.json'daki arka plan adaylarından 6 sn'lik numaralı önizlemeler yapıp Telegram'a albüm olarak yollar."""
    import subprocess, tempfile
    d = durum()
    chat = d["tg"].get("chat_id")
    adaylar = oku_json(os.path.join("video", "adaylar.json"), [])
    if not chat or not adaylar:
        log("Telegram bağlı değil ya da aday listesi yok")
        return
    tg_yaz(d, f"🎬 Arka plan video adayları ({len(adaylar)} adet). Her videonun altında numarası ve konusu yazıyor.\n"
              f"Beğendiklerinizin numaralarını not edin (örn. 1, 4, 13, 22…).")
    gecici = tempfile.mkdtemp()
    hazir = []
    for a in adaylar:
        try:
            ham = ham_indir(a["onizleme"], zaman=120)
            giris = os.path.join(gecici, f"g{a['no']}.mp4")
            cikis = os.path.join(gecici, f"o{a['no']}.mp4")
            open(giris, "wb").write(ham)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", giris, "-t", "6", "-an",
                            "-vf", "scale=360:640:force_original_aspect_ratio=increase,crop=360:640,fps=25",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", cikis], check=True)
            hazir.append((a, cikis))
        except Exception as e:
            log(f"{a['no']}: önizleme yapılamadı ({temizle(str(e))[:80]})")
    for i in range(0, len(hazir), 10):
        grup = hazir[i:i + 10]
        medya, dosyalar = [], {}
        for a, yol in grup:
            ad = f"v{a['no']}"
            medya.append({"type": "video", "media": f"attach://{ad}", "caption": f"{a['no']}) {a['kategori']}",
                          "width": 360, "height": 640, "supports_streaming": True})
            dosyalar[ad] = (f"{ad}.mp4", open(yol, "rb").read(), "video/mp4")
        try:
            tg("sendMediaGroup", chat_id=chat, media=medya, dosyalar=dosyalar)
            log(f"{grup[0][0]['no']}–{grup[-1][0]['no']} gönderildi")
        except Exception as e:
            log(f"Albüm gönderilemedi: {e}")
    log(f"Toplam {len(hazir)}/{len(adaylar)} önizleme gönderildi")


# =================================================================== Reels videosu
HAFIZ_KLASORLERI = ["Hudhaify_128kbps", "Hudhaify_64kbps", "Hudhaify_32kbps"]
SES_DIR = os.path.join(KOK, "ses")
VIDEO_DIR = os.path.join(KOK, "video")


def sure_olc(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def ust_katman_ciz(gonderi, parcalar, cikti):
    """Videonun üstüne binecek saydam yazı katmanı (1080x1920 PNG)."""
    ay = ayarlar()
    font_hazirla()
    arap_font = os.environ.get("FONT_AMIRI") or os.path.join(FONTLAR, "Amiri-Regular.ttf")
    tr_font = os.environ.get("FONT_LORA") or os.path.join(FONTLAR, "Lora.ttf")
    altin, krem = "#e3c47a", "#fbf6ea"
    cok = len(parcalar) > 1
    arapca = " ".join(f"{p['arapca']} ({str(p['no']).translate(ARAP_RAKAM)})" if cok else p["arapca"] for p in parcalar)
    meal = " ".join((f'<sup>{p["no"]}</sup>' if cok else "") + html.escape(p["meal"]) for p in parcalar)
    arap_blok = (f'<div id="arap">{html.escape(arapca)}</div><div class="ayrac"></div>'
                 if len(arapca) <= int(ay.get("arapca_maks_karakter", 260)) else '<div id="arap" style="display:none"></div>')
    sayfa = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Arap;src:url("{_url(arap_font)}")}}
@font-face{{font-family:Tr;src:url("{_url(tr_font)}")}}
html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;background:transparent}}
body{{color:{krem};position:relative;font-family:Tr,Georgia,serif;text-shadow:0 2px 14px rgba(0,0,0,.75),0 0 3px rgba(0,0,0,.5)}}
.ust{{position:absolute;top:250px;left:0;right:0;text-align:center}}
.baslik{{color:{altin};font-weight:700;font-size:38px;letter-spacing:12px;padding-left:12px}}
.ayrac{{margin:30px auto;width:240px;height:2px;background:{altin};position:relative;box-shadow:0 1px 6px rgba(0,0,0,.6)}}
.ayrac.kucuk{{width:180px;margin:26px auto 0}}
.ayrac::after{{content:"";position:absolute;left:50%;top:50%;width:13px;height:13px;background:{altin};transform:translate(-50%,-50%) rotate(45deg)}}
#govde{{position:absolute;left:100px;right:100px;top:400px;bottom:520px;display:flex;flex-direction:column;justify-content:center;text-align:center}}
#arap{{font-family:Arap,serif;direction:rtl;font-size:62px;line-height:1.8}}
#meal{{font-family:Tr,Georgia,serif;font-weight:600;font-size:66px;line-height:1.4}}
#meal sup{{color:{altin};font-size:.5em;font-weight:700;margin:0 .15em}}
.alt{{position:absolute;bottom:420px;left:0;right:0;text-align:center;color:{altin};font-weight:700;font-size:38px}}
.hesap{{position:absolute;bottom:365px;left:0;right:0;text-align:center;font-size:28px}}
</style></head><body>
<div class="ust"><div class="baslik">{html.escape(ay.get("baslik", "HER GÜN BİR AYET"))}</div><div class="ayrac kucuk"></div></div>
<div id="govde">{arap_blok}<div id="meal">“{meal}”</div></div>
<div class="alt">{html.escape(ref_etiket(gonderi["ref"]))}</div><div class="hesap">{html.escape(ay.get('hesap_adi', ''))}</div>
<script>
function sigdir(){{var g=document.getElementById('govde'),a=document.getElementById('arap'),m=document.getElementById('meal');
 var var_a=a.style.display!=='none',A=62,M=66;
 function sig(){{return a.scrollHeight+m.scrollHeight+(var_a?90:0)<=g.clientHeight}}
 function uy(){{a.style.fontSize=A+'px';m.style.fontSize=M+'px'}}
 uy();while(!sig()&&A>46){{A-=2;uy()}}while(!sig()&&M>36){{M-=2;uy()}}while(!sig()&&A>34){{A-=2;uy()}}}}
document.fonts.ready.then(sigdir);sigdir();
</script></body></html>"""
    sayfa_png(sayfa, cikti)


def kanca_katmani_ciz(kanca, cikti):
    """Videonun ilk saniyelerinde görünen açılış yazısı (saydam 1080x1920 PNG)."""
    ay = ayarlar()
    font_hazirla()
    tr_font = os.environ.get("FONT_LORA") or os.path.join(FONTLAR, "Lora.ttf")
    altin, krem = "#e3c47a", "#fbf6ea"
    sayfa = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Tr;src:url("{_url(tr_font)}")}}
html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;background:transparent}}
body{{color:{krem};position:relative;font-family:Tr,Georgia,serif;text-shadow:0 3px 18px rgba(0,0,0,.8),0 0 4px rgba(0,0,0,.6)}}
.ust{{position:absolute;top:250px;left:0;right:0;text-align:center}}
.baslik{{color:{altin};font-weight:700;font-size:38px;letter-spacing:12px;padding-left:12px}}
.ayrac{{margin:26px auto 0;width:180px;height:2px;background:{altin};position:relative}}
.ayrac::after{{content:"";position:absolute;left:50%;top:50%;width:13px;height:13px;background:{altin};transform:translate(-50%,-50%) rotate(45deg)}}
#k{{position:absolute;left:90px;right:90px;top:560px;bottom:640px;display:flex;align-items:center;justify-content:center;text-align:center;font-weight:700;font-size:104px;line-height:1.25}}
</style></head><body>
<div class="ust"><div class="baslik">{html.escape(ay.get("baslik", "HER GÜN BİR AYET"))}</div><div class="ayrac"></div></div>
<div id="k"><span id="m">{html.escape(kanca)}</span></div>
<script>
function sig(){{var k=document.getElementById('k'),m=document.getElementById('m'),f=104;
 while((m.offsetHeight>k.clientHeight||m.offsetWidth>k.clientWidth)&&f>56){{f-=4;k.style.fontSize=f+'px'}}}}
document.fonts.ready.then(sig);sig();
</script></body></html>"""
    sayfa_png(sayfa, cikti)


def sayfa_png(sayfa, cikti):
    """HTML sayfasını başsız Chrome ile saydam 1080x1920 PNG'ye çizer."""
    with tempfile.TemporaryDirectory() as td:
        h, png = os.path.join(td, "k.html"), os.path.join(td, "k.png")
        open(h, "w", encoding="utf-8").write(sayfa)
        komut = [tarayici_yolu(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                 "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                 "--default-background-color=00000000", "--force-device-scale-factor=1",
                 "--window-size=1080,1920", "--virtual-time-budget=8000", "--allow-file-access-from-files",
                 f"--user-data-dir={os.path.join(td, 'profil')}", f"--screenshot={png}", _url(h)]
        for _ in range(4):
            if os.path.exists(png):
                os.remove(png)
            subprocess.run(komut, capture_output=True, timeout=120)
            if os.path.exists(png):
                from PIL import Image
                img = Image.open(png).convert("RGBA").crop((0, 0, 1080, 1920))
                if img.getpixel((5, 5))[3] < 10:  # arka plan gerçekten saydam mı
                    img.save(cikti)
                    return
        raise RuntimeError("Yazı katmanı çizilemedi")


def video_uret(gonderi, video_yolu, ses_yolu, cikti):
    """Arka plan videosu + koyu yeşil perde + yazı katmanı + tilavet → 1080x1920 Reels."""
    ay = ayarlar()
    parcalar = parcalar_getir(gonderi["ref"], ay.get("meal", "tr.vakfi"))
    with tempfile.TemporaryDirectory() as td:
        katman = os.path.join(td, "katman.png")
        ust_katman_ciz(gonderi, parcalar, katman)
        kanca = (gonderi.get("kanca") or video_kancalari().get(gonderi["ref"], "")).strip()
        kanca_png = os.path.join(td, "kanca.png")
        if kanca:
            kanca_katmani_ciz(kanca, kanca_png)
        ses_sure = sure_olc(ses_yolu)
        giris = KANCA_SURE if kanca else 0.0  # açılış yazısının ekranda kaldığı süre
        bas, son = giris + (0.3 if kanca else 0.8), 1.6
        toplam = min(max(ses_sure + bas + son, VIDEO_EN_KISA), 90)  # kısa tilavette ayet metni sonda daha uzun kalır
        filtre = (f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,"
                  f"eq=saturation=0.85[bg];"
                  f"color=c=0x0a2a20@0.50:s=1080x1920:r=30[perde];"
                  f"[bg][perde]overlay=shortest=1[b2];"
                  f"[1:v]format=rgba,fade=t=in:st={max(giris - 0.35, 0):.2f}:d={0.35 if kanca else 0.4}:alpha=1[yazi];")
        if kanca:
            filtre += (f"[3:v]format=rgba,fade=t=out:st={giris - 0.35:.2f}:d=0.35:alpha=1[kanca];"
                       f"[b2][kanca]overlay=0:0[b3];[b3][yazi]overlay=0:0,")
        else:
            filtre += "[b2][yazi]overlay=0:0,"
        filtre += (f"fade=t=out:st={toplam - 0.9:.2f}:d=0.9,format=yuv420p[v];"
                   f"[2:a]adelay={int(bas * 1000)}|{int(bas * 1000)},apad,afade=t=out:st={toplam - 0.9:.2f}:d=0.9[a]")
        girdiler = ["-stream_loop", "-1", "-i", video_yolu, "-loop", "1", "-i", katman, "-i", ses_yolu]
        if kanca:
            girdiler += ["-loop", "1", "-i", kanca_png]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + girdiler + ["-filter_complex", filtre,
                        "-map", "[v]", "-map", "[a]", "-t", f"{toplam:.2f}", "-c:v", "libx264", "-preset", "medium",
                        "-crf", "21", "-maxrate", "6M", "-bufsize", "12M", "-profile:v", "high",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                        "-movflags", "+faststart", cikti], check=True)
    return toplam


def k_ornek_video(args):
    """Örnek Reels: python hgba.py ornek_video [ref] [video_no]"""
    d = durum()
    chat = d["tg"].get("chat_id")
    ref = args[0] if args else "94:5-6"
    no = int(args[1]) if len(args) > 1 else 9
    aday = next(a for a in oku_json(os.path.join(VIDEO_DIR, "adaylar.json"), []) if a["no"] == no)
    gecici = tempfile.mkdtemp()
    ses = os.path.join(gecici, "ses.mp3")
    if not tilavet_indir(HAFIZ_KLASORLERI, ref, ses):
        raise RuntimeError("Tilavet indirilemedi")
    vid = os.path.join(gecici, "arka.mp4")
    open(vid, "wb").write(ham_indir(aday["hd"], zaman=300))
    cikti = os.path.join(gecici, "reels.mp4")
    sure = video_uret({"tur": "ayet", "ref": ref}, vid, ses, cikti)
    log(f"Örnek video hazır: {sure:.1f} sn, {os.path.getsize(cikti) // 1024} KB")
    if chat:
        tg("sendVideo", chat_id=chat, width=1080, height=1920, duration=int(sure), supports_streaming=True,
           caption=f"🎬 Örnek Reels — {ref_etiket(ref)}\nArka plan: {aday['no']}) {aday['kategori']} · Tilavet: Ali el-Huzeyfi",
           dosyalar={"video": ("reels.mp4", open(cikti, "rb").read(), "video/mp4")})


# =================================================================== video kütüphanesi ve Reels paylaşımı
VIDEO_AYET_LISTESI = os.path.join(KOK, "video_ayetler.txt")
KANCA_SURE = 2.0       # açılış yazısının ekranda kaldığı saniye
VIDEO_EN_KISA = 11.0   # Reels en az bu kadar saniye olur (para kazanma için 10 sn şartı)
ARKA_DIR = os.path.join(VIDEO_DIR, "arka")
KUTUPHANE = os.path.join(VIDEO_DIR, "kutuphane.json")
SECILEN_ARKALAR = [4, 9, 10, 12, 13, 16, 19, 21, 24, 26, 30, 32, 33, 34, 40, 41, 43, 44, 45, 46, 47, 48, 49]
KATEGORI_TEMA = {  # kategori -> (kısa ad, temalar)
    "Bulutlar": ("bulut", ["tefekkur", "rahmet", "huzur", "dua"]),
    "Gün doğumu": ("gundogumu", ["umut", "sukur", "tovbe", "dua"]),
    "Deniz": ("deniz", ["kudret", "tefekkur", "ahiret"]),
    "Yağmur": ("yagmur", ["rahmet", "tovbe", "rizik"]),
    "Orman": ("orman", ["huzur", "sukur", "tefekkur"]),
    "Çöl": ("col", ["sabir", "tevekkul", "ahiret"]),
    "Yıldızlar": ("yildiz", ["tefekkur", "kudret", "ahiret", "dua"]),
    "Su/Şelale": ("selale", ["rahmet", "huzur", "rizik"]),
    "Sisli dağ": ("dag", ["sabir", "tevekkul", "huzur", "kudret", "dua"]),
    "Başak tarlası": ("basak", ["rizik", "infak", "sukur"]),
}
VIDEO_MAKS_SES = 45  # saniye; daha uzun tilavetli ayetler videoya alınmaz
ARKA_TEKRAR_GUN = 14


def video_liste_oku():
    """video_ayetler.txt: 'ref | tema1, tema2' satırları -> [(ref, [temalar])]"""
    sonuc = []
    if not os.path.exists(VIDEO_AYET_LISTESI):
        return sonuc
    for satir in open(VIDEO_AYET_LISTESI, encoding="utf-8"):
        satir = satir.split("#")[0].strip()
        if not satir:
            continue
        ref_k, _, tema_k = satir.partition("|")
        tema_k = tema_k.partition("|")[0]
        try:
            s_, a1, a2 = ref_coz(ref_k.strip())
        except ValueError:
            log(f"video_ayetler.txt: geçersiz satır atlandı: {satir}")
            continue
        sonuc.append((ref_metni(s_, a1, a2), [t.strip() for t in tema_k.split(",") if t.strip()]))
    return sonuc


def video_kancalari():
    """video_ayetler.txt'nin üçüncü sütunu: videonun başında gösterilen açılış yazısı -> {ref: yazı}"""
    sonuc = {}
    if not os.path.exists(VIDEO_AYET_LISTESI):
        return sonuc
    for satir in open(VIDEO_AYET_LISTESI, encoding="utf-8"):
        satir = satir.split("#")[0].strip()
        parcalar = [x.strip() for x in satir.split("|")]
        if len(parcalar) >= 3 and parcalar[2]:
            try:
                s_, a1, a2 = ref_coz(parcalar[0])
            except ValueError:
                continue
            sonuc[ref_metni(s_, a1, a2)] = parcalar[2]
    return sonuc


def ses_dosyalari(ref):
    s, a1, a2 = ref_coz(ref)
    return [os.path.join(SES_DIR, f"{s:03d}{a:03d}.mp3") for a in range(a1, a2 + 1)]


def ses_suresi(ref):
    """Kütüphanedeki tilavetin toplam süresi; eksik dosya varsa None."""
    sureler = oku_json(os.path.join(SES_DIR, "sureler.json"), {})
    toplam = 0.0
    for y in ses_dosyalari(ref):
        ad = os.path.basename(y)
        if not os.path.exists(y):
            return None
        toplam += sureler.get(ad) or sure_olc(y)
    return toplam


def ses_birlestir(ref, hedef):
    yollar = ses_dosyalari(ref)
    with tempfile.TemporaryDirectory() as td:
        liste = os.path.join(td, "liste.txt")
        open(liste, "w").write("".join(f"file '{os.path.abspath(y)}'\n" for y in yollar))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", liste,
                        "-ac", "2", "-ar", "44100", "-b:a", "160k", hedef], check=True)


def kutuphane_guncelle(sessiz=False):
    """Seçilen arka plan videolarını ve video listesindeki ayetlerin Huzeyfi tilavetlerini bir kez indirir."""
    os.makedirs(ARKA_DIR, exist_ok=True)
    os.makedirs(SES_DIR, exist_ok=True)
    adaylar = {a["no"]: a for a in oku_json(os.path.join(VIDEO_DIR, "adaylar.json"), [])}
    kut = {str(k["no"]): k for k in oku_json(KUTUPHANE, [])}
    yeni_video = yeni_ses = 0
    hatalar = []
    for no in SECILEN_ARKALAR:
        dosya = os.path.join(ARKA_DIR, f"{no}.mp4")
        if str(no) in kut and os.path.exists(dosya):
            continue
        a = adaylar.get(no)
        if not a:
            continue
        try:
            with tempfile.TemporaryDirectory() as td:
                giris = os.path.join(td, "g.mp4")
                for deneme in range(3):
                    try:
                        open(giris, "wb").write(ham_indir(a["hd"], zaman=300))
                        break
                    except Exception:
                        if deneme == 2:
                            raise
                        time.sleep(5)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", giris, "-t", "25", "-an",
                                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
                                "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-pix_fmt", "yuv420p",
                                "-movflags", "+faststart", dosya], check=True)
            kisa, temalar = KATEGORI_TEMA.get(a["kategori"], ("", []))
            kut[str(no)] = {"no": no, "kategori": a["kategori"], "kisa": kisa, "temalar": temalar,
                            "dosya": f"{no}.mp4", "sure": round(sure_olc(dosya), 1)}
            yeni_video += 1
            log(f"Arka plan videosu eklendi: {no}) {a['kategori']} ({os.path.getsize(dosya) // 1024} KB)")
        except Exception as e:
            hatalar.append(f"video {no}: {temizle(str(e))[:80]}")
    yaz_json(KUTUPHANE, sorted(kut.values(), key=lambda k: k["no"]))
    sureler = oku_json(os.path.join(SES_DIR, "sureler.json"), {})
    for ref, _ in video_liste_oku():
        s, a1, a2 = ref_coz(ref)
        for a in range(a1, a2 + 1):
            ad = f"{s:03d}{a:03d}.mp3"
            y = os.path.join(SES_DIR, ad)
            if os.path.exists(y) and ad in sureler:
                continue
            for k in HAFIZ_KLASORLERI:
                try:
                    veri = ham_indir(f"https://everyayah.com/data/{k}/{ad}")
                    if len(veri) < 2000:
                        raise RuntimeError("boş dosya")
                    open(y, "wb").write(veri)
                    sure = sure_olc(y)
                    if sure < 0.5:
                        raise RuntimeError("bozuk dosya")
                    sureler[ad] = round(sure, 2)
                    yeni_ses += 1
                    break
                except Exception as e:
                    if os.path.exists(y):
                        os.remove(y)
                    if k == HAFIZ_KLASORLERI[-1]:
                        hatalar.append(f"ses {ad}: {temizle(str(e))[:60]}")
    yaz_json(os.path.join(SES_DIR, "sureler.json"), dict(sorted(sureler.items())))
    log(f"Kütüphane: {yeni_video} yeni video, {yeni_ses} yeni tilavet, {len(hatalar)} hata")
    for h in hatalar[:20]:
        log(f"  - {h}")
    return yeni_video, yeni_ses, hatalar


def k_kutuphane(args):
    yv, ys, hatalar = kutuphane_guncelle()
    d = durum()
    kut = oku_json(KUTUPHANE, [])
    hazir = [r for r, _ in video_liste_oku() if (ses_suresi(r) or 999) <= VIDEO_MAKS_SES]
    tg_yaz(d, f"📚 Video kütüphanesi güncellendi\n• Arka plan videosu: {len(kut)} ({yv} yeni)\n"
              f"• Tilavet dosyası: {ys} yeni\n• Videoya hazır ayet: {len(hazir)}"
              + (f"\n⚠️ {len(hatalar)} dosya alınamadı, bir sonraki çalışmada tekrar denenecek." if hatalar else ""))


def video_sec(d, tarih, planda, haric=()):
    ay = ayarlar()
    meal_kodu = ay.get("meal", "tr.vakfi")
    liste = [(r, t) for r, t in video_liste_oku() if (ses_suresi(r) or 999) <= VIDEO_MAKS_SES]
    if not liste:
        raise RuntimeError("Videoya hazır ayet yok (kütüphane boş)")
    refs = [r for r, _ in liste]
    ref = listeden_sec(d, "video", refs, int(ay.get("ayet_tekrar_gun", 90)), planda, tarih, meal_kodu, haric)
    if not ref:
        ref = sorted([r for r in refs if r not in haric] or refs,
                     key=lambda r: son_paylasim(d, ayet_kumesi(r)) or "")[0]
    return {"tur": "video", "ref": ref, "temalar": dict(liste)[ref], "kanca": video_kancalari().get(ref, "")}


def arka_sec(d, temalar, haric=()):
    kut = oku_json(KUTUPHANE, [])
    kut = [k for k in kut if os.path.exists(os.path.join(ARKA_DIR, k["dosya"]))]
    if not kut:
        raise RuntimeError("Arka plan videosu yok (önce 'kutuphane' çalıştırılmalı)")
    gecmis = d.get("arka_gecmis", {})
    planli = {g.get("arka") for k, g in d["gunler"].items() if g.get("video") and not g.get("paylasildi")
              and not g.get("iptal")}

    def puan(k):
        kisa_eslesme = k["kisa"] in temalar
        tema_eslesme = len(set(k["temalar"]) & set(temalar))
        son = gecmis.get(str(k["no"]))
        taze = not son or (bugun() - dt.date.fromisoformat(son)).days >= ARKA_TEKRAR_GUN
        return (k["no"] not in haric, k["no"] not in planli, taze, kisa_eslesme, tema_eslesme > 0,
                -(int(son.replace("-", "")) if son else 0), tema_eslesme)

    return max(kut, key=puan)


def video_gonderi_hazirla(d, anahtar, secim, arka_haric=()):
    ay = ayarlar()
    meal_kodu = ay.get("meal", "tr.vakfi")
    os.makedirs(KUYRUK, exist_ok=True)
    eski = d["gunler"].get(anahtar, {})
    for a in eski.get("gorseller", []) + [x for x in [eski.get("video")] if x]:
        if os.path.exists(os.path.join(KUYRUK, a)):
            os.remove(os.path.join(KUYRUK, a))
    arka = arka_sec(d, secim.get("temalar", []), haric=tuple(x for x in arka_haric if x))
    ad = f"{anahtar}-{int(time.time())}.mp4"
    with tempfile.TemporaryDirectory() as td:
        ses = os.path.join(td, "ses.mp3")
        ses_birlestir(secim["ref"], ses)
        sure = video_uret(secim, os.path.join(ARKA_DIR, arka["dosya"]), ses, os.path.join(KUYRUK, ad))
    parcalar = parcalar_getir(secim["ref"], meal_kodu)
    g = {k: v for k, v in secim.items() if k not in ("gorseller", "video", "aciklama", "onay", "iptal")}
    g.update({"tur": "video", "onay": True, "iptal": False, "paylasildi": False, "gorseller": [], "video": ad,
              "arka": arka["no"], "arka_ad": arka["kategori"], "sure": round(sure, 1),
              "aciklama": aciklama_uret({"tur": "video", "ref": secim["ref"]}, parcalar),
              "hazirlanma": simdi().isoformat(timespec="seconds")})
    d["gunler"][anahtar] = g
    log(f"{anahtar}: video hazırlandı — {g['ref']} · arka plan {arka['no']}) {arka['kategori']} · {sure:.1f} sn")
    return g


def http_ham(url, govde, basliklar, zaman=300):
    req = urllib.request.Request(url, data=govde, headers={"User-Agent": "HerGunBirAyet/2.0", **basliklar})
    try:
        with urllib.request.urlopen(req, timeout=zaman) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(temizle(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")) from None


def instagram_reels(yol, aciklama):
    ig, tok = gizli("IG_ID"), gizli("META_TOKEN")
    ham = open(yol, "rb").read()
    r = http(f"{GRAPH}/{ig}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": aciklama,
                                      "share_to_feed": "true", "thumb_offset": "900", "access_token": tok})
    cid = r["id"]
    adres = r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[-1]}/{cid}"
    http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
    ig_bekle(cid, tok, deneme=100)
    mid = http(f"{GRAPH}/{ig}/media_publish", {"creation_id": cid, "access_token": tok})["id"]
    try:
        bag = http(f"{GRAPH}/{mid}?fields=permalink&access_token={tok}").get("permalink")
    except Exception:
        bag = None
    return mid, bag


def facebook_reels(yol, aciklama):
    sayfa, tok = gizli("FB_PAGE_ID"), gizli("META_TOKEN")
    ham = open(yol, "rb").read()
    bas = http(f"{GRAPH}/{sayfa}/video_reels", {"upload_phase": "start", "access_token": tok})
    vid = bas["video_id"]
    adres = bas.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH.rsplit('/', 1)[-1]}/{vid}"
    http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
    http(f"{GRAPH}/{sayfa}/video_reels", {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                          "description": aciklama, "access_token": tok})
    return vid


def hikaye_gorseli(yol, tur, cikti):
    """1080x1350 ayet görselini 1080x1920 hikâye zeminine yerleştirir."""
    from PIL import Image
    r1, r2, _, _ = TEMALAR.get(tur, TEMALAR["ayet"])
    c1 = tuple(int(r1[i:i + 2], 16) for i in (1, 3, 5))
    c2 = tuple(int(r2[i:i + 2], 16) for i in (1, 3, 5))
    serit = Image.new("RGB", (1, 1920))
    for y in range(1920):
        serit.putpixel((0, y), tuple(int(c1[k] + (c2[k] - c1[k]) * y / 1919) for k in range(3)))
    zemin = serit.resize((1080, 1920))
    slayt = Image.open(yol).convert("RGB").resize((1080, 1350))
    zemin.paste(slayt, (0, 285))
    zemin.save(cikti, "JPEG", quality=92)


def hikaye_hafif(yol):
    """Instagram hikâyesi yüksek bit hızlı videoları reddediyor; büyük dosyanın hafif bir kopyasını çıkarır."""
    if os.path.getsize(yol) < 12_000_000 or not shutil.which("ffmpeg"):
        return yol
    cikti = os.path.join(tempfile.mkdtemp(), "hikaye.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", yol, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "23", "-maxrate", "4M", "-bufsize", "8M", "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", cikti], check=True)
    log(f"Hikâye için hafif video: {os.path.getsize(yol) // 1_000_000} MB -> {os.path.getsize(cikti) // 1_000_000} MB")
    return cikti


def ig_hikaye_video(yol):
    ig, tok = gizli("IG_ID"), gizli("META_TOKEN")
    ham = open(hikaye_hafif(yol), "rb").read()
    for deneme in range(3):  # Instagram yüklemeyi ara sıra "ProcessingFailedError" ile reddediyor; yeni kapla tekrar dene
        try:
            r = http(f"{GRAPH}/{ig}/media", {"media_type": "STORIES", "upload_type": "resumable", "access_token": tok})
            adres = r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[-1]}/{r['id']}"
            http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
            ig_bekle(r["id"], tok, deneme=100)
            return http(f"{GRAPH}/{ig}/media_publish", {"creation_id": r["id"], "access_token": tok})["id"]
        except Exception as e:
            if deneme == 2:
                raise
            log(f"Instagram hikâye videosu yüklenemedi, tekrar deneniyor: {temizle(str(e))[:120]}")
            time.sleep(30)


def ig_hikaye_gorsel(url):
    ig, tok = gizli("IG_ID"), gizli("META_TOKEN")
    cid = http(f"{GRAPH}/{ig}/media", {"media_type": "STORIES", "image_url": url, "access_token": tok})["id"]
    ig_bekle(cid, tok)
    return http(f"{GRAPH}/{ig}/media_publish", {"creation_id": cid, "access_token": tok})["id"]


def fb_hikaye_video(yol):
    sayfa, tok = gizli("FB_PAGE_ID"), gizli("META_TOKEN")
    ham = open(yol, "rb").read()
    bas = http(f"{GRAPH}/{sayfa}/video_stories", {"upload_phase": "start", "access_token": tok})
    vid = bas["video_id"]
    adres = bas.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH.rsplit('/', 1)[-1]}/{vid}"
    http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
    r = http(f"{GRAPH}/{sayfa}/video_stories", {"upload_phase": "finish", "video_id": vid, "access_token": tok})
    return r.get("post_id") or vid


def fb_hikaye_gorsel(yol):
    sayfa, tok = gizli("FB_PAGE_ID"), gizli("META_TOKEN")
    fid = http(f"{GRAPH}/{sayfa}/photos", {"published": "false", "access_token": tok},
               zaman=120, dosyalar={"source": ("hikaye.jpg", open(yol, "rb").read(), "image/jpeg")})["id"]
    r = http(f"{GRAPH}/{sayfa}/photo_stories", {"photo_id": fid, "access_token": tok})
    return r.get("post_id") or fid


def hikaye_paylas(d, anahtar, g):
    """Paylaşımı Instagram ve Facebook hikâyesine de koyar. Hata olursa ana paylaşımı etkilemez."""
    ay = ayarlar()
    if not ay.get("hikaye_paylas", True):
        return
    if not g.get("video") and not ay.get("hikaye_gorsel", True):
        return
    hedefler = ["instagram"] + (["facebook"] if ay.get("facebook_paylas", True) else [])
    hatalar = []
    g["hikaye_deneme"] = g.get("hikaye_deneme", 0) + 1
    with tempfile.TemporaryDirectory() as td:
        gorseller = []
        if not g.get("video"):
            for i, a in enumerate(g.get("gorseller", [])[:4]):
                y = os.path.join(td, f"h{i}.jpg")
                hikaye_gorseli(os.path.join(KUYRUK, a), g.get("tur", "ayet"), y)
                gorseller.append(y)
        if "instagram" in hedefler and not g.get("hikaye_ig"):
            try:
                if g.get("video"):
                    g["hikaye_ig"] = [ig_hikaye_video(os.path.join(KUYRUK, g["video"]))]
                else:
                    g["hikaye_ig"] = [ig_hikaye_gorsel(gorsel_yukle(y)) for y in gorseller]
                log(f"{anahtar}: Instagram hikâyesi paylaşıldı")
            except Exception as e:
                hatalar.append(f"Instagram: {temizle(str(e))[:200]}")
        if "facebook" in hedefler and not g.get("hikaye_fb"):
            try:
                if g.get("video"):
                    g["hikaye_fb"] = [fb_hikaye_video(os.path.join(KUYRUK, g["video"]))]
                else:
                    g["hikaye_fb"] = [fb_hikaye_gorsel(y) for y in gorseller]
                log(f"{anahtar}: Facebook hikâyesi paylaşıldı")
            except Exception as e:
                hatalar.append(f"Facebook: {temizle(str(e))[:200]}")
    if hatalar:
        for h in hatalar:
            log(f"{anahtar}: hikâye paylaşılamadı — {h}")
        tg_yaz(d, f"⚠️ {etiket(anahtar)} gönderisi paylaşıldı ama hikâyeye konamadı:\n" + "\n".join(hatalar))


def k_reels_dene(args):
    """Reels yükleme yolunu yayınlamadan dener: video üretir, Instagram'a ve Facebook'a yükler, yayınlamaz."""
    d = durum()
    secim = video_sec(d, bugun(), set())
    with tempfile.TemporaryDirectory() as td:
        ses, cikti = os.path.join(td, "s.mp3"), os.path.join(td, "r.mp4")
        ses_birlestir(secim["ref"], ses)
        arka = arka_sec(d, secim["temalar"])
        sure = video_uret(secim, os.path.join(ARKA_DIR, arka["dosya"]), ses, cikti)
        ham = open(cikti, "rb").read()
        sonuc = [f"Video: {ref_etiket(secim['ref'])} · {arka['no']}) {arka['kategori']} · {sure:.1f} sn · "
                 f"{len(ham) // 1024} KB"]
        ig, fb, tok = gizli("IG_ID"), gizli("FB_PAGE_ID"), gizli("META_TOKEN")
        try:
            r = http(f"{GRAPH}/{ig}/media", {"media_type": "REELS", "upload_type": "resumable",
                                              "caption": "deneme", "access_token": tok})
            adres = r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[-1]}/{r['id']}"
            http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
            ig_bekle(r["id"], tok, deneme=100)
            sonuc.append("✅ Instagram Reels: yükleme ve işleme başarılı (yayınlanmadı)")
        except Exception as e:
            sonuc.append(f"❌ Instagram Reels: {temizle(str(e))[:300]}")
        try:
            r = http(f"{GRAPH}/{ig}/media", {"media_type": "STORIES", "upload_type": "resumable", "access_token": tok})
            adres = r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[-1]}/{r['id']}"
            http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
            ig_bekle(r["id"], tok, deneme=100)
            sonuc.append("✅ Instagram hikâye: yükleme ve işleme başarılı (yayınlanmadı)")
        except Exception as e:
            sonuc.append(f"❌ Instagram hikâye: {temizle(str(e))[:300]}")
        try:
            b = http(f"{GRAPH}/{fb}/video_reels", {"upload_phase": "start", "access_token": tok})
            adres = b.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH.rsplit('/', 1)[-1]}/{b['video_id']}"
            http_ham(adres, ham, {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(ham))})
            sonuc.append("✅ Facebook Reels: yükleme başarılı (yayınlanmadı)")
        except Exception as e:
            sonuc.append(f"❌ Facebook Reels: {temizle(str(e))[:300]}")
    for x in sonuc:
        log(x)
    tg_yaz(d, "🧪 Reels deneme\n" + "\n".join(sonuc))
    if any(x.startswith("❌") for x in sonuc):
        raise SystemExit(1)


def k_videolari_yenile(args):
    """Henüz paylaşılmamış öğle videolarını aynı ayet ve arka planla yeniden üretir (onay durumu korunur)."""
    d = durum()
    sayi = 0
    for anahtar, g in sorted(d["gunler"].items()):
        if not g.get("video") or g.get("paylasildi") or anahtar[:10] < bugun().isoformat():
            continue
        arka = next((k for k in oku_json(KUTUPHANE, []) if k["no"] == g.get("arka")), None)
        if not arka:
            continue
        eski = os.path.join(KUYRUK, g["video"])
        ad = f"{anahtar}-{int(time.time())}.mp4"
        with tempfile.TemporaryDirectory() as td:
            ses = os.path.join(td, "ses.mp3")
            ses_birlestir(g["ref"], ses)
            g["sure"] = round(video_uret(g, os.path.join(ARKA_DIR, arka["dosya"]), ses, os.path.join(KUYRUK, ad)), 1)
        if os.path.exists(eski):
            os.remove(eski)
        g["video"] = ad
        yaz_json(DURUM, d)
        sayi += 1
        log(f"{anahtar}: video yenilendi ({g['ref']} · {arka['kategori']})")
    log(f"Toplam {sayi} video yenilendi")


KOMUTLAR = {"hazirla": k_hazirla, "telegram": k_telegram, "paylas": k_paylas, "kuran_indir": k_kuran_indir,
            "test": k_test, "ornek_ses": k_ornek_ses, "video_ornekleri": k_video_ornekleri,
            "ornek_video": k_ornek_video, "kutuphane": k_kutuphane,
            "reels_dene": k_reels_dene, "videolari_yenile": k_videolari_yenile}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in KOMUTLAR:
        print(__doc__)
        sys.exit(1)
    os.chdir(KOK)
    KOMUTLAR[sys.argv[1]](sys.argv[2:])

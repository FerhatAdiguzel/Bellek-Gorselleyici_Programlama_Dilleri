#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sunum.py  —  Programlama Dilleri / Hafta 6 · sınıf demosu

Spyder'da F5'e basın. Konsola bölüm başlıkları ve ölçümler düşer,
Plots paneline (sağ üst) sırayla figürler çizilir; anlatırken panelin
ok tuşlarıyla adım adım gezersiniz.

Ayarlar aşağıdaki üç satırda:
    TEMA     "acik" / "koyu"   (Spyder temanızla aynı olsun)
    SENARYO  "hepsi" veya tek bir bölüm anahtarı
    RAM_RAPORU  son bölümde gerçek bellek haritasını (vmmap + mincore) çıkar
    HIZ      kaç adımda bir figür çizilsin (1 = hepsi, 2 = atlayarak)

Gereken ayar: Tools > Preferences > IPython console > Graphics > Backend = Inline
Uyarı: dosyayı DEBUG ile değil, normal Run (F5) ile çalıştırın —
Spyder'ın hata ayıklayıcısı da sys.settrace kullandığı için ikisi çakışır.
"""

import os
import sys

TEMA = "acik"
SENARYO = "hepsi"
HIZ = 1
RAM_RAPORU = True      # son bölüm: nesneler bilgisayarın RAM'inde gerçekten nerede?

BURASI = os.path.dirname(os.path.abspath(__file__))
if BURASI not in sys.path:
    sys.path.insert(0, BURASI)

# Bu dosya Spyder/IPython icindir (figurler Plots panelinde birikir). VS Code'da
# dogrudan calistirilirsa, import bile patlamadan once ne yapilmasi gerektigini soyle.
if __name__ == "__main__":
    try:
        get_ipython()           # noqa: F821
    except NameError:
        sys.exit(
            "\nBu dosya Spyder/IPython icin yazildi; VS Code'da bunun yerine\n"
            "sunum_vscode.py kullanin:\n"
            "  - hucre hucre: sunum_vscode.py'yi acip '# %%' hucresinde Shift+Enter\n"
            "  - ya da script olarak:\n"
            "      ./.venv/bin/python sunum_vscode.py   (figurleri cikti/ klasorune yazar)\n"
            f"\n(Secili yorumlayici: {sys.executable})\n")

from bellek_spyder import calistir, goster, tablolar, tema   # noqa: E402
import nerede as ram                                          # noqa: E402

tema(TEMA)

# ----------------------------------------------------------------------------------
# Sunum planı: (anahtar, başlık, dosya, slayt, sınıfta söylenecek cümle, kaç adımda bir figür)
# ----------------------------------------------------------------------------------
PLAN = [
    ("stack", "1 · Çağrı yığını", "ornekler/01_cagri_yigini.py", "slayt 12-13",
     "Her çağrı stack'e bir frame ekler, her dönüş onu tek hamlede siler (LIFO). "
     "Bu programda heap hiç kullanılmaz.", 1),

    ("heap", "2 · Heap ve ömür", "ornekler/02_heap_omur.py", "slayt 19",
     "Frame çağrıyla gider; heap'teki liste, referansı kaldıkça yaşar. "
     "x = liste_yap(3) döndükten sonra frame yok ama nesne duruyor.", 1),

    ("dongu", "3 · Döngüsel referans", "ornekler/03_dongusel_referans.py", "slayt 33",
     "Birbirini gösteren iki nesnenin sayacı sıfıra inmez. Ölçüt sayaç değil "
     "erişilebilirlik olmalı: bu yüzden CPython bir de döngü toplayıcı taşır.", 3),

    ("sizinti", "4 · GC'li dilde sızıntı", "ornekler/05_sizinti.py", "slayt 42",
     "Global listeye eklenen her veri canlı kalır. GC kusursuz çalışıyor — "
     "sorun unutulan referans, yani mantık hatası.", 2),
]


def _baslik(m, alt=""):
    print("\n" + "=" * 78)
    print(m)
    if alt:
        print(alt)
    print("=" * 78)


def bolum(anahtar):
    """Tek bir bölümü çalıştırır; izi, son adımın tablolarıyla birlikte döndürür."""
    k, baslik, dosya, slayt, cumle, her = next(p for p in PLAN if p[0] == anahtar)
    _baslik(f"{baslik}   ({slayt})", cumle)
    yol = os.path.join(BURASI, dosya)
    print(f"-- {dosya} çalışıyor, çıktısı aşağıda --")
    iz = calistir(yol, her=max(her, HIZ))

    son = iz["adimlar"][-1]
    canli = [n for n in son["heap"] if n.get("durum") != "silindi"]
    print(f"bitişte: stack {len(son['stack'])} frame · heap {len(canli)} canlı nesne "
          f"· izlenen heap {son.get('heap_bayt', 0):,} bayt".replace(",", "."))
    return iz


def calistir_sunum():
    _baslik("HAFTA 6 · BELLEK YÖNETİMİ VE ÇALIŞMA ZAMANI",
            "Ölçüm: sys.settrace · sys.getsizeof · sys.getrefcount · tracemalloc · gc")
    izler = {}
    for k, baslik, *_ in PLAN:
        if SENARYO in ("hepsi", k):
            izler[k] = bolum(k)

    if RAM_RAPORU and SENARYO == "hepsi":
        _baslik("5 · Peki bu nesneler bilgisayarımın RAM'inde nerede?   (slayt 5)",
                "id(nesne) = sanal adres; vmmap hangi bölgede olduğunu, mincore ise o sayfanın "
                "şu an fiziksel RAM'de\nbulunup bulunmadığını söyler. Fiziksel adres çekirdeğe aittir.")
        izler["ram"] = ram.rapor(cizim=True)

    _baslik("KAPANIŞ",
            "Stack: otomatik, hızlı, sınırlı.  Heap: esnek ama birinin temizlemesi gerekir.\n"
            "Python'da temizleyen runtime'dır: referans sayma + döngü toplayıcı.\n"
            "C'de programcı (malloc/free), Rust'ta derleyici (ownership), "
            "gömülüde ise bellek baştan planlanır.")
    toplam = sum(len(i["adimlar"]) for i in izler.values() if isinstance(i, dict) and "adimlar" in i)
    print(f"{len(izler)} senaryo · {toplam} adım izlendi. "
          "Plots panelinde ok tuşlarıyla geri dönebilirsiniz.")
    return izler


if __name__ == "__main__":
    izler = calistir_sunum()

    # Variable Explorer için: son senaryonun son adımı
    izlemeler = {k: v for k, v in izler.items() if isinstance(v, dict) and "adimlar" in v}
    if izlemeler:
        son_iz = list(izlemeler.values())[-1]
        stack, heap, olcum = tablolar(son_iz, -1)
        print("\nVariable Explorer'da hazır: stack · heap · olcum · izler")
        print("Tek adıma dönmek için:  goster(izler['dongu'], 10)")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sunum_vscode.py  —  Programlama Dilleri / Hafta 6 · sınıf demosu (VS Code sürümü)

Spyder'ın "Plots" panelinin VS Code'daki karşılığı Interactive Window'dur.
Aşağıdaki `# %%` satırları hücre sınırıdır: hücrenin üstünde çıkan
"Run Cell"e basın ya da imleç hücredeyken Shift+Enter.
Figürler Interactive Window'da birikir, yukarı kaydırarak geri dönersiniz.

İki çalıştırma yolu:

  1) HÜCRE HÜCRE (önerilen, sınıfta anlatım için)
     Shift+Enter ile sırayla ilerleyin. Her bölüm kendi figürlerini çizer.

  2) NORMAL SCRIPT  (`python3 sunum_vscode.py` ya da ▷ Run Python File)
     IPython yoksa tüm figürler `cikti/` klasörüne PNG olarak yazılır;
     konsol hangi dosyaların oluştuğunu söyler.

Yorumlayıcı: matplotlib + ipykernel kurulu olan Python seçili olmalı.
Bu makinede /usr/local/bin/python3.13 uygun (.vscode/settings.json bunu seçiyor).
"""

# %% 0 · Hazırlık  —  önce bu hücreyi çalıştırın
import os
import sys

TEMA = "koyu"          # VS Code koyu temadaysa "koyu", açık temadaysa "acik"
RAM_RAPORU = True      # son bölüm: nesneler RAM'de gerçekten nerede? (vmmap + mincore)

KLASOR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if KLASOR not in sys.path:
    sys.path.insert(0, KLASOR)
os.chdir(KLASOR)

# Doğru yorumlayıcı seçili mi? (homebrew 3.15'te matplotlib yok)
try:
    import matplotlib
except ModuleNotFoundError:
    raise SystemExit(
        "\nmatplotlib bulunamadi.\n"
        f"Secili yorumlayici: {sys.executable}\n"
        "Bu makinede grafik destekli Python: /usr/local/bin/python3.13\n"
        "  - Interactive Window: sag ustteki cekirdek secicisinden\n"
        "    'Hafta 6 · Python 3.13 (matplotlib)' cekirdegini secin\n"
        "  - Editor/Code Runner: Komut Paleti -> Python: Select Interpreter -> 3.13.1\n"
        "Homebrew'daki 3.15'e pip ile kurmaya calismayin: PEP 668 nedeniyle engelli\n"
        "(externally-managed-environment).\n"
    ) from None

# IPython (Interactive Window) var mı? Yoksa figürleri dosyaya yazacağız.
try:
    get_ipython()                      # noqa: F821
    ETKILESIMLI = True
except NameError:
    ETKILESIMLI = False
    matplotlib.use("Agg")

import matplotlib.pyplot as plt                                   # noqa: E402
from bellek_spyder import tema, goster, tablolar, calistir        # noqa: E402
import nerede as ram                                              # noqa: E402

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
    """Tek bir bölümü çalıştırır ve izi döndürür."""
    k, baslik, dosya, slayt, cumle, her = next(p for p in PLAN if p[0] == anahtar)
    _baslik(f"{baslik}   ({slayt})", cumle)
    print(f"-- {dosya} çalışıyor, çıktısı aşağıda --")
    iz = calistir(os.path.join(KLASOR, dosya), her=her)

    son = iz["adimlar"][-1]
    canli = [n for n in son["heap"] if n.get("durum") != "silindi"]
    print(f"bitişte: stack {len(son['stack'])} frame · heap {len(canli)} canlı nesne "
          f"· izlenen heap {son.get('heap_bayt', 0):,} bayt".replace(",", "."))
    return iz
CIKTI = os.path.join(KLASOR, "cikti")


def figurler(onek):
    """Etkileşimli modda figürleri olduğu gibi bırakır; script modunda PNG'ye yazar."""
    if ETKILESIMLI:
        return
    os.makedirs(CIKTI, exist_ok=True)
    nolar = plt.get_fignums()
    for sira, no in enumerate(nolar, 1):
        f = plt.figure(no)
        yol = os.path.join(CIKTI, f"{onek}_{sira:03d}.png")
        f.savefig(yol, dpi=110, facecolor=f.get_facecolor())
        plt.close(f)
    if nolar:
        print(f"-> {len(nolar)} figür yazıldı: cikti/{onek}_001.png … "
              f"{onek}_{len(nolar):03d}.png")


print(f"Python {sys.version.split()[0]} · matplotlib {plt.matplotlib.__version__} · "
      f"{'Interactive Window' if ETKILESIMLI else 'script modu (PNG)'}")
_baslik("HAFTA 6 · BELLEK YÖNETİMİ VE ÇALIŞMA ZAMANI",
        "Ölçüm: sys.settrace · sys.getsizeof · sys.getrefcount · tracemalloc · gc")
izler = {}

# %% 1 · Çağrı yığını  (slayt 12-13)
# Her çağrı stack'e bir frame ekler, her dönüş onu tek hamlede siler. Heap hiç kullanılmaz.
izler["stack"] = bolum("stack")
figurler("1_stack")

# %% 2 · Heap ve ömür  (slayt 19)
# Frame çağrıyla gider; heap'teki liste referansı kaldıkça yaşar.
izler["heap"] = bolum("heap")
figurler("2_heap")

# %% 3 · Döngüsel referans  (slayt 33)
# Birbirini gösteren iki nesnenin sayacı sıfıra inmez; ölçüt erişilebilirlik olmalı.
izler["dongu"] = bolum("dongu")
figurler("3_dongu")

# %% 4 · GC'li dilde sızıntı  (slayt 42)
# GC kusursuz çalışıyor; sorun unutulan referans, yani mantık hatası.
izler["sizinti"] = bolum("sizinti")
figurler("4_sizinti")

# %% 5 · Bu nesneler RAM'de tam olarak nerede?  (slayt 5)
# id(nesne) = sanal adres · vmmap = hangi bölge · mincore = o sayfa şu an fiziksel RAM'de mi
if RAM_RAPORU:
    _baslik("5 · Peki bu nesneler bilgisayarımın RAM'inde nerede?   (slayt 5)",
            "Fiziksel adres çekirdeğe aittir; kullanıcı süreci yalnızca "
            "'bu sayfa fiziksel bellekte mi' diye sorabilir.")
    izler["ram"] = ram.rapor(cizim=True)
    figurler("5_ram")

# %% 6 · Tek bir adıma dönmek / tabloları incelemek
# goster(...) o adımın figürünü yeniden çizer; tablolar(...) Variable Explorer'a düşer.
goster(izler["dongu"], 10)
figurler("6_tek_adim")

stack, heap, olcum = tablolar(izler["dongu"], 10)
print(olcum)
print("\nDeğişkenler hazır: stack · heap · olcum · izler")
print("VS Code'da sağdaki Jupyter: Variables panelinden çift tıklayıp içine girebilirsiniz.")

# %% 7 · Kapanış
_baslik("KAPANIŞ",
        "Stack: otomatik, hızlı, sınırlı.  Heap: esnek ama birinin temizlemesi gerekir.\n"
        "Python'da temizleyen runtime'dır: referans sayma + döngü toplayıcı.\n"
        "C'de programcı (malloc/free), Rust'ta derleyici (ownership), "
        "gömülüde ise bellek baştan planlanır.")
toplam = sum(len(i["adimlar"]) for i in izler.values()
             if isinstance(i, dict) and "adimlar" in i)
print(f"{len(izler)} senaryo · {toplam} adım izlendi.")
if not ETKILESIMLI:
    print(f"Figürler: {CIKTI}")

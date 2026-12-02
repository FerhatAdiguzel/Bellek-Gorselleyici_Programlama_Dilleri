#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bellek_izleyici.py  —  Programlama Dilleri / Hafta 6 (Bellek Yonetimi ve Calisma Zamani)

Sorunun cevabi: EVET. Calisan bir Python programinin bellegini adim adim izleyebiliriz.
Bu arac bunu uc standart kutuphane ozelligiyle yapar:

  1) sys.settrace(...)      -> her satirda calisma zamani cagri yiginini (stack frame'leri) okur
  2) sys.getsizeof(nesne)   -> heap'teki nesnenin kac bayt yer kapladigini soyler
  3) sys.getrefcount(nesne) -> CPython'un referans sayacini okur (GC'nin ana olcutu)
  + gc modulu              -> dongusel referanslari toplayan kusakli toplayiciyi yonetir
  + tracemalloc            -> toplam heap kullanimini bayt duzeyinde olcer

Kullanim
--------
    python3 bellek_izleyici.py ornekler/01_cagri_yigini.py            # terminalde ASCII canli gorunum
    python3 bellek_izleyici.py ornekler/01_cagri_yigini.py -o iz.json # tarayici gorselleyicisi icin JSON iz
    python3 bellek_izleyici.py --kendi-testi                          # aracin kendi dogrulamasi

Uretilen JSON'u gorselleyiciye (gorsel.html / Artifact sayfasi) "Gercek iz yukle" ile verin.

Not: Burada olculen her sey gercek olcumdur, tahmin degil. Ancak sys.getrefcount'un
kendisi de gecici bir referans yaratir; bu yuzden rapor edilen sayac 1 azaltilmistir
("izleyicinin kendi elini tartidan cekmesi").
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import tracemalloc

# --------------------------------------------------------------------------------------
# Hangi degerler "heap nesnesi" sayilir?
# Kucuk int / None / bool gibi degerler CPython'da onbelleklenir ve ogrenci icin gurultu
# uretir; onlari frame'in icinde "deger" olarak gosterir, heap'e kutu acmayiz.
# --------------------------------------------------------------------------------------
SKALER = (int, float, bool, type(None), complex)


import types

GURULTU = (types.FunctionType, types.BuiltinFunctionType, types.ModuleType,
           types.MethodType, type)


def heap_nesnesi_mi(d) -> bool:
    if isinstance(d, SKALER):
        return False
    if isinstance(d, GURULTU):   # fonksiyon/sinif/modul: heap'te ama dersin konusu degil
        return False
    if isinstance(d, str) and len(d) <= 1:   # tek karakterli str'ler onbellekli
        return False
    return True


def kisa_repr(d, sinir: int = 42) -> str:
    try:
        m = repr(d)
    except Exception:                        # repr'i patlayan nesneler olabilir
        m = f"<{type(d).__name__} nesnesi>"
    return m if len(m) <= sinir else m[: sinir - 1] + "…"


def refsayac(d) -> int:
    # getrefcount'un kendi argumani +1 referans yaratir: onu dusuyoruz.
    return max(sys.getrefcount(d) - 1, 0)


class BellekIzleyici:
    """sys.settrace kancasiyla stack + heap anlik goruntulerini toplar."""

    def __init__(self, kaynak_satirlari, dosya_adi, max_adim=600, sessiz=False):
        self.kod = kaynak_satirlari
        self.dosya = os.path.abspath(dosya_adi)
        self.max_adim = max_adim
        self.sessiz = sessiz
        self.adimlar = []
        self._bitti = False
        self._kimlikler = {}     # id(nesne) -> "n1", "n2", ...  (okunur kimlikler)

    # -- kimlik -------------------------------------------------------------------
    def _kimlik(self, d) -> str:
        k = id(d)
        if k not in self._kimlikler:
            self._kimlikler[k] = f"n{len(self._kimlikler) + 1}"
        return self._kimlikler[k]

    # -- anlik goruntu ------------------------------------------------------------
    def _anlik(self, frame, olay, taban):
        """Suanki cagri yiginini ve ondan erisilebilen heap nesnelerini topla."""
        yigin = []
        f = frame
        while f is not None and f.f_code.co_filename == self.dosya:
            yigin.append(f)
            f = f.f_back
        yigin.reverse()

        stack, heap, gorulen = [], {}, set()

        def heap_ekle(d, kok: bool):
            kimlik = self._kimlik(d)
            if kimlik in gorulen:
                if kok:
                    heap[kimlik]["kok"] = True
                return kimlik
            gorulen.add(kimlik)
            heap[kimlik] = {
                "id": kimlik,
                "tur": type(d).__name__,
                "deger": kisa_repr(d),
                "bayt": sys.getsizeof(d),
                "say": refsayac(d),
                "kok": kok,
                "baglar": [],
            }
            # kaplari bir seviye ac: heap icindeki referanslar (graf kenarlari)
            try:
                if isinstance(d, dict):
                    cocuklar = list(d.values())
                elif isinstance(d, (list, tuple, set, frozenset)):
                    cocuklar = list(d)
                elif hasattr(d, "__dict__"):
                    cocuklar = list(vars(d).values())
                else:
                    cocuklar = []
            except Exception:
                cocuklar = []
            for c in cocuklar[:8]:
                if heap_nesnesi_mi(c):
                    heap[kimlik]["baglar"].append(heap_ekle(c, False))
            return kimlik

        for f in yigin:
            yereller = []
            for ad, deger in list(f.f_locals.items()):
                if ad.startswith("__"):
                    continue
                if heap_nesnesi_mi(deger):
                    yereller.append({"ad": ad, "deger": kisa_repr(deger),
                                     "ref": heap_ekle(deger, True)})
                else:
                    yereller.append({"ad": ad, "deger": kisa_repr(deger), "ref": None})
            stack.append({"ad": f.f_code.co_name if f is not yigin[0] else f.f_code.co_name,
                          "satir": f.f_lineno, "yereller": yereller})

        kullanim, zirve = tracemalloc.get_traced_memory()
        return {
            "no": len(self.adimlar),
            "satir": max(frame.f_lineno, 1),
            "olay": olay,
            "anlatim": self._anlatim(frame, olay, stack),
            "stack": stack,
            "heap": list(heap.values()),
            "heap_bayt": kullanim - taban,
            "gc": {"esikler": gc.get_threshold(), "nesne": len(gc.get_objects())},
        }

    def _anlatim(self, frame, olay, stack):
        ad = frame.f_code.co_name
        gorunen = "<modül>" if ad == "<module>" else f"{ad}()"
        if olay == "cagri":
            return (f"{gorunen} çağrıldı: stack'e yeni bir frame eklendi (push). "
                    f"Parametreler ve yereller bu frame'in içinde doğdu.")
        if olay == "donus":
            return (f"{gorunen} döndü: frame tek hamlede silindi (pop). "
                    f"Yerelleri frame'iyle birlikte gitti — heap'teki nesneler referansı kaldıkça yaşar.")
        return f"{gorunen}, satır {frame.f_lineno} çalışmak üzere. Stack derinliği: {len(stack)}."

    # -- settrace kancasi ---------------------------------------------------------
    def kanca(self, frame, olay, arg):
        if self._bitti or frame.f_code.co_filename != self.dosya:
            return None
        if olay == "call":
            self.adimlar.append(self._anlik(frame, "cagri", self.taban))
            return self.kanca
        if olay == "line":
            self.adimlar.append(self._anlik(frame, "satir", self.taban))
        elif olay == "return":
            self.adimlar.append(self._anlik(frame, "donus", self.taban))
        if len(self.adimlar) >= self.max_adim:
            self._bitti = True
            sys.settrace(None)
        return self.kanca

    # -- calistir -----------------------------------------------------------------
    def calistir(self, kaynak):
        tracemalloc.start()
        self.taban = tracemalloc.get_traced_memory()[0]
        kod = compile(kaynak, self.dosya, "exec")
        alan = {"__name__": "__main__", "__file__": self.dosya}
        sys.settrace(self.kanca)
        try:
            exec(kod, alan)
        except BaseException as e:            # hedef programin hatasi izin parcasidir
            sys.settrace(None)
            self.hata = f"{type(e).__name__}: {e}"
        else:
            sys.settrace(None)
            self.hata = None
        finally:
            sys.settrace(None)
            tracemalloc.stop()
        return self

    def iz(self, program_adi):
        return {
            "program": program_adi,
            "kaynak": "bellek_izleyici.py (sys.settrace + sys.getsizeof + sys.getrefcount)",
            "kod": self.kod,
            "hata": getattr(self, "hata", None),
            "adimlar": self.adimlar,
        }


# --------------------------------------------------------------------------------------
# Terminal icin ASCII canli gorunum
# --------------------------------------------------------------------------------------
def ascii_bas(iz, her_adim=1):
    kod = iz["kod"]
    for a in iz["adimlar"][::her_adim]:
        print("\n" + "=" * 78)
        print(f"adim {a['no']:>3} | satir {a['satir']:>3} | {a['olay']:<5} | "
              f"heap {a['heap_bayt']:>8} bayt | izlenen nesne {a['gc']['nesne']}")
        print("-" * 78)
        i = a["satir"] - 1
        for j in range(max(0, i - 1), min(len(kod), i + 2)):
            isaret = "->" if j == i else "  "
            print(f" {isaret} {j+1:>3} | {kod[j]}")
        print("-" * 78)
        print(" STACK (en son cagrilan en altta)            | HEAP")
        sol, sag = [], []
        for f in a["stack"]:
            sol.append(f"  [{f['ad']}]  satir {f['satir']}")
            for y in f["yereller"]:
                ok = f" --> {y['ref']}" if y["ref"] else ""
                sol.append(f"     {y['ad']} = {y['deger']}{ok}")
        for n in a["heap"]:
            yildiz = "*" if n["kok"] else " "
            sag.append(f"{yildiz}{n['id']}: {n['tur']} {n['deger']} "
                       f"({n['bayt']} bayt, sayac {n['say']})")
        for k in range(max(len(sol), len(sag))):
            s = sol[k] if k < len(sol) else ""
            h = sag[k] if k < len(sag) else ""
            print(f"{s:<44}| {h}")
        print(f" {a['anlatim']}")
    if iz["hata"]:
        print(f"\n!! Hedef program hata ile bitti: {iz['hata']}")


# --------------------------------------------------------------------------------------
# Aracin kendi testi: olctuklerimiz gercekten dogru mu?
# --------------------------------------------------------------------------------------
def kendi_testi():
    print("1) sys.getsizeof: kucuk bir int bile heap'te yer kaplar")
    for d in (0, 3.14, "ali", [], {}, [1, 2, 3]):
        print(f"   {kisa_repr(d):<12} {type(d).__name__:<6} {sys.getsizeof(d):>4} bayt")

    print("\n2) sys.getrefcount: referans sayaci gercekten degisiyor")
    _yeni = sys.version_info >= (3, 14)
    print(f"   Python {sys.version.split()[0]} - " + (
        "CPython 3.14+ yerel degiskenler icin 'deferred reference' kullanir;\n"
        "   bu yuzden sayaclar ders slaytindaki klasik degerlerden dusuk cikar."
        if _yeni else
        "sayaclar ders slaytindaki klasik degerlerle ayni\n"
        "   (3.14+ 'deferred reference' kullandigi icin orada daha dusuk cikar)."))
    a = [1, 2, 3]
    print(f"   a = [1,2,3]          -> sayac {refsayac(a)}")
    kutu = [a]
    print(f"   kutu = [a]           -> sayac {refsayac(a)}  (atama kopyalamaz, baglar)")
    sozluk = {"k": a}
    print(f"   sozluk = {{'k': a}}    -> sayac {refsayac(a)}  (ayni nesne, 2 yol)")
    del kutu
    print(f"   del kutu             -> sayac {refsayac(a)}")
    del sozluk
    print(f"   del sozluk           -> sayac {refsayac(a)}  (geri dondu: tek yol kaldi)")
    if _yeni:
        print("   Not: sayac 0 gorunuyor cunku kalan tek referans bir yerel degisken.")

    print("\n3) Dongusel referans: sayac sifira inmez, dongu toplayicisi gerekir")

    class Dugum:
        def __init__(self, ad):
            self.ad, self.komsu = ad, None

    gc.collect()
    x, y = Dugum("x"), Dugum("y")
    x.komsu, y.komsu = y, x
    del x, y
    print(f"   gc.collect()     -> {gc.collect()} nesne toplandi (sayac temizleyemedi)")

    print("\n4) tracemalloc: sizan bellegi bayt olarak gorebiliyoruz")
    tracemalloc.start()
    taban = tracemalloc.get_traced_memory()[0]
    gecmis = []
    for i in range(1000):
        gecmis.append([i] * 100)
    dolu = tracemalloc.get_traced_memory()[0] - taban
    gecmis.clear()
    gc.collect()
    bos = tracemalloc.get_traced_memory()[0] - taban
    tracemalloc.stop()
    print(f"   global liste dolu -> {dolu/1e6:.2f} MB")
    print(f"   .clear() sonrasi  -> {bos/1e6:.2f} MB  (unutulan referans = sizinti)")
    print("\nHepsi standart kutuphane. Bellek, calisirken gercekten olculebilir.")


def main(argv=None):
    p = argparse.ArgumentParser(description="Calisan bir Python programinin bellegini adim adim izler.")
    p.add_argument("hedef", nargs="?", help="izlenecek .py dosyasi")
    p.add_argument("-o", "--cikti", help="JSON iz dosyasi (gorselleyiciye verilir)")
    p.add_argument("--max-adim", type=int, default=600, help="en fazla kac adim kaydedilsin")
    p.add_argument("--her", type=int, default=1, help="ASCII goruntude her N. adimi bas")
    p.add_argument("--sessiz", action="store_true", help="ASCII goruntuyu basma")
    p.add_argument("--kendi-testi", action="store_true", help="olcum araclarinin kendi testi")
    a = p.parse_args(argv)

    if a.kendi_testi or not a.hedef:
        if not a.hedef:
            print(__doc__)
        kendi_testi()
        return 0

    with open(a.hedef, encoding="utf-8") as f:
        kaynak = f.read()
    izleyici = BellekIzleyici(kaynak.splitlines(), a.hedef, max_adim=a.max_adim)
    izleyici.calistir(kaynak)
    iz = izleyici.iz(os.path.basename(a.hedef))

    if not a.sessiz:
        ascii_bas(iz, a.her)
    if a.cikti:
        with open(a.cikti, "w", encoding="utf-8") as f:
            json.dump(iz, f, ensure_ascii=False)
        print(f"\nJSON iz yazildi: {os.path.abspath(a.cikti)}  ({len(iz['adimlar'])} adim)")
        print("Gorselleyicide 'Gercek iz yukle (JSON)' ile acin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

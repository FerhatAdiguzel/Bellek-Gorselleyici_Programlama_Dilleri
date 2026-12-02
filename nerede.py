#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nerede.py  —  Programlama Dilleri / Hafta 6 · "bu nesne bilgisayarımın neresinde?"

Bu dosya tahmin yürütmez: işletim sisteminin kendi verdiği sayıları okur.

  id(nesne)                 -> nesnenin SANAL adresi (CPython'da id = adres)
  vmmap <pid>               -> sürecin gerçek bellek haritası (macOS)
  /proc/self/maps           -> aynısının Linux karşılığı
  mincore(adres, uzunluk)   -> bu sayfa ŞU AN fiziksel RAM'de mi?
  ps -o rss,vsz / getrusage -> sürecin RAM'de kapladığı yer (RSS) ve sanal alanı (VSZ)
  resource.getpagesize()    -> sayfa boyutu (Apple Silicon'da 16 KB)

Dürüst sınır: bir kullanıcı süreci FİZİKSEL RAM adresini göremez. Sanal adresi fizikseline
çeviren MMU'dur ve bu eşleme çekirdeğe aittir; üstelik sayfa her an başka bir fiziksel
çerçeveye taşınabilir. Görebileceğimiz üç şey var ve hepsi burada:
  1) sanal adres,  2) o adresin hangi bölgede olduğu (code/static/heap/stack),
  3) o sayfanın fiziksel bellekte olup olmadığı (mincore).

Kullanım (Spyder konsolu):
    from nerede import rapor, nerede, bolgeler, harita
    rapor()                      # tam rapor + Plots paneline bellek haritası
    x = [0] * 100000
    nerede(x)                    # tek nesne: adres, bölge, sayfa, RAM'de mi
"""

from __future__ import annotations

import ctypes
import os
import re
import resource
import subprocess
import sys

SAYFA = resource.getpagesize()
_libc = ctypes.CDLL(None)

# ------------------------------------------------------------------ süreç ölçümleri
def rss_vsz():
    """(RSS, VSZ) bayt: RAM'de gerçekten kaplanan yer ve sanal adres alanı."""
    try:
        c = subprocess.run(["ps", "-o", "rss=,vsz=", "-p", str(os.getpid())],
                           capture_output=True, text=True, timeout=5).stdout.split()
        return int(c[0]) * 1024, int(c[1]) * 1024
    except Exception:
        ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return (ru if sys.platform == "darwin" else ru * 1024), 0


def _bayt(n):
    if n is None:
        return "—"
    for b, e in ((1 << 40, "TB"), (1 << 30, "GB"), (1 << 20, "MB"), (1 << 10, "KB")):
        if abs(n) >= b:
            return f"{n / b:,.1f} {e}".replace(",", ".")
    return f"{n} B"


def _coz(m):
    """vmmap'in '16.0M' / '64K' biçimini bayta çevirir."""
    m = m.strip()
    kat = {"K": 1 << 10, "M": 1 << 20, "G": 1 << 30, "T": 1 << 40}.get(m[-1:], 1)
    try:
        return int(float(m[:-1] if kat > 1 else m) * kat)
    except ValueError:
        return 0


# ------------------------------------------------------------------ bellek haritası
_VM = re.compile(r"^(?P<ad>\S.*?)\s{2,}(?P<bas>[0-9a-f]+)-(?P<son>[0-9a-f]+)\s+"
                 r"\[\s*(?P<vsize>\S+)\s+(?P<rsdnt>\S+)\s+(?P<dirty>\S+)\s+(?P<swap>\S+)\]\s+"
                 r"(?P<prt>\S+)\s+(?P<kalan>.*)$")


def bolgeler(pid=None):
    """Sürecin gerçek bellek bölgeleri: [{ad, bas, son, boyut, rsdnt, izin, detay}]."""
    pid = pid or os.getpid()
    cikti = []
    if sys.platform == "darwin":
        try:
            ham = subprocess.run(["vmmap", str(pid)], capture_output=True, text=True,
                                 timeout=30).stdout
        except Exception as e:
            print("vmmap çalıştırılamadı:", e)
            return cikti
        for satir in ham.splitlines():
            m = _VM.match(satir)
            if not m:
                continue
            bas, son = int(m["bas"], 16), int(m["son"], 16)
            cikti.append({"ad": m["ad"].strip(), "bas": bas, "son": son, "boyut": son - bas,
                          "rsdnt": _coz(m["rsdnt"]), "izin": m["prt"],
                          "detay": m["kalan"].split("SM=")[-1][10:].strip()})
    else:   # Linux
        try:
            for satir in open(f"/proc/{pid}/maps"):
                p = satir.split()
                bas, son = (int(x, 16) for x in p[0].split("-"))
                cikti.append({"ad": (p[5] if len(p) > 5 else "anon"), "bas": bas, "son": son,
                              "boyut": son - bas, "rsdnt": None, "izin": p[1],
                              "detay": p[5] if len(p) > 5 else ""})
        except OSError as e:
            print("maps okunamadı:", e)
    return cikti


def _ders_bolgesi(ad, izin):
    """vmmap adını Hafta 6'daki dört bölgeye eşler (slayt 5)."""
    a = ad.upper()
    if a.startswith("STACK"):
        return "stack"
    # CPython'un nesne ayırıcısı (obmalloc) arenaları vmmap'te MALLOC_*, VM_ALLOCATE
    # ya da isimsiz ("Untagged") yazılabilir bölgeler olarak görünür: hepsi heap'tir.
    if (a.startswith("MALLOC") or a.startswith("VM_ALLOCATE") or a.startswith("ANON")
            or (a.startswith("UNTAGGED") and izin.startswith("rw"))):
        return "heap"
    if "__TEXT" in a or izin.startswith("r-x"):
        return "code"
    if "__DATA" in a or "__LINKEDIT" in a or "__OBJC" in a or "__AUTH" in a:
        return "static"
    return "diğer"


# ------------------------------------------------------------------ tek nesne
def ramde_mi(adres, uzunluk=1):
    """mincore: bu adresin sayfaları şu an fiziksel RAM'de mi? (sayfa listesi döner)"""
    bas = (adres // SAYFA) * SAYFA
    uz = ((adres + uzunluk - bas + SAYFA - 1) // SAYFA) * SAYFA
    vec = ctypes.create_string_buffer(uz // SAYFA)
    rc = _libc.mincore(ctypes.c_void_p(bas), ctypes.c_size_t(uz), vec)
    if rc != 0:
        return None
    return [bool(b & 1) for b in vec.raw]


def nerede(obj, harita=None, yazdir=True):
    """Bir nesnenin gerçek adresi, hangi bölgede durduğu ve RAM'de olup olmadığı."""
    harita = harita if harita is not None else bolgeler()
    adres = id(obj)
    boy = sys.getsizeof(obj)
    yer = next((b for b in harita if b["bas"] <= adres < b["son"]), None)
    sayfalar = ramde_mi(adres, boy)
    bilgi = {
        "tür": type(obj).__name__,
        "adres": adres, "adres_hex": hex(adres),
        "getsizeof": boy,
        "sayfa": hex((adres // SAYFA) * SAYFA),
        "sayfa_ici_offset": adres % SAYFA,
        "bölge": yer["ad"] if yer else "bilinmiyor",
        "bölge_aralığı": f"{hex(yer['bas'])}-{hex(yer['son'])}" if yer else "—",
        "bölge_boyutu": yer["boyut"] if yer else None,
        "ders_bölgesi": _ders_bolgesi(yer["ad"], yer["izin"]) if yer else "?",
        "ramde": None if sayfalar is None else all(sayfalar),
        "sayfa_sayısı": None if sayfalar is None else len(sayfalar),
    }
    if yazdir:
        print(f"  {bilgi['tür']:<12} {bilgi['adres_hex']:>14}  "
              f"{_bayt(boy):>9}  {bilgi['bölge']:<16} ({bilgi['ders_bölgesi']})  "
              f"RAM'de: {'evet' if bilgi['ramde'] else 'hayır' if bilgi['ramde'] is not None else '?'}")
    return bilgi


# ------------------------------------------------------------------ deneyler
def ayirmak_rame_yazmak_degildir(mb=256):
    """Ayırmak ≠ RAM kaplamak. mmap ile mb MB ayır, yarısına dokun, sayfaları say."""
    import mmap
    rss0 = rss_vsz()[0]
    buf = mmap.mmap(-1, mb * 1024 * 1024)
    adres = ctypes.addressof(ctypes.c_char.from_buffer(buf))
    rss1 = rss_vsz()[0]
    once = ramde_mi(adres, mb * 1024 * 1024)
    yari = (mb * 1024 * 1024) // 2
    for off in range(0, yari, SAYFA):          # yalnızca ilk yarıya dokun
        buf[off] = 1
    sonra = ramde_mi(adres, mb * 1024 * 1024)
    rss2 = rss_vsz()[0]
    sonuc = {"istenen": mb * 1024 * 1024, "adres": hex(adres),
             "sayfa_sayısı": len(sonra), "dokunmadan_ramde": sum(once),
             "yarisina_dokununca_ramde": sum(sonra),
             "rss_once": rss0, "rss_ayirinca": rss1, "rss_dokununca": rss2,
             "_buf": buf, "_sayfalar": sonra}
    return sonuc


def rss_deltasi(mb=100):
    """100 MB'lık liste gerçekten RSS'i artırıyor mu? del edince geri veriliyor mu?"""
    once = rss_vsz()[0]
    veri = bytearray(mb * 1024 * 1024)
    veri[::SAYFA] = b"\x01" * len(veri[::SAYFA])     # her sayfaya dokun
    dolu = rss_vsz()[0]
    adres = id(veri)
    del veri
    bos = rss_vsz()[0]
    return {"önce": once, "ayırınca": dolu, "silince": bos,
            "artış": dolu - once, "geri_dönen": dolu - bos, "nesne_adresi": hex(adres)}


# ------------------------------------------------------------------ figür
def harita(obj=None, deney=None, boyut=(12.4, 7.2)):
    """Spyder'ın Plots paneline: gerçek bellek haritası + RSS/VSZ + sayfa yerleşimi."""
    import matplotlib.pyplot as plt
    try:
        from bellek_spyder import R
    except Exception:
        R = {"zemin": "#ffffff", "yazi": "#1b1b19", "soluk": "#6f6f68", "cizgi": "#d7d7d2",
             "stack": "#0e7a74", "heap": "#b4600c", "cop": "#a52828", "isaret": "#1d7a33",
             "vurgu": "#3d4ed6", "kod": "#1c1d22", "heap_z": "#fbeada", "stack_z": "#dceeec"}
    koyu_mu = R["zemin"] != "#ffffff"
    renk = {"code": R["vurgu"] if koyu_mu else R["kod"], "static": R["isaret"],
            "heap": R["heap"], "stack": R["stack"], "diğer": R["soluk"]}

    harita_l = bolgeler()
    rss, vsz = rss_vsz()
    fig = plt.figure(figsize=boyut, facecolor=R["zemin"])
    fig.subplots_adjust(left=.155, right=.975, top=.89, bottom=.08, hspace=.6, wspace=.22)
    fig.suptitle(f"Bu süreç gerçekte nerede duruyor?   PID {os.getpid()}   "
                 f"sayfa {SAYFA // 1024} KB   RSS {_bayt(rss)}   VSZ {_bayt(vsz)}",
                 fontsize=11.5, color=R["yazi"], fontweight="bold")

    # (a) bölgeler: ders bölgesine göre toplanmış, adres sırasına göre
    ax = fig.add_subplot(2, 2, (1, 2))
    gruplar = {}
    for b in harita_l:
        g = _ders_bolgesi(b["ad"], b["izin"])
        d = gruplar.setdefault(g, {"boyut": 0, "rsdnt": 0, "bas": b["bas"], "son": b["son"], "n": 0})
        d["boyut"] += b["boyut"]; d["rsdnt"] += (b["rsdnt"] or 0); d["n"] += 1
        d["bas"] = min(d["bas"], b["bas"]); d["son"] = max(d["son"], b["son"])
    sira = [g for g in ("code", "static", "heap", "stack", "diğer") if g in gruplar]
    for i, g in enumerate(sira):
        d = gruplar[g]
        ax.barh(i, max(d["boyut"], 1), color=renk[g], alpha=.35, height=.62)
        ax.barh(i, max(d["rsdnt"], 1), color=renk[g], height=.62)
        ax.text(1.6e4, i + .36,
                f"{hex(d['bas'])} – {hex(d['son'])}   ·   ayrılan {_bayt(d['boyut'])}   "
                f"·   RAM'de {_bayt(d['rsdnt'])}   ·   {d['n']} bölge",
                va="bottom", ha="left", fontsize=7.8, color=R["yazi"], family="monospace")
    ax.set_yticks(range(len(sira)))
    ax.set_yticklabels([{"code": "code (__TEXT)", "static": "static (__DATA)",
                         "heap": "heap (MALLOC)", "stack": "stack", "diğer": "diğer / eşlenen"}[g]
                        for g in sira], fontsize=9)
    ax.set_xscale("log"); ax.set_xlim(1 << 13, 1 << 42); ax.set_ylim(-.6, len(sira) - .25)
    ax.set_xlabel("bayt (log) — soluk: ayrılan sanal alan, koyu: fiziksel RAM'de olan",
                  fontsize=8.5, color=R["soluk"])
    ax.set_title("Gerçek bellek haritası (vmmap)", fontsize=10, loc="left", color=R["yazi"])
    ax.tick_params(colors=R["soluk"]); ax.set_facecolor(R["zemin"])
    for k in ax.spines.values():
        k.set_color(R["cizgi"])

    # (b) nesnenin yeri
    ax2 = fig.add_subplot(2, 2, 3)
    ax2.axis("off")
    ax2.set_title("İzlenen nesne", fontsize=10, loc="left", color=R["yazi"])
    if obj is not None:
        b = nerede(obj, harita_l, yazdir=False)
        satirlar = [
            f"tür            : {b['tür']}",
            f"sanal adres    : {b['adres_hex']}",
            f"sys.getsizeof  : {_bayt(b['getsizeof'])}",
            f"sayfa          : {b['sayfa']}  (+{b['sayfa_ici_offset']} bayt)",
            f"bölge          : {b['bölge']}  →  {b['ders_bölgesi']}",
            f"bölge aralığı  : {b['bölge_aralığı']}",
            f"fiziksel RAM'de: {'evet' if b['ramde'] else 'hayır' if b['ramde'] is not None else '?'}",
        ]
        for i, s in enumerate(satirlar):
            ax2.text(0, .95 - i * .135, s, fontsize=9, family="monospace",
                     color=R["yazi"], va="top", transform=ax2.transAxes)
        ax2.text(0, .02, "id(nesne) = sanal adres. Fiziksel adres çekirdeğe aittir.",
                 fontsize=8, color=R["soluk"], transform=ax2.transAxes)
    else:
        ax2.text(0, .9, "nerede(x) ile bir nesne verin", fontsize=9, color=R["soluk"],
                 transform=ax2.transAxes, va="top")

    # (c) sayfa yerleşimi deneyi
    ax3 = fig.add_subplot(2, 2, 4)
    ax3.set_title("Ayırmak ≠ RAM kaplamak (mincore)", fontsize=10, loc="left", color=R["yazi"])
    if deney:
        s = deney["_sayfalar"]
        n = len(s)
        en = int(n ** .5) + 1
        izgara = [[0] * en for _ in range(en)]
        for i, v in enumerate(s):
            izgara[i // en][i % en] = 1 if v else 0
        from matplotlib.colors import ListedColormap
        ax3.imshow(izgara, cmap=ListedColormap([R["cizgi"], R["heap"]]), vmin=0, vmax=1,
                   interpolation="nearest")
        ax3.set_xticks([]); ax3.set_yticks([])
        ax3.set_xlabel(f"{_bayt(deney['istenen'])} ayrıldı · {n} sayfa · "
                       f"dokunmadan RAM'de {deney['dokunmadan_ramde']} · "
                       f"yarısına dokununca {deney['yarisina_dokununca_ramde']}\n"
                       f"koyu = fiziksel RAM'de olan sayfa, soluk = yalnızca sanal alan",
                       fontsize=8.2, color=R["soluk"])
    else:
        ax3.axis("off")
        ax3.text(0, .9, "ayirmak_rame_yazmak_degildir() çağırın", fontsize=9,
                 color=R["soluk"], transform=ax3.transAxes, va="top")
    return fig


# ------------------------------------------------------------------ rapor
def rapor(cizim=True):
    """Tam rapor: süreç, bölgeler, örnek nesneler, iki deney ve (isteğe bağlı) figür."""
    rss, vsz = rss_vsz()
    print("=" * 78)
    print(f"SÜREÇ  PID {os.getpid()}  ·  {sys.implementation.name} {sys.version.split()[0]}  "
          f"·  sayfa boyutu {SAYFA // 1024} KB")
    print(f"       RSS (RAM'de kaplanan)   : {_bayt(rss)}")
    print(f"       VSZ (sanal adres alanı) : {_bayt(vsz)}   ← ikisi aynı şey değil")
    print("=" * 78)

    h = bolgeler()
    grup = {}
    for b in h:
        g = _ders_bolgesi(b["ad"], b["izin"])
        d = grup.setdefault(g, [0, 0, 0, 1 << 62, 0])
        d[0] += b["boyut"]; d[1] += (b["rsdnt"] or 0); d[2] += 1
        d[3] = min(d[3], b["bas"]); d[4] = max(d[4], b["son"])
    print("\nBELLEK BÖLGELERİ (slayt 5'in gerçek karşılığı)")
    print(f"  {'bölge':<22}{'ayrılan':>12}{'RAM\'de':>12}  aralık")
    for g in ("code", "static", "heap", "stack", "diğer"):
        if g in grup:
            d = grup[g]
            print(f"  {g:<22}{_bayt(d[0]):>12}{_bayt(d[1]):>12}  "
                  f"{hex(d[3])} – {hex(d[4])}  ({d[2]} bölge)")

    print("\nNESNELER (gerçek adresler)")
    ornekler = [0, 3.14, "ali", [1, 2, 3], {"a": 1}, [0] * 100000, sys._getframe()]
    for o in ornekler:
        nerede(o, h)
    print("  not 1: int 0 heap'te DEĞİL — küçük tam sayılar yorumlayıcının static alanında")
    print("          önbelleklidir (ölümsüz nesneler), bu yüzden __DATA bölgesinde görünür.")
    print("  not 2: CPython'da Python frame'i de heap'tedir — 'isimler frame'de, frame heap'te'.")

    print("\nDENEY 1 · ayırmak RAM kaplamak değildir")
    d1 = ayirmak_rame_yazmak_degildir(256)
    print(f"  256 MB mmap ayrıldı → adres {d1['adres']}, {d1['sayfa_sayısı']} sayfa")
    print(f"  dokunmadan fiziksel RAM'de olan sayfa : {d1['dokunmadan_ramde']}")
    print(f"  yarısına dokununca                    : {d1['yarisina_dokununca_ramde']}")
    print(f"  RSS: {_bayt(d1['rss_once'])} → ayırınca {_bayt(d1['rss_ayirinca'])} "
          f"→ dokununca {_bayt(d1['rss_dokununca'])}")
    print("  sonuç: sanal alan hemen ayrılır, fiziksel sayfa ancak DOKUNULDUĞUNDA verilir.")

    print("\nDENEY 2 · 100 MB'lık nesne RSS'te gerçekten görünüyor mu?")
    d2 = rss_deltasi(100)
    print(f"  nesne adresi {d2['nesne_adresi']}")
    print(f"  RSS önce {_bayt(d2['önce'])} → ayırınca {_bayt(d2['ayırınca'])} "
          f"(+{_bayt(d2['artış'])}) → del sonrası {_bayt(d2['silince'])}")
    print(f"  işletim sistemine geri dönen: {_bayt(d2['geri_dönen'])}")
    print("  not: free edilen bellek her zaman anında işletim sistemine iade edilmez;")
    print("       ayırıcı (malloc) onu sonraki istekler için elinde tutabilir.")

    print("\nGÖREMEDİĞİMİZ ŞEY")
    print("  Fiziksel RAM adresi. Sanal → fiziksel çeviri MMU'da, eşleme tablosu çekirdekte;")
    print("  üstelik aynı sayfa her an başka bir fiziksel çerçeveye taşınabilir. Bir kullanıcı")
    print("  süreci yalnızca 'bu sayfa fiziksel bellekte mi' sorusunu sorabilir (mincore).")

    if cizim:
        try:
            import matplotlib.pyplot as plt
            ornek = [0] * 100000
            harita(ornek, d1)
            plt.show()
            print("\nBellek haritası Plots paneline çizildi.")
        except ImportError:
            print("\n(matplotlib yok, figür çizilmedi)")
    return {"rss": rss, "vsz": vsz, "bölgeler": h, "deney1": d1, "deney2": d2}


if __name__ == "__main__":
    rapor(cizim="--figursuz" not in sys.argv)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bellek_spyder.py  —  Programlama Dilleri / Hafta 6

Belleği Spyder'ın KENDİ panellerinde gösterir:

  * Plots paneli (sağ üst)  : her adım bir figür. Panelin ok tuşlarıyla adım adım ileri geri
                              gidersiniz; stack frame'leri, heap nesneleri ve aralarındaki
                              referans okları çizilir.
  * Variable Explorer (sağ) : aynı adımın stack / heap tabloları değişken olarak görünür,
                              çift tıklayıp içine girebilirsiniz.

Kullanım (Spyder konsolunda):

    from bellek_spyder import calistir
    iz = calistir("ornekler/02_heap_omur.py")      # tüm adımları Plots'a çizer
    calistir("ornekler/05_sizinti.py", her=2)      # her 2. adımı çiz

    # tek adıma bakmak:
    from bellek_spyder import goster, tablolar
    goster(iz, 6)
    stack, heap, olcum = tablolar(iz, 6)           # Variable Explorer'da açılır

Önce Spyder'da: Tools > Preferences > IPython console > Graphics > Backend = "Inline"
(grafikler Plots panelinde birikir). "Automatic" seçiliyse figürler ayrı pencerede açılır.
"""

from __future__ import annotations

import os
import sys

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from bellek_izleyici import BellekIzleyici

# ---------------------------------------------------------------------------- renkler
R = {
    "zemin":   "#ffffff",
    "yazi":    "#1b1b19",
    "soluk":   "#6f6f68",
    "cizgi":   "#d7d7d2",
    "stack":   "#0e7a74", "stack_z": "#dceeec",
    "heap":    "#b4600c", "heap_z":  "#fbeada",
    "cop":     "#a52828", "cop_z":   "#f7dede",
    "isaret":  "#1d7a33", "isaret_z":"#dcf0df",
    "kod":     "#1c1d22", "kod_y":   "#e8e8e3", "kod_aktif": "#33353f",
    "vurgu":   "#3d4ed6",
}
MONO = {"family": "monospace"}

_ACIK = dict(R)
_KOYU = {
    "zemin": "#19191d", "yazi": "#edede8", "soluk": "#9a9a93", "cizgi": "#33343c",
    "stack": "#5fd3c9", "stack_z": "#17322f", "heap": "#f0b36a", "heap_z": "#352518",
    "cop": "#f08a8a", "cop_z": "#3a1f1f", "isaret": "#86d79a", "isaret_z": "#1b3322",
    "kod": "#101116", "kod_y": "#e8e8e3", "kod_aktif": "#2a2c36", "vurgu": "#9aa6ff",
}


def tema(ad="acik"):
    """Spyder'ın koyu temasıyla uyumlu figürler için: tema("koyu")."""
    R.update(_KOYU if ad.startswith("koy") else _ACIK)
    return ad


# ---------------------------------------------------------------------------- yardımcı
def _kutu(ax, x, y, g, y_uz, kenar, dolgu, kesik=False, kalin=1.2):
    k = FancyBboxPatch((x, y), g, y_uz, boxstyle="round,pad=0,rounding_size=1.2",
                       linewidth=kalin, edgecolor=kenar, facecolor=dolgu,
                       linestyle=(0, (3, 2)) if kesik else "solid", zorder=2)
    ax.add_patch(k)
    return k


def _ok(ax, x1, y1, x2, y2, renk, kesik=False):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2),
                 connectionstyle="arc3,rad=-0.18", arrowstyle="-|>,head_width=2,head_length=3.5",
                 mutation_scale=1, linewidth=1.3, color=renk, zorder=5,
                 linestyle=(0, (3, 2)) if kesik else "solid"))


def hayaletler(iz, en_fazla=3):
    """Bir adımda köklerden düşen nesneleri, o karede 'çöp' kutusu olarak gösterir.

    Köklerden (stack'teki yereller + globaller) artık erişilemeyen nesne çöptür:
    sayacı sıfıra indiyse CPython onu anında siler, döngüdeyse döngü toplayıcı alır.
    Kutu bir kare görünüp kaybolur — temizliğin olduğu an budur.
    """
    adimlar = iz["adimlar"]
    for k in range(1, len(adimlar)):
        onceki = {n["id"]: n for n in adimlar[k - 1]["heap"]
                  if n.get("durum", "canli") != "silindi"}
        simdiki = {n["id"] for n in adimlar[k]["heap"]}
        giden = [n for i, n in onceki.items() if i not in simdiki][:en_fazla]
        for n in giden:
            adimlar[k]["heap"].append({**n, "say": "?", "durum": "cop", "kok": False})
        if giden:
            adlar = ", ".join(n["id"] for n in giden)
            adimlar[k]["ek"] = (adimlar[k].get("ek") or "") + \
                f"  köklerden düştü: {adlar} → çöp ({sum(n['bayt'] for n in giden)} bayt)"
    return iz


def _kirp(m, n):
    m = str(m)
    return m if len(m) <= n else m[: n - 1] + "…"


# ---------------------------------------------------------------------------- çizim
def goster(iz, no=0, boyut=(12.4, 7.0)):
    """İzin `no` numaralı adımını tek bir figür olarak çizer (Plots paneline düşer)."""
    adimlar = iz["adimlar"]
    no = max(0, min(no, len(adimlar) - 1))
    a = adimlar[no]
    kod = iz.get("kod", [])

    fig, ax = plt.subplots(figsize=boyut, facecolor=R["zemin"])
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    fig.subplots_adjust(left=.01, right=.99, top=.99, bottom=.01)

    # --- başlık şeridi ---------------------------------------------------------
    ax.text(0, 97.4, f"{iz.get('program', 'program')}", fontsize=12, fontweight="bold",
            color=R["yazi"], va="top", **MONO)
    ax.text(0, 93.2, f"adım {no + 1}/{len(adimlar)}  ·  satır {a['satir']}  ·  olay: {a['olay']}",
            fontsize=9, color=R["soluk"], va="top")
    derinlik = len(a.get("stack", []))
    canli = [n for n in a.get("heap", []) if n.get("durum", "canli") != "silindi"]
    bayt = a.get("heap_bayt", sum(n["bayt"] for n in canli))
    ax.text(100, 97.4, f"stack {derinlik} frame   ·   heap {len(canli)} nesne   ·   {bayt:,} bayt"
            .replace(",", "."), fontsize=9.5, color=R["vurgu"], va="top", ha="right", **MONO)

    # --- kod kutusu (sol üst) --------------------------------------------------
    kx, kg, k_ust, k_alt = 0, 47, 89, 56
    _kutu(ax, kx, k_alt, kg, k_ust - k_alt, R["kod"], R["kod"])
    if kod:
        pencere = 11
        akt = a["satir"] - 1
        bas = max(0, min(akt - pencere // 2, len(kod) - pencere))
        son = min(len(kod), bas + pencere)
        yy = k_ust - 2.6
        for j in range(bas, son):
            aktif = (j == akt)
            if aktif:
                _kutu(ax, kx + .6, yy - 1.5, kg - 1.2, 2.5, R["kod_aktif"], R["kod_aktif"])
                ax.plot([kx + .9, kx + .9], [yy - 1.4, yy + .9], color=R["vurgu"], lw=2.2, zorder=3)
            ax.text(kx + 3.4, yy, f"{j + 1:>3}", fontsize=8.2, ha="right",
                    color=R["vurgu"] if aktif else "#63656f", zorder=4, **MONO)
            ax.text(kx + 4.4, yy, _kirp(kod[j], 58), fontsize=8.2,
                    color=R["kod_y"] if aktif else "#b9bac4", zorder=4, **MONO)
            yy -= 2.9

    # --- stack (sol alt) -------------------------------------------------------
    sx, sg, s_ust, s_alt = 0, 47, 51, 7
    ax.text(sx, s_ust + 1.4, "STACK", fontsize=9, fontweight="bold", color=R["stack"], **MONO)
    ax.text(sx + 10, s_ust + 1.4, "frame'ler · aşağı doğru büyür", fontsize=7.6, color=R["soluk"])
    noktalar = {}            # ref -> (x, y)  oklar için
    y = s_ust - 1
    for k, f in enumerate(a.get("stack", [])):
        yereller = f.get("yereller", [])
        h = 3.2 + 2.6 * max(len(yereller), 1)
        if y - h < s_alt:
            ax.text(sx + 1, y - 2, f"… {len(a['stack']) - k} frame daha", fontsize=8,
                    color=R["soluk"], **MONO)
            break
        ust = (k == len(a["stack"]) - 1)
        _kutu(ax, sx, y - h, sg, h, R["stack"], R["stack_z"], kalin=2.0 if ust else 1.2)
        ax.text(sx + 1.2, y - 2.3, _kirp(f["ad"], 26), fontsize=9, fontweight="bold",
                color=R["stack"], zorder=4, **MONO)
        ax.text(sx + sg - 1.2, y - 2.3, f"satır {f['satir']}", fontsize=7.6, ha="right",
                color=R["soluk"], zorder=4)
        yy = y - 5.4
        for yer in yereller:
            ax.text(sx + 2.4, yy, f"{_kirp(yer['ad'], 12)} = {_kirp(yer['deger'], 24)}",
                    fontsize=8.4, color=R["yazi"], zorder=4, **MONO)
            if yer.get("ref"):
                ax.plot([sx + sg - 2.4], [yy + .5], marker="o", ms=4.5,
                        color=R["heap"], zorder=6)
                noktalar.setdefault(yer["ref"], []).append((sx + sg - 2.0, yy + .5))
            yy -= 2.6
        if not yereller:
            ax.text(sx + 2.4, y - 5.4, "(yerel yok)", fontsize=8, color=R["soluk"], zorder=4, **MONO)
        y -= h + 1.3
    if not a.get("stack"):
        ax.text(sx + 1, s_ust - 3, "stack boş", fontsize=8.5, color=R["soluk"], **MONO)

    # --- heap (sağ) ------------------------------------------------------------
    hx, hg, h_ust, h_alt = 53, 47, 89, 7
    ax.text(hx, h_ust + 1.4, "HEAP", fontsize=9, fontweight="bold", color=R["heap"], **MONO)
    ax.text(hx + 9, h_ust + 1.4, "çalışırken istenen veri", fontsize=7.6, color=R["soluk"])
    kutular = {}
    y = h_ust - 1
    for n in a.get("heap", []):
        durum = n.get("durum") or ("kok" if n.get("kok") else "canli")
        h = 9.0
        if y - h < h_alt:
            ax.text(hx + 1, y - 2, "… daha fazla nesne (gösterilmedi)", fontsize=8,
                    color=R["soluk"], **MONO)
            break
        kenar, dolgu, kesik = R["heap"], R["heap_z"], False
        if durum == "isaretli": kenar, dolgu = R["isaret"], R["isaret_z"]
        elif durum == "cop":    kenar, dolgu, kesik = R["cop"], R["cop_z"], True
        elif durum == "silindi":kenar, dolgu, kesik = R["soluk"], R["cizgi"], True
        kutu = _kutu(ax, hx, y - h, hg, h, kenar, dolgu, kesik,
                     kalin=2.0 if durum == "kok" else 1.2)
        if durum == "silindi":
            kutu.set_alpha(.45)
        ax.text(hx + 1.3, y - 2.5, f"{n['tur']}", fontsize=9, fontweight="bold",
                color=kenar, zorder=4, **MONO)
        ax.text(hx + hg - 1.3, y - 2.5, n["id"], fontsize=8.2, ha="right",
                color=kenar, zorder=4, **MONO)
        ax.text(hx + 1.3, y - 5.2, _kirp(n["deger"], 44), fontsize=8.6,
                color=R["yazi"], zorder=4, **MONO)
        etiket = {"kok": "kökten erişilir", "isaretli": "✓ işaretli (canlı)",
                  "cop": "✗ çöp — köklerden erişilemiyor", "silindi": "serbest bırakıldı"}.get(durum, "")
        ax.text(hx + 1.3, y - 7.6, f"{n['bayt']} bayt   sayaç {n['say']}   {etiket}",
                fontsize=7.6, color=R["soluk"], zorder=4, **MONO)
        kutular[n["id"]] = (hx, y - h, hg, h)
        y -= h + 1.4
    if not a.get("heap"):
        ax.text(hx + 1, h_ust - 3, "heap boş — bu adımda dinamik bellek kullanılmıyor",
                fontsize=8.5, color=R["soluk"], **MONO)

    # --- oklar: isim → nesne ---------------------------------------------------
    for ref, uclar in noktalar.items():
        if ref not in kutular:
            continue
        bx, by, bg, bh = kutular[ref]
        durum = next((x.get("durum", "canli") for x in a["heap"] if x["id"] == ref), "canli")
        renk = R["cop"] if durum in ("cop", "silindi") else R["heap"]
        for (px, py) in uclar:
            _ok(ax, px, py, bx - .6, by + bh - 2.5, renk, durum in ("cop", "silindi"))

    # --- oklar: nesne → nesne (döngüsel referans) ------------------------------
    for n in a.get("heap", []):
        if n["id"] not in kutular:
            continue
        bx, by, bg, bh = kutular[n["id"]]
        for hedef in n.get("baglar", []):
            if hedef not in kutular or hedef == n["id"]:
                continue
            tx, ty, tg, th = kutular[hedef]
            renk = R["cop"] if n.get("durum") in ("cop", "silindi") else R["heap"]
            _ok(ax, bx + bg - 1.5, by + 1.6, tx + tg - 1.5, ty + th / 2,
                renk, n.get("durum") in ("cop", "silindi"))

    # --- anlatım ---------------------------------------------------------------
    _kutu(ax, 0, 0, 100, 5.4, R["cizgi"], R["stack_z"] if R["zemin"] != "#ffffff" else "#f6f6f4")
    ax.plot([0.35, 0.35], [0.3, 5.1], color=R["vurgu"], lw=3, zorder=3)
    ax.text(1.5, 3.4, _kirp(a.get("anlatim", ""), 150), fontsize=9.2, color=R["yazi"], zorder=4)
    ek = a.get("ek") or ""
    if ek:
        ax.text(1.5, 1.2, _kirp(ek, 150), fontsize=8.4, color=R["vurgu"], zorder=4, **MONO)
    return fig


def calistir(dosya, her=1, max_adim=400, cizim=True, tablo_adimi=-1):
    """Bir .py dosyasını izler, adımları Plots paneline çizer ve izi döndürür."""
    with open(dosya, encoding="utf-8") as f:
        kaynak = f.read()
    izleyici = BellekIzleyici(kaynak.splitlines(), dosya, max_adim=max_adim)
    izleyici.calistir(kaynak)
    iz = izleyici.iz(os.path.basename(dosya))

    hayaletler(iz)
    print(f"{iz['program']}: {len(iz['adimlar'])} adım izlendi"
          + (f"  ·  program hata ile bitti: {iz['hata']}" if iz["hata"] else ""))
    if cizim:
        for k in range(0, len(iz["adimlar"]), max(1, her)):
            goster(iz, k)
        plt.show()
        print(f"{-(-len(iz['adimlar']) // max(1, her))} figür Plots paneline çizildi — "
              "panelin ok tuşlarıyla adım adım gezebilirsiniz.")
    return iz


# ---------------------------------------------------------------------------- tablolar
def tablolar(iz, no=-1):
    """Variable Explorer'da açılacak stack / heap / ölçüm tablolarını döndürür.

    pandas varsa DataFrame, yoksa sözlük listesi döner (Spyder ikisini de gösterir).
    """
    a = iz["adimlar"][no]
    stack = [{"frame": f["ad"], "satır": f["satir"],
              "yerel": y["ad"], "değer": y["deger"], "heap_ref": y.get("ref") or "—"}
             for f in a["stack"] for y in (f["yereller"] or [{"ad": "—", "deger": "—", "ref": None}])]
    heap = [{"id": n["id"], "tür": n["tur"], "değer": n["deger"], "bayt": n["bayt"],
             "sayaç": n["say"], "durum": n.get("durum", "canli"),
             "gösterdikleri": ", ".join(n.get("baglar", [])) or "—"} for n in a["heap"]]
    olcum = {"adım": a["no"] if "no" in a else no, "satır": a["satir"], "olay": a["olay"],
             "stack_derinliği": len(a["stack"]), "heap_nesnesi": len(a["heap"]),
             "izlenen_heap_bayt": a.get("heap_bayt"),
             "gc_eşikleri": a.get("gc", {}).get("esikler"),
             "anlatım": a.get("anlatim", "")}
    try:
        import pandas as pd
        return pd.DataFrame(stack), pd.DataFrame(heap), pd.Series(olcum)
    except ImportError:
        return stack, heap, olcum


if __name__ == "__main__":
    hedef = sys.argv[1] if len(sys.argv) > 1 else "ornekler/02_heap_omur.py"
    iz = calistir(hedef)
    stack, heap, olcum = tablolar(iz)
    print("\nSon adımın heap tablosu:\n", heap)

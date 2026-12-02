# Bellek Görselleyici

**Programlama Dilleri dersi · Hafta 6 — Bellek Yönetimi ve Çalışma Zamanı**

Dersin sorusu şuydu: *"Yazdığımız kodun belleğini çalışırken gerçekten bilebilir miyiz?
Görselleştirmesini nasıl kodlarız?"*

Bu depo o soruya verilen cevap. İçindeki hiçbir sayı simülasyon değil: hepsi çalışan bir
programdan `sys.settrace`, `sys.getsizeof`, `sys.getrefcount`, `tracemalloc`, `gc`, `vmmap` ve
`mincore` ile **ölçülüyor**.

---

## Hiçbir şey kurmadan denemek

**Canlı bellek laboratuvarı → https://claude.ai/artifact/XFireCwVQdZMp3toJiqeWL**

Tarayıcıda açılan bu sayfa, **sayfayı açan kişinin kendi bilgisayarında** ölçüm yapar.
Dört deney var, her biri bir butonla çalışır:

| Deney | Ne kanıtlıyor | Kullanılan API |
|---|---|---|
| Ayır ve dokun | Bellek ayırmak RAM kaplamak değildir; fiziksel sayfa ilk yazmada verilir | `WebAssembly.Memory`, `performance.now()` |
| Döngüsel referans | Ölçüt referans sayacı değil, köklerden erişilebilirliktir | `WeakRef`, `FinalizationRegistry` |
| Sızıntı | Çöp toplayıcı kusursuzken de bellek sızar — sebep unutulan referanstır | global dizi + canlı ölçüm |
| Çalışma zamanının nabzı | Bellek işinin ve GC duraklamalarının gerçek maliyeti | `requestAnimationFrame` delta |

Örnek sonuç (bir MacBook Air'de): 128 MB ayırmak **1,5 ms**, o belleğin her sayfasına ilk kez
dokunmak **17,7 ms**, ikinci kez dokunmak **3,2 ms** sürdü. Aradaki **5,5 kat** fark, sayfa
hatalarının (page fault) maliyetidir — yani ayırma anında 128 MB fiziksel RAM verilmemişti.

> Dürüstlük notu: bir tarayıcı sekmesi işletim sisteminin bellek haritasını okuyamaz. Fiziksel
> adresi, bir nesnenin hangi bölgede olduğunu ve bir sayfanın şu an RAM'de olup olmadığını
> göremez. Sayfa bunu saklamıyor, ayrı bir bölümde açıkça yazıyor — o üç soruyu aşağıdaki
> Python aracı yanıtlıyor.

---

## Depodaki dosyalar

| Dosya | Ne işe yarar |
|---|---|
| `hoca_sayfasi.html` | Yukarıdaki canlı laboratuvarın kaynağı. Tek dosya, bağımlılığı yok — indirip çift tıklamak yeter. |
| `bellek_izleyici.py` | **Ölçen parça.** Bir Python programını adım adım çalıştırıp her adımda stack + heap anlık görüntüsü alır. Terminalde canlı ASCII görünüm verir ya da JSON iz yazar. |
| `bellek_spyder.py` | **Çizen parça.** Aynı izi matplotlib ile çizer: solda kod ve stack frame'leri, sağda heap nesneleri, aralarında referans okları. |
| `sunum_vscode.py` | **Sınıf demosu (VS Code).** `# %%` hücreleri; Interactive Window'da Shift+Enter ile bölüm bölüm ilerler. Jupyter eklentisi yoksa figürleri `cikti/` klasörüne PNG yazar. |
| `sunum.py` | Aynı demonun Spyder sürümü (F5). |
| `nerede.py` | **"RAM'imde tam olarak nerede?"** Simülasyon değil, işletim sisteminin kendi sayıları: adres, bölge, sayfanın fiziksel RAM'de olup olmadığı. |
| `gorsel.html` | Tarayıcıda 8 senaryoyu adım adım oynatan anlatım sayfası. Kendi `iz.json` dosyanızı da yükleyebilirsiniz. |
| `ornekler/` | Dersin slaytlarına karşılık gelen beş küçük Python programı. |
| `BENIOKU.md` | Ayrıntılı kullanım notları (bu dosyanın uzun hali). |

---

## Python tarafını çalıştırmak

Gereken: Python 3.9+. Terminal araçları için ek paket yok; grafikler için `matplotlib`.

### 1. Ölçümlerin doğruluk kanıtı

```bash
python3 bellek_izleyici.py --kendi-testi
```

Sırayla gösterir: `getsizeof` ile nesne boyutları, `getrefcount` ile referans sayacının
atamalarla gerçekten değişmesi, döngüsel referansın sayaçla temizlenememesi ve `gc.collect()`
ile toplanması, `tracemalloc` ile sızan baytlar.

### 2. Bir programın belleğini adım adım izlemek

```bash
python3 bellek_izleyici.py ornekler/02_heap_omur.py
```

Her adımda şöyle bir kare basar:

```
adim   9 | satir   9 | satir | heap 26377 bayt
 STACK (en son cagrilan en altta)   | HEAP
  [<module>]  satir 9               | *n1: list [0, 0, 0] (80 bayt, sayac 2)
     x = [0, 0, 0] --> n1           |
 <modül> döndü: frame tek hamlede silindi (pop). Heap'teki nesneler referansı kaldıkça yaşar.
```

Kendi programınız için de çalışır:

```bash
python3 bellek_izleyici.py kendi_kodum.py -o iz.json
```

### 3. Nesnenin RAM'de nerede olduğunu sormak

```python
from nerede import rapor, nerede
x = [0] * 100000
nerede(x)     # adres, bölge, sayfa, RAM'de mi
rapor()       # tam rapor + iki deney
```

| Soru | Ölçüm |
|---|---|
| nesnenin adresi | `id(nesne)` — CPython'da id = sanal adres |
| hangi bölgede (code/static/heap/stack) | `vmmap <pid>` (macOS) · `/proc/self/maps` (Linux) |
| o sayfa şu an fiziksel RAM'de mi | `mincore()` (ctypes ile libc) |
| süreç RAM'de ne kadar yer kaplıyor | `ps -o rss,vsz` · `resource.getrusage` |

Raporun içindeki iki deney: 256 MB `mmap` ayrılıp hiç dokunulmadığında fiziksel RAM'de
**0 sayfa** görünür (yarısına dokununca 8192 sayfa) — *ayırmak RAM kaplamak değildir*. Ve
100 MB'lık bir nesne RSS'i gerçekten 100 MB artırır ama `del` sonrası RSS **düşmez**, çünkü
ayırıcı belleği işletim sistemine hemen iade etmez.

### 4. Sınıf demosu (VS Code)

`sunum_vscode.py` dosyasını açın, `# %%` ile başlayan ilk hücrede **Shift+Enter**.
Interactive Window açılır ve hücreler sırayla: çağrı yığını → heap ömrü → döngüsel referans →
sızıntı → gerçek RAM haritası → kapanış. Figürler pencerede birikir, yukarı kaydırarak geri
dönersiniz.

Jupyter eklentisi kullanmak istemezseniz dosyayı normal script olarak çalıştırın; bütün
figürler `cikti/` klasörüne PNG olarak yazılır:

```bash
python3 sunum_vscode.py
```

---

## Platform notları

* **Windows:** `hoca_sayfasi.html` ve `gorsel.html` sorunsuz çalışır (Chrome/Edge). Python
  tarafında `bellek_izleyici.py`, `bellek_spyder.py` ve sunum dosyaları da çalışır. Yalnızca
  `nerede.py` macOS/Linux'a özeldir (`vmmap` + `mincore` kullanır); Windows'ta aynı soruların
  karşılığı Sysinternals **VMMap** aracı, `VirtualQuery` ve `QueryWorkingSetEx`'tir. Görev
  Yöneticisi'ndeki *Çalışma kümesi* ile *Ayrılmış boyut* sütunlarının farkı da aynı ayrımdır.
* **Apple Silicon:** bellek sayfası 16 KB'dır (Intel ve Windows'ta 4 KB). `nerede.py` bunu
  `resource.getpagesize()` ile okur.
* **CPython 3.14+:** yerel değişkenler için *deferred reference* kullanılır, bu yüzden fonksiyon
  içindeki `getrefcount` değerleri ders slaytındaki klasik sayılardan düşük çıkar. Araç bunu
  tespit edip uyarır; sayaçları klasik haliyle görmek için nesneyi bir liste/sözlük içinde tutun.

---

## Ekran görüntüleri

| | |
|---|---|
| ![çağrı yığını](ornek_cikti.png) | ![döngüsel referans](ornek_cikti_dongu.png) |
| Çağrı yığını: frame push/pop | Döngüsel referans: sayaç temizleyemiyor, `gc` topluyor |

![RAM haritası](ornek_cikti_ram.png)

*Sürecin gerçek bellek haritası: `vmmap` bölgeleri ve `mincore` ile hangi sayfaların fiziksel
RAM'de olduğu.*

---

## Ders ile eşleşme

| Slayt | Konu | Nerede |
|---|---|---|
| 5 | Bellek hiyerarşisi, sanal → fiziksel | `nerede.py` · canlı sayfanın 1. ve 6. bölümü |
| 12–13 | Çağrı yığını, frame push/pop | `ornekler/01_cagri_yigini.py` |
| 19 | Heap ve nesne ömrü | `ornekler/02_heap_omur.py` |
| 33 | Döngüsel referans, sayacın yetmemesi | `ornekler/03_dongusel_referans.py` · canlı sayfanın 4. deneyi |
| 42 | GC'li dilde sızıntı | `ornekler/04_unutulan_referans.py` · canlı sayfanın 5. deneyi |

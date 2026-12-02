# Bellek Sahnesi — Hafta 6 (Bellek Yönetimi ve Çalışma Zamanı)

Soru: *"Yazdığımız kodun belleğini dinamik olarak bilebilir miyiz? Görselleştirmesini nasıl kodlarız?"*
Cevap: evet, standart kütüphaneyle. Bu klasör iki parçadan oluşur.

## 1. Ölçen parça — `bellek_izleyici.py`
Çalışan bir Python programının her adımında stack + heap anlık görüntüsü alır.

| Ne ölçülüyor | Hangi API |
|---|---|
| çağrı yığını, frame'ler, yereller | `sys.settrace` + `frame.f_back` |
| heap nesnesinin boyutu | `sys.getsizeof` |
| referans sayacı | `sys.getrefcount` |
| döngü toplayıcı | `gc.collect` / `gc.get_threshold` |
| toplam heap kullanımı | `tracemalloc` |

```bash
python3 bellek_izleyici.py ornekler/02_heap_omur.py        # terminalde ASCII canlı görünüm
python3 bellek_izleyici.py kendi_kodum.py -o iz.json       # görselleyici için JSON iz
python3 bellek_izleyici.py --kendi-testi                   # ölçümlerin doğruluk kanıtı
```

## 2. Gösteren parça (VS Code) — `sunum_vscode.py`  ← önerilen

Spyder'ın "Plots" panelinin VS Code'daki karşılığı **Interactive Window**'dur.
`sunum_vscode.py` içindeki `# %%` satırları hücre sınırıdır: hücrenin üstündeki **Run Cell**'e
basın ya da imleç hücredeyken **Shift+Enter**. Figürler pencerede birikir, yukarı kaydırarak
geri dönersiniz; sağdaki **Variables** panelinden `stack` / `heap` / `olcum` tablolarına girebilirsiniz.

Hücreler: 0 hazırlık → 1 çağrı yığını → 2 heap ömrü → 3 döngüsel referans → 4 sızıntı →
5 gerçek RAM haritası → 6 tek adıma dönüş → 7 kapanış.
Dosyanın başındaki iki ayar: `TEMA` ("koyu"/"acik"), `RAM_RAPORU`.

**Yorumlayıcı:** matplotlib + ipykernel kurulu olan Python seçili olmalı. Bu makinede
`/usr/local/bin/python3.13` uygun (homebrew'daki 3.15'te matplotlib yok); `.vscode/settings.json`
bunu zaten seçiyor. Komut paleti → *Python: Select Interpreter* ile de değiştirebilirsiniz.
Bonus: 3.13'te `getrefcount` değerleri ders slaytındaki klasik sayılarla birebir aynı çıkar.

Jupyter eklentisi kullanmak istemezseniz dosyayı normal script olarak da çalıştırabilirsiniz
(`▷ Run Python File`): o zaman bütün figürler `cikti/` klasörüne PNG olarak yazılır (56 figür).

```bash
/usr/local/bin/python3.13 sunum_vscode.py
```

## 2b. Gösteren parça (Spyder) — `bellek_spyder.py`
Ayrı bir arayüz açmaz; **Spyder'ın kendi panellerini** kullanır.

* **Plots paneli (sağ üst):** her adım bir figür — solda kod + stack frame'leri,
  sağda heap nesneleri, aralarında referans okları. Panelin ok tuşlarıyla adım adım gezersiniz.
  Sayacı sıfırlanan nesne, silindiği karede soluk kesikli kutu olarak görünür.
* **Variable Explorer:** `tablolar(iz, adim)` ile `stack`, `heap`, `olcum` değişkenleri;
  çift tıklayıp içine girebilirsiniz.

```python
from bellek_spyder import calistir, goster, tablolar, tema

tema("koyu")                                  # Spyder koyu temadaysa
iz = calistir("ornekler/05_sizinti.py")       # tüm adımları Plots'a çizer
goster(iz, 12)                                # tek bir adım
stack, heap, olcum = tablolar(iz, 12)         # Variable Explorer'a düşer
```

### Sınıf demosu: `sunum.py`
Spyder'da **F5**. Dört bölüm sırayla çalışır (çağrı yığını → heap ömrü → döngüsel referans → sızıntı → RAM haritası);
konsola bölüm başlığı + anlatılacak cümle + ölçümler düşer, Plots paneline figürler birikir.
Dosyanın başındaki üç ayar: `TEMA` ("acik"/"koyu"), `SENARYO` ("hepsi" veya `stack`/`heap`/`dongu`/`sizinti`),
`HIZ` (kaç adımda bir figür), `RAM_RAPORU` (son bölümde gerçek bellek haritası).

Tek bölüm çalıştırmak için konsolda: `iz = bolum("dongu")`.

Ayar: **Tools > Preferences > IPython console > Graphics > Backend = Inline**
(grafikler Plots panelinde birikir; "Automatic" seçiliyse ayrı pencere açılır).
Dosyaları **debug ile değil normal Run (F5)** ile çalıştırın: Spyder'ın hata ayıklayıcısı da
`sys.settrace` kullandığı için ikisi çakışır.

## 3. "RAM'imde tam olarak nerede?" — `nerede.py`
Simülasyon değil; işletim sisteminin kendi sayıları.

| Soru | Ölçüm |
|---|---|
| nesnenin adresi | `id(nesne)` (CPython'da id = sanal adres) |
| hangi bölgede (code/static/heap/stack) | `vmmap <pid>` (macOS) · `/proc/self/maps` (Linux) |
| o sayfa şu an fiziksel RAM'de mi | `mincore()` (ctypes ile libc) |
| süreç RAM'de ne kadar yer kaplıyor | `ps -o rss,vsz` · `resource.getrusage` |
| sayfa boyutu | `resource.getpagesize()` (Apple Silicon: 16 KB) |

```python
from nerede import rapor, nerede
rapor()            # tam rapor + Plots paneline gerçek bellek haritası
x = [0] * 100000
nerede(x)          # adres, bölge, sayfa, RAM'de mi
```

İki deney de rapora dahil: 256 MB `mmap` ayrılıp hiç dokunulmadığında **fiziksel RAM'de 0 sayfa**
(yarısına dokununca 8192 sayfa) — yani *ayırmak RAM kaplamak değildir*; ve 100 MB'lık bir nesne
RSS'i gerçekten 100 MB artırır ama `del` sonrası RSS **düşmez**, çünkü ayırıcı belleği
işletim sistemine hemen iade etmez.

Göremediğimiz tek şey fiziksel adres: sanal→fiziksel çeviri MMU'da, eşleme tablosu çekirdekte ve
sayfa her an başka bir fiziksel çerçeveye taşınabilir. Kullanıcı süreci yalnızca
"bu sayfa fiziksel bellekte mi" diye sorabilir — `mincore` tam olarak bunu yapar.

## 4. Gösteren parça (tarayıcı) — `gorsel.html`
8 senaryoyu adım adım oynatır: çağrı yığını, isim/nesne, heap ömrü, referans sayma,
döngüsel referans, işaretle-süpür, sızıntı, stack taşması.
`iz.json` yükleyerek **kendi programınızı** da oynatabilirsiniz.

## Örnekler
- `ornekler/01_cagri_yigini.py` — frame push/pop (slayt 12-13)
- `ornekler/02_heap_omur.py` — frame ölür, nesne yaşar (slayt 19)
- `ornekler/03_dongusel_referans.py` — sayaç temizleyemez, `gc` toplar (slayt 33)
- `ornekler/04_unutulan_referans.py` — GC'li dilde sızıntı (slayt 42)
- `ornekler/05_sizinti.py` — Spyder demosu için kısa sızıntı örneği

Not: CPython 3.14+ yerel değişkenler için *deferred reference* kullanır; bu yüzden
fonksiyon içindeki `getrefcount` değerleri ders slaytındaki klasik sayılardan düşük çıkabilir.
Sayacı net görmek için nesneyi bir liste/sözlük içinde tutun (araç bunu `--kendi-testi`'nde böyle gösterir).

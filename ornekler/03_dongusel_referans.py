# Hafta 6 / slayt 33 + 43: birbirini gosteren nesneleri referans sayaci temizleyemez.
import gc
import weakref

class Dugum:
    def __init__(self, ad):
        self.ad = ad
        self.komsu = None

x = Dugum("x")
y = Dugum("y")
x.komsu = y
y.komsu = x           # dongu: x -> y -> x

izler = [weakref.ref(x), weakref.ref(y)]   # zayif referans: sayaci artirmaz
del x, y              # isimler gitti, sayaclar 1'de kaldi

canli = sum(r() is not None for r in izler)
print("del sonrasi hala canli:", canli)    # 2 -> sayac temizleyemedi

gc.collect()          # dongu toplayici: olcut erisilebilirlik
canli = sum(r() is not None for r in izler)
print("gc.collect() sonrasi canli:", canli)  # 0 -> toplandi

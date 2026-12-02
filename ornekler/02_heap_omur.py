# Hafta 6 / slayt 19: frame cagriyla gider, heap'teki nesne referansi kaldikca yasar.
def liste_yap(n):
    sonuc = [0] * n
    return sonuc

x = liste_yap(3)
y = x            # atama kopyalamaz, baglar: ayni nesne, sayac 2
del y            # sayac 1
print(x)

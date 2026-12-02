# Hafta 6 / slayt 42: GC'li dilde de bellek sizar - unutulan referans yuzunden.
gecmis = []          # global liste: hic bosalmaz

def islem(i):
    veri = [i] * 50  # her cagrida yeni liste (heap)
    gecmis.append(veri)   # unutulan referans: GC bunu silemez

for i in range(5):
    islem(i)
print(len(gecmis))
gecmis.clear()       # referanslari birak -> artik toplanabilir
print(len(gecmis))

# Hafta 6 / slayt 42: GC'li dilde sizinti - unutulan referans.
gecmis = []              # global liste: hic bosalmaz

def islem(i):
    veri = [i] * 200     # her cagrida yeni liste (heap)
    gecmis.append(veri)  # unutulan referans: GC bunu silemez
    return len(veri)

for i in range(3):
    islem(i)

print("tutulan liste sayisi:", len(gecmis))
gecmis.clear()           # referanslari birak -> nesneler toplanabilir
print("temizlik sonrasi:", len(gecmis))

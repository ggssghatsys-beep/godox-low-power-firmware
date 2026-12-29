from v7.replay import *
new='engineering/v7/X5/iT32R_V1.02.bin'
for m,b,e,h in [(2,120,153,0),(2,8,153,1),(3,68,153,0),(4,61,153,0),(5,62,153,0),(7,61,153,0)]:
 a=shoot(new,m,b,e,True,h)
 z=shoot(new,m,b,None,True,h)
 print(m,h,a,z)
 assert a==z and a[0][0]==m and a[0][1]==b
for m,b in [(2,120),(3,68)]:
 print('only E5',m,shoot(new,m,None,153))
print('extra',shoot(new,extra=True),shoot(base,extra=True))

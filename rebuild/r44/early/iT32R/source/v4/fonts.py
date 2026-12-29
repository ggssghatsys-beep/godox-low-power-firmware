"""Repack complete LVGL glyphs losslessly, using a bounded per-glyph history."""
from struct import unpack_from,pack
from groups import b,BASE,word
def encode(s):
    d=bytearray();buf=bytearray()
    def flush():
        if buf:d.append(len(buf));d.extend(buf);buf.clear()
    i=0
    while i<len(s):
        best=2;step=0
        for j in range(i-1,max(-1,i-256),-1):
            if s[j:j+3]!=s[i:i+3]:continue
            n=3
            while n<130 and i+n<len(s) and s[j+n]==s[i+n]:n+=1
            if n>best:best,step=n,i-j
            if n==130:break
        if step and i+best<=len(s):
            flush();d.extend((best+125,step));i+=best
        else:
            buf.append(s[i]);i+=1
            if len(buf)==127:flush()
    flush();d.append(0)
    return d
def decode(d):
    a=bytearray()
    i=0
    while d[i]:
        k=d[i];i+=1
        if k<128:a.extend(d[i:i+k]);i+=k
        else:
            for _ in range(k-125):a.append(a[-d[i]])
            i+=1
    assert i==len(d)-1
    return a
def face(img,i,count):
    desc=word(b,i+16)-BASE
    p,g,m=[x-BASE for x in unpack_from('<III',b,desc)]
    assert img.data[p:m]==b[p:m] and word(img.data,i+4)==0x8047921
    assert img.data.count(pack('<I',p+BASE))==1
    data=bytearray()
    end=0
    for j in range(count):
        at=g+16*j
        o,_,w,h=unpack_from('<IIHH',b,at)
        n=(w*h+1)//2
        assert end==o and n<=480
        end=o+n
        if n==0:continue
        raw=b[p+o:p+end]
        chunk=encode(raw)
        assert bytes(decode(chunk))==raw
        if o!=len(data):img.change(at,pack('<I',len(data)),'packed glyph index')
        data+=chunk
    assert 0<=g-p-end<4
    free=(p+len(data)+3)&~3
    img.change(p,bytes(data).ljust(g-p,b'\xff'),'lossless LVGL glyph data')
    print(hex(i),'glyphs',count,'saved',g-free)
    return (BASE+free,BASE+g)
FACES=[(0x6e348,22),(0x6fb44,17),(0x6bc84,76)]
def install(img,symbols):
    for i,_ in FACES:img.change(i+4,pack('<I',symbols['glyph_read']|1),'decode on LVGL glyph request')
if __name__=='__main__':
    from groups import RImage
    img=RImage(b)
    print(sum(h-l for l,h in [face(img,*a)for a in FACES]))

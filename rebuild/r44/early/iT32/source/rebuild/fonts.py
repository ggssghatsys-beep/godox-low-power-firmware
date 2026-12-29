"""从带字形和度量的文本重新生成旧版 LVGL 字库，地址沿用原菜单布局。"""
from pathlib import Path
from struct import pack
HERE=Path(__file__).parent
PAGE=0x08090d84
LIMIT=0x0809145e

def face(address,icons=False):
    src=iter((HERE/f'font_{address:x}.txt').read_text().splitlines())
    height,baseline,bits=map(int,next(src).split())
    pixels=bytearray()
    metrics=bytearray(16)
    codes=[]
    for line in src:
        name,adv,w,h,x,y,*_=line.split()
        code=int(name[2:],16)
        w,h=int(w),int(h)
        rows=[next(src) for _ in range(h)]
        if icons and not 0xe001<=code<=0xe003:continue
        codes.append(code)
        metrics+=pack('<IIHHhh',len(pixels),int(adv),w,h,int(x),int(y))
        bitmap=bytearray((w*h*bits+7)//8)
        for i,row in enumerate(rows):
            if len(row)!=w:raise ValueError(name)
            for j,s in enumerate(row):
                z=(i*w+j)*bits
                bitmap[z//8]|='.+*#'[:1<<bits].index(s)<<(8-bits-z%8)
        pixels+=bitmap
    offsets=b''.join(pack('<H',c-codes[0]) for c in codes)
    offsets+=bytes(-len(offsets)%4)
    info=address+28
    cmap=info+24
    chars=cmap+20
    widths=chars+len(offsets)
    font=pack('<IIhhIIII',0x8047a95,0x8047999,height,baseline,0x1fe00,info,0,0)
    font+=pack('<6I',widths+len(metrics),widths,cmap,0,(bits<<25)|0x10000,0)
    font+=pack('<IHHIIHBB',codes[0],codes[-1]-codes[0]+1,1,chars,0,len(codes),3,0)
    return font+offsets+metrics+pixels

def strings():
    start=0x8090cd2
    # 6124f1a 的 12 个字符串指针和 4 字节对齐，保留当时填充。
    labels=['造型灯','焦距','功率','\ue003','\ue002','\ue001','Empty','Apply','Clear current','Error','Clear','Confirm','mm','Cancel','Save','Overwrite','Delete','Done','Saved']
    prompts=['','Save','Overwrite','Delete','Clear current']
    fields=['功率','焦距','造型灯']
    buttons=['Apply','Save','Delete','Clear']
    blob=b''.join(s.encode()+b'\0' for s in labels)
    table=prompts+fields+buttons
    offset=start+2+len(table)*4
    pointers=[offset+(len(blob)-1 if not t else blob.index(t.encode()+b'\0')) for t in table]
    return start,b'\xd4'*2+pack('<12I',*pointers)+blob+b'\xd4'*3

def fonts():
    yield strings()
    for p in sorted(HERE.glob('font_*.txt')):
        addr=int(p.stem[5:],16)
        data=face(addr)
        if addr==PAGE:data+=b'\xd4'*2
        elif 0x8091460<=addr<0x809261c:data+=bytes(-len(data)%4)
        yield addr,data

"""从 R40 的整件复编 C17 和 C21 通用分片。由 ELF 符号和交接清单生成跳转。"""
from pathlib import Path
import hashlib,json,sys,subprocess,tempfile
D=Path(__file__).resolve().parent
L=D/'late'
sys.path.insert(0,str(D/'mid/sony-zh'))
from elf import iter_sections, branch
from struct import unpack_from
from runpy import run_path
apply_ui=run_path(str(L/'model_ui.py'))['apply_ui']
# C17/base/信号.py，许可位。分区见 C17/base/底座.py 与 C21 交接清单。
CONFIG=1<<7
M4=0x0800c000
X5=0x08002000
PARTS={'wake':0xa0000,'fuji':0xa8000,'olympus':0xb0000}
CHECK=0xe1000

def read_targets(table,targets):
    for _,h,data in table:
        if h[1]!=2: continue  # ELF32 SHT_SYMTAB
        strings=table[h[6]][2]
        for pos in range(0,len(data),h[9]):
            start,value,_,_,_,index=unpack_from('<IIIBBH',data,pos)
            if not index:continue
            symbol=strings[start:strings.index(b'\0',start)].decode()
            if symbol in targets:
                if targets[symbol] not in (None,value & ~1):raise ValueError(symbol)
                targets[symbol]=value & ~1

def connect(image,sites,targets):
    for symbol,rec in sites.items():
        pc=int(rec['site'],16)
        offset=pc-X5+PARTS['wake'] if symbol.startswith(('x5n_','gx16_')) else pc-M4
        before=bytes.fromhex(rec['before'])
        if image[offset:offset+len(before)]!=before:raise ValueError((symbol,rec['site'],'原指令不匹配'))
        if symbol=='gx16_config':
            new=bytes((CONFIG,before[1]))
        else:
            if targets[symbol] is None:raise ValueError('未定义的链接符号 '+symbol)
            new=branch(pc,targets[symbol],rec['link'])
        if len(new)!=len(before):raise ValueError(symbol)
        image[offset:offset+len(new)]=new

def payload(name,model,targets):
    cpu='cortex-m4' if model else 'cortex-m0'
    key=name+model
    args=json.loads((L/'params.json').read_text()).get(key,[])
    with tempfile.TemporaryDirectory() as t:
        obj=Path(t)/'code.o'
        out=Path(t)/'part.elf'
        subprocess.run(['clang','--target=arm-none-eabi','-mthumb','-mcpu='+cpu,*args,'-c',L/(name+'.S'),'-o',obj],check=True)
        subprocess.run(['ld.lld','-T',L/(key+'.ld'),obj,'-o',out,*(['-e','c17_apply' if name=='meter' else 'c17_reattach'] if name in ('meter','rearm') else [])],check=True)
        table=list(iter_sections(out.read_bytes()))
        read_targets(table,targets)
        for label,h,data in table:
            if h[2]&2 and data and h[1]==1:
                yield label,h[3],data
def sections(model,version,targets):
    # M4 和 X5N/F/O 的原始起始位置见 C17、C21 交接清单。
    for name in (['meter','rearm','wake'] if version=='41' else ['group','contact','fuji','olympus']):
        m=model if name in ('meter','rearm','group','contact') else ''
        for label,addr,data in payload(name,m,targets):
            if name=='wake' and not label.startswith('.x5n_general'):continue
            if name=='olympus' and not label.endswith('_O'):continue
            offset=addr-M4 if m else addr-X5+PARTS[name]
            yield offset,data

def build(root):
    recipe=json.loads((L/'hooks.json').read_text())
    for model in ('iT32','iT32R'):
        file=recipe[model+'41']['file']
        image=bytearray((root/'mid/sony-zh/master-ui/output/it'/model/file).read_bytes())
        image=bytearray(apply_ui(bytes(image),model+'-R40'))
        for version in ('41','42'):
            row=recipe[model+version]
            targets=dict.fromkeys(row['sites'])
            for offset,data in sections(model,version,targets):
                image[offset:offset+len(data)]=data
            connect(image,row['sites'],targets)
            image[CHECK:CHECK+16]=hashlib.md5(image[:CHECK]).digest()
            digest=hashlib.sha256(image).hexdigest()
            if digest!=row['sha']:raise ValueError((model,version,digest))
            target=root/('R'+version)
            target.mkdir(exist_ok=True)
            (target/file).write_bytes(image)
            print(model,version,digest,flush=True)
if __name__=='__main__':build(D)

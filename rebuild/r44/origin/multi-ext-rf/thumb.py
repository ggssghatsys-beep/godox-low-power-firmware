import sys
from pathlib import Path
w=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(w/'model-light-rf'))
from inspect_thumb import Image, IMAGES
IMAGES.update(stock=('multi-iteration/stock.bin',0x800c000),r2=('dec-ui/r2/iT32_V1.18.bin',0x800c000))
if __name__=='__main__':
    im=Image(sys.argv[1])
    for term in sys.argv[2:]:
        if '-' in term:
            im.dump(*(int(n,16) for n in term.split('-')))
        elif term.startswith('@'):
            print(term,*map(hex,im.pointers(int(term[1:],16))))
        else:
            print(term,*map(hex,im.refs.get(int(term,16),[])))

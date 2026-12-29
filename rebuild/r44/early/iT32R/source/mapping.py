from align import *
import json
assert hashlib.sha256(Path('align.json').read_bytes()).hexdigest()=='37c6bc7f176a9287aae6c680d84e664eb661813892065d7d717531c008e2b048'
m={int(k):v for k,v in json.load(open('align.json')).items()}
def ptrs(x,start,end,lo=BASE,hi=BASE+0xa0000):
 for i in range(start,end,4):
  w=word(x,i)
  if lo<=w<hi: yield i,w
def RAM(x,start,end):return ptrs(x,start,end,0x20000000,0x20020000)

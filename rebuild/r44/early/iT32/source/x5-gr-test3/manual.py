from send import *
b,frames=boot()
b.set(0x20000afb,1);b.set(0x1000ff21,50);b.call(0x80a434c,1);b.settle(2);frames.clear()
swipe(b,'Manual',118,9)
print('frames',bytes(frames).hex())
b.drag(12,90,135,90);b.capture('Edge')

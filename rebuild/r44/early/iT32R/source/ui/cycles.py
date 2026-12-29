from ui.replay import *
b=Board(sys.argv[1],int(sys.argv[2]))
for i in range(min(20,int(sys.argv[3]))):
 b.scene(0)
 b.scene(1)
 rows=b.check_rows(False)
 b.call(0x0803e128)
 for x in (-1,1):
    b.poll(x)
    assert b.call(0x0804854c,b.group)==rows[-1 if x==-1 else 0]
 b.heap('Gr dial '+str(i))
b.summary()

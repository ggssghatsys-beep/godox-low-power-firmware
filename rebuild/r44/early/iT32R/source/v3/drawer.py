from groups import BASE,wide
def install(img,s):
 def edit(i,old,data):
    assert img.data[i:i+len(data)]==bytes.fromhex(old),hex(i)
    img.change(i,data,'iT32 release drawer')
 for i,old,new in [(0xa058,'0023a5221946','a223a5220021'),(0xa124,'5123a522','f323a522'),
                    (0xa242,'a223a522','f3230a22'),(0xa2a6,'f3230a22','0023a522'),
                    (0xa344,'f323a522','5123a522'),(0x2f2a8,'002808bf0024','012400bf00bf'),
                    (0x9405c,'2de9f041','704700bf')]:
    edit(i,old,bytes.fromhex(new))
 edit(0x9c98,'7b4c2078',wide(0x9c98,s['preset_card_hook']-BASE,'b.w'))
 edit(0xa29a,'34f03bfc',wide(0xa29a,s['r3_caption']-BASE,'bl'))
 assert img.instruction(0x91b00).mnemonic=='cbnz'
 img.change(0x91b00,wide(0x91b00,0x91b58,'b.w'),'mounted-idle initial focus')
 edit(0x19b80,'2af0e6f8',wide(0x19b80,s['r3_gr_lit']-BASE,'bl'))
 edit(0x206e0,'23f036fb',wide(0x206e0,s['r3_gr_reset']-BASE,'bl'))
 i=0x320cc
 order=[0x94,0x14,0xb4,0xd4,0xf4,0x54,0x74]
 body=bytearray()
 for off in order:
    body+=img.assemble(i+len(body),'ldr r1,[r5,#%d]'%off)
    if off==0x74:break
    body+=bytes.fromhex('2068')
    body+=wide(i+len(body),s['r3_register']-BASE if off==0x54 else 0x3c2b8,'bl')
 assert len(body)==0x32106-i,len(body)
 assert img.data[i:0x32106]==img.original[i:0x32106]
 img.change(i,body,'release focus order')

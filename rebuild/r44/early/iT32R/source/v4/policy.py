from groups import BASE,b,wide
# All positions are file offsets in R V1.02. Vendor R code still owns panel
# timeout, button debounce, charging hardware, RTC maintenance and shutdown.
def install(img,s):
 def change(i,payload):
    assert img.data[i:i+len(payload)]==b[i:i+len(payload)],hex(i)
    img.change(i,payload,'R power '+hex(i))
 def redirect(i,f,link=False):
    w=wide(i,s[f]-BASE,'bl' if link else 'b.w')
    change(i,w)
    assert int(img.instruction(i).op_str[1:],16)==s[f]
 assert b[0x233a6:0x233ac].hex()=='25480078335c'
 assert b[0x2343c:0x23440].hex()=='d5000020'
 assert b[0x2340c:0x23410].hex()=='70150020'
 assert b[0x22f4e:0x22f56].hex()=='308a401c80b23082'
 for i,f in {
    0x30b8a:'e4_period',0x22e22:'energy_request',0x12218:'energy_accept',
    0x1cdae:'e4_frame',0xa9ce:'e4_touch_read',0xaade:'e4_debounce',
    0xaae6:'e4_select',0x22f02:'e4_arm',0x22e92:'e4_rtc_on',
    0x2309a:'e4_rtc_off',0x22f18:'e4_wait',
    0xbeb8:'e4_brand',0xbf36:'e4_single',0xc002:'e4_single'}.items():
    redirect(i,f,True)
 for i,f in {
    0x231f8:'e4_due',0x17868:'e4_mark_alarm',0x22f4e:'e4_account',
    0x22f24:'e4_decide',0x22ffe:'e4_sampled',0x230de:'e4_finish',0x1ce4c:'e4_b0',
    0x248cc:'e4_packet',0xa9d8:'e4_accept_touch',0xa9b2:'e4_touch_irq',
    0xaac2:'e4_fired'}.items():redirect(i,f)
 # Skip OEM automatic standby and minute accumulator only. Their shared
 # screen/forced power-off branches still execute.
 for i,t in [(0x23336,0x23304),(0x233a6,0x233b4)]:change(i,wide(i,t,'b.w'))
 # The R B0 parser writes a camera preference to the lamp standby setting.
 # Keep the lamp setting. Incidental shoe updates do not grant a display wake.
 for i,n in [(0x10dd0,4),(0x1ced4,4),(0x10ac8,6),(0x10bac,6),(0x10ae6,4),(0x10bce,4),
             (0x83cc,4),(0x17106,4)]:
    change(i,bytes.fromhex('00bf')*(n//2))
 for i in (0xc13c,0x24f6e):
    assert int(img.instruction(i).op_str[1:],16)==0x0802edc8
    change(i,bytes.fromhex('704700bf'))

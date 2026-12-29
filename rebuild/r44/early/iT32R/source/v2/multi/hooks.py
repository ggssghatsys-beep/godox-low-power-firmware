"""iT32R V1.02 Multi on top of the R group-ring image."""
from power.manual_r import BASE
from build_ring import branch
HOOKS={
    0x1b23e:('28780024','multi_gr_sync',False),
    0x1b496:('7c7498f80000','multi_gr_periodic',False),
    0x4e470:('e8f771fb','multi_popup',False),
    0x4cf70:('2de9f047','multi_redraw',False),
    0x4cd8c:('6846b3f73ffb','multi_caption',False),
    0x33404:('61f0eaf8','multi_prev',True),
    0x3342e:('61f0d3f8','multi_next',True),
    0x1b2f6:('2f48be21','multi_sync',False),
    0x1b654:('414cf87b','multi_periodic',False),
    0x1b5e6:('fbf74bfc','multi_rearm',True),
}
def install(img,symbols):
    assert img.base==BASE and __debug__
    for at,(pre,name,link) in HOOKS.items():
        assert img.data[at:at+len(pre)//2]==bytes.fromhex(pre),(hex(at),name)
        dest=symbols[name]&~1
        img.change(at,branch(img.base+at,dest,link)+bytes.fromhex('00bf')*((len(pre)-8)//4),'R '+name)
        assert img.instruction(at).op_str==f'#{dest:#x}'

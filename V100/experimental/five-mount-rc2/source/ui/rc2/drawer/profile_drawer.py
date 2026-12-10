"""Resolve OEM code, fonts and producer callsites in each pinned ordinary RC1 ROM."""
import re
import struct
from pathlib import Path


def profile(model, linker, port):
    base = linker.BASE
    def rom(m):
        data = next(linker.PARENT.glob(f'V100{m}_*.bin')).read_bytes()
        assert linker.sha(data) == linker.PINS[m]
        return data
    reference = rom('F')
    image = rom(model)
    defs, step_site, spans = linker.prepare(model, image)

    def unique(pattern, name):
        matches = [hit.start() for hit in re.finditer(pattern, image, re.DOTALL) if hit.start()%2 == 0]
        if len(matches) != 1:
            raise ValueError((model, name, [hex(base+x) for x in matches]))
        return matches[0]+base

    def signature(address, size):
        # Ignore relocation operands only. All other instruction bytes must match.
        instructions = linker.DIS.disasm(reference[address-base:address-base+size], address)
        pattern = []
        for ins in instructions:
            if ins.mnemonic in ('bl','b.w'):
                pattern.append(b'.{4}')
            elif '[pc,' in ins.op_str and ins.size==2:
                pattern.append(b'.'+re.escape(ins.bytes[1:]))
            elif ins.mnemonic.startswith('b') and ins.op_str.startswith('#') and ins.size==2:
                pattern.append(b'.'+re.escape(ins.bytes[1:]))
            else:
                pattern.append(re.escape(ins.bytes))
        return unique(b''.join(pattern), hex(address))

    def word(address): return struct.unpack_from('<I',image,address-base)[0]
    def target(address):
        call, = linker.DIS.disasm(image[address-base:address-base+4],address)
        assert call.mnemonic == 'bl', (model, hex(address),call.mnemonic)
        return int(call.op_str[1:],0)
    def literal(address):
        instruction = struct.unpack_from('<H',image,address-base)[0]
        assert instruction >> 8 == 0x48
        return word(((address+4)&~3)+(instruction&255)*4)

    for name,address,size in [('color',0x803e844,20),('set_font',0x803e85c,20),('add_state',0x803a14e,20),
                              ('clear_state',0x803aa7c,20),('timer_create',0x8041d6c,44),('timer_delete',0x8041dac,26),
                              ('native_tile_event',0x8019dd4,110)]:
        defs[name] = signature(address,size)|1
    assert target(defs['label']-1+0x1a)|1 == defs['set_font']
    cb=defs['native_tile_event']-1
    defs.update(tx_lock=literal(cb+0x34),rx_lock=literal(cb+0x4a),live_shoot=0x1000ffe4)
    # The role-cap producer replaces the native role_other call on each mount.
    locals_={'F':0x151a6,'C':0x1503a,'S':0x152fa,'N':0x14432,'O':0x1455a}
    defs['native_role']=target(base+locals_[model]+0x22)|1
    for name,addr in [('bulb_font',0x8075778),('english_font',0x80bbbe8),('han_font',0x805fd1c)]:
        descriptor=struct.pack('<II',defs['font_get_dsc'],defs['font_get_bmp'])+reference[addr-base+8:addr-base+16]
        defs[name]=unique(re.escape(descriptor),name)
    native=linker.record(f'ui/rc2/zoom/candidate/{model}.json')['native']
    for key,macro in [('back_font','ZOOM_ICON_FONT'),('back_symbol','ZOOM_BACK')]:
        defs[key]=int(re.search(macro+r'.*?(0x[0-9a-fA-F]+)',native)[1],16)
    assert image[defs['back_symbol']-base:defs['back_symbol']-base+4]=='\ue692\0'.encode()
    guards={}
    for name, address, size in [('tiles',0x80bfc2a,24),('lamp',0x8082908,24),('sync',0x80830a2,26),
                               ('step',0x8083d54,24)]:
        at=signature(address,size)
        guards[name]=(at-base,target(at))
    payload, = [e for e in linker.record(f'link/step/candidate/{model}.json')['edits'] if e['name']=='step_payload']
    start=int(payload['offset'],0)
    target_pc=guards['step'][1]
    action, = [off for off in range(start,start+len(payload['after'])//2-3,2)
               if off!=guards['step'][0] and image[off:off+4]==linker.branch(off,target_pc-base,True)]
    guards['step_action']=(action,target_pc)
    return defs,step_site,spans,guards

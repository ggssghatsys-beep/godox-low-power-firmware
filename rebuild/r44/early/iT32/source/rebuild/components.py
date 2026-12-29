"""普通 iT32 V1.18 的历史组件。按双列 TTL 的原始构建参数重编。"""
from pathlib import Path
import os,subprocess as sp,tempfile,runpy
S=Path(__file__).resolve().parents[1]
T=S/'ttl-duplex'
P=S/'preset-page/layers/it32-preset-page'
U=S/'modeling-standby/layers/it32-ui-work/src'
contents=runpy.run_path(str(P/'build.py'))['contents']

def link(src,script,entry,options=()):
    with tempfile.TemporaryDirectory() as tmp:
        ld=Path(tmp)/'layout.ld'
        ld.write_text(script)
        elf=ld.with_suffix('.elf')
        sp.run([os.environ['IT32_ZIG'],'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-nostdlib','-Wl,--no-gc-sections',f'-Wl,-e,{entry}',f'-Wl,-T,{ld}',*options,*src,'-o',elf],check=True)
        return contents(elf)

def layout(addr,binds):
    return f'SECTIONS {{ .code 0x{addr:x} : {{ *(.text*) *(.rodata*) }} /DISCARD/ : {{ *(.ARM.exidx* .ARM.extab*) }} }}\n'+''.join(f'{k} = 0x{v|1:x};\n' for k,v in binds.items())
def store():
    p=P/'storage'
    return link([p/'entries.S',T/'storage.c',p/'live.c'],(p/'storage.ld').read_text(),'preset_fields',['-I'+str(p),'-I'+str(T)])
def protocol(syms):
    binds=dict(send_prop=0x8022dbc,delay_us=0x8036c28,ttl_save=syms['ttl_save'],old_rx=0x8095558,end_rx=0x8026f04,native_heap=0x804b36a,read_settings=syms['ttl_load'],original_scene=0x805d144,info_click=0x80a41c8,make_card=0x8057074,align_obj=0x804b8ca,bg=0x804fdc8,font=0x804ff04,text=0x804ab8c,prev_touch=0x8090574,prev_encoder=0x80909ec,raw_encoder=0x80ab124,new_tile=0x805712c,del_obj=0x804c1f8)
    native=(U/'ui.ld').read_text().split('SECTIONS')[0].split('\n',1)[1]
    return link([T/'page.c',T/'rx.S',T/'tx.c',T/'font.S',U/'paint.c'],layout(0x8096000,binds)+native,'construct',['-I'+str(U),'-I'+str(P/'entry')])
def wake():
    binds=dict(rtc_rearm=0x08059de0, read_pin=0x0801a250, local_wake=0x08095918,old_decision=0x0809547c, maintenance=0x0802ef72, rearm=0x0802eee8, restore=0x0802f034)
    return link([T/'power/wake.S'],layout(0x8095d00,binds),'arm')
# 原 power/hooks.S、entry.S 的回跳及原生函数位置由 6124f1a 对应指令核实。
def power():
    binds=dict(init_return=0x80968e4,next_tick=0x802f3ce,tick_return=0x802f322,timer_exit=0x802f3dc,native_reset=0x802ede8,packet_return=0x80308d8,irq_return=0x8016a62,restore=0x802f034,maintenance=0x802ef72,wait_again=0x802ef2c,decide_return=0x802ef4e,rearm=0x802eee8,finish_return=0x802f106,stop_compare=0x802ee46,off_compare_done=0x802f224,native_suspend=0x8057a60,power_off=0x802295c,original_rtc=0x808f9da,frame_continue=0x8028e00,config_continue=0x802690e,normal_flash=0x803121c,multi_flash=0x8031650,global_continue=0x8022fae,delay=0x8036c28,read_touch=0x803ee28,rtc_rearm=0x8059de0,account=0x8095516,after_restore=0x802f038,group_body=0x8016870,group_tail=0x8016910)
    return link([T/'power'/n for n in ('hooks.S','policy.c','entry.S','monitor.c')],layout(0x8095400,binds),'init',['-DHOTSHOE_WAKE','-DON_CAMERA_WAKE'])
# 菜单刷新和手势调用取自 986298c。
def menu():
    binds=dict(add_flag=0x804b792,clear_flag=0x804c0be,clear_state=0x804c138,add_state=0x804b806,set_bg=0x804fdc8,prop=0x804f900,add_to_group=0x8048330,page_open=0x8090000,old_refresh=0x808dc00)
    return link([S/'role-cycle/menu.c'],layout(0x8090e84,binds),'shoot_available')
def home():
    binds=dict(previous_touch=0x80962ee,native_toggle=0x8020a80,refresh_shoe=0x8056640,refresh_receiver=0x8026034,tick=0x80533fc,screen_active=0x8042fe4,scroll_y=0x804d15c,refresh_link=0x80a3e3e,refresh_cards=0x80a07f2,object_valid=0x804e4b4,has_state=0x804dd18,shoot_available=0x8090e84)
    return link([S/'role-cycle/home.c'],layout(0x8091000,binds),'home_touch')

# 各组件的链接地址和符号来自同名 ld，底座槽布局沿用半按唤醒审计表。
D=Path(__file__).resolve().parent
def assemble(unit,cpu='cortex-m4'):
    with tempfile.TemporaryDirectory() as t:
        obj=Path(t)/'code.o'
        elf=obj.with_suffix('.elf')
        sp.run(['clang','--target=arm-none-eabi','-mcpu='+cpu,'-mthumb','-c',D/(unit+'.S'),'-o',obj],check=True)
        sp.run(['ld.lld','--entry=0','-T',D/(unit+'.ld'),obj,'-o',elf],check=True)
        return contents(elf)[0]

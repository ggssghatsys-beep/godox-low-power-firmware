"""Three sealed-image iT32 dispatcher replays with native peripherals and fixed IRQ deadlines."""
from collections import Counter
from hashlib import sha256
from functools import lru_cache
import argparse
import json
from pathlib import Path
from struct import unpack_from
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'it32-shallow-idle'))
import bench_idle as idle
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_HOOK_CODE, UC_MEM_WRITE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R12)
from bench_idle import (APP,BOOT,RET,PC,LR,PM,BP,FM,FLAGS,BIT0,BIT3,ROLE,SHALLOW,BUSY,
                        RCC,TIM4,TIM6,NVIC,SCR,GPIOC,EXTI,SPI2,get,put)
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS

NAME=idle.NAME
PREVIOUS='69df9e6e13b921dd381689a05bbcde4714c685b5bcfa21cf2d106be20c45c29e'
MOUNT,DETECT=0x20000a23,0x20000a24
ORIGINAL_PREPARED=idle.prepared
ORIGINAL_SEGMENT=idle.segment
SCRATCH=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R12)
WATCH={SCR:'SCR',RCC:'AHB1ENR',RCC+32:'AHB1LPENR',RCC+16:'APB1ENR',RCC+48:'APB1LPENR',
       RCC+20:'APB2ENR',RCC+52:'APB2LPENR',TIM4:'TIM4_CR1',TIM4+8:'TIM4_SMCR',
       TIM4+12:'TIM4_DIER',TIM4+44:'TIM4_ARR',NVIC:'NVIC_ISER0'}


def vector(image,irq):
    return unpack_from('<I',image,4*(16+irq))[0]&~1


def call(u,entry):
    u.reg_write(LR,RET|1)
    ORIGINAL_SEGMENT(u,entry,RET)


def prepare(image,role,*,mounted=False,ready=0,brand=2,**config):
    # Capture the emulator's write-one-to-set NVIC latch so drift can model
    # another handler disabling one IRQ after the first WFI release.
    original_native=idle.native_setup
    def expose_latch(*args,**kwargs):
        cpu,latch=original_native(*args,**kwargs)
        cpu.bench_nvic=latch
        return cpu,latch
    with patch.object(idle,'native_setup',expose_latch):
        u=ORIGINAL_PREPARED(image,role,**config)
    if mounted:
        # The identity exchange has already reported a known shoe. Let the native
        # debounce routine set its own attached flag, then park NSS via real IRQ40.
        put(u,DETECT,3,1)
        put(u,0x200009f6,brand,1)
        put(u,0x200000bc,brand,1)
        call(u,0x0801c988)
        call(u,0x0801c988)
        assert get(u,MOUNT,1)==1 and get(u,DETECT,1)==3 and get(u,ROLE,1)==role
        u.bench_exti_pending=1<<13
        call(u,vector(image,40))
        assert u.bench_exti_pending==0 and get(u,SPI2)==0x8343
        put(u,0x40020410,0x8000)   # PB15 direct-sync wire rests high.
        put(u,0x200000a4,4,1)      # normal operating/flash-enable flag
        put(u,0x20000b44,ready,1)  # physical charge completion represented by its native flag
        assert get(u,0x200009f6,1)==brand and get(u,0x200000bc,1)==brand
    return u


def mmio_hooks(u,callback):
    for first,last in ((0x40000000,0x5fffffff),(0xe000e000,0xe000ffff)):
        u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,callback,begin=first,end=last)


@lru_cache(maxsize=3)
def mounted_sites(image):
    start,end=0x08093c2c,0x08094000
    code=image[start-APP:end-APP]
    if code[:8]==bytes([255])*8:
        return None,None
    cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
    ins=list(cs.disasm(code,start))
    wait=[i.address for i in ins if i.mnemonic=='wfe']
    poll=[i.address for j,i in enumerate(ins[:-3]) if i.mnemonic=='ldrb' and i.op_str=='r0, [r4]'
          and ins[j+3].mnemonic=='movs' and ins[j+3].op_str=='r1, #4']
    assert len(wait)==len(poll)==1,(wait,poll)
    return wait[0],poll[0]


def measure(image,role,mounted,mixed,clock_mismatch=False,ready=0,brand=2):
    u=prepare(image,role,mounted=mounted,mixed=mixed,ready=ready,brand=brand)
    if clock_mismatch:
        put(u,RCC,get(u,RCC)|(1<<20))
    wfe,poll=mounted_sites(image)
    counters=Counter()
    accesses=Counter()
    irq=None
    pending=None
    event_latch=mounted  # the mounted fixture just returned from native IRQ40
    now=index=0
    due_at=0
    delay=0
    events=[(n*idle.PERIOD,30) for n in range(1,idle.TICKS+1)]
    if mixed:
        events.extend((n*idle.PERIOD+(2*j+1)*idle.PERIOD//10,54) for n in range(idle.TICKS) for j in range(5))
    events.sort()
    deadline=(idle.TICKS*2+1)*idle.PERIOD//2
    service=[]
    release_time={}
    task_delays={1:[],8:[]}
    owner=lambda: 'irq'+str(irq) if irq else 'dispatcher'
    def io(_u,access,addr,size,value,data):
        accesses[owner(),'mmio_writes' if access==UC_MEM_WRITE else 'mmio_reads']+=1
    mmio_hooks(u,io)
    def ram(_u,access,addr,size,value,data):
        accesses[owner(),'flag_reads']+=1
    u.hook_add(UC_HOOK_MEM_READ,ram,begin=FLAGS,end=FLAGS)
    def step(_u,pc,size,data):
        nonlocal now,index,pending,due_at,event_latch
        if now==deadline:
            u.emu_stop()
            return
        if index<len(events) and now==events[index][0]:
            assert pending is None and irq is None
            due_at,pending=events[index]
            put(u,(TIM4 if pending==30 else TIM6)+16,1)
            index+=1
        if not irq and pending and not u.reg_read(PM):
            u.emu_stop()
            return
        if not irq and pc in idle.AFTER_CLEAR:
            bit=idle.AFTER_CLEAR[pc]
            assert not get(u,FLAGS,1)&bit and not u.reg_read(PM)
            service.append(bit)
            task_delays[bit].append(now-release_time.pop(bit))
            # Foreground bodies may clobber caller-saved registers.
            for i,reg in enumerate(SCRATCH):
                u.reg_write(reg,0xdedddd00+(i<<4))
            u.reg_write(PC,idle.REDISPATCH|1)
            return
        now+=1
        if irq:
            counters[f'irq{irq}_instructions']+=1
            return
        counters['dispatch_instructions']+=1
        if pc==BUSY:
            counters['busy_loop_flag_reads']+=1
        if pc==poll:
            counters['mounted_poll_flag_reads']+=1
        if pc not in (SHALLOW,wfe):
            return
        assert not get(u,SCR)&6 and not get(u,FLAGS,1)&9
        if pc==SHALLOW:
            assert u.reg_read(PM)==1
            kind='wfi'
        else:
            assert not u.reg_read(PM)
            kind='wfe'
        counters[kind+'_entries']+=1
        if kind=='wfe' and event_latch:
            counters['wfe_consumed_stale_event']+=1
            event_latch=False
        else:
            counters[kind+'_parks']+=1
            until=events[index][0] if index<len(events) else deadline
            if not pending:
                assert until>=now
                counters['waiting_quanta']+=until-now
                now=until
            if now<deadline:
                counters[kind+'_releases']+=1
        u.reg_write(PC,(pc+2)|1)
    u.hook_add(UC_HOOK_CODE,step)
    u.ctl_flush_tb()
    pc=BOOT
    while now<deadline:
        u.emu_start(pc|1,RET,count=deadline+100)
        if now==deadline:
            break
        assert pending in (30,54)
        irq,pending=pending,None
        context=u.context_save()
        delay=max(delay,now-due_at)
        before=get(u,FLAGS,1)
        call(u,vector(image,irq))
        added=get(u,FLAGS,1)&~before
        for bit in (1,8):
            if added&bit:
                release_time[bit]=now
        counters[f'irq{irq}_count']+=1
        irq=None
        event_latch=True
        u.context_restore(context)
        pc=u.reg_read(PC)
    expected=[b for n in range(1,idle.TICKS+1) for b in (1,8) if n%(5 if b==1 else 20)==0]
    assert service==expected and not get(u,FLAGS,1)&9
    counters['irq_instructions']=counters['irq30_instructions']+counters['irq54_instructions']
    assert now==counters['dispatch_instructions']+counters['irq_instructions']+counters['waiting_quanta']
    names=('dispatch_instructions','irq_instructions','irq30_instructions','irq54_instructions',
           'busy_loop_flag_reads','mounted_poll_flag_reads','wfi_entries','wfi_parks','wfi_releases',
           'wfe_entries','wfe_consumed_stale_event','wfe_parks','wfe_releases','waiting_quanta')
    return {**{k:counters[k] for k in names},'tim4_interrupts':counters['irq30_count'],
            'tim6_interrupts':counters['irq54_count'],'elapsed_quanta':now,
            'max_irq_dispatch_delay_quanta':delay,'task_service_order':service,
            'irq_return_to_task_clear_quanta':task_delays,
            'memory_accesses':{actor:{k:accesses[actor,k] for k in ('mmio_reads','mmio_writes','flag_reads')}
                               for actor in ('dispatcher','irq30','irq54')}}


def run_to_wfi(u):
    ORIGINAL_SEGMENT(u,BOOT,SHALLOW)
    assert u.reg_read(PM)==1 and not get(u,FLAGS,1)&9


def wake_no_work(u,image,wait=SHALLOW):
    # A pending peripheral wakes WFI even with PRIMASK=1. Run the resume
    # sequence to the first open instruction boundary, then execute IRQ54.
    def opened(_u,pc,size,data):
        if not u.reg_read(PM):
            u.emu_stop()
    hook=u.hook_add(UC_HOOK_CODE,opened)
    u.ctl_flush_tb()
    u.emu_start((wait+2)|1,RET,count=24)
    u.hook_del(hook)
    assert not u.reg_read(PM)
    return_pc=u.reg_read(PC)
    regs=u.context_save()
    put(u,TIM6+16,1)
    call(u,vector(image,54))
    assert not get(u,FLAGS,1)&9
    u.context_restore(regs)
    assert u.reg_read(PC)==return_pc
    return return_pc


def apply_value(u,addr,value,size):
    if addr==EXTI+20:
        u.bench_exti_pending=value
    if NVIC<=addr<NVIC+12:
        u.bench_nvic[(addr-NVIC)//4]=value
    put(u,addr,value,size)


def reentry(u,start,*,inject_step=None,event=0,post_wfi=False,wfe=None,event_latch=False):
    """Execute the post-IRQ path, optionally posting one item at a numbered instruction."""
    pcs=[]
    reads=Counter()
    busy=False
    waiting=False
    pending=False
    posted=False
    posted_pc=None
    def memory(_u,access,addr,size,value,data):
        if addr in WATCH and access!=UC_MEM_WRITE:
            reads[WATCH[addr]]+=1
    mmio_hooks(u,memory)
    def monitor(_u,pc,size,data):
        nonlocal pending,posted,posted_pc,busy,waiting,event_latch
        if not posted and len(pcs)==inject_step:
            pending=posted=True
        pcs.append(pc)
        if pending and not u.reg_read(PM):
            put(u,FLAGS,get(u,FLAGS,1)|event,1)
            posted_pc=pc
            pending=False
            event_latch=True
        if pc in (BIT0,BIT3):
            u.emu_stop()
        elif pc==SHALLOW:
            assert u.reg_read(PM) and not get(u,FLAGS,1)&9
            waiting=True
            if pending or post_wfi:
                u.reg_write(PC,pc+2|1)
            else:
                u.emu_stop()
        elif pc==wfe:
            assert not u.reg_read(PM)
            if event_latch:
                event_latch=False
                u.reg_write(PC,(pc+2)|1)
            else:
                assert not get(u,FLAGS,1)&9, 'task would be stranded at WFE'
                waiting=True
                if post_wfi:
                    event_latch=True
                    u.reg_write(PC,(pc+2)|1)
                else:
                    u.emu_stop()
        elif pc==BUSY:
            busy=True
            if inject_step is None:
                u.emu_stop()
    u.hook_add(UC_HOOK_CODE,monitor)
    # The cold pass may have populated Unicorn's translation cache before
    # installing this instruction hook. Recompile the hot blocks for coverage.
    u.ctl_flush_tb()
    u.emu_start(start|1,RET,count=1200)
    return dict(pcs=pcs,reads=reads,busy=busy,waiting=waiting,posted=posted,posted_pc=posted_pc,mask=u.reg_read(PM))


def drift_cases(u):
    def change(addr,val,size=4):
        return [(addr,val,size)]
    def clear(addr,bits):
        return change(addr,get(u,addr)&~bits)
    return {
        'stable':([],None,True),
        'event_wake_only_SCR':(change(SCR,0x10),None,True),
        'unrelated_task_bits':(change(FLAGS,0xf6,1),None,True),
        'valid_alternative_CR1':(change(TIM4,1),None,True),
        'valid_alternative_SMCR':(change(TIM4+8,0x80),None,True),
        'additional_UI_sources':(change(TIM4+12,0x101),None,True), 'work_bit0':(change(FLAGS,1,1),None,False),
        'work_bit3':(change(FLAGS,8,1),None,False),'work_both':(change(FLAGS,9,1),None,False),
        'AHB1_new_uncovered_run_clock':(change(RCC,get(u,RCC)|(1<<20)),None,False),
        'AHB1_DMA2_sleep_gate':(clear(RCC+32,1<<22),None,False),
        'APB1_new_uncovered_run_clock':(change(RCC+16,get(u,RCC+16)|2),None,False),
        'APB1_SPI2_sleep_gate':(clear(RCC+48,1<<14),None,False),
        'APB2_new_uncovered_run_clock':(change(RCC+20,get(u,RCC+20)|1),None,False),
        'APB2_SYSCFG_sleep_gate':(clear(RCC+52,1<<14),None,False),
        'TIM4_removed_from_run_tree':(clear(RCC+16,4),None,False),
        'TIM4_sleep_gated':(clear(RCC+48,4),None,False),
        'TIM4_stopped':(clear(TIM4,1),None,False),
        'TIM4_update_disabled':(change(TIM4,get(u,TIM4)|2),None,False),
        'TIM4_one_pulse':(change(TIM4,get(u,TIM4)|8),None,False),
        'TIM4_ARR_zero':(change(TIM4+44,0),None,False),
        'TIM4_update_interrupt_disabled':(clear(TIM4+12,1),None,False),
        'TIM4_hardware_clock':(change(TIM4+8,1<<14),None,False),
        **{f'TIM4_slave_{n}':(change(TIM4+8,n),None,False) for n in range(1,8)},
        'TIM4_IRQ30_disabled':(change(NVIC,u.bench_nvic[0]&~(1<<30)),None,False),
        'sleepdeep_set':(change(SCR,4),None,False),'sleeponexit_set':(change(SCR,2),None,False),
        'PRIMASK_set':([],(PM,1),False),'BASEPRI_set':([],(BP,0x80),False),
        'FAULTMASK_set':([],(FM,1),False),
        'role_unrecognized':(change(ROLE,2,1),None,False),
        'role0_shoe_detection_started':(change(ROLE,0,1)+change(DETECT,1,1),None,False),
        'role4_receiver_FTSR_disabled':(change(ROLE,4,1)+clear(EXTI+12,0x100),None,False),
        'role0_eligible':(change(ROLE,0,1),None,True),
        'role4_eligible':(change(ROLE,4,1),None,True),
    }


def drift(image):
    result={}
    for name,(edits,mask,expected) in drift_cases(prepare(image,3,mixed=True)).items():
        u=prepare(image,3,mixed=True)
        run_to_wfi(u)
        start=wake_no_work(u,image)
        for args in edits:
            apply_value(u,*args)
        if mask:
            u.reg_write(*mask)
        replay=reentry(u,start)
        pcs=replay['pcs']
        assert replay['waiting']==expected,(name,hex(pcs[-1]))
        if name.startswith('work_'):
            assert pcs[-1]==(BIT3 if name=='work_bit3' else BIT0)
        if mask:
            assert u.reg_read(mask[0])==mask[1]
        if name=='stable':
            assert set(replay['reads'])==set(WATCH.values()),replay['reads']
        result[name]=dict(reached_wfi=replay['waiting'],reached_busy=replay['busy'],
                          instructions=len(pcs),exit_pc=hex(pcs[-1]))
        if expected:
            result[name]['live_reads']=dict(replay['reads'])
    return result


def race_fixture(image,role,mounted,hot):
    u=prepare(image,role,mounted=mounted,mixed=True)
    wfe,_=mounted_sites(image)
    if hot:
        if mounted:
            ORIGINAL_SEGMENT(u,BOOT,wfe)
            # First WFE consumes the event left by initial IRQ40 and returns.
            ORIGINAL_SEGMENT(u,wfe+2,wfe)
            start=wake_no_work(u,image,wfe)
        else:
            run_to_wfi(u)
            start=wake_no_work(u,image)
    else:
        start=BOOT
    return u,start


def sweep(image,role,mounted,hot):
    u,start=race_fixture(image,role,mounted,hot)
    wfe,_=mounted_sites(image)
    cfg=dict(wfe=wfe,event_latch=mounted)
    normal=reentry(u,start,**cfg)
    assert normal['waiting'],(role,mounted,hot,hex(normal['pcs'][-1]))
    path=normal['pcs']
    samples=len(path)+2
    sent=Counter()
    both=Counter()
    for step in range(samples):
        for event in (1,8,9):
            u,start=race_fixture(image,role,mounted,hot)
            replay=reentry(u,start,inject_step=step,event=event,post_wfi=step>=len(path),**cfg)
            reached=replay['pcs'][-1]
            assert replay['posted'] and not u.reg_read(PM),(step,event,role)
            # Only the native split-read interval can give bit3 priority when
            # both bits arrive together: first bit0 snapshot has already occurred.
            split=replay['posted_pc'] in (0x08055d40,0x08055d44,0x08055d7a)
            expected=BIT3 if event==8 or (event==9 and split) else BIT0
            assert reached==expected,(step,event,hex(replay['posted_pc']),hex(reached),hex(expected))
            if event==9:
                both['bit0_first' if reached==BIT0 else 'bit3_first_native_split']+=1
            assert get(u,FLAGS,1)&event==event
            sent['bit0' if reached==BIT0 else 'bit3']+=1
    return dict(instruction_boundaries=samples,injections=3*samples,
                service_entries=dict(sent),simultaneous_priority=dict(both),entry_pc=hex(path[0]),
                to_first_park_instructions=len(path),full_gate_mmio_reads=dict(normal['reads']))


def ready_poll_phase(image):
    _,mounted_poll=mounted_sites(image)
    head=mounted_poll or BUSY
    def ready_cpu():
        u=prepare(image,0,mounted=True,mixed=True,ready=1)
        ORIGINAL_SEGMENT(u,BOOT,head)
        return u
    u=ready_cpu()
    pcs=[]
    def one_iteration(_u,pc,size,data):
        if pcs and pc==head:
            u.emu_stop()
            return
        pcs.append(pc)
    u.hook_add(UC_HOOK_CODE,one_iteration)
    u.ctl_flush_tb()
    u.emu_start(head|1,RET,count=64)
    assert u.reg_read(PC)==head and 1<len(pcs)<32
    delays={1:[],8:[],9:[]}
    for step in range(len(pcs)):
        for event in delays:
            u=ready_cpu()
            replay=reentry(u,head,inject_step=step,event=event)
            assert replay['posted'] and replay['pcs'][-1]==(BIT3 if event==8 else BIT0)
            assert not u.reg_read(PM) and get(u,FLAGS,1)&event==event
            delays[event].append(len(replay['pcs'])-step)
    return dict(poll_loop_instruction_boundaries=len(pcs),injections=len(pcs)*3,
                instruction_hooks_from_post_to_native_handler=delays)


def measurements(image):
    scenarios={}
    profiles=[('on_camera_detached',0,False,0,2),('sender_detached',3,False,0,2),
              ('sender_mounted',3,True,0,2),('receiver_detached',4,False,0,2),
              ('receiver_mounted',4,True,0,2)]
    for brand,label in ((2,'Nikon'),(3,'Sony'),(6,'unknown_to_guard')):
        for ready in (0,1):
            profiles.append((f'on_camera_mounted_{label}_'+('ready' if ready else 'recycling'),0,True,ready,brand))
    for key,role,mounted,ready,brand in profiles:
        scenarios[key]={}
        for profile in ('TIM4','TIM4_TIM6'):
            stats=measure(image,role,mounted,profile=='TIM4_TIM6',ready=ready,brand=brand)
            assert stats['tim4_interrupts']==40 and stats['tim6_interrupts']==(200 if profile=='TIM4_TIM6' else 0)
            assert stats['memory_accesses']['dispatcher']['mmio_writes']==0
            scenarios[key][profile]=stats
    for role,mounted in ((3,False),(0,True)):
        key='sender_clock_mismatch' if role==3 else 'mounted_clock_mismatch'
        row=measure(image,role,mounted,True,clock_mismatch=True)
        assert row['wfi_entries']==row['wfe_entries']==0 and row['busy_loop_flag_reads']>0
        scenarios[key]={'TIM4_TIM6':row}
    return scenarios


def main():
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    bins={}
    for name,folder,pin in (('performance','it32-performance',idle.PARENT_PIN),
                            ('previous','it32-shallow-idle',PREVIOUS),('candidate',HERE.name,None)):
        path=args.stages/folder/'candidate'/NAME
        blob=path.read_bytes()
        actual=sha256(blob).hexdigest()
        assert actual==(pin or path.with_name('SHA256SUMS.txt').read_text().split()[0])
        bins[name]=dict(sha256=actual,calendars=measurements(blob),ready_poll_phases=ready_poll_phase(blob))
        if name!='performance':
            bins[name]['sender_after_no_work_irq_drift']=drift(blob)
        if name=='candidate':
            bins[name]['task_races']={}
            for role,mounted,hot in ((3,False,False),(3,False,True),(0,True,False),(0,True,True)):
                key=f'role_{role}_{"mounted" if mounted else "detached"}_{"hot" if hot else "cold"}'
                bins[name]['task_races'][key]=sweep(blob,role,mounted,hot)
    for scene,profiles in bins['candidate']['calendars'].items():
        for calendar in profiles:
            rows=[d['calendars'][scene][calendar] for d in bins.values()]
            for key in ('elapsed_quanta','tim4_interrupts','tim6_interrupts','task_service_order'):
                assert rows[0][key]==rows[1][key]==rows[2][key]
            if 'clock_mismatch' in scene:
                assert all(row['wfi_entries']==0 for row in rows)
                continue
            if scene.startswith('sender'):
                assert all(row['busy_loop_flag_reads']==0 for row in rows)
                assert rows[2]['dispatch_instructions']<rows[1]['dispatch_instructions']
            elif scene.startswith(('on_camera_mounted_Nikon','on_camera_mounted_Sony')):
                assert rows[0]['wfi_entries']==rows[1]['wfi_entries']==0
                assert rows[0]['wfe_entries']==rows[1]['wfe_entries']==0
                assert rows[2]['busy_loop_flag_reads']==0
                if scene.endswith('_ready'):
                    assert rows[2]['mounted_poll_flag_reads']>0 and rows[2]['waiting_quanta']==0
                else:
                    assert rows[2]['wfe_parks']>0 and rows[2]['wfe_consumed_stale_event']>0
            elif 'unknown_to_guard' in scene:
                assert all(row['wfe_entries']==0 and row['busy_loop_flag_reads']>0 for row in rows)
            assert rows[1]['irq30_instructions']==rows[2]['irq30_instructions']
    report=dict(method=dict(
        calendar='Same 331,776 instruction-equivalent quanta per scenario, 40 real IRQ30s, optional 200 phase-shifted IRQ54s. Stationary encoder high/high. Peripherals run actual firmware ISRs. Each native foreground task has its flag cleared, then its body is replaced by equivalent scratch-register clobbers on all three BINs.',
        measurements='MMIO counts include CPU accesses to peripheral, bit-band and Cortex system space, split between dispatcher and each IRQ. Flag reads count every CPU read of the scheduler byte. Busy-loop reads count visits to 0808D222. WFI parks until the scheduled IRQ. WFE tracks a one-bit event register: any exception return sets it, and WFE consumes it without parking if already set. For a mounted fixture, native initial IRQ40 has left an event pending. Native ready and not-ready paths are measured separately.',
        hardware='Native clocks, TIM4, optional TIM6+DAC, SPI2/EXTI13 and radio line8 configured as in the shallow-idle bench. For mounted profiles the X5 is pre-identified (state=3), PC13 sampled high by the full native detector to establish attached=1, then IRQ40 raises software NSS. Remaining line levels and LPEN clocks are modeled. No direct battery, wire-timing, current, or cycle measurements.',
        drift='After first WFI, execute unmask and a complete no-work IRQ54. Mutate one guard input (or role/its matching hazard) before exception return. Continue from the actual continuation PC. Masked/SCR rejection may loop through dispatcher; capped at 1200 instructions.',
        races='Post 01, 08 and 09 before every instruction of a clean cold or post-IRQ path and immediately following WFI. Delayed IRQs post flags after unmask, including a no-work wake for post-wait instruction boundaries and exception-return latching for mounted WFE. Assert both branch and surviving pending flags.'),
        event_register_reference='https://support.arm.com/documentation/ka001269/latest/',images=bins)
    out=args.output
    out.write_text(json.dumps(report,indent=2)+'\n')
    for name,record in bins.items():
        print(name,record['sha256'])
        for k in ('sender_detached','on_camera_mounted_Nikon_recycling','on_camera_mounted_Nikon_ready'):
            r=record['calendars'][k]['TIM4_TIM6']
            print(k,'dispatch',r['dispatch_instructions'],'IRQ54',r['irq54_instructions'],
                  'polls',r['busy_loop_flag_reads'],'reads',r['memory_accesses']['dispatcher']['mmio_reads'],
                  'WFI',r['wfi_releases'],'WFE',r['wfe_releases'],'poll loop',r['mounted_poll_flag_reads'])
    print('Race cases',sum(r['injections'] for r in bins['candidate']['task_races'].values()))


if __name__=='__main__':
    main()

"""Run sealed iT32 dispatch code and its real TIM4 vector on a common event calendar."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC, UC_ARM_REG_SP as SP,
                               UC_ARM_REG_PRIMASK as PM, UC_ARM_REG_BASEPRI as BP, UC_ARM_REG_FAULTMASK as FM)

APP, BOOT, REDISPATCH, RET = 0x0800c000, 0x08055d3a, 0x08055d3e, 0x080ffe00
FLAGS, ROLE = 0x2000009c, 0x20000828
BIT0, BIT3 = 0x08055d46, 0x08055d82
AFTER_CLEAR = {0x08055d4e: 1, 0x08055d8a: 8}
SHALLOW, BUSY = 0x0808d216, 0x0808d222
RCC, TIM4, NVIC, SCR = 0x40023830, 0x40000800, 0xe000e100, 0xe000ed10
GPIOC, EXTI, EXTICR3 = 0x40020800, 0x40013c00, 0x40013810
SPI2, TIM6 = 0x40003800, 0x40001000
PARENT_PIN = 'b72f78b7ed6441486b3202fb4c1141e16cba399531db930211b8c0974bfe192e'
NAME = 'iT32_V1.18.bin'
PERIOD, TICKS = 8192, 40


def put(u, addr, val, size=4):
    u.mem_write(addr, val.to_bytes(size, 'little'))


def get(u, addr, size=4):
    return int.from_bytes(u.mem_read(addr, size), 'little')


def chip(image):
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for addr, size in ((0x08000000,0x100000), (0x10000000,0x10000), (0x20000000,0x20000),
                       (0x40000000,0x30000), (0x42000000,0x500000), (0xe000e000,0x2000)):
        u.mem_map(addr,size)
    u.mem_write(APP,image)
    u.reg_write(SP,0x2001e000)
    # NVIC ISER is write-one-to-set; represent the underlying enable latch.
    latch = [0,0,0]
    def iser_write(_u,_kind,addr,_size,value,_data):
        latch[(addr-NVIC)//4] |= value
    def iser_read(_u,_kind,addr,size,_value,_data):
        put(u,addr,latch[(addr-NVIC)//4],size)
    u.hook_add(UC_HOOK_MEM_WRITE,iser_write,begin=NVIC,end=NVIC+11)
    u.hook_add(UC_HOOK_MEM_READ,iser_read,begin=NVIC,end=NVIC+11)
    # EXTI_PR is write-one-to-clear and TIM4_SR is write-zero-to-clear.
    # Native init clears line 8; the event calendar only raises TIM4.UIF.
    u.bench_exti_pending=0
    def exti_ack(_u,_k,_a,_n,value,_d):
        u.bench_exti_pending &= ~value
    u.hook_add(UC_HOOK_MEM_WRITE,exti_ack,begin=EXTI+20,end=EXTI+23)
    u.hook_add(UC_HOOK_MEM_READ,lambda _u,k,a,n,v,d: put(u,a,u.bench_exti_pending,n),begin=EXTI+20,end=EXTI+23)
    for timer in (TIM4,TIM6):
        u.hook_add(UC_HOOK_MEM_READ,lambda _u,k,a,n,v,d: put(u,a,get(u,a,n)&1,n),begin=timer+16,end=timer+19)
    return u,latch


def segment(u, start, end):
    u.emu_start(start|1,end,count=12000)
    assert u.reg_read(PC)==end, (hex(start),hex(u.reg_read(PC)),hex(end))


def native_setup(image, clock='startup', edge='falling'):
    u,latch = chip(image)
    # Actual startup clocks for GPIOA-H, DMA2, SYSCFG and PWR.
    u.reg_write(LR,RET|1)
    segment(u,0x0801a3b4,RET)
    segment(u,0x08055ab8,0x08055ac4)
    callers = {'startup':(0x08055afc,0x08055b06), 'bright':(0x0803ba1e,0x0803ba28),
               'dark':(0x0803d90a,0x0803d914)}
    segment(u,*callers[clock])
    assert get(u,0x200017f8)==TIM4
    assert [get(u,TIM4+n) for n in (0,8,12,40,44)] == [0x81,0,1,55 if clock=='dark' else 83,999]
    assert get(u,RCC+16)&4 and latch[0]&1<<30
    u.reg_write(LR,RET|1)
    segment(u,0x08018824 if edge=='rising' else 0x08018874,RET)
    assert get(u,GPIOC)>>16&3==0 and get(u,GPIOC+12)>>16&3==1
    assert get(u,EXTICR3)&15==2 and get(u,EXTI)&256 and latch[0]&1<<23
    assert [bool(get(u,EXTI+n)&256) for n in (8,12)] == [edge=='rising',edge=='falling']
    u.reg_write(LR,RET|1)
    segment(u,0x0803e590,RET)
    assert get(u,SPI2)&0x40 and get(u,SPI2+4)&0x40 and latch[1]&16
    assert get(u,RCC)==0x004000ff and get(u,RCC+16)==0x10004004 and get(u,RCC+20)==0x4000
    return u,latch


def prepared(image,role,*,edge='falling',edits=(),mask=None,mixed=False,optical_off=False):
    u,latch = native_setup(image,edge=edge)
    if mixed:
        u.reg_write(LR,RET|1)
        segment(u,0x0801f60c,RET)  # IRQ54 also services the native DAC handle.
        put(u,0x2000007d,3,1)  # Stationary high-high encoder history.
        segment(u,0x0803ba28,0x0803ba30)  # Native bright-clock TIM6 setup.
        assert get(u,TIM6+44)==199 and get(u,TIM6+40)==83 and latch[1]&(1<<22)
    if optical_off:
        # Native close path, also used after a manual S1/S2 -> OFF transition.
        u.reg_write(LR,RET|1)
        segment(u,0x08057a60,RET)
    # Dormant peripheral envelope, conditional on the modeled sleep-clock values.
    # Preserve native TIM4/EXTI registers; explicitly distinguish the remaining
    # role-specific input/clock assumptions from native register programming.
    for addr,val in ((RCC+32,0x7e6791ff),(RCC+48,get(u,RCC+16)),(RCC+52,get(u,RCC+20)),
                     (GPIOC+16,0x3280|(256 if edge=='falling' else 0)),
                     (SPI2+8,2)):
        put(u,addr,val)
    put(u,ROLE,role,1)
    for addr,value,size in edits:
        if addr==EXTI+20:
            u.bench_exti_pending=value
        if NVIC <= addr < NVIC+12:
            latch[(addr-NVIC)//4] = value
        put(u,addr,value,size)
    if mask:
        u.reg_write(*mask)
    return u


def calendar(image,role,**profile):
    """One synthetic time quantum per instruction; interrupts have the same fixed deadlines in both BINs."""
    u=prepared(image,role,**profile)
    now=0
    mixed=profile.get('mixed',False)
    # Five IRQ54s between IRQ30 updates. The first is offset by half an
    # interval so IRQ30 and IRQ54 never arrive at the same time.
    period=PERIOD
    ticks=[(n*period,30) for n in range(1,TICKS+1)]
    if mixed:
        ticks+= [(n*period+(2*j+1)*period//10,54) for n in range(TICKS) for j in range(5)]
    ticks.sort()
    event_index=0
    deadline=TICKS*period+period//2
    pending=None
    in_irq=None
    due_at=0
    latencies=[]
    pause=None
    counts=Counter()
    service=[]
    def monitor(_u,pc,_size,_data):
        nonlocal now,event_index,pending,pause,due_at
        if now==deadline:
            pause='end'
            u.emu_stop()
            return
        if event_index<len(ticks) and now==ticks[event_index][0]:
            assert pending is None and in_irq is None
            pending=ticks[event_index][1]
            due_at=now
            put(u,(TIM4 if pending==30 else TIM6)+16,1)
            event_index+=1
        if not in_irq and pending and not u.reg_read(PM):
            pause='deliver'
            u.emu_stop()
            return
        if not in_irq and pc in AFTER_CLEAR:
            event=AFTER_CLEAR[pc]
            assert not get(u,FLAGS,1)&event and not u.reg_read(PM)
            service.append(event)
            # Isolate dispatch overhead. Each unmodified native read/clear has
            # executed. The foreground task body has the same zero cost on A/B.
            u.reg_write(PC,REDISPATCH|1)
            return
        now+=1
        if in_irq:
            counts['irq_instructions']+=1
            counts[f'irq{in_irq}_instructions']+=1
            return
        counts['dispatch_instructions']+=1
        if pc==BUSY:
            counts['busy_loop_flag_reads']+=1
        if pc==SHALLOW:
            assert u.reg_read(PM)==1 and not (get(u,SCR)&6) and not (get(u,FLAGS,1)&9)
            counts['wfi_entries']+=1
            if not pending:
                next_event=ticks[event_index][0] if event_index<len(ticks) else deadline
                assert now<=next_event
                counts['waiting_quanta']+=next_event-now
                now=next_event
            if now<deadline:
                counts['wfi_releases']+=1
            u.reg_write(PC,pc+2|1)
    u.hook_add(UC_HOOK_CODE,monitor)
    pc=BOOT
    while now<deadline:
        pause=None
        u.emu_start(pc|1,RET,count=deadline+100)
        if pause=='end':
            break
        assert pause=='deliver'
        in_irq=pending
        latencies.append(now-due_at)
        pending=None
        ctx=u.context_save()
        vector=unpack_from('<I',image,(16+in_irq)*4)[0]
        u.reg_write(LR,RET|1)
        segment(u,vector,RET)
        counts['tim4_interrupts' if in_irq==30 else 'tim6_interrupts']+=1
        in_irq=None
        u.context_restore(ctx)
        pc=u.reg_read(PC)
    expected=[]
    for n in range(1,TICKS+1):
        if n%5==0:
            expected.append(1)
        if n%20==0:
            expected.append(8)
    assert service==expected and counts['tim4_interrupts']==TICKS and not get(u,FLAGS,1)&9
    assert counts['tim6_interrupts']==(TICKS*5 if mixed else 0)
    assert counts['irq_instructions']+counts['dispatch_instructions']+counts['waiting_quanta']==deadline
    keys=('dispatch_instructions','irq_instructions','irq30_instructions','irq54_instructions',
          'busy_loop_flag_reads','tim4_interrupts','tim6_interrupts','wfi_entries',
          'wfi_releases','waiting_quanta')
    return {**{k:counts[k] for k in keys},'elapsed_quanta':now,'max_irq_dispatch_delay_quanta':max(latencies),'task_service_order':service}


def probe(image, role, *, inject=None, flags=0, **profile):
    u=prepared(image,role,**profile)
    put(u,FLAGS,flags,1)
    trace=[]
    waits=0
    injected=pending=False
    def monitor(_u,pc,_size,_data):
        nonlocal waits,injected,pending
        trace.append(pc)
        if inject is not None and not injected and pc==inject[0]:
            pending=injected=True
        if pending and not u.reg_read(PM):
            put(u,FLAGS,get(u,FLAGS,1)|inject[1],1)
            pending=False
        if pc in (BIT0,BIT3):
            u.emu_stop()
        elif pc==SHALLOW:
            assert u.reg_read(PM) and not get(u,SCR)&6 and not get(u,FLAGS,1)&9
            waits+=1
            # For post-WFI points, a modeled no-work IRQ released the WFI first.
            if pending or (inject and not injected):
                u.reg_write(PC,pc+2|1)
            else:
                u.emu_stop()
        elif pc==BUSY and not inject:
            u.emu_stop()
    u.hook_add(UC_HOOK_CODE,monitor)
    u.emu_start(BOOT|1,RET,count=500)
    return trace,waits,u.reg_read(PM),injected


def races(image,role):
    path,waits,mask,_=probe(image,role)
    assert waits==1 and mask==1
    points=list(dict.fromkeys([*path,SHALLOW+2,SHALLOW+4]))
    mask_indices=[i for i,pc in enumerate(path) if image[pc-APP:pc-APP+2]==b'\x72\xb6']
    assert len(mask_indices)==1
    # Count executed instructions strictly between CPSID and WFI, including DSB.
    # This upper-bounds instruction count with deferred IRQ handler entry, not cycles.
    protected=len(path)-mask_indices[0]-2
    results=Counter()
    for pc in points:
        for event,expected in ((1,BIT0),(8,BIT3),(9,BIT0)):
            pcs,_,mask,injected=probe(image,role,inject=(pc,event))
            # Posting work after the native bit0 snapshot sometimes selects bit3
            # first. Both paths must preserve a work bit until its own dispatch.
            if event==9 and pc in (0x08055d40,0x08055d44,0x08055d7a):
                expected=BIT3
            assert injected and mask==0 and pcs[-1]==expected,(role,hex(pc),event,[hex(x) for x in pcs[-5:]])
            results['bit0' if pcs[-1]==BIT0 else 'bit3']+=1
    for flags,address in ((1,BIT0),(8,BIT3),(9,BIT0)):
        pcs,waits,mask,_=probe(image,role,flags=flags)
        assert not waits and not mask and pcs[-1]==address
    return dict(instruction_boundaries=len(points),injections=len(points)*3,pre_wfi_masked_instructions=protected,
                preexisting_flag_cases=3,dispatches=dict(results))


def gate_matrix(image,candidate):
    both_irqs=(1<<30)|(1<<23)
    gates={
        'native_cold_exti2_enabled_listener_off': ([],True,True),
        'all_historical_clock_bits_match': ([(RCC+32,0x004000ff,4)],True,True),
        'AHB1_run_bit20_without_sleep_bit20': ([(RCC,0x005000ff,4)],False,False),
        'same_AHB1_bit20_in_ENR_and_LPENR': ([(RCC,0x005000ff,4),(RCC+32,0x7e7791ff,4)],True,True),
        'AHB1_DMA2_sleep_gated': ([(RCC+32,0x7e2791ff,4)],False,False),
        'APB1_SPI2_sleep_gated': ([(RCC+48,0x10000004,4)],False,False),
        'APB2_SYSCFG_sleep_gated': ([(RCC+52,0,4)],False,False),
        'TIM4_run_clock_disabled': ([(RCC+16,0x10004000,4)],False,False),
        'TIM4_CEN_clear': ([(TIM4,0x80,4)],False,False),
        'TIM4_UIE_clear': ([(TIM4+12,0,4)],False,False),
        'TIM4_NVIC30_disabled': ([(NVIC,both_irqs&~(1<<30),4)],False,False),
        'TIM4_UDIS': ([(TIM4,0x83,4)],True,False),
        'TIM4_OPM': ([(TIM4,0x89,4)],True,False),
        'TIM4_ARR_zero': ([(TIM4+44,0,4)],True,False),
        'TIM4_ARR_low_16_zero': ([(TIM4+44,0x10000,4)],True,False),
        'TIM4_ARR_one': ([(TIM4+44,1,4)],True,True),
        'TIM4_external_clock_ECE': ([(TIM4+8,0x4000,4)],True,False),
        'SCR_SLEEPDEEP': ([(SCR,4,4)],False,False),
        'SCR_SLEEPONEXIT': ([(SCR,2,4)],False,False),
        **{f'TIM4_SMS_{s}': ([(TIM4+8,s,4)],True,False) for s in range(1,8)}
    }
    results={}
    for role in (0,3,4):
        rows={}
        for name,(edits,old_ok,new_ok) in gates.items():
            _,waits,_,_=probe(image,role,edits=edits)
            assert bool(waits)==(new_ok if candidate else old_ok and role==3),(role,name,waits)
            rows[name]=bool(waits)
        for name,mask in (('PRIMASK',(PM,1)),('BASEPRI',(BP,0x80)),('FAULTMASK',(FM,1))):
            _,waits,pm,_=probe(image,role,mask=mask)
            assert not waits and pm==(mask[0]==PM)
            rows[name]=False
        results[role]=rows
    if candidate:
        for role in (1,2,5,255):
            assert not probe(image,role)[1]
    return results


def native_profiles(image):
    evidence={}
    for clock in ('startup','bright','dark'):
        u,latch=native_setup(image,clock=clock)
        evidence[clock]=dict(PSC=get(u,TIM4+40),ARR=get(u,TIM4+44),CR1=get(u,TIM4),
            SMCR=get(u,TIM4+8),DIER=get(u,TIM4+12),NVIC30=bool(latch[0]&(1<<30)))
    u,latch=native_setup(image)
    evidence['live_clocks_executed_from_zero']={k:hex(get(u,RCC+offset)) for k,offset in
        (('AHB1',0),('AHB2',4),('AHB3',8),('APB1',16),('APB2',20))}
    evidence['native_shoe_setup']=dict(SPI2_CR1=hex(get(u,SPI2)),SPI2_CR2=hex(get(u,SPI2+4)),
        EXTI_IMR=hex(get(u,EXTI)),EXTI_RTSR=hex(get(u,EXTI+8)),EXTI_FTSR=hex(get(u,EXTI+12)),
        EXTICR4=hex(get(u,EXTICR3+4)),NVIC36=bool(latch[1]&16),NVIC40=bool(latch[1]&256))
    evidence['native_optical_init_line2_unmasked_software_idle']=bool(get(u,EXTI)&4 and not get(u,0x20000b9c,1))
    assert evidence['native_optical_init_line2_unmasked_software_idle']
    evidence['rf_edge']={}
    for edge in ('rising','falling'):
        u,latch=native_setup(image,edge=edge)
        evidence['rf_edge'][edge]=dict(line8_imr=bool(get(u,EXTI)&256),line8_rtsr=bool(get(u,EXTI+8)&256),
            line8_ftsr=bool(get(u,EXTI+12)&256),EXTICR3_line8=get(u,EXTICR3)&15,NVIC23=bool(latch[0]&1<<23))
    return evidence


def run(path,candidate):
    image=path.read_bytes()
    digest=sha256(image).hexdigest()
    if candidate:
        assert path.with_name('SHA256SUMS.txt').read_text().split()==[digest,path.name]
    else:
        assert digest==PARENT_PIN
    result=dict(sha256=digest,native=native_profiles(image),calendar={},task_flag_races={},
                gate_matrix=gate_matrix(image,candidate))
    for role in (0,3,4):
        result['calendar'][role]={}
        for name,profile in (('TIM4_only',{}),('TIM4_and_TIM6',{'mixed':True}),
                             ('native_optical_off',{'optical_off':True}),
                             ('AHB1_bit20_mismatch',{'edits':[(RCC,0x005000ff,4)]})):
            row=calendar(image,role,**profile)
            should_sleep=name!='AHB1_bit20_mismatch' and (role==3 or candidate)
            assert bool(row['wfi_entries'])==should_sleep and bool(row['busy_loop_flag_reads'])!=should_sleep
            assert row['wfi_releases']==(row['tim4_interrupts']+row['tim6_interrupts'] if should_sleep else 0)
            result['calendar'][role][name]=row
        if candidate or role==3:
            result['task_flag_races'][role]=races(image,role)
    return result


def main():
    if not __debug__:
        raise SystemExit('Run without -O; assertions verify the replay.')
    old=run(ROOT/'it32-performance/candidate'/NAME,False)
    new=run(HERE/'candidate'/NAME,True)
    assert old['native']==new['native']
    for role in (0,3,4):
        for profile,left in old['calendar'][role].items():
            right=new['calendar'][role][profile]
            assert tuple(left[k] for k in ('irq30_instructions','irq54_instructions','task_service_order'))==tuple(
                right[k] for k in ('irq30_instructions','irq54_instructions','task_service_order'))
    report=dict(method=dict(
        engine='Unicorn M-class Thumb; actual sealed dispatcher and complete native TIM4/IRQ30 and TIM6/IRQ54 handlers.',
        model='Each hooked instruction consumes one virtual quantum. WFI parks until the next enabled modeled IRQ. No CPU cycle, wall time, current, energy or physical residency measurements.',
        calendar=f'{TICKS} IRQ30 updates {PERIOD} quanta apart. Mixed run adds five evenly spaced IRQ54 per period, at floor((2*j+1)*period/10) for j=0..4. Both scenarios end half a period after final IRQ30. No arrivals during active ISRs; pending PRIMASK delivery is modeled.',
        service='Native task-bit snapshots, branch selection and clears run. Each foreground service body is excluded in both images. No tail-chaining, preemption, exception-stack or clock startup latency is charged. Encoder input stays high/high.',
        hardware='Native startup clock slices at 0801A3B4 and 08055AB8..08055AC4, SPI2/select setup at 0803E590, PC8 at 08018824/08018874, and native TIM4/6 caller argument sequences. Other clock/reset gates and input levels are modeled. Bright and dark timer setups are exercised. No board or DBGMCU_IDCODE captured.',
        clocks='AHB1LPENR=7E6791FF, APB1/2 LPENRs cover the exercised native run enables. Additional profile overlays AHB1ENR bit20 while its LPENR counterpart stays clear. State after these native slices from zero is not a full silicon-reset/run snapshot.',
        races='For every dynamic instruction boundary of a clean gate and the post-WFI CPSIE/ISB, inject abstract IRQ work flags 01, 08 and 09. The delayed-posting interrupt is pending under PRIMASK. An unrelated wake supplies post-WFI instruction points. Separate calendars execute full original vectors.'),
        baseline=old,candidate=new)
    output=HERE/'idle-results.json'
    output.write_text(json.dumps(report,indent=2)+'\n')
    for role,rows in new['calendar'].items():
        for profile,data in rows.items():
            print(role,profile,'dispatch',old['calendar'][role][profile]['dispatch_instructions'],'->',
                  data['dispatch_instructions'],'IRQ',data['irq_instructions'],'releases',data['wfi_releases'])
    print('SHA',new['sha256'],'race replays',sum(r['injections'] for r in new['task_flag_races'].values()))


if __name__=='__main__':
    main()

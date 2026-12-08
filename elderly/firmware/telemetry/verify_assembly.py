"""Audit linked RAM, untouched functions, bounded reads and added EA-off time."""
from pathlib import Path
import hashlib
import json
import re

from build import ROOT, WORK, STEM, linked_movx, addresses
from generate import derive

UNCHANGED = ['now','delay_counts','lcd_put','lcd_init','line_send','dec3',
             'adc_send','one_wait_500','one_reset','one_read_bit','one_write','temp_step',
             'control_init','control_stop','control_allowed','control_start','control_ack',
             'two','setting_get','keys','clock_second']


def functions(asm):
    result = {}
    matches=list(re.finditer(r'^;\s*function (\w+)\s*$',asm,re.M))
    for i,m in enumerate(matches):
        body=asm[m.end():matches[i+1].start() if i+1<len(matches) else len(asm)]
        body=body[body.index('_'+m[1]+':'):]
        body=body.split('\n\t.area')[0]
        code=[]
        for line in body.splitlines():
            line=line.split(';')[0].strip()
            if not line or '=' in line: continue
            line=re.sub(r'_(\d+)_(\d+)(?=\W|$)','_N_N',line)
            code.append(re.sub(r'\s+',' ',line))
        result[m[1]]=code
    return result


def memory_audit(rst,mapping):
    reserved=set(range(11,32));actual={};area='';pending=''
    allocations=[]
    for line in rst.splitlines():
        m=re.search(r'\.area\s+(\w+)',line)
        if m: area=m[1]
        m=re.match(r'\s*([0-9A-F]{6})\s+\d+\s+(\w+):',line)
        if m: pending=m[2]
        m=re.match(r'\s*([0-9A-F]{6})\s+\d+\s+(?:\w+:\s*)?\.ds\s+(\d+)',line)
        if m and area in ('REG_BANK_0','REG_BANK_1','REG_BANK_2','REG_BANK_3','DSEG','OSEG','ISEG'):
            start=int(m[1],16);size=int(m[2]);cells=set(range(start,start+size))
            assert not (cells&reserved),(area,pending,start,size)
            allocations.append({'area':area,'name':pending,'start':start,'size':size})
            actual.setdefault(area,set()).update(cells)
    assert re.search(r'_tm_state\s*=\s*0x000b',rst)
    for bank in (1,2,3): assert re.search(r'C:\s+00000000\s+l_REG_BANK_'+str(bank)+r'\b',mapping)
    assert actual['REG_BANK_0']==set(range(8))
    assert actual['OSEG'] and min(actual['OSEG'])==8 and max(actual['OSEG'])<11
    assert min(actual['DSEG'])>=0x21 and max(actual['DSEG'])<128
    assert len(actual['ISEG'])==78 and min(actual['ISEG'])>max(actual['DSEG'])
    assert re.search(r'C:\s+00000020\s+s_BSEG_BYTES\b',mapping)
    assert re.search(r'C:\s+00000001\s+l_BSEG_BYTES\b',mapping)
    assert not any('REG_BANK_'+str(i) in actual and actual['REG_BANK_'+str(i)] for i in (1,2,3))
    return {'reserved_state_start':'0x0b','reserved_state_end':'0x1f','reserved_state_bytes':21,
            'register_bank_bytes':len(actual['REG_BANK_0']),'overlay_bytes':len(actual['OSEG']),
            'allocated_data_bytes':len(actual['DSEG']),'idata_bytes':len(actual['ISEG']),
            'bit_ram_bytes':1,'allocations':allocations}


def ea_cycles(rst,function):
    start=re.search(r'^\s*[0-9A-F]{6}\s+\d+ _'+function+r':$',rst,re.M).end()
    end=re.search(r'^\s*[0-9A-F]{6}\s+\d+ _\w+:$',rst[start:],re.M)
    body=rst[start:start+end.start()] if end else rst[start:]
    groups=[];current=None
    for line in body.splitlines():
        m=re.search(r'\[(\d+)\]\s+\d+\s+(.+)',line)
        if not m: continue
        ins=m[2].strip()
        if re.match(r'clr\s+_EA$',ins): current=[]
        if current is not None:
            current.append((int(m[1]),ins))
            if re.match(r'setb\s+_EA$',ins):
                assert not any(re.match(r'(lcall|acall|sjmp|ljmp)\b',x) for _,x in current)
                groups.append({'machine_cycles_upper':sum(c for c,_ in current)//12,
                               'instructions':len(current),'body':[x for _,x in current]});current=None
    return groups


def stack_inspection(funcs):
    # Compiler-generated pushes are inspected per source function. Branches
    # here have balanced caller-save blocks; report this limited reasoning,
    # not a proof of all linked library paths or interrupt scheduling.
    local={};calls={}
    for name,code in funcs.items():
        depth=peak=0;sites=[]
        for ins in code:
            if ins.startswith('push '): depth+=1;peak=max(peak,depth)
            elif ins.startswith('pop '): depth-=1
            elif ins.startswith('lcall '): sites.append((depth,ins.split()[-1].lstrip('_')))
        local[name]=peak;calls[name]=sites
    def walk(name,path):
        if name in path: return (0,path+[name,'RECURSION'])
        best=(local.get(name,0),path+[name])
        for depth,callee in calls.get(name,[]):
            cost,chain=walk(callee,path+[name])
            candidate=depth+2+cost
            if candidate>best[0]:best=(candidate,chain)
        return best
    count,path=walk('main',[])
    return {'inspected_foreground_call_save_bytes':count,'inspected_path':path,
            'startup_return_bytes':2,'timer2_hardware_and_saved_bytes':2+local.get('timer2_isr',0),
            'scope':'Source-module call-save inspection; linked library internals and all CFG paths not formally bounded. Machine-code stress is additional evidence.'}


def adc_critical_change(before,after):
    def window(code):
        return code[code.index('clr _EA'):code.index('setb _EA')+1]
    old,new=window(before),window(after)
    # Only compiler caller-save pushes/pops may disappear. Every clock, data,
    # CS, call, branch and argument in the ADC critical section must remain
    # identical after the compiler's consistent register renaming.
    rename={0:3,1:4,2:5,3:6,4:7}
    def canonical(code,original):
        result=[]
        for ins in code:
            if ins.startswith(('push ','pop ')):continue
            if original:
                ins=re.sub(r'\b(ar|r)([0-7])\b',lambda m:m[1]+str(rename.get(int(m[2]),int(m[2]))),ins)
            result.append(ins)
        return result
    assert canonical(old,True)==canonical(new,False),'ADC critical logic changed beyond register-save optimization'
    def saves(code):
        weight=1;count=0
        for ins in code:
            if ins=='00107$:':weight=8
            if ins=='00109$:':weight=7
            if ins.startswith(('push ','pop ')):count+=weight
            if ins in ('jc 00107$','jc 00109$'):weight=1
        return count
    delta=(saves(new)-saves(old))*2
    assert delta<=0
    return {'machine_cycle_change':delta,'non_save_critical_instructions_identical_after_register_renaming':True,
            'reason':'3-byte generic result pointer becomes 1-byte internal-RAM pointer; fewer caller-save registers, unchanged ADC delays/edges/order.'}


def internal_startup_audit(directory,rst,mapping):
    memory=addresses(directory/(STEM+'.ihx'))
    def sym(name):return int(re.search(r'C:\s+([0-9A-F]{8})\s+'+re.escape(name)+r'\s',mapping)[1],16)
    clear=sym('__mcs51_genRAMCLEAR');startup=sym('__sdcc_gsinit_startup')
    assert bytes(memory[clear+i] for i in range(6))==bytes.fromhex('e4 78 ff f6 d8 fd')
    assert bytes(memory[startup+i] for i in range(3))==bytes.fromhex('75 81 bd')
    assert '[ crtclear.rel ]' in mapping and '[ crtstart.rel ]' in mapping
    assert '[ crtxinit.rel ]' not in mapping and '[ crtxclear.rel ]' not in mapping
    return {'standard_crtclear_bytes':'e4 78 ff f6 d8 fd','standard_startup_stack_bytes':'75 81 bd',
            'no_new_startup_instructions':True,'xram_init_and_clear_modules_linked':False}


def main():
    derive();results=[]
    for tag,freq in [('11M0592',11059200),('12MHz',12000000)]:
        directory=WORK/('telemetry_'+tag);baseline=WORK/('baseline_'+tag)
        asm=(directory/(STEM+'.asm')).read_text();rst=(directory/(STEM+'.rst')).read_text()
        baseasm=(baseline/'planter_elderly_v10.asm').read_text();baserst=(baseline/'planter_elderly_v10.rst').read_text()
        f=functions(asm);b=functions(baseasm)
        for name in UNCHANGED: assert f[name]==b[name],name
        assert not re.search(r'\b(lcall|acall)\b','\n'.join(f['timer2_isr']))
        assert not re.search(r'^\s*movx\b',asm,re.M|re.I)
        assert not linked_movx(directory,STEM),'linked runtime contains MOVX (translation-unit scan is insufficient)'
        for name in ('tm_capture','tm_event'):
            code='\n'.join(f[name]);assert not re.search(r'\b(clr|setb) _EA',code)
            assert '#0x02' in code
            assert re.search(r'mov [^,]+,\(_tm_state \+ 0x0006\)',code)
        current=ea_cycles(rst,'outputs_apply');old=ea_cycles(baserst,'outputs_apply')
        assert len(current)==len(old)==2
        delta=[a['machine_cycles_upper']-b['machine_cycles_upper'] for a,b in zip(current,old)]
        microseconds=[v*12/freq*1e6 for v in delta]
        assert max(microseconds)<100
        entry={'tag':tag,'unchanged_functions':UNCHANGED,'isr_new_calls':0,
               'ihx_sha256':hashlib.sha256((directory/(STEM+'.ihx')).read_bytes()).hexdigest(),
               'memory':memory_audit(rst,(directory/(STEM+'.map')).read_text()),
               'output_ea_off_original_cycles':[a['machine_cycles_upper'] for a in old],
               'output_ea_off_new_cycles':[a['machine_cycles_upper'] for a in current],
               'output_ea_off_added_cycles':delta,'output_ea_off_added_us':microseconds,
               'changed_original_function_instructions':sorted(n for n in b if n in f and f[n]!=b[n]),
               'explicit_address_space_abi_functions':['line_set','text_at','adc_read'],
               'abi_callers_changed':['render','main'],
               'adc_critical_change':adc_critical_change(b['adc_read'],f['adc_read']),
               'internal_startup':internal_startup_audit(directory,rst,(directory/(STEM+'.map')).read_text()),
               'stack_inspection':stack_inspection(f)}
        results.append(entry);print(json.dumps({k:v for k,v in entry.items() if k!='memory'}))
    names=['generate.py','telemetry.h',STEM+'.c','elderly_control_v103_telemetry.h','runtime.s']
    evidence={'passed':True,'source_hashes':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names},'builds':results}
    (WORK/'assembly.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')


if __name__=='__main__': main()

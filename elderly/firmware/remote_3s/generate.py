"""Derive Elderly V1.0.6: default and maximum manual/automatic pulse = 3 seconds."""
from pathlib import Path
import argparse
import importlib.util

ROOT=Path(__file__).resolve().parent
STEM='planter_elderly_v106_3s'
CTRL_H='elderly_control_v106_3s.h'


def generated():
    spec=importlib.util.spec_from_file_location('elderly_remote_v105',ROOT.parent/'remote/generate.py')
    legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
    output=legacy.generated()
    c=output[legacy.STEM+'.c']
    h=output[legacy.CTRL_H]
    assert c.count(legacy.CTRL_H)==1
    c=c.replace(legacy.CTRL_H,CTRL_H)
    assert c.count('setting_max[]={20,45,5,120,254,254,1,23,59}')==1
    c=c.replace('setting_max[]={20,45,5,120,254,254,1,23,59}',
                'setting_max[]={20,45,3,120,254,254,1,23,59}')
    assert h.count('c.seconds=5;')==1
    h=h.replace('c.seconds=5;','c.seconds=3;')
    assert h.count('c.pulse_seconds=c.seconds;')==1
    h=h.replace('c.pulse_seconds=c.seconds;','c.pulse_seconds=c.seconds>3u ? 3u:c.seconds;')
    banner='/* GENERATED Elderly V1.0.6: default 3s, hard maximum 3s for manual and auto. */\n'
    return {STEM+'.c':banner+c,CTRL_H:banner+h}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');a=p.parse_args()
    for name,text in generated().items():
        path=ROOT/name
        if a.check:assert path.read_text(encoding='utf-8')==text,name
        else:path.write_text(text,encoding='utf-8',newline='\n')
    print('PASS protected baseline -> V1.0.6 3-second generated files')


if __name__=='__main__':main()

"""Independently test actual generated SDCC math bodies on simulated 8052."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "planter_office_v27_remote.c"
BIN = Path("D:/Codex/tools/sdcc-office/portable/sdcc/bin")
import argparse
args_parser = argparse.ArgumentParser(description=__doc__)
args_parser.add_argument("--work", type=Path, required=True)
args_parser.add_argument("--bin", type=Path, default=BIN)
args = args_parser.parse_args()
BIN = args.bin
WORK = args.work.resolve()
WORK.mkdir(parents=True, exist_ok=True)
raw = SOURCE.read_bytes()
source = raw.decode("utf-8")


def extract(name):
    match = re.search(r"static[^\n]*\b" + name + r"\([^)]*\)[^{;]*\{", source)
    assert match, name
    brace = source.index("{", match.start())
    depth = 1
    i = brace + 1
    while depth:
        if source[i] == "{": depth += 1
        if source[i] == "}": depth -= 1
        i += 1
    return source[match.start():i]


code = """
#include <8052.h>
typedef unsigned char u8;
typedef unsigned int u16;
static u8 lcd_line[16];
volatile u16 failures;
volatile unsigned long cases;
volatile u8 done;
""" + "\n".join(extract(name) for name in ("dec3", "two", "bcd", "unbcd", "bcd_ok", "crc8_byte")) + """
void math_complete(void) { done=0xa5; for(;;); }
void main(void)
{
    u16 x,y;
    u8 pos,crc,k;
    failures=cases=0;
    for(x=0;x<256u;++x) {
        if(bcd((u8)x)!=(u8)((x/10u)*16u+x%10u)) ++failures;
        ++cases;
        if(unbcd((u8)x)!=(u8)((x>>4)*10u+(x&15u))) ++failures;
        ++cases;
        for(pos=0;pos<15u;++pos) {
            two(pos,(u8)x);
            if(lcd_line[pos]!=(u8)('0'+x/10u) || lcd_line[pos+1]!=(u8)('0'+x%10u)) ++failures;
            ++cases;
            if(pos<14u) {
                dec3(pos,(u8)x);
                if(lcd_line[pos]!=(u8)('0'+x/100u) || lcd_line[pos+1]!=(u8)('0'+x/10u%10u) || lcd_line[pos+2]!=(u8)('0'+x%10u)) ++failures;
                ++cases;
            }
        }
    }
    for(x=0;x<256u;++x) for(y=0;y<256u;++y) {
        if(bcd_ok((u8)x,(u8)y)!=(u8)((x&15u)<=9u && x<=y)) ++failures;
        ++cases;
        crc=(u8)(x^y);
        for(k=0;k<8;k++) crc=(u8)((crc<<1)^((crc&128u)?7u:0u));
        if(crc8_byte((u8)x,(u8)y)!=crc) ++failures;
        ++cases;
    }
    math_complete();
}
"""
(WORK / "math_probe.c").write_text(code, encoding="utf-8")
compile_result = subprocess.run([str(BIN / "sdcc.exe"), "-mmcs51", "--model-small", "--iram-size", "256", "--code-size", "8192", "--opt-code-size", "--norestartseqatomics", "math_probe.c"], cwd=WORK, capture_output=True, text=True, timeout=60)
(WORK / "compiler.log").write_text(compile_result.stdout + compile_result.stderr, encoding="utf-8")
assert compile_result.returncode == 0, compile_result.stderr
mapping = (WORK / "math_probe.map").read_text()


def address(name):
    match = re.search(r"^\s*(?:[A-Z]:\s*)?([0-9A-F]{8})\s+_" + name + r"\b", mapping, re.M)
    assert match, name
    return int(match[1], 16)


fail, count, complete = address("failures"), address("cases"), address("math_complete")
commands = f"break 0x{complete:x}\nrun\ndump iram 0x{min(fail,count):x} 0x{max(fail+1,count+3):x}\nquit\n"
result = subprocess.run([str(BIN / "s51.exe"), "-t", "C52", "-q", "-c", "-", "math_probe.ihx"], input=commands, cwd=WORK, capture_output=True, text=True, timeout=60)
log = result.stdout + result.stderr
(WORK / "s51.log").write_text(log, encoding="utf-8")
assert result.returncode == 0
memory = {}
for line in log.splitlines():
    match = re.match(r"^0x([0-9a-f]+)\s+((?:[0-9a-f]{2}\s+){1,15}[0-9a-f]{2})(?:\s|$)", line, re.I)
    if match:
        start = int(match[1], 16)
        for i, value in enumerate(match[2].split()): memory[start+i] = int(value, 16)
failed = memory[fail] | memory[fail+1] << 8
tested = sum(memory[count+i] << (8*i) for i in range(4))
report = {"test": "independent actual generated SDCC math bodies on 8052 s51", "source_sha256": hashlib.sha256(raw).hexdigest(), "cases": tested, "failures": failed, "expected_cases": 139008, "domain": "all256 byte values;two15positions;dec3 14positions;bcd/unbcd all256;all65536value/maximum combinations and all65536CRC/state-byte combinations", "hardware_test": False}
(WORK / "REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
assert tested == 139008 and failed == 0

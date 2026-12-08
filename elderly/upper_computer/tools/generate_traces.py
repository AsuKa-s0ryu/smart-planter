"""Build checked demonstration traces using the unchanged portable C core."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCENES = ("normal", "dry", "auto", "manual", "cooldown", "wet_stop", "low_confirm",
          "low", "low_release", "high", "high_watering", "third_wait", "limit", "ack",
          "temp_fault", "soil_fault", "reboot", "mute", "setup")


def generate(build_dir):
    build_dir = Path(build_dir).resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    core = ROOT.parent / "firmware" / "elderly_control_v10.h"
    sha = hashlib.sha256(core.read_bytes()).hexdigest()
    if sha != "74de623f86c69a615d6d41f246b95333ed6ef239b10f691cd8934bfb32e8f992":
        raise ValueError("原控制核心SHA不匹配，拒绝更新演示轨迹")
    exe = build_dir / "reference_trace.exe"
    subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(core.parent),
                    str(ROOT / "tools/reference_trace.c"), "-o", str(exe)], check=True)
    result = {"product": 2, "source_sha256": sha,
              "note": "Host traces from original controller; not electrical or real Bluetooth verification.", "scenes": {}}
    for name in SCENES:
        output = subprocess.check_output([str(exe), name], text=True)
        result["scenes"][name] = [json.loads(line) for line in output.splitlines()]
    (ROOT / "tools/controller_traces.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Generated {len(SCENES)} scenes / {sum(map(len, result['scenes'].values()))} checked snapshots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-dir", required=True)
    generate(parser.parse_args().build_dir)

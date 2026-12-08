"""Verify the 27 immutable hardware, original-firmware, and preserved-release HEX files."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "docs/phase3/PROTECTED_IMMUTABLE_FILES.json"


def verify():
    expected = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    differences = [
        name for name, digest in expected.items()
        if not (ROOT / name).is_file() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest
    ]
    return {"protected_files": len(expected), "differences": differences, "passed": not differences}


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["passed"] else 1)

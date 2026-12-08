from pathlib import Path


def test_windows_cmd_launchers_have_unambiguous_crlf_lines():
    root = Path(__file__).resolve().parents[1]
    for file in ("run.bat", "run_demo.bat", "setup.bat", "build_exe.bat"):
        raw = (root / file).read_bytes()
        assert b"\r\n" in raw
        assert b"\n" not in raw.replace(b"\r\n", b"")
        assert not raw.startswith(b"\xef\xbb\xbf")

from tools.verify_originals import verify


def test_original_office_elderly_firmware_hex_and_pcb_still_match():
    result = verify()
    assert result["protected_files"] == 27
    assert result["passed"], result["differences"]

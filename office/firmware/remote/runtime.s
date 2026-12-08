; Zero-byte definitions for unsupported, zero-length external memory areas.
; Standard crtstart and crtclear (all internal RAM) remain linked unchanged.
; build.py rejects ANY nonzero XSEG/PSEG/XISEG/XINIT and any linked MOVX.
; No instructions, no stack/EA changes, no replacement of IRAM initialization.
        .module office_no_external_ram
        .area GSINIT3 (CODE)
__mcs51_genXINIT::
        .area GSINIT4 (CODE)
__mcs51_genXRAMCLEAR::

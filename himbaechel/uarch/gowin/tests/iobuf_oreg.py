#!/usr/bin/env python3
"""Pack the output FF of a bidirectional pad without packing SD-like inputs or OE."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
yosys = os.environ.get("YOSYS", "yosys")
nextpnr = os.environ.get("NEXTPNR_HIMBAECHEL", "nextpnr-himbaechel")

with tempfile.TemporaryDirectory() as directory:
    inp = Path(directory) / "input.json"
    out = Path(directory) / "routed.json"
    cst = Path(directory) / "pins.cst"
    constraints = (here / "iobuf_oreg.cst").read_text()
    subprocess.run([
        yosys, "-Q", "-T", "-q", "-p",
        'read_verilog -lib +/gowin/cells_sim.v; '
        f'read_verilog "{here / "iobuf_oreg.v"}"; '
        f'synth_gowin -family gw5a -nowidelut -top top -json "{inp}"',
    ], check=True)
    for option in ("default", "pad", "global", "ineligible"):
        cst.write_text(constraints if option == "pad" else constraints.replace(" OREG_IN_IOB=ON", ""))
        if option == "ineligible":
            cst.write_text(cst.read_text() + 'IO_PORT "sense" OREG_IN_IOB=ON;\n')
        args = [nextpnr, "--json", str(inp), "--write", str(out),
                "--device", "GW5A-LV25MG121NC1/I0", "--vopt", "family=GW5A-25A",
                "--vopt", f"cst={cst}", "--timing-allow-fail"]
        if option == "global":
            args += ["--vopt", "ioreg_in_iob"]
        run = subprocess.run(args, capture_output=True, text=True)
        if option == "ineligible":
            assert run.returncode != 0 and "Cannot pack requested output register" in run.stderr, run.stderr
            continue
        assert run.returncode == 0, run.stderr
        top = json.loads(out.read_text())["modules"]["top"]
        cells = top["cells"]
        pad, = [cell for cell in cells.values() if cell["type"] == "IOBUF"
                and cell["connections"].get("IO") == top["ports"]["pad"]["bits"]]
        assert "&DRIVE=8" in pad["attributes"], pad
        assert not any(c["type"] == "IOLOGICI_EMPTY" for c in cells.values())
        drivers = [c for c in cells.values() if c["type"] in ("DFFN", "IOLOGICO_EMPTY")]
        reg, = drivers
        assert reg["type"] == ("DFFN" if option == "default" else "IOLOGICO_EMPTY"), reg
        if option != "default":
            assert reg["attributes"]["OREG_TYPE"] == "DFFN", reg
        assert pad["connections"]["OEN"] and pad["connections"]["O"], pad
        print(f"PASS bidirectional output register: {option}")

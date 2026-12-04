#!/usr/bin/env python3
"""Run the supplemental x86-64 Linux CRC-24 code-placement experiment."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

BENCHMARK = Path(__file__).resolve().parent
PACKAGE = BENCHMARK.parent
REGION = 131072
GAP = 65536
SYMBOLS = ("port_hash", "rust_hash")
CLOCKS = ("wall", "cpu")
SOURCES = ("Kamotsu.toml", "src/crc24.mkt", "src/crc24.spec.mkt", "benchmark/bridge.c",
           "benchmark/src/main.rs", "benchmark/Cargo.toml", "benchmark/Cargo.lock")
CASES = {("raw", n, 0) for n in (0, 1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 31, 64, 256, 1024, 4096, 65535)}
CASES.update({("stream", 65535, n) for n in (64, 1024, 4096)} | {("stream", 1048576, 65535)})


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def command(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True)


@dataclass(frozen=True)
class Layout:
    a: int
    phase: int
    swap: int

    @property
    def b(self):
        return (self.a + 32) % 64

    @property
    def name(self):
        return f"p{self.phase}-a{self.a}-b{self.b}-s{self.swap}"

    @property
    def symbols(self):
        return SYMBOLS[::-1] if self.swap else SYMBOLS

    def script(self):
        first, second = self.symbols
        return (
            "SECTIONS {\n"
            f" .layout_slot0 ALIGN({REGION}) + {self.phase + self.a} : {{ KEEP(*(.text.{first})) }}\n"
            f" .layout_slot1 ADDR(.layout_slot0) + {GAP + self.b - self.a} : {{ KEEP(*(.text.{second})) }}\n"
            f" .layout_reserved ADDR(.layout_slot0) + {REGION - self.phase - self.a - 1} : {{ BYTE(0) }}\n"
            "} INSERT BEFORE .text;\n"
        )

    def region_base(self, addresses):
        first, second = self.symbols
        base = addresses[first] - self.phase - self.a
        if base % REGION or addresses[second] != base + GAP + self.phase + self.b:
            raise ValueError(f"{self.name}: unexpected entry addresses {addresses}")
        return base


def layouts():
    settings = [Layout(a, p, s) for a in (0, 16, 32, 48) for p in (0, 256) for s in (0, 1)]
    random.Random(24024).shuffle(settings)
    return settings


def prepare_build(compiler, cc, work):
    probe = work / "probe"
    (probe / "src").mkdir(parents=True)
    dependency = json.dumps(os.path.relpath(PACKAGE, probe))
    (probe / "Kamotsu.toml").write_text(
        '[package]\nname="layout"\nversion="0.1.0"\nedition="2027"\n[toolchain]\n'
        f'makoto="0.1.0"\n[dependencies]\ncrc24={{path={dependency}}}\n'
    )
    (probe / "src/main.mkt").write_text("mod crc24;\nfn main() {}\n")
    functions = json.loads(command(compiler, "emit-core", probe))["fns"]
    with (work / "ids.h").open("w") as header:
        for index, function in enumerate(functions):
            name = function["name"]
            if name["module"] == "crc24":
                header.write(f"#define CRC_{name['name'].upper()} mk_fn{index}\n")
    (work / "program.c").write_text(command(compiler, "emit-c", probe))
    command(cc, "-std=c11", "-O3", "-ffunction-sections", "-fwrapv", "-fno-strict-aliasing",
            "-fno-builtin", "-D_FORTIFY_SOURCE=0", "-D_DARWIN_C_SOURCE",
            "-I", work, "-c", BENCHMARK / "bridge.c", "-o", work / "bridge.o")

    rust = work / "rust"
    (rust / "src").mkdir(parents=True)
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(BENCHMARK / name, rust / name)
    main = (BENCHMARK / "src/main.rs").read_text()
    for api in ("hash", "stream"):
        signature = f'unsafe extern "C" fn rust_{api}('
        if main.count(signature) != 1:
            raise ValueError(f"Expected exactly one Rust wrapper for {api}")
        main = main.replace(signature, f"#[unsafe(no_mangle)]\n{signature}")
    (rust / "src/main.rs").write_text(main)
    return rust


def link(rust, bridge, script):
    output = command("cargo", "rustc", "--locked", "--release", "--message-format=json-render-diagnostics",
                     "--", "-C", f"link-arg={bridge}", "-C", "link-arg=-no-pie",
                     "-C", f"link-arg=-Wl,-T,{script}", cwd=rust)
    binaries = [m["executable"] for m in map(json.loads, output.splitlines()) if m.get("executable")]
    if len(binaries) != 1:
        raise ValueError(f"Expected one Cargo executable, got {binaries}")
    return Path(binaries[0])


def caller_assembly(binary):
    assembly = command("objdump", "-d", "-M", "intel", binary)
    functions = list(re.finditer(r"^[0-9a-f]+ <([^>]+)>:", assembly, re.MULTILINE))
    bodies = []
    for i, symbol in enumerate(functions):
        if "crc24_compare" in symbol[1] and "measure" in symbol[1]:
            end = functions[i + 1].start() if i + 1 < len(functions) else len(assembly)
            bodies.append(assembly[symbol.start():end])
    if len(bodies) != 1:
        raise ValueError("Expected a single benchmark timing function")
    return bodies[0]


def indirect_calls(assembly):
    # Skip indirect GOT calls through RIP (e.g. the thread timer). The timed
    # operation is a register or stack-indirect call on this x86-64 ABI.
    pattern = r"^\s*([0-9a-f]+):[^\n]*\bcall\s+(?:r[a-z0-9]+\b|QWORD PTR \[(?:rsp|rbp)\b)"
    calls = re.findall(pattern, assembly, re.MULTILINE)
    if len(calls) != 1:
        raise ValueError(f"Could not identify a unique benchmark operation call: {calls}")
    return int(calls[0], 16)


def inspect_binary(binary, layout, directory):
    if not re.search(r"^\s*Type:\s+EXEC\b", command("readelf", "-h", binary), re.MULTILINE):
        raise ValueError("The experiment requires a fixed-address ELF executable")
    addresses = {}
    for line in command("nm", "-an", binary).splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] in SYMBOLS:
            addresses[fields[2]] = int(fields[0], 16)
    if set(addresses) != set(SYMBOLS):
        raise ValueError(f"Missing hash wrappers in {binary}: {addresses}")
    body = caller_assembly(binary)
    (directory / "caller.asm").write_text(body)
    for name in SYMBOLS:
        assembly = command("objdump", "-d", "-M", "intel", f"--disassemble={name}", binary)
        (directory / f"{name}.asm").write_text(assembly)
    metadata = {"name": layout.name, "addresses": addresses, "sha256": sha256(binary.read_bytes())}
    return metadata, (layout.region_base(addresses), indirect_calls(body))


def run_experiment(args):
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("New measurements require x86-64 Linux with GNU binutils")
    if args.samples < 2 or args.samples % 2 or args.mib < 1:
        raise ValueError("Choose an even number of samples of at least two and a positive MiB budget")
    work = args.work.resolve()
    if work == PACKAGE or PACKAGE in work.parents or (work.exists() and any(work.iterdir())):
        raise ValueError("Use a new or empty work directory outside the package")
    work.mkdir(parents=True, exist_ok=True)
    compiler = shutil.which(args.makotoc)
    if compiler is None:
        raise ValueError(f"Cannot find Makoto compiler {args.makotoc}")
    compiler = Path(compiler).resolve()
    cc = os.environ.get("CC", "clang")
    rust = prepare_build(compiler, cc, work)
    records = []
    metadata = []
    sites = set()
    for layout in layouts():
        directory = work / layout.name
        directory.mkdir()
        script = directory / "layout.ld"
        script.write_text(layout.script())
        binary = link(rust, work / "bridge.o", script)
        details, sites_for_layout = inspect_binary(binary, layout, directory)
        sites.add(sites_for_layout)
        if len(sites) != 1:
            raise ValueError(f"{layout.name}: common caller or reserved region moved")
        metadata.append(details)
        output = command(binary, str(args.samples), str(args.mib))
        (directory / "samples.csv").write_text(output)
        for row in csv.DictReader(io.StringIO(output)):
            row.update(layout=layout.name, a=layout.a, phase=layout.phase, swap=layout.swap)
            records.append(row)
    (work / "all.csv").write_bytes(as_csv(records))
    base, caller = sites.pop()
    environment = {
        "cc": command(cc, "--version"), "rustc": command("rustc", "-vV"),
        "host": platform.platform(), "lscpu": command("lscpu"), "layouts": metadata,
        "samples": args.samples, "mib": args.mib, "region_base": base, "operation_call": caller,
        "makotoc_sha256": sha256(compiler.read_bytes()),
        "source_sha256": {name: sha256((PACKAGE / name).read_bytes()) for name in SOURCES},
        "generated_sha256": {
            name: sha256((work / name).read_bytes()) for name in ("program.c", "ids.h", "bridge.o")
        },
    }
    (work / "environments.json").write_text(json.dumps(environment, indent=2) + "\n")
    summary, _ = summarize(records, args.samples, args.mib)
    (work / "summary.csv").write_bytes(as_csv(summary))


def as_csv(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def summarize(records, samples, mib):
    """Check a complete run and summarize Rust time / Makoto time for each clock."""
    by_name = {layout.name: layout for layout in layouts()}
    groups = defaultdict(dict)
    checksums = {}
    for row in records:
        layout = by_name[row["layout"]]
        if (int(row["a"]), int(row["phase"]), int(row["swap"])) != (layout.a, layout.phase, layout.swap):
            raise ValueError(f"Layout labels disagree in {row}")
        case = row["mode"], int(row["bytes"]), int(row["chunk"])
        pair = int(row["pair"])
        group = groups[case, layout]
        if case not in CASES or pair in group or not 0 <= pair < samples:
            raise ValueError(f"Unexpected workload or duplicate/invalid pair in {row}")
        if row["first"] != ("rust", "makoto")[pair % 2]:
            raise ValueError(f"Unexpected sample order in {row}")
        calls = max(16, min(1_000_000, mib * 1048576 // max(1, case[1])))
        times = [int(row[f"{lang}_{clock}_ns"]) for lang in ("rust", "makoto") for clock in CLOCKS]
        if int(row["calls"]) != calls or min(times) <= 0:
            raise ValueError(f"Invalid calls or time in {row}")
        checksum = int(row["checksum"])
        if checksums.setdefault(case, checksum) != checksum:
            raise ValueError(f"Checksum disagreement for {case}")
        group[pair] = row

    results = []
    for case in sorted(CASES):
        for clock in CLOCKS:
            effects = []
            for phase in (0, 256):
                for a in (0, 16, 32, 48):
                    swaps = []
                    for swap in (0, 1):
                        layout = Layout(a, phase, swap)
                        group = groups[case, layout]
                        if len(group) != samples:
                            raise ValueError(f"Incomplete run for {case} in {layout.name}")
                        pair_ratios = [
                            int(r[f"rust_{clock}_ns"]) / int(r[f"makoto_{clock}_ns"])
                            for r in group.values()
                        ]
                        swaps.append(statistics.median(pair_ratios))
                    effects.append(math.sqrt(swaps[0] * swaps[1]))
            results.append({
                "mode": case[0], "bytes": case[1], "chunk": case[2], "clock": clock,
                "min": f"{min(effects):.6f}", "median": f"{statistics.median(effects):.6f}",
                "max": f"{max(effects):.6f}", "mirrored_wins": sum(e > 1 for e in effects),
            })
    return results, checksums


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="compile, audit and time sixteen layouts on Linux")
    run.add_argument("--work", type=Path, required=True)
    run.add_argument("--makotoc", default=os.environ.get("MAKOTOC", "makotoc"))
    report = sub.add_parser("summarize", help="check one all.csv and write its summary to stdout")
    report.add_argument("csv", type=Path)
    for p in (run, report):
        p.add_argument("--samples", type=int, default=8)
        p.add_argument("--mib", type=int, default=1)
    args = parser.parse_args()
    if args.action == "run":
        run_experiment(args)
    else:
        with args.csv.open(newline="") as source:
            summary, _ = summarize(csv.DictReader(source), args.samples, args.mib)
        sys.stdout.buffer.write(as_csv(summary))


if __name__ == "__main__":
    main()

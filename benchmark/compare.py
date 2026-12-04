#!/usr/bin/env python3
"""Compare the installed Makoto compiler's output with crates.io crc24 0.1.6."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent


def output(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--mib", type=int, default=4, help="target MiB per timed interval")
    parser.add_argument("--out", type=Path, default=PACKAGE / "target/benchmark")
    args = parser.parse_args()
    if not (4 <= args.samples <= 1000 and 1 <= args.mib <= 1024):
        parser.error("samples must be in 4..1000 and MiB in 1..1024")
    args.out.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("CC", "clang")
    kamotsu = shutil.which(os.environ.get("KAMOTSU", "kamotsu"))
    compiler = shutil.which(os.environ.get("MAKOTOC", "makotoc"))
    if not compiler or not kamotsu:
        parser.error("add the Kamotsu bin directory to PATH or set KAMOTSU and MAKOTOC")
    compiler = Path(compiler).resolve()
    kamotsu = Path(kamotsu).resolve()
    subprocess.run([kamotsu, "--package", PACKAGE, "check"], check=True)
    # Keep the library outside its consumer, as required by Kamotsu path dependencies.
    with tempfile.TemporaryDirectory(prefix="crc24-compare-") as tmp:
        work = Path(tmp).resolve()
        (work / "src").mkdir()
        dependency = json.dumps(os.path.relpath(PACKAGE, work))
        (work / "Kamotsu.toml").write_text(
            '[package]\nname = "probe"\nversion = "0.1.0"\nedition = "2027"\n'
            '\n[toolchain]\nmakoto = "0.1.0"\n'
            f'\n[dependencies]\ncrc24 = {{ path = {dependency} }}\n'
        )
        (work / "src/main.mkt").write_text("mod crc24;\nfn main() {}\n")
        core = json.loads(output(compiler, "emit-core", cwd=work))
        names = {fn["name"]["name"]: i for i, fn in enumerate(core["fns"])
                 if fn["name"]["module"] == "crc24"}
        (work / "ids.h").write_text("".join(
            f"#define CRC_{name.upper()} mk_fn{names[name]}\n"
            for name in ("new", "init", "finish", "hash_raw", "update")))
        c_source = work / "program.c"
        c_source.write_text(output(compiler, "emit-c", cwd=work))
        flags = ["-std=c11", "-O3", "-fno-strict-aliasing", "-fwrapv", "-fno-builtin",
                 "-D_FORTIFY_SOURCE=0", "-D_DARWIN_C_SOURCE"]
        subprocess.run([cc, *flags, "-I", work, "-c", HERE / "bridge.c",
                        "-o", work / "bridge.o"], check=True)
        build = output("cargo", "rustc", "--locked", "--release",
                       "--message-format=json-render-diagnostics", "--",
                       "-C", f"link-arg={work / 'bridge.o'}", cwd=HERE)
        binary, = [Path(msg["executable"]) for line in build.splitlines()
                   if (msg := json.loads(line)).get("executable")]
        if args.check_only:
            subprocess.run([binary, "--check-only"], check=True)
            return
        load_start = os.getloadavg()
        data = output(binary, str(args.samples), str(args.mib))
        load_end = os.getloadavg()
        (args.out / "samples.csv").write_text(data)
        specs = {"kamotsu": output(kamotsu, "--version").strip(), "makotoc": output(compiler, "--version").strip(),
                 "makotoc_sha256": digest(compiler),
                 "generated_c_sha256": digest(c_source), "rustc": output("rustc", "-vV").strip(),
                 "clang": output(cc, "--version").strip(), "c_flags": flags,
                 "cargo_profile": "release, opt-level=3, fat LTO, codegen-units=1",
                 "RUSTFLAGS": os.environ.get("RUSTFLAGS", ""), "platform": platform.platform(),
                 "samples": args.samples, "mib": args.mib, "logical_cpus": os.cpu_count(),
                 "load_1m_5m_15m_before": load_start, "load_1m_5m_15m_after": load_end,
                 "source_sha256": {p.name: digest(p) for p in sorted((PACKAGE / "src").glob("*.mkt"))}}
        if platform.system() == "Darwin":
            specs["cpu"] = output("sysctl", "-n", "machdep.cpu.brand_string").strip()
        elif Path("/proc/cpuinfo").exists():
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                key, _, value = line.partition(":")
                if key.strip() == "model name":
                    specs["cpu"] = value.strip()
                    break
        (args.out / "environment.json").write_text(json.dumps(specs, indent=2) + "\n")

    groups = {}
    for row in csv.DictReader(io.StringIO(data)):
        case = row["mode"], int(row["bytes"]), int(row["chunk"])
        groups.setdefault(case, []).append(row)
    failed = []
    intel = "intel" in specs.get("cpu", "").casefold()
    for (mode, size, chunk), rows in groups.items():
        ratios = [int(row["rust_wall_ns"]) / int(row["makoto_wall_ns"]) for row in rows]
        wins = sum(r > 1.0 for r in ratios)
        print(f"{mode:6} {size:8} bytes  chunk {chunk:4}  {median(ratios):6.2f}x  wins {wins}/{len(rows)}")
        cpu = [int(row["rust_cpu_ns"]) / int(row["makoto_cpu_ns"]) for row in rows]
        # The Intel short-message regression check uses the same rule as throughput.
        required = size >= 64 or (intel and (size == 0 or size >= 3))
        if required and (median(ratios) <= 1 or median(cpu) <= 1 or wins < 0.75 * len(rows)):
            failed.append((mode, size, chunk))
    if failed:
        raise SystemExit(f"Performance check failed for {failed}")


if __name__ == "__main__":
    main()

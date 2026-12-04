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

from layout_control import CASES

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent


def output(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gate_summary(data, samples, cpu_model, policy):
    groups = {}
    for row in csv.DictReader(io.StringIO(data)):
        case = row["mode"], int(row["bytes"]), int(row["chunk"])
        groups.setdefault(case, []).append(row)
    if groups.keys() != CASES:
        raise ValueError("Incomplete or unexpected benchmark workloads")
    intel = "intel" in cpu_model.casefold()
    summary = []
    for (mode, size, chunk), rows in groups.items():
        if sorted(int(row["pair"]) for row in rows) != list(range(samples)):
            raise ValueError(f"Missing or duplicate timing pair for {mode} {size} {chunk}")
        ratios = {}
        for clock in ("wall", "cpu"):
            timings = [(int(row[f"rust_{clock}_ns"]), int(row[f"makoto_{clock}_ns"])) for row in rows]
            if any(min(pair) <= 0 for pair in timings):
                raise ValueError(f"Nonpositive {clock} interval for {mode} {size} {chunk}")
            ratios[clock] = [rust / makoto for rust, makoto in timings]
        wall, cpu = median(ratios["wall"]), median(ratios["cpu"])
        wins = sum(ratio > 1 for ratio in ratios["wall"])
        required = size >= 64 or (policy == "historical" and intel and (size == 0 or size >= 3))
        status = "observed"
        if required:
            status = "pass" if wall > 1 and cpu > 1 and 4 * wins >= 3 * samples else "fail"
        summary.append({"mode": mode, "bytes": size, "chunk": chunk, "wall_ratio": wall,
                        "cpu_ratio": cpu, "wall_wins": wins, "samples": samples, "gate": status})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--gate-policy", choices=("historical", "throughput"), default="historical",
                        help="historical also gates Intel 0-byte and 3–63-byte cases; both gate all sizes >=64")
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
        cc_version = output(cc, "--version").strip()
        specs = {"kamotsu": output(kamotsu, "--version").strip(),
                 "makotoc_sha256": digest(compiler),
                 "generated_c_sha256": digest(c_source), "rustc": output("rustc", "-vV").strip(),
                 "c_compiler": cc, "c_compiler_version": cc_version, "c_flags": flags,
                 "gate_policy": args.gate_policy,
                 "cargo_profile": "release, opt-level=3, fat LTO, codegen-units=1",
                 "RUSTFLAGS": os.environ.get("RUSTFLAGS", ""), "platform": platform.platform(),
                 "samples": args.samples, "mib": args.mib, "logical_cpus": os.cpu_count(),
                 "load_1m_5m_15m_before": load_start, "load_1m_5m_15m_after": load_end,
                 "source_sha256": {p.name: digest(p) for p in sorted((PACKAGE / "src").glob("*.mkt"))}}
        if "clang" in cc_version.splitlines()[0].casefold():
            specs["clang"] = cc_version  # Retain the historical Clang metadata field.
        if platform.system() == "Darwin":
            specs["cpu"] = output("sysctl", "-n", "machdep.cpu.brand_string").strip()
        elif Path("/proc/cpuinfo").exists():
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                key, _, value = line.partition(":")
                if key.strip() == "model name":
                    specs["cpu"] = value.strip()
                    break
        (args.out / "environment.json").write_text(json.dumps(specs, indent=2) + "\n")

    summary = gate_summary(data, args.samples, specs.get("cpu", ""), args.gate_policy)
    with (args.out / "summary.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    print(f"{cc} | {specs.get('cpu', 'unknown CPU')} | {args.gate_policy} gate")
    for row in summary:
        print("{mode:6} {bytes:8} bytes  chunk {chunk:4}  elapsed {wall_ratio:6.3f}x"
              "  CPU {cpu_ratio:6.3f}x  wins {wall_wins}/{samples}  {gate}".format(**row))
    failed = [(r["mode"], r["bytes"], r["chunk"]) for r in summary if r["gate"] == "fail"]
    if failed:
        raise SystemExit(f"Performance check failed for {failed}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Verify the recorded v0.1.1 placement study using the Python standard library."""

import csv
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from layout_control import PACKAGE, SOURCES, SYMBOLS, as_csv, indirect_calls, layouts, sha256, summarize

EVIDENCE = Path(__file__).resolve().parent / "results" / "layout-v0.1.1"


def stored_address(assembly, symbol):
    pattern = rf"^([0-9a-f]+) <{re.escape(symbol)}>:$"
    addresses = re.findall(pattern, assembly, re.MULTILINE)
    if len(addresses) != 1:
        raise ValueError(f"Missing or duplicate disassembled entry for {symbol}")
    return int(addresses[0], 16)


def verify():
    manifest = json.loads((EVIDENCE / "manifest.json").read_bytes())
    archive = EVIDENCE / "samples.zip"
    if sha256(archive.read_bytes()) != manifest["archive_sha256"]:
        raise ValueError("Archive digest differs from its manifest")
    if {name: sha256((PACKAGE / name).read_bytes()) for name in SOURCES} != manifest["source_sha256"]:
        raise ValueError("Package or benchmark inputs differ from the measured release")
    summary = []
    binaries = {}
    signatures = set()
    total = 0
    with ZipFile(archive) as z:
        for name, expected in manifest["shared_sha256"].items():
            if sha256(z.read(f"shared/{name}")) != expected:
                raise ValueError(f"Shared artifact digest mismatch for {name}")
        for job in manifest["jobs"]:
            prefix = f"job-{job['slot']}/"
            raw = z.read(prefix + "all.csv")
            env = z.read(prefix + "environments.json")
            if sha256(raw) != job["csv_sha256"] or sha256(env) != job["env_sha256"]:
                raise ValueError(f"Sample or environment digest mismatch for {prefix}")
            env = json.loads(env)
            model = re.search(r"^Model name:\s*(.+)$", env["lscpu"], re.MULTILINE)
            if not model or model[1] != job["cpu"]:
                raise ValueError(f"CPU model mismatch for {prefix}")
            settings = layouts()
            if [x["name"] for x in env["layouts"]] != [x.name for x in settings]:
                raise ValueError(f"Unexpected layout order for {prefix}")
            for layout, entry in zip(settings, env["layouts"]):
                addresses = entry["addresses"]
                base = layout.region_base(addresses)
                elf = (entry["sha256"], tuple(sorted(addresses.items())))
                if not re.fullmatch(r"[0-9a-f]{64}", elf[0]) or binaries.setdefault(layout, elf) != elf:
                    raise ValueError(f"ELF identity differs across jobs for {layout.name}")
                root = f"shared/{layout.name}/"
                if z.read(root + "layout.ld").decode() != layout.script():
                    raise ValueError(f"Linker script mismatch for {layout.name}")
                for name in SYMBOLS:
                    assembly = z.read(root + name + ".asm").decode()
                    if stored_address(assembly, name) != addresses[name]:
                        raise ValueError(f"Incorrect recorded address of {name}")
                pc = indirect_calls(z.read(root + "caller.asm").decode())
                if (base, pc) != (manifest["region_base"], manifest["operation_call"]):
                    raise ValueError(f"Caller or region moved for {layout.name}")

            records = list(csv.DictReader(io.StringIO(raw.decode())))
            rows, checksums = summarize(records, manifest["samples"], manifest["mib"])
            signatures.add(tuple(sorted(checksums.items())))
            total += len(records)
            summary.extend({"job": job["slot"], "cpu": job["cpu"], **r} for r in rows)

    if [j["slot"] for j in manifest["jobs"]] != list(range(1, 7)) or len(signatures) != 1:
        raise ValueError("Incomplete job list or mismatched checksum accumulators")
    if len(binaries) != 16 or total != 16128 or len(summary) != 252:
        raise ValueError("Incomplete layout, sample or workload grid")
    if as_csv(summary) != (EVIDENCE / "summary.csv").read_bytes():
        raise ValueError("Recorded summary differs from recomputed results")
    print(f"Verified {total:,} timing pairs, {len(binaries)} layouts, six jobs and {len(summary)} summary rows.")


if __name__ == "__main__":
    verify()

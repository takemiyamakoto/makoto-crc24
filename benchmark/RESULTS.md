# CRC-24/OPENPGP benchmark

This benchmark compares the compiled Makoto port with Rust’s `crc24` 0.1.6 on three hosts. The two implementations produced identical checksums for all measured messages. [Rust crate](https://crates.io/crates/crc24/0.1.6)

On AMD Linux, Makoto’s median elapsed speedup was **4.30–4.52×** for the tested one-shot messages from 64 through 65,535 bytes and **4.46–4.49×** for the streaming cases. Makoto won 144 of 144 elapsed-time pairs across those workloads. Makoto also had lower median elapsed time at each measured length from 0 through 7 bytes.

On Intel Linux, Makoto’s median elapsed speedup was **4.54–4.65×** for the tested one-shot messages from 64 through 65,535 bytes and **4.03–4.56×** for the streaming cases. Makoto won 144 of 144 elapsed-time pairs across those workloads. Rust had lower median elapsed time on messages of 0, 3, and 4 bytes.

On the heavily loaded Apple M4 Max, the 1 MiB stream used **17.4% of Rust’s thread CPU time** in Makoto. The table includes elapsed and CPU measurements so the effect of scheduling is visible.

Each cell shows **elapsed speedup / thread CPU speedup (elapsed wins/pairs)**. Both values are median paired ratios of Rust time to Makoto time. Values above 1 favor Makoto.

| Operation | Message bytes | Bytes/write | AMD Linux | Intel Linux | Apple macOS |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | 0 | — | 1.41 / 1.41 (16/16) | 0.97 / 0.97 (5/16) | 0.89 / 0.97 (7/16) |
| raw | 1 | — | 1.42 / 1.42 (16/16) | 1.16 / 1.16 (16/16) | 0.58 / 0.93 (5/16) |
| raw | 2 | — | 1.22 / 1.22 (16/16) | 1.22 / 1.22 (16/16) | 1.52 / 1.16 (9/16) |
| raw | 3 | — | 1.10 / 1.10 (16/16) | 0.84 / 0.84 (0/16) | 6.81 / 1.08 (13/16) |
| raw | 4 | — | 1.13 / 1.13 (16/16) | 0.97 / 0.97 (3/16) | 1.02 / 1.35 (8/16) |
| raw | 5 | — | 1.43 / 1.43 (16/16) | 1.07 / 1.07 (16/16) | 2.70 / 1.29 (11/16) |
| raw | 6 | — | 1.67 / 1.67 (16/16) | 1.31 / 1.31 (16/16) | 1.13 / 1.53 (9/16) |
| raw | 7 | — | 2.06 / 2.06 (16/16) | 1.78 / 1.78 (16/16) | 2.15 / 1.64 (13/16) |
| raw | 8 | — | 1.20 / 1.20 (16/16) | 1.09 / 1.09 (16/16) | 0.75 / 1.21 (6/16) |
| raw | 15 | — | 1.78 / 1.78 (16/16) | 1.83 / 1.83 (16/16) | 3.29 / 1.82 (11/16) |
| raw | 16 | — | 2.12 / 2.12 (16/16) | 1.99 / 1.99 (16/16) | 1.43 / 2.31 (9/16) |
| raw | 31 | — | 2.97 / 2.97 (16/16) | 2.92 / 2.92 (16/16) | 7.12 / 3.30 (12/16) |
| raw | 64 | — | 4.30 / 4.30 (16/16) | 4.57 / 4.57 (16/16) | 5.84 / 5.53 (14/16) |
| raw | 256 | — | 4.52 / 4.52 (16/16) | 4.65 / 4.65 (16/16) | 4.94 / 6.00 (16/16) |
| raw | 1,024 | — | 4.51 / 4.51 (16/16) | 4.60 / 4.60 (16/16) | 15.21 / 5.68 (16/16) |
| raw | 4,096 | — | 4.49 / 4.50 (16/16) | 4.54 / 4.54 (16/16) | 5.88 / 5.96 (16/16) |
| raw | 65,535 | — | 4.48 / 4.48 (16/16) | 4.56 / 4.56 (16/16) | 9.71 / 5.64 (14/16) |
| stream | 65,535 | 64 | 4.46 / 4.46 (16/16) | 4.50 / 4.50 (16/16) | 5.72 / 5.66 (14/16) |
| stream | 65,535 | 1,024 | 4.49 / 4.49 (16/16) | 4.56 / 4.56 (16/16) | 66.56 / 6.01 (16/16) |
| stream | 65,535 | 4,096 | 4.48 / 4.48 (16/16) | 4.56 / 4.56 (16/16) | 84.07 / 5.75 (15/16) |
| stream | 1,048,576 | 65,535 | 4.49 / 4.49 (16/16) | 4.03 / 4.03 (16/16) | 6.06 / 5.74 (16/16) |

For a 4,096-byte message, median elapsed times per call (Makoto / Rust) were 2.88 / 12.95 µs on AMD, 2.10 / 9.55 µs on Intel, and 80.48 / 428.13 µs on the Mac.

Each 1,048,576-byte streaming call uses 16 full writes of 65,535 bytes and one final write of 16 bytes.

## Hosts and raw measurements

**AMD Linux** ran on AMD EPYC 9V74 80-Core Processor with 4 logical CPUs visible. The one-minute load averages before and after the run were 0.30 and 0.49. [Paired samples](results/linux-amd/samples.csv) · [Environment](results/linux-amd/environment.json) · [GitHub Actions run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47326681707)

**Intel Linux** ran on Intel(R) Xeon(R) 6975P-C with 4 logical CPUs visible. The one-minute load averages before and after the run were 1.29 and 1.27. [Paired samples](results/linux-intel/samples.csv) · [Environment](results/linux-intel/environment.json) · [GitHub Actions run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47327129536)

**macOS** ran on Apple M4 Max with 16 logical CPUs visible. The one-minute load averages before and after the run were 637.52 and 601.33. [Paired samples](results/macos/samples.csv) · [Environment](results/macos/environment.json)

The Mac recorded high system load. Its elapsed ratios include scheduling delays. Thread CPU time measures time spent running the checksum and its harness.

## Measurement

One thread repeatedly read 16 preallocated messages from memory. Each raw call starts at the OpenPGP initial state and accepts up to 65,535 bytes, the Makoto 0.1 slice bound. For streaming, bytes/message is the complete message length and bytes/write is the maximum size of each slice passed to an update. Both implementations start from the same seed, process every byte including any shorter final write, and finalize once per message.

After warming both implementations, the runner alternates which one goes first. The timed calls include the same optimization barriers and checksum accumulator. Short-message timings include call and loop overhead. Allocation, input generation, compilation and conformance checks take place outside the timed intervals. The throughput check requires median speedups above 1× on both clocks and at least 75% elapsed-time wins for every measured case of 64 bytes or more.

Clang compiled the Makoto compiler’s checked C output at `-O3`. The Rust crate used Cargo’s release profile with optimization level 3, fat link-time optimization and one code-generation unit. [Benchmark runner](compare.py) · [Rust dependency lock](Cargo.lock)

To reproduce from the package root, put the measured Kamotsu toolchain on your path and run the following command.

```sh
python3 benchmark/compare.py --samples 16 --mib 4
```

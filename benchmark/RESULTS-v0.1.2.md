# CRC-24 v0.1.2 performance

The release benchmark compared the checked Makoto port with Rust `crc24` 0.1.6 on four production runners with both GCC and Clang. Each ratio divides Rust time by Makoto time for identical calls. Values above 1 favor Makoto. [Full per-host results](results/v0.1.2/summary.csv) · [Raw samples and environments](results/v0.1.2/samples.zip)

## Production throughput

Ranges are the smallest and largest per-workload, per-runner medians. Wins count individual timed pairs across those workloads.

| C compiler | Operation | Elapsed speedup | CPU speedup | Elapsed wins | CPU wins |
| --- | --- | ---: | ---: | ---: | ---: |
| Clang | Whole, 64–65,535 B | 3.89–5.07× | 3.89–5.07× | 640/640 | 640/640 |
| Clang | Streaming | 3.95–4.95× | 3.95–4.95× | 512/512 | 512/512 |
| GCC | Whole, 64–65,535 B | 4.05–4.37× | 4.05–4.37× | 640/640 | 640/640 |
| GCC | Streaming | 3.54–4.36× | 3.54–4.36× | 512/512 | 512/512 |

## Short messages by runner

The three numeric columns show elapsed / CPU speedup. The final column lists every tested length below 64 bytes where Rust had a lower median on at least one clock. A clock name identifies a split decision.

| Job | CPU | C compiler | Empty | 1 byte | 2 bytes | Rust faster, bytes |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | Intel Xeon 6975P-C | Clang | 1.167 / 1.167 | 1.226 / 1.226 | 1.081 / 1.081 | — |
| 1 | Intel Xeon 6975P-C | GCC | 1.117 / 1.117 | 0.860 / 0.860 | 0.969 / 0.969 | 1, 2 |
| 2 | AMD EPYC 7763 | Clang | 0.800 / 0.800 | 0.900 / 0.901 | 0.989 / 0.989 | 0, 1, 2 |
| 2 | AMD EPYC 7763 | GCC | 0.777 / 0.777 | 0.839 / 0.839 | 0.955 / 0.955 | 0, 1, 2 |
| 3 | Intel Xeon Platinum 8573C | Clang | 1.171 / 1.171 | 1.181 / 1.181 | 0.993 / 0.991 | 2 |
| 3 | Intel Xeon Platinum 8573C | GCC | 1.210 / 1.210 | 0.889 / 0.889 | 1.021 / 1.021 | 1 |
| 4 | Intel Xeon 6975P-C | Clang | 1.138 / 1.138 | 1.257 / 1.257 | 1.111 / 1.111 | — |
| 4 | Intel Xeon 6975P-C | GCC | 1.104 / 1.104 | 0.869 / 0.869 | 0.961 / 0.961 | 1, 2 |

## CPU-targeted holdout

A separate workflow recorded the CPU model on 16 new runners and measured all 3 slots that matched the preselected Xeon Platinum 8573C or EPYC 9V74 filter. The host filter ran before checkout and timing. The table gives elapsed speedups for this holdout. Each range spans all measured whole messages of at least 64 bytes and streams on that runner. The last column includes every tested short-input median favoring Rust on either clock. [Holdout run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47411857943) · [Holdout CPU inventory](results/v0.1.2/manifest.json)

| Slot | CPU | C compiler | Bulk and stream range | Empty | 1 byte | 2 bytes | Rust faster, bytes |
| ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| 6 | Intel Xeon Platinum 8573C | Clang | 4.62–5.07× | 1.145× | 1.170× | 0.990× | 2 |
| 6 | Intel Xeon Platinum 8573C | GCC | 4.12–4.35× | 1.221× | 0.896× | 1.026× | 1 |
| 9 | AMD EPYC 9V74 | Clang | 4.65–5.06× | 1.498× | 1.424× | 1.499× | — |
| 9 | AMD EPYC 9V74 | GCC | 4.06–4.25× | 1.496× | 1.296× | 1.255× | — |
| 10 | Intel Xeon Platinum 8573C | Clang | 4.62–5.07× | 1.057× | 1.172× | 0.962× | 2, 5 |
| 10 | Intel Xeon Platinum 8573C | GCC | 4.12–4.35× | 1.207× | 0.909× | 1.024× | 1 |

On the holdout bulk and streaming workloads Makoto won 1,728/1,728 elapsed pairs and 1,728/1,728 thread-CPU pairs. 93 of 94 historical holdout gates passed. Slot 10 with Clang missed the 5-byte gate at 0.9748× elapsed and 0.9748× thread CPU. Makoto won 14/32 elapsed pairs.

## What the compiler change measured

The same runner compiled the same Makoto lookup table with the prior backend and the static-table backend. Both builds used the same Rust release comparator, C compiler version and workload settings. The static backend emits a shared immutable C array for eligible checked integer-table lookups. This removes the source-level local array initialization on that path.

The first two columns of ratios compare each build with Rust by thread CPU time. The last divides the old Makoto median CPU time per call by the new Makoto median on the same runner and workload. These builds ran sequentially, with the stock build first.

| C compiler | Operation | Prior speedup vs. Rust | Static speedup vs. Rust | Makoto improvement |
| --- | --- | ---: | ---: | ---: |
| GCC | Whole, 64–65,535 B | 0.02–0.05× | 4.02–4.54× | 85.38–217.54× |
| GCC | Streaming | 0.02–0.05× | 4.10–4.45× | 83.40–198.57× |
| Clang | Whole, 64–65,535 B | 3.44–5.29× | 3.94–5.29× | 0.99–1.23× |
| Clang | Streaming | 4.18–5.28× | 4.59–5.31× | 0.98–1.14× |

On all six pilot hosts the linked Clang whole-message wrapper had the same addresses and instruction bytes for both Makoto compiler versions. The timing differences on Clang alone do not establish a change in the speed of that code.

The pilot also measured short messages. These entries list every length below 64 bytes where Rust had a lower median with the static-table compiler.

| Pilot slot | CPU | Clang losses, bytes | GCC losses, bytes |
| ---: | --- | --- | --- |
| 1 | AMD EPYC 9V45 | 0 | — |
| 2 | Intel Xeon 6975P-C | — | 1, 2 |
| 3 | AMD EPYC 7763 | 0, 1, 2 | 0, 1, 2 |
| 4 | AMD EPYC 7763 | 0, 1, 2 | 0, 1, 2 |
| 5 | AMD EPYC 7763 | 0, 1, 2 | 0, 1, 2 |
| 6 | AMD EPYC 9V74 | 0, 1, 2, 3 | — |

## Inputs and reproduction

The checked Makoto sources match across the measurements. The pilot’s static-table backend and the pinned release compiler emitted byte-identical C. The recorded compiler flags, native timing harness, C bridge and locked Rust crate recipe also match.

The original harness calls both native wrappers through the same indirect call, rotates through 16 preallocated inputs and alternates which language runs first. The full differential suite runs before timing. Each run reports the median of its paired ratios, with elapsed and thread CPU time computed independently. Shared-host load averages, compiler flags, Makoto compiler-binary hashes and emitted-C hashes are in the archived environment records.

Pilot used 16 pairs at 1 MiB per workload. [Workflow run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47410684738) · [Measured package source](https://github.com/takemiyamakoto/makoto-crc24/tree/903bac6a036dd5711b57e4b29787606ed544c961) · [Workflow recipe](https://github.com/takemiyamakoto/makoto-crc24/blob/903bac6a036dd5711b57e4b29787606ed544c961/.github/workflows/benchmark.yml)

Production used 32 pairs at 4 MiB per workload. [Workflow run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47411701823) · [Measured package source](https://github.com/takemiyamakoto/makoto-crc24/tree/fdd2ed19d51be5d4b94c41f06ec812c71239a0a1) · [Workflow recipe](https://github.com/takemiyamakoto/makoto-crc24/blob/fdd2ed19d51be5d4b94c41f06ec812c71239a0a1/.github/workflows/benchmark.yml)

Holdout used 32 pairs at 4 MiB per workload. [Workflow run](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47411857943) · [Measured package source](https://github.com/takemiyamakoto/makoto-crc24/tree/fdd2ed19d51be5d4b94c41f06ec812c71239a0a1) · [Workflow recipe](https://github.com/takemiyamakoto/makoto-crc24/blob/5a19c4bf6a12835fff2224d204a3e009ea392450/.github/workflows/benchmark.yml)

The pilot began with the v0.1.1 compiler and applied the static-table patch before recompiling. [Prior Makoto compiler](https://github.com/takemiyamakoto/makoto/commit/7e2905821f6af0ba46633fea22c5ebf2e22b13fa4cef04b62c4cbd1e562bfb49) · [Pilot patch](https://github.com/takemiyamakoto/makoto-crc24/blob/903bac6a036dd5711b57e4b29787606ed544c961/trials/static-tables.patch) · [Release Makoto compiler](https://github.com/takemiyamakoto/makoto/commit/ac7156fb1e8f80d716e2ca5cac5ee4b8f2660b4555659c154eca5c96e9069fb1)

Both C compilers used the historical gate. Every workload of at least 64 bytes is gated. On Intel the gate also covers empty input and every tested length from three bytes upward. A gated result needs a median above 1× on both clocks and at least three quarters of elapsed pairs favoring Makoto.

All 132 gated runner/workload combinations passed.

With the pinned release compiler on PATH, reproduce the two C toolchains from the package root.

```sh
CC=clang python3 benchmark/compare.py --samples 32 --mib 4 --gate-policy historical --out target/report-clang
CC=gcc python3 benchmark/compare.py --samples 32 --mib 4 --gate-policy historical --out target/report-gcc
```

[Sample and source digests](results/v0.1.2/manifest.json) · [All workloads and win counts](results/v0.1.2/summary.csv) · [Original timing harness](src/main.rs) · [Earlier v0.1.1 results](RESULTS.md)

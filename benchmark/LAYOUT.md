# How code placement affects CRC-24 timings

The v0.1.1 Makoto port was **3.90–5.05× as fast as Rust** by median thread CPU time across the nine bulk and streaming workloads on six Linux runners. Makoto won all 432 comparisons that exchanged the whole-message function addresses, on both clocks. At zero to two bytes, the winner depended on the processor and the linked executable. [Release measurements](RESULTS.md) · [Six-job experiment](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47406708154)

## Results for short inputs

Each cell gives the median CPU speedup and the number of exchanged address pairs favoring Makoto, out of eight. A speedup of 1.414× means Rust took 1.414 times as long for the same calls.

| Job | Processor | 0 bytes | 1 byte | 2 bytes |
| --- | --- | ---: | ---: | ---: |
| 1 | AMD EPYC 9V74 | 1.414× (8) | 1.354× (8) | 1.267× (8) |
| 2 | Intel Xeon 6975P-C | 1.160× (8) | 0.957× (2) | 1.114× (8) |
| 3 | Intel Xeon 6975P-C | 1.134× (8) | 0.969× (2) | 1.096× (7) |
| 4 | Intel Xeon 6975P-C | 1.173× (8) | 0.951× (2) | 1.114× (8) |
| 5 | AMD EPYC 9V74 | 1.414× (8) | 1.351× (8) | 1.279× (8) |
| 6 | AMD EPYC 7763 | 0.779× (0) | 0.855× (1) | 1.041× (6) |

On the EPYC 9V74, the ordinary release executable favored Rust at all three lengths on three runners. The exchanged layouts favored Makoto at all three lengths on both 9V74 runners. On the Xeon 6975P-C, Makoto led at one byte on all four ordinary release runners and Rust led on all three control runners. The earlier Xeon Platinum 8573C measurement favored Rust at two bytes, with a 0.982× median for Makoto. This six-job control sampled the three processor models in the table. [Release measurements by job](RESULTS.md) · [Full control results for both clocks](results/layout-v0.1.1/summary.csv)

### Follow-up on the Xeon Platinum 8573C

A later job measured both layouts on one 8573C. For v0.1.1, ordinary elapsed speedups at zero, one and two bytes were 1.076×, 1.160× and 0.991×. After exchanging addresses they were 1.202×, 0.944× and 1.040×, with eight, zero and five of the eight exchanges favoring Makoto. An experimental interleaved-table variant on the same runner reached 1.238× at two bytes in the ordinary build and 0.998× at zero bytes. These measurements belong to the follow-up run. [8573C results, job 3](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47408440429)

## What changed between layouts

The experiment uses the v0.1.1 package, the release benchmark and Rust crate `crc24` 0.1.6. Its temporary Rust build exposes the two existing Rust wrapper names to the linker. It compiles the C bridge into separate function sections and links a fixed-address ELF executable. Only the whole-message wrappers, `port_hash` and `rust_hash`, occupy the two reserved slots. The stream wrappers stay in ordinary text. The four streaming workloads check behavior as the whole-message functions move. [Historical driver](https://github.com/takemiyamakoto/makoto-crc24/blob/50ba012632e24dfd61f2fd87a51d54ee916664c3/trials/layout.py) · [Common timing harness](src/main.rs)

The first slot uses each of four 16-byte alignments within a 64-byte cache line. The second, about 64 KiB away, uses the opposite half of its line. Two phases shift both slots by either zero or 256 bytes. Each of the eight configurations runs twice, exchanging which implementation occupies each slot. A fixed shuffle determines the order of these 16 binaries on every runner. The surrounding reserved region holds the common timed indirect call at `0x242a19` in all 16 captured executables. Corresponding ELF hashes match across all six runners. [Addresses, linker scripts and disassembly](results/layout-v0.1.1/samples.zip)

Each executable first runs the release differential checks. It times eight pairs per workload, alternating which implementation runs first. It uses the same 16 input buffers, alignment variation, accumulator and indirect call for both implementations. Each batch targets 1 MiB of input with a minimum of 16 calls and a maximum of one million. The five whole-message bulk sizes are 64, 256, 1,024, 4,096 and 65,535 bytes. Three streams process 65,535 bytes with 64-, 1,024- and 4,096-byte chunks. The fourth processes 1 MiB in chunks of at most 65,535 bytes, the Makoto slice limit.

For each layout and clock, take the median of the eight individual Rust-time/Makoto-time ratios. Combine the two exchanged layouts with a geometric mean. The summary gives the minimum, median and maximum across the eight resulting values. Exchanging addresses balances a multiplicative advantage common to one slot. Real engines can interact differently with a call site, instruction alignment and branch history. With nanosecond-scale calls, the timing includes the shared loop and dispatch costs. The shared GitHub runners had no recorded system-load snapshot in this control. These runs establish a change in the observed ranking across builds. They cannot isolate which hardware mechanism caused it.

## Reproduce or verify

The verifier checks the source hashes of the v0.1.1 study, including its package manifest. Use the recorded study checkout with Python 3.10 or later to verify the archive, fixed addresses, caller, checksum accumulators and summary.

```sh
git worktree add --detach target/placement-study 08036f19a744fb37c4088d1d7f5d106fedcac392
(cd target/placement-study && python3 benchmark/verify_layout.py)
```

To collect new timings on x86-64 Linux, build the pinned Makoto compiler as described in the README. Use Cargo, Clang and GNU binutils with a new output directory outside the checkout. The six captured jobs used Ubuntu Clang 18.1.3 and rustc 1.100.1. The command writes `all.csv`, `summary.csv`, the environment and the disassembly for all 16 layouts. [v0.1.1 compiler and build instructions](https://github.com/takemiyamakoto/makoto-crc24/blob/v0.1.1/README.md#test-and-benchmark)

```sh
work=$(mktemp -d)
python3 benchmark/layout_control.py run --work "$work" --samples 8 --mib 1
python3 benchmark/layout_control.py summarize "$work/all.csv" > "$work/recomputed.csv"
cmp "$work/summary.csv" "$work/recomputed.csv"
```

The archive contains each job’s original combined CSV and environment record. Files identical across all six captures appear once under `shared/`, including the emitted C, symbol map, linker scripts and disassembly. That directory also includes the exact historical driver from the workflow checkout. The manifest identifies that revision, the pinned compiler, release input hashes and per-job sample hashes. [Raw archive](results/layout-v0.1.1/samples.zip) · [Manifest](results/layout-v0.1.1/manifest.json) · [Per-job results](results/layout-v0.1.1/summary.csv) · [Reproduction driver](layout_control.py)

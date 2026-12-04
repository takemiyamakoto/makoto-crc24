# CRC-24/OPENPGP v0.1.1 benchmark

On eight Linux runners, the Makoto port was **4.60–5.06× as fast** as Rust’s `crc24` 0.1.6 on whole messages of 64 to 65,535 bytes. Streaming speedups ranged from **3.92–5.05×**. Makoto won all 2,304 elapsed-time pairs across those workloads. The two implementations returned identical checksums, and all eight runners passed the workflow’s performance check. [Production run A](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47336259537) · [Production run B](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47336273083)

Makoto had lower median elapsed and thread CPU times in **all 21 workloads on all four Intel Xeon 6975P-C runners**. On the Intel Xeon Platinum 8573C, Rust was faster at two bytes. On the three AMD EPYC 9V74 runners, Rust was faster for empty, one-byte and two-byte input. Every runner favored Makoto at all tested lengths from three bytes upward. At three bytes the elapsed speedups ranged from 1.10× to 1.21×, and at four bytes from 1.22× to 1.47×.

On an EPYC 9V74 runner, a separate same-host comparison reproduced the v0.1.0 advantage on empty input. Its median Makoto call took 1.64 ns. With v0.1.1 and the pinned compiler, the call took 2.73 ns. The measured Rust medians for those two executables were 2.45 ns and 1.92 ns. [Same-host version comparison](https://github.com/takemiyamakoto/makoto-crc24/actions/runs/47336379555)

## Speedups by processor

For each runner and workload, divide Rust time by Makoto time in each of 32 pairs, then take the median. Each range shows the smallest and largest of those medians. A value above 1 favors Makoto. Elapsed wins count individual pairs across the runners in that group.

| Workload | Intel elapsed / CPU speedup | Intel elapsed wins | AMD elapsed / CPU speedup | AMD elapsed wins |
| --- | --- | --- | --- | --- |
| 0 bytes | 1.129–1.229× / 1.129–1.229× | 144/160 | 0.702–0.705× / 0.702–0.705× | 0/96 |
| 1 byte | 1.166–1.234× / 1.166–1.234× | 153/160 | 0.676–0.801× / 0.675–0.801× | 0/96 |
| 2 bytes | 0.982–1.140× / 0.982–1.140× | 131/160 | 0.837–0.921× / 0.838–0.921× | 4/96 |
| 3 bytes | 1.107–1.209× / 1.106–1.209× | 160/160 | 1.098–1.105× / 1.098–1.105× | 95/96 |
| 4 bytes | 1.303–1.470× / 1.306–1.469× | 160/160 | 1.217–1.304× / 1.218–1.305× | 96/96 |
| 8 bytes | 1.719–1.800× / 1.719–1.800× | 160/160 | 2.214–2.259× / 2.214–2.257× | 96/96 |
| 64–65,535 bytes | 4.614–5.020× / 4.613–5.019× | 800/800 | 4.596–5.062× / 4.594–5.060× | 480/480 |
| Streaming cases | 3.922–4.904× / 3.922–4.903× | 640/640 | 4.909–5.048× / 4.907–5.046× | 384/384 |

## Empty call latency

Median nanoseconds per call include the common harness and call overhead. Each implementation made one million empty calls per timed interval.

| Runner | CPU | Makoto elapsed ns | Rust elapsed ns | Makoto CPU ns | Rust CPU ns |
| --- | --- | --- | --- | --- | --- |
| A1 | AMD EPYC 9V74 | 2.737 | 1.930 | 2.738 | 1.932 |
| A2 | AMD EPYC 9V74 | 2.731 | 1.921 | 2.732 | 1.921 |
| A3 | Intel Xeon 6975P-C | 1.560 | 1.928 | 1.561 | 1.928 |
| A4 | Intel Xeon Platinum 8573C | 1.675 | 1.929 | 1.675 | 1.929 |
| B1 | Intel Xeon 6975P-C | 1.615 | 1.870 | 1.615 | 1.870 |
| B2 | Intel Xeon 6975P-C | 1.561 | 1.737 | 1.562 | 1.738 |
| B3 | AMD EPYC 9V74 | 2.733 | 1.925 | 2.734 | 1.926 |
| B4 | Intel Xeon 6975P-C | 1.465 | 1.724 | 1.466 | 1.725 |

## All measured sizes

Each cell gives elapsed speedup / thread CPU speedup, followed by elapsed wins out of 32 pairs. The 1 MiB stream consists of sixteen writes of 65,535 bytes and one final write of 16 bytes.

### Production run A

| Operation | Message bytes | Bytes/write | A1 · AMD | A2 · AMD | A3 · Intel | A4 · Intel |
| --- | --- | --- | --- | --- | --- | --- |
| Whole | 0 | — | 0.705× / 0.705× (0/32) | 0.702× / 0.702× (0/32) | 1.229× / 1.229× (30/32) | 1.167× / 1.166× (31/32) |
| Whole | 1 | — | 0.801× / 0.801× (0/32) | 0.676× / 0.675× (0/32) | 1.166× / 1.166× (32/32) | 1.189× / 1.189× (32/32) |
| Whole | 2 | — | 0.921× / 0.921× (2/32) | 0.837× / 0.838× (2/32) | 1.140× / 1.140× (31/32) | 0.982× / 0.982× (12/32) |
| Whole | 3 | — | 1.105× / 1.105× (32/32) | 1.098× / 1.098× (31/32) | 1.150× / 1.150× (32/32) | 1.107× / 1.106× (32/32) |
| Whole | 4 | — | 1.304× / 1.305× (32/32) | 1.217× / 1.218× (32/32) | 1.308× / 1.308× (32/32) | 1.470× / 1.469× (32/32) |
| Whole | 5 | — | 1.358× / 1.357× (32/32) | 1.239× / 1.239× (32/32) | 1.134× / 1.134× (32/32) | 1.042× / 1.042× (28/32) |
| Whole | 6 | — | 1.705× / 1.705× (32/32) | 1.676× / 1.675× (32/32) | 1.259× / 1.259× (32/32) | 1.186× / 1.186× (32/32) |
| Whole | 7 | — | 1.943× / 1.943× (32/32) | 1.916× / 1.916× (32/32) | 1.540× / 1.540× (32/32) | 1.457× / 1.457× (32/32) |
| Whole | 8 | — | 2.259× / 2.257× (32/32) | 2.216× / 2.215× (32/32) | 1.749× / 1.749× (32/32) | 1.729× / 1.729× (32/32) |
| Whole | 15 | — | 1.785× / 1.784× (32/32) | 1.805× / 1.805× (32/32) | 1.815× / 1.814× (32/32) | 1.754× / 1.754× (32/32) |
| Whole | 16 | — | 2.197× / 2.196× (32/32) | 2.190× / 2.190× (32/32) | 1.902× / 1.902× (32/32) | 1.865× / 1.865× (32/32) |
| Whole | 31 | — | 3.009× / 3.009× (32/32) | 3.047× / 3.047× (32/32) | 2.860× / 2.860× (32/32) | 2.783× / 2.782× (32/32) |
| Whole | 64 | — | 4.596× / 4.594× (32/32) | 4.653× / 4.651× (32/32) | 4.692× / 4.691× (32/32) | 4.614× / 4.613× (32/32) |
| Whole | 256 | — | 4.990× / 4.986× (32/32) | 5.008× / 5.006× (32/32) | 4.844× / 4.843× (32/32) | 5.020× / 5.019× (32/32) |
| Whole | 1,024 | — | 5.042× / 5.041× (32/32) | 5.058× / 5.056× (32/32) | 4.823× / 4.822× (32/32) | 4.947× / 4.946× (32/32) |
| Whole | 4,096 | — | 5.057× / 5.055× (32/32) | 5.057× / 5.055× (32/32) | 4.816× / 4.815× (32/32) | 4.910× / 4.910× (32/32) |
| Whole | 65,535 | — | 5.060× / 5.058× (32/32) | 5.052× / 5.050× (32/32) | 4.844× / 4.837× (32/32) | 4.904× / 4.903× (32/32) |
| Stream | 65,535 | 64 | 4.909× / 4.907× (32/32) | 4.910× / 4.908× (32/32) | 4.730× / 4.729× (32/32) | 4.770× / 4.770× (32/32) |
| Stream | 65,535 | 1,024 | 5.037× / 5.035× (32/32) | 5.039× / 5.037× (32/32) | 4.811× / 4.810× (32/32) | 4.904× / 4.903× (32/32) |
| Stream | 65,535 | 4,096 | 5.041× / 5.039× (32/32) | 5.047× / 5.046× (32/32) | 4.839× / 4.838× (32/32) | 4.895× / 4.894× (32/32) |
| Stream | 1,048,576 | 65,535 | 5.043× / 5.042× (32/32) | 5.048× / 5.046× (32/32) | 3.936× / 3.937× (32/32) | 4.895× / 4.896× (32/32) |

### Production run B

| Operation | Message bytes | Bytes/write | B1 · Intel | B2 · Intel | B3 · AMD | B4 · Intel |
| --- | --- | --- | --- | --- | --- | --- |
| Whole | 0 | — | 1.159× / 1.159× (28/32) | 1.129× / 1.129× (26/32) | 0.705× / 0.705× (0/32) | 1.214× / 1.214× (29/32) |
| Whole | 1 | — | 1.199× / 1.199× (30/32) | 1.234× / 1.234× (28/32) | 0.801× / 0.801× (0/32) | 1.184× / 1.184× (31/32) |
| Whole | 2 | — | 1.099× / 1.098× (30/32) | 1.119× / 1.119× (30/32) | 0.911× / 0.911× (0/32) | 1.120× / 1.120× (28/32) |
| Whole | 3 | — | 1.209× / 1.209× (32/32) | 1.154× / 1.154× (32/32) | 1.102× / 1.102× (32/32) | 1.154× / 1.154× (32/32) |
| Whole | 4 | — | 1.357× / 1.357× (32/32) | 1.327× / 1.327× (32/32) | 1.301× / 1.301× (32/32) | 1.303× / 1.306× (32/32) |
| Whole | 5 | — | 1.146× / 1.146× (32/32) | 1.165× / 1.165× (32/32) | 1.327× / 1.327× (32/32) | 1.105× / 1.105× (31/32) |
| Whole | 6 | — | 1.277× / 1.276× (32/32) | 1.311× / 1.311× (32/32) | 1.675× / 1.675× (32/32) | 1.250× / 1.250× (32/32) |
| Whole | 7 | — | 1.503× / 1.503× (32/32) | 1.528× / 1.528× (32/32) | 1.908× / 1.908× (32/32) | 1.477× / 1.477× (32/32) |
| Whole | 8 | — | 1.771× / 1.771× (32/32) | 1.800× / 1.800× (32/32) | 2.214× / 2.214× (32/32) | 1.719× / 1.719× (32/32) |
| Whole | 15 | — | 1.795× / 1.795× (32/32) | 1.777× / 1.777× (32/32) | 1.759× / 1.759× (32/32) | 1.805× / 1.805× (32/32) |
| Whole | 16 | — | 1.922× / 1.922× (32/32) | 1.896× / 1.896× (32/32) | 2.184× / 2.183× (32/32) | 1.905× / 1.905× (32/32) |
| Whole | 31 | — | 2.827× / 2.826× (32/32) | 2.818× / 2.818× (32/32) | 3.060× / 3.059× (32/32) | 2.839× / 2.839× (32/32) |
| Whole | 64 | — | 4.675× / 4.674× (32/32) | 4.631× / 4.630× (32/32) | 4.638× / 4.637× (32/32) | 4.688× / 4.687× (32/32) |
| Whole | 256 | — | 4.840× / 4.840× (32/32) | 4.842× / 4.841× (32/32) | 4.996× / 4.992× (32/32) | 4.843× / 4.842× (32/32) |
| Whole | 1,024 | — | 4.832× / 4.831× (32/32) | 4.857× / 4.856× (32/32) | 5.048× / 5.044× (32/32) | 4.846× / 4.846× (32/32) |
| Whole | 4,096 | — | 4.818× / 4.816× (32/32) | 4.851× / 4.850× (32/32) | 5.062× / 5.060× (32/32) | 4.825× / 4.825× (32/32) |
| Whole | 65,535 | — | 4.837× / 4.836× (32/32) | 4.864× / 4.863× (32/32) | 5.047× / 5.045× (32/32) | 4.833× / 4.832× (32/32) |
| Stream | 65,535 | 64 | 4.726× / 4.725× (32/32) | 4.710× / 4.712× (32/32) | 4.916× / 4.915× (32/32) | 4.734× / 4.733× (32/32) |
| Stream | 65,535 | 1,024 | 4.814× / 4.813× (32/32) | 4.844× / 4.843× (32/32) | 5.041× / 5.039× (32/32) | 4.801× / 4.801× (32/32) |
| Stream | 65,535 | 4,096 | 4.843× / 4.842× (32/32) | 4.845× / 4.845× (32/32) | 5.032× / 5.030× (32/32) | 4.813× / 4.812× (32/32) |
| Stream | 1,048,576 | 65,535 | 3.922× / 3.922× (32/32) | 4.342× / 4.342× (32/32) | 5.048× / 5.046× (32/32) | 4.634× / 4.634× (32/32) |

## Raw measurements

Both workflows used the same package revision. The environment files record tool versions, binary and source digests, CPU models and system load. [Frozen package source](https://github.com/takemiyamakoto/makoto-crc24/tree/5d75332fd7f5bb68e08964b14187bf724804a022)

| Runner | CPU | Logical CPUs | Production artifact |
| --- | --- | --- | --- |
| A1 | AMD EPYC 9V74 | 4 | [Paired samples](results/v0.1.1/run-47336259537/linux-x86_64-samples-1/samples.csv) · [Environment](results/v0.1.1/run-47336259537/linux-x86_64-samples-1/environment.json) |
| A2 | AMD EPYC 9V74 | 4 | [Paired samples](results/v0.1.1/run-47336259537/linux-x86_64-samples-2/samples.csv) · [Environment](results/v0.1.1/run-47336259537/linux-x86_64-samples-2/environment.json) |
| A3 | Intel Xeon 6975P-C | 4 | [Paired samples](results/v0.1.1/run-47336259537/linux-x86_64-samples-3/samples.csv) · [Environment](results/v0.1.1/run-47336259537/linux-x86_64-samples-3/environment.json) |
| A4 | Intel Xeon Platinum 8573C | 4 | [Paired samples](results/v0.1.1/run-47336259537/linux-x86_64-samples-4/samples.csv) · [Environment](results/v0.1.1/run-47336259537/linux-x86_64-samples-4/environment.json) |
| B1 | Intel Xeon 6975P-C | 4 | [Paired samples](results/v0.1.1/run-47336273083/linux-x86_64-samples-1/samples.csv) · [Environment](results/v0.1.1/run-47336273083/linux-x86_64-samples-1/environment.json) |
| B2 | Intel Xeon 6975P-C | 4 | [Paired samples](results/v0.1.1/run-47336273083/linux-x86_64-samples-2/samples.csv) · [Environment](results/v0.1.1/run-47336273083/linux-x86_64-samples-2/environment.json) |
| B3 | AMD EPYC 9V74 | 4 | [Paired samples](results/v0.1.1/run-47336273083/linux-x86_64-samples-3/samples.csv) · [Environment](results/v0.1.1/run-47336273083/linux-x86_64-samples-3/environment.json) |
| B4 | Intel Xeon 6975P-C | 4 | [Paired samples](results/v0.1.1/run-47336273083/linux-x86_64-samples-4/samples.csv) · [Environment](results/v0.1.1/run-47336273083/linux-x86_64-samples-4/environment.json) |

## Method and reproduction

The harness runs on one thread and rotates through 16 preallocated messages and alignments. Both implementations receive identical input and alternate measurement order. Allocation, input generation and compilation occur outside the timed intervals. Rust uses release mode, optimization level 3, fat LTO and one code-generation unit. Clang compiles Makoto’s checked C output at `-O3`. [Timing harness](src/main.rs) · [Compiler flags](compare.py)

Every runner first checks both implementations against a separate bit-at-a-time oracle, including every one- and two-byte input. The performance gate requires median speedups above 1× on both clocks and at least 24 of 32 elapsed-time wins for every workload of 64 bytes or more. On Intel it also checks empty input and every tested size from three bytes upward. [Performance gate](compare.py) · [Pinned Rust crate](https://crates.io/crates/crc24/0.1.6)

The SHA-256 of the measured `src/crc24.mkt` is `b8319b7b81b4e5ca2ba5128a1bc4982bfc903138f22d359bdeb7585a5200f9d2`. Both runs used the personal Makoto compiler revision `7e2905821f6af0ba46633fea22c5ebf2e22b13fa4cef04b62c4cbd1e562bfb49`. From the tagged package checkout, follow the README to build the pinned compiler, put its release binaries on your path, and run the command below. [Pinned compiler source](https://github.com/takemiyamakoto/makoto/commit/7e2905821f6af0ba46633fea22c5ebf2e22b13fa4cef04b62c4cbd1e562bfb49) · [Build instructions](../README.md#test-and-benchmark)

```sh
python3 benchmark/compare.py --samples 32 --mib 4
```

The previous release has a separate benchmark report and raw measurements. [v0.1.0 results](https://github.com/takemiyamakoto/makoto-crc24/blob/v0.1.0/benchmark/RESULTS.md)

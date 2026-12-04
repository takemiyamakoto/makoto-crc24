# CRC-24/OPENPGP for Makoto

Compute a 24-bit OpenPGP checksum in one call or across successive chunks. This Kamotsu source library ports the byte-oriented API of Sebastian Gesemann’s Rust crate `crc24` 0.1.6. The implementation, including the lookup tables, is Makoto. It has no runtime dependencies or capability grants. [Rust crate](https://crates.io/crates/crc24/0.1.6) · [OpenPGP checksum specification](https://www.rfc-editor.org/rfc/rfc4880#section-6.1)

With GCC and the Makoto compiler pinned for v0.1.2, Intel Xeon runners measured **1.10–1.22×** Rust’s speed for empty input, **1.26–1.36×** for three bytes and **1.38–1.46×** for four bytes. The two-byte checksum also beat Rust on all three Xeon Platinum 8573C runs (1.02–1.03×). On two AMD EPYC 9V74 runners, GCC beat Rust for zero, one and two bytes. Production whole-message and streaming workloads of 64 bytes and larger measured **3.54–5.07×** across GCC and Clang. [v0.1.2 results, including short-input losses and raw samples](benchmark/RESULTS-v0.1.2.md) · [v0.1.1 measurements](benchmark/RESULTS.md)

## Use

Clone the tagged package alongside your application.

```sh
git clone --branch v0.1.2 https://github.com/takemiyamakoto/makoto-crc24.git
```

Add the path to your application's `Kamotsu.toml`.

```toml
[dependencies]
crc24 = { path = "../makoto-crc24" }
```

Declare the module in the application and pass a borrowed byte slice.

```rust
mod crc24;

fn main() -> u8 {
    let digits = b"123456789";
    let checksum = crc24::hash_raw(&digits);
    if checksum == 0x21cf02 { 0 } else { 1 }
}
```

The checksum of the nine ASCII digits is `0x21cf02`. The empty input yields `0xb704ce`. Makoto 0.1 allows up to 65,535 bytes in each slice. To process a longer message, feed successive slices to `update` and carry the returned state forward.

| Rust 0.1.6 | Makoto |
| --- | --- |
| `hash_raw(bytes)` | `crc24::hash_raw(&bytes)` |
| `Crc24Hasher::new()` or `default()` | `crc24::new()` returns the initial state |
| `Crc24Hasher::init(seed)` | `crc24::init(seed)` keeps the low 24 bits of a `u32` |
| `hasher.write(bytes)` | `state = crc24::update(state, &bytes)` |
| `hasher.finish()` | `crc24::finish(state)` returns the checksum as a `u64` |

Each eight-byte block advances the CRC with eight independent lookups. The eight byte positions share one 8 KiB table. The first four rows include successive contributions of the OpenPGP seed, so one- through four-byte calls can combine their table entries directly. An eight-byte message uses a direct fold across the eight positions. The internal remainder occupies the high 24 bits of a word, so shifting discards each consumed byte. Callers receive the usual low 24 bits. The generator derives the table from the polynomial `0x864cfb`. Run `python3 tools/generate_tables.py --check` to check the committed values.

## Test and benchmark

To reproduce the native benchmark, use Python 3, Cargo and a C compiler. The pinned Makoto compiler optimizes read-only integer lookup helpers and the empty-slice return. The Linux workflow runs Clang and GCC against the same Rust crate, inputs and optimization profile on each worker. [Personal compiler revision](https://github.com/takemiyamakoto/makoto/commit/ac7156fb1e8f80d716e2ca5cac5ee4b8f2660b4555659c154eca5c96e9069fb1)

```sh
mkdir -p target/benchmark-compiler
curl -fsSL https://codeload.github.com/takemiyamakoto/makoto/tar.gz/ac7156fb1e8f80d716e2ca5cac5ee4b8f2660b4555659c154eca5c96e9069fb1 -o target/benchmark-compiler/source.tar.gz
(cd target/benchmark-compiler && echo '69000fdcd40731d94e550a17131dba7d8df31a7188f7c4538b0280bd7be3e626  source.tar.gz' | shasum -a 256 -c -)
tar -xzf target/benchmark-compiler/source.tar.gz --strip-components=1 -C target/benchmark-compiler
(cd target/benchmark-compiler && cargo build --locked --release -p kamotsu -p makotoc)
export PATH="$PWD/target/benchmark-compiler/target/release:$PATH"
kamotsu check
kamotsu test --native
CC=clang python3 benchmark/compare.py --samples 32 --out target/benchmark/clang
CC=gcc python3 benchmark/compare.py --samples 32 --out target/benchmark/gcc
```

The differential test compares the compiled Makoto functions with both the pinned Rust crate and a separate bit-at-a-time implementation. It covers every one- and two-byte message, split writes, custom seeds, unaligned buffers, all block tails and larger patterned inputs. The benchmark uses the same preallocated messages and a common timing harness. [Full results and raw samples](benchmark/RESULTS-v0.1.2.md) · [Benchmark driver](benchmark/compare.py) · [Code-placement control](benchmark/LAYOUT.md)

## Verify the release

The v0.1.2 release includes the portable Kamotsu Core artifact, its Ofuda certificate, the matching lock and the replay evidence. To verify the download, use the tagged source checkout and the ARM64 macOS Kamotsu 0.1.0 distribution with Lean 4.30.0. Run these commands from the checkout.

```sh
mkdir -p target/download target/verify
gh release download v0.1.2 --repo takemiyamakoto/makoto-crc24 --pattern 'crc24-0.1.2-kamotsu.tar.gz*' --dir target/download
(cd target/download && shasum -a 256 -c crc24-0.1.2-kamotsu.tar.gz.sha256)
tar -xzf target/download/crc24-0.1.2-kamotsu.tar.gz -C target/verify
kamotsu verify target/verify/crc24.ofuda target/verify/crc24
```

Replay checks the generated safety and contract obligations, including bounds, loop progress, seed normalization and the empty-input result. General agreement with Rust’s OpenPGP checksum is exercised by the differential suite. The release workflow also rebuilds from the lock and compares the Core artifact byte for byte. All 143 generated obligations were proved with an empty assumption ledger. [Verification workflow](.github/workflows/release-check.yml)

## License

Apache License 2.0. [License text](LICENSE)

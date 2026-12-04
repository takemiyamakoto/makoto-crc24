# CRC-24/OPENPGP for Makoto

Compute a 24-bit OpenPGP checksum in one call or across successive chunks. This Kamotsu source library ports the byte-oriented API of Sebastian Gesemann’s Rust crate `crc24` 0.1.6. The implementation, including the lookup tables, is Makoto. It has no runtime dependencies or capability grants. [Rust crate](https://crates.io/crates/crc24/0.1.6) · [OpenPGP checksum specification](https://www.rfc-editor.org/rfc/rfc4880#section-6.1)

Across five Intel Xeon runners, Makoto was **1.13–1.23× as fast as Rust for empty input**, **1.11–1.21× for three bytes** and **1.30–1.47× for four bytes**. The eight Intel and AMD runners measured **4.60–5.06×** for whole messages from 64 to 65,535 bytes and **3.92–5.05×** for streams. Rust was faster on two-byte messages on the Xeon Platinum 8573C and on messages of zero, one and two bytes on the AMD EPYC 9V74. [Benchmark results and raw samples](benchmark/RESULTS.md)

## Use

Clone the tagged package alongside your application.

```sh
git clone --branch v0.1.1 https://github.com/takemiyamakoto/makoto-crc24.git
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

The package uses Makoto 0.1. The Intel measurements use a personal revision of the Makoto C backend that lets an empty slice return a constant without taking a jump. To reproduce the benchmark, run these commands from the package root with Python 3, Clang, Cargo and Rust 1.94 or later. [Compiler change](https://github.com/takemiyamakoto/makoto/commit/7e2905821f6af0ba46633fea22c5ebf2e22b13fa4cef04b62c4cbd1e562bfb49)

```sh
mkdir -p target/benchmark-compiler
curl -fsSL https://codeload.github.com/takemiyamakoto/makoto/tar.gz/7e2905821f6af0ba46633fea22c5ebf2e22b13fa4cef04b62c4cbd1e562bfb49 -o target/benchmark-compiler/source.tar.gz
(cd target/benchmark-compiler && echo '4b84670afc1cac4334abc0710be994598ed31fca3ee7ae06304bd80d93d5a06f  source.tar.gz' | shasum -a 256 -c -)
tar -xzf target/benchmark-compiler/source.tar.gz --strip-components=1 -C target/benchmark-compiler
(cd target/benchmark-compiler && cargo build --locked --release -p kamotsu -p makotoc)
export PATH="$PWD/target/benchmark-compiler/target/release:$PATH"
kamotsu check
kamotsu test --native
python3 benchmark/compare.py --samples 32
```

The differential test compares the compiled Makoto functions with both the pinned Rust crate and a separate bit-at-a-time implementation. It covers every one- and two-byte message, split writes, custom seeds, unaligned buffers, all block tails and larger patterned inputs. The benchmark uses the same preallocated messages and a common timing harness. [Full results and raw samples](benchmark/RESULTS.md) · [Benchmark driver](benchmark/compare.py) · [Code-placement control](benchmark/LAYOUT.md)

## Verify the release

The v0.1.1 release includes the portable Kamotsu Core artifact, its Ofuda certificate, the matching lock and the replay evidence. To verify the download, use the tagged source checkout and the ARM64 macOS Kamotsu 0.1.0 distribution with Lean 4.30.0. Run these commands from the checkout.

```sh
mkdir -p target/download target/verify
gh release download v0.1.1 --repo takemiyamakoto/makoto-crc24 --pattern 'crc24-0.1.1-kamotsu.tar.gz*' --dir target/download
(cd target/download && shasum -a 256 -c crc24-0.1.1-kamotsu.tar.gz.sha256)
tar -xzf target/download/crc24-0.1.1-kamotsu.tar.gz -C target/verify
kamotsu verify target/verify/crc24.ofuda target/verify/crc24
```

Replay checks the generated safety and contract obligations, including bounds, loop progress, seed normalization and the empty-input result. General agreement with Rust’s OpenPGP checksum is exercised by the differential suite. The release workflow also rebuilds from the lock and compares the Core artifact byte for byte. All 143 generated obligations were proved with an empty assumption ledger. [Verification workflow](.github/workflows/release-check.yml)

## License

Apache License 2.0. [License text](LICENSE)

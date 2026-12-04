# CRC-24/OPENPGP for Makoto

Compute a 24-bit OpenPGP checksum in one call or across successive chunks. This Kamotsu source library ports the byte-oriented API of Sebastian Gesemann’s Rust crate `crc24` 0.1.6. The implementation, including the lookup tables, is Makoto. It has no runtime dependencies or capability grants. [Rust crate](https://crates.io/crates/crc24/0.1.6) · [OpenPGP checksum specification](https://www.rfc-editor.org/rfc/rfc4880#section-6.1)

For 4,096-byte messages, the Makoto port ran **4.5× faster** than the Rust crate on both AMD EPYC and Intel Xeon. A 1 MiB stream ran **4.49× faster on AMD and 4.03× faster on Intel** when split into 65,535-byte writes. Tiny inputs varied by CPU. [Benchmark results](benchmark/RESULTS.md)

## Use

Clone the tagged package alongside your application.

```sh
git clone --branch v0.1.0 https://github.com/takemiyamakoto/makoto-crc24.git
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

Each eight-byte block advances the CRC with eight independent table lookups. An optional four-byte step and a byte-at-a-time loop handle the remainder. One-shot inputs shorter than eight bytes use direct table lookups. A 1 KiB table incorporates the OpenPGP seed for one- and two-byte inputs. The table generator derives the entries from the OpenPGP polynomial `0x864cfb`. Check the committed values with `python3 tools/generate_tables.py --check`.

## Test and benchmark

Run these commands at the package root with Kamotsu and makotoc on your path. The comparison also uses Python 3, Clang and Cargo with Rust 2024 support.

```sh
kamotsu check
kamotsu test --native
python3 benchmark/compare.py --check-only
python3 benchmark/compare.py
```

The differential test compares the compiled Makoto functions with both the pinned Rust crate and a separate bit-at-a-time implementation. It covers every one- and two-byte message, split writes, custom seeds, unaligned buffers, all block tails and larger patterned inputs. The benchmark uses the same preallocated messages and a common timing harness. [Full results and raw samples](benchmark/RESULTS.md) · [Benchmark driver](benchmark/compare.py)

## Verify the release

The v0.1.0 release includes the portable Kamotsu Core artifact, its Ofuda certificate, the matching lock and the replay evidence. To verify the download, use the tagged source checkout and the ARM64 macOS Kamotsu 0.1.0 distribution with Lean 4.30.0. Run these commands from the checkout.

```sh
mkdir -p target/download target/verify
gh release download v0.1.0 --repo takemiyamakoto/makoto-crc24 --pattern 'crc24-0.1.0-kamotsu.tar.gz' --dir target/download
tar -xzf target/download/crc24-0.1.0-kamotsu.tar.gz -C target/verify
kamotsu verify target/verify/crc24.ofuda target/verify/crc24
```

Replay checks the generated safety and contract obligations, including bounds, loop progress, seed normalization and the empty-input result. General agreement with Rust’s OpenPGP checksum is exercised by the differential suite. The release workflow also rebuilds from the lock and compares the Core artifact byte for byte. [Verification workflow](.github/workflows/release-check.yml)

## License

Apache License 2.0. [License text](LICENSE)

# CRC-24/OPENPGP for Makoto

Compute a 24-bit OpenPGP checksum in one call or across successive chunks. This Kamotsu source library ports the byte-oriented API of Sebastian Gesemann’s Rust crate `crc24` 0.1.6. The implementation, including the lookup tables, is Makoto. It has no runtime dependencies or capability grants. [Rust crate](https://crates.io/crates/crc24/0.1.6) · [OpenPGP checksum specification](https://www.rfc-editor.org/rfc/rfc4880#section-6.1)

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

The checksum of the nine ASCII digits is `0x21cf02`. The empty input yields `0xb704ce`.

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

The differential test compares the compiled Makoto functions with both the pinned Rust crate and a separate bit-at-a-time implementation. It covers every one- and two-byte message, split writes, custom seeds, unaligned buffers, all block tails and larger patterned inputs. The benchmark uses the same preallocated messages and a common timing harness. [Benchmark driver](benchmark/compare.py)

## License

Apache License 2.0. [License text](LICENSE)

//! Conformance oracle and single-threaded, in-process comparison.
use crc24::Crc24Hasher;
use std::{hash::Hasher, hint::black_box, time::Instant};

type Operation = unsafe extern "C" fn(u32, *const u8, usize, usize) -> u64;

unsafe extern "C" {
    fn port_new() -> u32;
    fn port_init(seed: u32) -> u32;
    fn port_finish(state: u32) -> u64;
    fn port_update(state: u32, bytes: *const u8, size: usize) -> u32;
    fn port_hash(seed: u32, bytes: *const u8, size: usize, chunk: usize) -> u64;
    fn port_stream(seed: u32, bytes: *const u8, size: usize, chunk: usize) -> u64;
    fn thread_cpu_ns() -> u64;
    fn prepare_thread();
}

// Both targets use C-ABI entry points behind opaque function pointers.
// LTO lets Rust optimize through the actual upstream crate inside each wrapper.
#[inline(never)]
unsafe extern "C" fn rust_hash(_: u32, p: *const u8, n: usize, _: usize) -> u64 {
    crc24::hash_raw(unsafe { std::slice::from_raw_parts(p, n) }).into()
}

#[inline(never)]
unsafe extern "C" fn rust_stream(seed: u32, p: *const u8, n: usize, chunk: usize) -> u64 {
    let mut h = Crc24Hasher::init(seed);
    for part in unsafe { std::slice::from_raw_parts(p, n) }.chunks(chunk) {
        h.write(part);
    }
    h.finish()
}

fn run(op: Operation, seed: u32, bytes: &[u8], chunk: usize) -> u64 {
    // All callers supply a live slice for the duration of the call. The streaming
    // operations receive a positive chunk size. Empty slices have non-null pointers.
    unsafe { op(seed, bytes.as_ptr(), bytes.len(), chunk) }
}

fn reference(seed: u32, data: &[u8]) -> u32 {
    let mut crc = seed & 0xffffff;
    for &byte in data {
        crc ^= u32::from(byte) << 16;
        for _ in 0..8 {
            crc = (crc << 1) ^ if crc & 0x800000 != 0 { 0x864cfb } else { 0 };
        }
    }
    crc & 0xffffff
}

const INITIAL: u32 = 0xb704ce;
// Makoto 0.1 can borrow at most 65,535 elements in one slice.
const MAX_SLICE: usize = 65535;

fn random_bytes(n: usize) -> Vec<u8> {
    let mut state = 0x2a508ae14df119a3_u64;
    (0..n)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            (state >> 24) as u8
        })
        .collect()
}

fn check_raw(data: &[u8]) {
    assert!(data.len() <= MAX_SLICE);
    let expected = reference(INITIAL, data) as u64;
    assert_eq!(run(rust_hash, 0, data, 0), expected);
    assert_eq!(
        run(port_hash, 0, data, 0),
        expected,
        "raw len {}",
        data.len()
    );
}

fn check_split(seed: u32, data: &[u8], split: usize) {
    assert!(split <= MAX_SLICE && data.len() - split <= MAX_SLICE);
    let mut h = Crc24Hasher::init(seed);
    let mut state = unsafe { port_init(seed) };
    for chunk in [&data[..split], &[][..], &data[split..]] {
        h.write(chunk);
        state = unsafe { port_update(state, chunk.as_ptr(), chunk.len()) };
        assert_eq!(
            unsafe { port_finish(state) },
            h.finish(),
            "seed {seed:#x}, split {split}"
        );
    }
    assert_eq!(h.finish(), u64::from(reference(seed, data)));
}

fn conformance() {
    assert_eq!(unsafe { port_new() }, INITIAL);
    assert_eq!(
        unsafe { port_finish(port_new()) },
        Crc24Hasher::new().finish()
    );
    assert_eq!(run(port_hash, 0, b"123456789", 0), 0x21cf02);
    check_raw(&[]);
    for a in 0..=255u8 {
        check_raw(&[a]);
        for b in 0..=255u8 {
            check_raw(&[a, b]);
        }
    }

    // Exercise every table entry through the compiled eight-byte path. With
    // zero bytes, each bit of the incoming state is tested independently too.
    for lane in 0..8 {
        let mut block = [0; 8];
        for byte in 0..=255 {
            block[lane] = byte;
            check_split(0, &block, block.len());
        }
    }
    for bit in 0..32 {
        check_split(1 << bit, &[0; 8], 8);
    }

    let bytes = random_bytes(65535 + 16);
    for len in 0..=72 {
        for offset in 0..16 {
            let data = &bytes[offset..offset + len];
            check_raw(data);
            for split in 0..=len {
                let seed = [0, INITIAL, 0xffffff, 0xdeadbeef, u32::MAX][split % 5];
                check_split(seed, data, split);
            }
        }
    }
    for filler in [None, Some(0), Some(255)] {
        let arena = filler
            .map(|x| vec![x; bytes.len()])
            .unwrap_or_else(|| bytes.clone());
        for len in [255, 256, 257, 1023, 1024, 4095, 4096, 4097, 65535] {
            let data = &arena[1..1 + len];
            check_raw(data);
            for seed in [0, INITIAL, 1, u32::MAX, 0x12345678] {
                check_split(seed, data, len / 3);
                for chunk in [1, 7, 8, 15, 16, 31, 64, 511, 1024, 4096] {
                    assert_eq!(
                        run(port_stream, seed, data, chunk),
                        run(rust_stream, seed, data, chunk)
                    );
                }
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Sample {
    wall: u128,
    cpu: u64,
    checksum: u64,
}

#[inline(never)]
fn measure(op: Operation, arena: &[u8], size: usize, chunk: usize, count: usize) -> Sample {
    let op = black_box(op);
    let mut checksum = 0u64;
    let cpu = unsafe { thread_cpu_ns() };
    let start = Instant::now();
    for i in 0..count {
        // Rotate across 16 different messages and alignments. No allocation or
        // data generation occurs inside the timed interval.
        let slot = i % 16;
        let start = slot * (size + 16) + slot;
        let data = black_box(&arena[start..start + size]);
        let seed = (i as u32).wrapping_mul(0x9e3779b9);
        checksum = checksum.wrapping_add(black_box(run(op, seed, data, chunk)));
    }
    let wall = start.elapsed().as_nanos();
    Sample {
        wall,
        cpu: unsafe { thread_cpu_ns() } - cpu,
        checksum,
    }
}

fn benchmark(samples: usize, mib: usize) {
    println!(
        "mode,bytes,chunk,pair,first,calls,makoto_wall_ns,rust_wall_ns,makoto_cpu_ns,rust_cpu_ns,checksum"
    );
    let raw = [
        0, 1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 31, 64, 256, 1024, 4096, MAX_SLICE,
    ];
    let cases = raw.map(|size| (size, 0)).into_iter().chain([
        (MAX_SLICE, 64),
        (MAX_SLICE, 1024),
        (MAX_SLICE, 4096),
        (1048576, MAX_SLICE),
    ]);
    for (size, chunk) in cases {
        assert!(if chunk == 0 {
            size <= MAX_SLICE
        } else {
            chunk <= MAX_SLICE
        });
        let (mode, m, r): (_, Operation, Operation) = if chunk == 0 {
            ("raw", port_hash, rust_hash)
        } else {
            ("stream", port_stream, rust_stream)
        };
        let arena = random_bytes((size + 16) * 16);
        for slot in 0..16 {
            let start = slot * (size + 16) + slot;
            let input = &arena[start..start + size];
            assert_eq!(
                run(m, slot as u32, input, chunk),
                run(r, slot as u32, input, chunk)
            );
        }
        let count = (mib * 1024 * 1024 / size.max(1)).clamp(16, 1_000_000);
        let warm = count.clamp(1, 256);
        assert_eq!(
            measure(m, &arena, size, chunk, warm).checksum,
            measure(r, &arena, size, chunk, warm).checksum
        );
        for pair in 0..samples {
            let (first, mk, rs) = if pair % 2 == 0 {
                let rs = measure(r, &arena, size, chunk, count);
                ("rust", measure(m, &arena, size, chunk, count), rs)
            } else {
                let mk = measure(m, &arena, size, chunk, count);
                ("makoto", mk, measure(r, &arena, size, chunk, count))
            };
            assert_eq!(mk.checksum, rs.checksum);
            println!(
                "{mode},{size},{chunk},{pair},{first},{count},{},{},{},{},{}",
                mk.wall, rs.wall, mk.cpu, rs.cpu, mk.checksum
            );
        }
    }
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    conformance();
    eprintln!("CRC-24 differential conformance passed");
    if args[1] != "--check-only" {
        unsafe { prepare_thread() };
        benchmark(args[1].parse().unwrap(), args[2].parse().unwrap());
    }
}

// Rattle's Rust dialect. No functional proof claim for framing or I/O.
// One fixed-width little-endian request and reply at a time. Invalid input
// closes the stream so that no subsequent command can reuse a partial reply.
use std::io::{self, Read, Write};

fn quantity(q: u32) -> bool {
    q > 0 && q <= 1_000_000
}

fn price(p: u32) -> bool {
    p > 0 && p <= 100_000_000
}

fn decide(op: u32, a: u32, b: u32, c: u32, d: u32, e: u32) -> Option<[u64; 5]> {
    match op {
        1 if quantity(a) && quantity(b) && c == 0 && d == 0 && e == 0 => {
            Some([hbr::fill(a, b) as u64, 0, 0, 0, 0])
        }
        2 if quantity(a) && quantity(b) && a <= b && price(c) && price(d) && c <= d && e == 0 => {
            let (refund, held, credit, cost, stock) = hbr::settle(a, b, c, d);
            Some([refund, held, credit as u64, cost, stock as u64])
        }
        3 if a <= 1
            && price(b)
            && price(d)
            && c > 0
            && c <= 1024
            && e > 0
            && e <= 1024
            && c != e =>
        {
            Some([hbr::first(a == 1, b, c, d, e) as u64, 0, 0, 0, 0])
        }
        4 if a <= 1 && b <= 1_000_000 && price(c) && d == 0 && e == 0 => {
            let (cash, stock, remaining) = hbr::release(a == 1, b, c);
            Some([cash, stock as u64, remaining as u64, 0, 0])
        }
        _ => None,
    }
}

fn main() {
    let mut input = io::stdin();
    let mut output = io::stdout();
    let mut frame = [0u8; 32];
    while input.read_exact(&mut frame).is_ok() {
        let mut words = [0u32; 8];
        for i in 0..8 {
            let k = i * 4;
            words[i] = u32::from_le_bytes([frame[k], frame[k + 1], frame[k + 2], frame[k + 3]]);
        }
        if words[0] != 1 || words[2] == 0 {
            return;
        }
        let Some(values) = decide(words[1], words[3], words[4], words[5], words[6], words[7])
        else {
            return;
        };
        let mut response = [0u8; 52];
        response[..12].copy_from_slice(&frame[..12]);
        for i in 0..5 {
            let k = 12 + i * 8;
            response[k..k + 8].copy_from_slice(&values[i].to_le_bytes());
        }
        if output.write_all(&response).is_err() || output.flush().is_err() {
            return;
        }
    }
}

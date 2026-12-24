// Single-threaded browser benchmark. JS owns histogram updates between scans.
// The final slot holds the P95 bin after each synchronous call.
#[unsafe(no_mangle)]
pub static mut BINS: [u32; 10002] = [0; 10002];

#[unsafe(no_mangle)]
pub extern "C" fn scan(count: u32, top: u32) -> u32 {
    if count == 0 || top > 10000 {
        return 0;
    }
    let slow = count.div_ceil(100);
    let mut remaining = slow;
    let mut rank = count / 20 + 1;
    let mut sum = 0_u64;
    for i in (0..=top).rev() {
        // No JS callback or memory growth during the scan.
        let n = unsafe { BINS[i as usize] };
        let take = n.min(remaining);
        sum += u64::from(take) * u64::from(i);
        remaining -= take;
        if n >= rank {
            unsafe { BINS[10001] = i };
            break;
        }
        rank -= n;
    }
    if sum == 0 {
        0
    } else {
        ((10000 * u64::from(slow) + sum / 2) / sum) as u32
    }
}

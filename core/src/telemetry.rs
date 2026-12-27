//! Live Linux system telemetry reader directly from `/proc` (zero external crates).
//! Measures RAM, Swap, CPU load, Disk availability, and Linux Pressure Stall Information (PSI).

use std::fs;
use std::process::Command;
use std::thread;
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct SystemStatus {
    pub ram_total_mb: f64,
    pub ram_used_mb: f64,
    pub ram_pct: f64,
    pub swap_total_mb: f64,
    pub swap_used_mb: f64,
    pub swap_pct: f64,
    pub cpu_pct: f64,
    pub disk_total_gb: f64,
    pub disk_free_gb: f64,
    pub disk_pct: f64,
    pub load_1m: f64,
    pub psi_mem_avg10: f64,
    pub psi_cpu_avg10: f64,
    pub health_level: &'static str,
}

pub fn read_status() -> SystemStatus {
    let (ram_total_kb, ram_avail_kb, swap_total_kb, swap_free_kb) = read_meminfo();
    let ram_used_kb = ram_total_kb.saturating_sub(ram_avail_kb);
    let swap_used_kb = swap_total_kb.saturating_sub(swap_free_kb);

    let ram_pct = pct(ram_used_kb as f64, ram_total_kb as f64);
    let swap_pct = pct(swap_used_kb as f64, swap_total_kb as f64);
    let cpu_pct = measure_cpu_pct();
    let (disk_total_b, disk_free_b) = read_root_disk_bytes();
    let disk_used_b = disk_total_b.saturating_sub(disk_free_b);
    let disk_pct = pct(disk_used_b as f64, disk_total_b as f64);

    let load_1m = read_load_1m();
    let psi_mem_avg10 = read_psi_avg10("/proc/pressure/memory");
    let psi_cpu_avg10 = read_psi_avg10("/proc/pressure/cpu");

    let health_level = if ram_pct >= 84.0 || disk_pct >= 92.0 || psi_mem_avg10 >= 15.0 {
        "high"
    } else if ram_pct >= 68.0 || disk_pct >= 82.0 || cpu_pct >= 75.0 {
        "warn"
    } else {
        "ok"
    };

    SystemStatus {
        ram_total_mb: round1(ram_total_kb as f64 / 1024.0),
        ram_used_mb: round1(ram_used_kb as f64 / 1024.0),
        ram_pct: round1(ram_pct),
        swap_total_mb: round1(swap_total_kb as f64 / 1024.0),
        swap_used_mb: round1(swap_used_kb as f64 / 1024.0),
        swap_pct: round1(swap_pct),
        cpu_pct: round1(cpu_pct),
        disk_total_gb: round1(disk_total_b as f64 / 1_073_741_824.0),
        disk_free_gb: round1(disk_free_b as f64 / 1_073_741_824.0),
        disk_pct: round1(disk_pct),
        load_1m: round2(load_1m),
        psi_mem_avg10: round2(psi_mem_avg10),
        psi_cpu_avg10: round2(psi_cpu_avg10),
        health_level,
    }
}

fn pct(used: f64, total: f64) -> f64 {
    if total <= 0.0 { 0.0 } else { (used / total * 100.0).clamp(0.0, 100.0) }
}

fn round1(v: f64) -> f64 { (v * 10.0).round() / 10.0 }
fn round2(v: f64) -> f64 { (v * 100.0).round() / 100.0 }

fn read_meminfo() -> (u64, u64, u64, u64) {
    let mut mem_total = 0u64;
    let mut mem_avail = 0u64;
    let mut swap_total = 0u64;
    let mut swap_free = 0u64;

    if let Ok(txt) = fs::read_to_string("/proc/meminfo") {
        for line in txt.lines() {
            let mut it = line.split_whitespace();
            let Some(k) = it.next() else { continue };
            let Some(v) = it.next().and_then(|s| s.parse::<u64>().ok()) else { continue };
            match k {
                "MemTotal:" => mem_total = v,
                "MemAvailable:" => mem_avail = v,
                "SwapTotal:" => swap_total = v,
                "SwapFree:" => swap_free = v,
                _ => {}
            }
        }
    }
    (mem_total, mem_avail, swap_total, swap_free)
}

fn read_cpu_ticks() -> Option<(u64, u64)> {
    let txt = fs::read_to_string("/proc/stat").ok()?;
    let line = txt.lines().next()?;
    let nums: Vec<u64> = line
        .split_whitespace()
        .skip(1)
        .filter_map(|s| s.parse::<u64>().ok())
        .collect();
    if nums.len() < 5 {
        return None;
    }
    let idle = nums[3].saturating_add(nums[4]);
    let total: u64 = nums.iter().copied().sum();
    Some((idle, total))
}

fn measure_cpu_pct() -> f64 {
    let Some((i1, t1)) = read_cpu_ticks() else { return 0.0 };
    thread::sleep(Duration::from_millis(80));
    let Some((i2, t2)) = read_cpu_ticks() else { return 0.0 };
    let dt = t2.saturating_sub(t1);
    if dt == 0 {
        return 0.0;
    }
    let di = i2.saturating_sub(i1);
    ((dt.saturating_sub(di)) as f64 / dt as f64 * 100.0).clamp(0.0, 100.0)
}

fn read_load_1m() -> f64 {
    fs::read_to_string("/proc/loadavg")
        .ok()
        .and_then(|s| s.split_whitespace().next()?.parse::<f64>().ok())
        .unwrap_or(0.0)
}

fn read_psi_avg10(path: &str) -> f64 {
    let Ok(txt) = fs::read_to_string(path) else { return 0.0 };
    for line in txt.lines() {
        if line.starts_with("some ") {
            for part in line.split_whitespace() {
                if let Some(val) = part.strip_prefix("avg10=") {
                    if let Ok(n) = val.parse::<f64>() {
                        return n;
                    }
                }
            }
        }
    }
    0.0
}

fn read_root_disk_bytes() -> (u64, u64) {
    let target = std::env::var("HOME").unwrap_or_else(|_| "/".into());
    if let Ok(out) = Command::new("stat")
        .args(["-f", "-c", "%S %b %a", &target])
        .output()
    {
        if let Ok(s) = String::from_utf8(out.stdout) {
            let parts: Vec<u64> = s.split_whitespace().filter_map(|t| t.parse().ok()).collect();
            if parts.len() == 3 {
                return (parts[0].saturating_mul(parts[1]), parts[0].saturating_mul(parts[2]));
            }
        }
    }
    (0, 0)
}


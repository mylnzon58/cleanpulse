//! Minimal zero-dependency JSON serializer for clean Core <-> UI IPC.

use crate::cleaner::{CategoryScan, CleanReport, ScanReport};
use crate::processes::ProcEntry;
use crate::telemetry::SystemStatus;

fn esc(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {}
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn categories_json(cats: &[CategoryScan]) -> String {
    let items: Vec<String> = cats
        .iter()
        .map(|c| {
            format!(
                "{{\"id\":{},\"label\":{},\"description\":{},\"default_enabled\":{},\"bytes\":{},\"files\":{}}}",
                esc(c.id),
                esc(c.label),
                esc(c.description),
                c.default_enabled,
                c.bytes,
                c.files
            )
        })
        .collect();
    format!("[{}]", items.join(","))
}

pub fn status_json(st: &SystemStatus) -> String {
    format!(
        "{{\"ram_total_mb\":{:.1},\"ram_used_mb\":{:.1},\"ram_pct\":{:.1},\"swap_total_mb\":{:.1},\"swap_used_mb\":{:.1},\"swap_pct\":{:.1},\"cpu_pct\":{:.1},\"disk_total_gb\":{:.1},\"disk_free_gb\":{:.1},\"disk_pct\":{:.1},\"load_1m\":{:.2},\"psi_mem_avg10\":{:.2},\"psi_cpu_avg10\":{:.2},\"health_level\":{}}}",
        st.ram_total_mb,
        st.ram_used_mb,
        st.ram_pct,
        st.swap_total_mb,
        st.swap_used_mb,
        st.swap_pct,
        st.cpu_pct,
        st.disk_total_gb,
        st.disk_free_gb,
        st.disk_pct,
        st.load_1m,
        st.psi_mem_avg10,
        st.psi_cpu_avg10,
        esc(st.health_level)
    )
}

pub fn scan_json(r: &ScanReport) -> String {
    format!(
        "{{\"total_bytes\":{},\"total_files\":{},\"categories\":{}}}",
        r.total_bytes,
        r.total_files,
        categories_json(&r.categories)
    )
}

pub fn clean_json(r: &CleanReport) -> String {
    format!(
        "{{\"freed_bytes\":{},\"removed_files\":{},\"skipped_entries\":{},\"categories\":{}}}",
        r.freed_bytes,
        r.removed_files,
        r.skipped_entries,
        categories_json(&r.categories)
    )
}

pub fn processes_json(list: &[ProcEntry]) -> String {
    let items: Vec<String> = list
        .iter()
        .map(|p| {
            format!(
                "{{\"pid\":{},\"name\":{},\"state\":{},\"rss_mb\":{:.1},\"unstable_reason\":{},\"can_stop\":{}}}",
                p.pid,
                esc(&p.name),
                esc(&p.state.to_string()),
                p.rss_mb,
                esc(p.unstable_reason),
                p.can_stop
            )
        })
        .collect();
    format!("{{\"processes\":[{}]}}", items.join(","))
}

pub fn result_json(ok: bool, message: &str) -> String {
    format!("{{\"ok\":{},\"message\":{}}}", ok, esc(message))
}


//! User-space process inspector and safe graceful stopper (POLA-first).
//! Detects zombies, high-RAM consumers, and unstable/runaway processes owned by the current UID,
//! while explicitly shielding desktop infrastructure from accidental termination.

use crate::safety::current_uid;
use std::fs;
use std::path::Path;
use std::process::Command;

#[derive(Debug, Clone)]
pub struct ProcEntry {
    pub pid: u32,
    pub name: String,
    pub state: char,
    pub rss_mb: f64,
    pub unstable_reason: &'static str,
    pub can_stop: bool,
}

const PROTECTED_PROCS: &[&str] = &[
    "systemd",
    "gnome-shell",
    "gnome-session",
    "Xwayland",
    "Xorg",
    "mutter",
    "dbus-daemon",
    "dbus-broker",
    "pipewire",
    "wireplumber",
    "pulseaudio",
    "cleanpulse",
    "cleanpulse-core",
    "gdm",
    "init",
    "sshd",
];

pub fn list_user_processes(limit: usize) -> Vec<ProcEntry> {
    let my_uid = current_uid();
    let my_pid = std::process::id();
    let Ok(entries) = fs::read_dir("/proc") else {
        return Vec::new();
    };

    let mut procs = Vec::new();
    for ent in entries.flatten() {
        let fname = ent.file_name();
        let Some(s) = fname.to_str() else { continue };
        let Ok(pid) = s.parse::<u32>() else { continue };
        if pid == my_pid || pid <= 2 {
            continue;
        }
        let pdir = ent.path();
        if let Some(entry) = inspect_pid(pid, &pdir, my_uid) {
            procs.push(entry);
        }
    }

    // Sort unstable/zombie first, then highest RAM descending
    procs.sort_by(|a, b| {
        let a_bad = !a.unstable_reason.is_empty();
        let b_bad = !b.unstable_reason.is_empty();
        b_bad
            .cmp(&a_bad)
            .then_with(|| b.rss_mb.partial_cmp(&a.rss_mb).unwrap_or(std::cmp::Ordering::Equal))
    });
    procs.truncate(limit);
    procs
}

fn inspect_pid(pid: u32, pdir: &Path, my_uid: u32) -> Option<ProcEntry> {
    let status = fs::read_to_string(pdir.join("status")).ok()?;
    let mut uid = None;
    let mut rss_kb = 0u64;
    for line in status.lines() {
        if let Some(rest) = line.strip_prefix("Uid:") {
            uid = rest.split_whitespace().next().and_then(|v| v.parse::<u32>().ok());
        } else if let Some(rest) = line.strip_prefix("VmRSS:") {
            rss_kb = rest
                .split_whitespace()
                .next()
                .and_then(|v| v.parse::<u64>().ok())
                .unwrap_or(0);
        }
    }
    if uid != Some(my_uid) {
        return None;
    }

    let stat = fs::read_to_string(pdir.join("stat")).ok()?;
    let lp = stat.find('(')?;
    let rp = stat.rfind(')')?;
    let name = stat[lp + 1..rp].to_string();
    let state = stat[rp + 2..].chars().next().unwrap_or('?');
    let rss_mb = ((rss_kb as f64 / 1024.0) * 10.0).round() / 10.0;

    // Skip tiny idle background helpers unless zombie/stopped
    if rss_mb < 25.0 && state != 'Z' && state != 'T' && state != 'D' {
        return None;
    }

    let protected = PROTECTED_PROCS
        .iter()
        .any(|&p| name == p || name.starts_with("gnome-") || name.starts_with("xdg-"));

    let unstable_reason = match state {
        'Z' => "Proceso zombie",
        'T' => "Detenido / congelado",
        'D' => "Bloqueado en E/S",
        _ if rss_mb >= 1800.0 => "Consumo alto de RAM",
        _ => "",
    };

    Some(ProcEntry {
        pid,
        name,
        state,
        rss_mb,
        unstable_reason,
        can_stop: !protected && state != 'Z',
    })
}

/// Sends a graceful `SIGTERM` to a user-owned, non-protected process (never kills root/desktop).
pub fn stop_process_safely(pid: u32) -> Result<String, String> {
    if pid <= 2 || pid == std::process::id() {
        return Err("PID protegido del sistema".into());
    }
    let my_uid = current_uid();
    let pdir = Path::new("/proc").join(pid.to_string());
    let Some(info) = inspect_pid(pid, &pdir, my_uid) else {
        return Err("Proceso no encontrado o pertenece a otro usuario".into());
    };
    if !info.can_stop {
        return Err(format!("Proceso protegido ({})", info.name));
    }
    let status = Command::new("kill")
        .args(["-TERM", &pid.to_string()])
        .status()
        .map_err(|e| format!("Error enviando SIGTERM: {e}"))?;
    if status.success() {
        Ok(format!("Señal de cierre enviada a {} (PID {})", info.name, pid))
    } else {
        Err(format!("No se pudo cerrar {} (PID {})", info.name, pid))
    }
}


//! CleanPulse Core CLI — thin dispatcher delegating 100% of logic to domain modules.
//! Zero external crates, `#![forbid(unsafe_code)]`, JSON stdout for deterministic UI IPC.

#![forbid(unsafe_code)]

mod audio;
mod cleaner;
mod json;
mod processes;
mod rules;
mod safety;
mod telemetry;

use std::collections::HashSet;
use std::env;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    let cmd = args.first().map(|s| s.as_str()).unwrap_or("status");

    match cmd {
        "status" => {
            let st = telemetry::read_status();
            println!("{}", json::status_json(&st));
            ExitCode::SUCCESS
        }
        "scan" => {
            let report = cleaner::scan_all();
            println!("{}", json::scan_json(&report));
            ExitCode::SUCCESS
        }
        "clean" => {
            let dry_run = args.iter().any(|a| a == "--dry-run");
            let selected = parse_categories_arg(&args);
            let report = cleaner::clean_selected(selected.as_ref(), dry_run);
            println!("{}", json::clean_json(&report));
            ExitCode::SUCCESS
        }
        "processes" => {
            let list = processes::list_user_processes(18);
            println!("{}", json::processes_json(&list));
            ExitCode::SUCCESS
        }
        "stop" => {
            let Some(pid) = args.get(1).and_then(|s| s.parse::<u32>().ok()) else {
                println!("{}", json::result_json(false, "Uso: cleanpulse-core stop <pid>"));
                return ExitCode::FAILURE;
            };
            match processes::stop_process_safely(pid) {
                Ok(msg) => {
                    println!("{}", json::result_json(true, &msg));
                    ExitCode::SUCCESS
                }
                Err(err) => {
                    println!("{}", json::result_json(false, &err));
                    ExitCode::FAILURE
                }
            }
        }
        "chime" => match audio::play_clean_chime() {
            Ok(path) => {
                println!("{}", json::result_json(true, &path.to_string_lossy()));
                ExitCode::SUCCESS
            }
            Err(err) => {
                println!("{}", json::result_json(false, &err));
                ExitCode::FAILURE
            }
        },
        _ => {
            eprintln!("cleanpulse-core v1.0.0 — Comandos: status | scan | clean [--dry-run] [--only=a,b] | processes | stop <pid> | chime");
            ExitCode::FAILURE
        }
    }
}

fn parse_categories_arg(args: &[String]) -> Option<HashSet<String>> {
    for a in args {
        if let Some(rest) = a.strip_prefix("--only=") {
            let set: HashSet<String> = rest
                .split(',')
                .map(|s| s.trim().to_string())
                .filter(|s| !s.is_empty())
                .collect();
            return Some(set);
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    #[test]
    fn safety_blocks_outside_roots_and_credentials() {
        let home = Path::new("/home/tester");
        assert!(safety::is_safe_cleanup_path(
            Path::new("/home/tester/.cache/thumbnails/abc.png"),
            home,
            false
        ));
        assert!(safety::is_safe_cleanup_path(
            Path::new("/home/tester/.local/share/Trash/files/old.txt"),
            home,
            false
        ));
        assert!(!safety::is_safe_cleanup_path(
            Path::new("/home/tester/Documents/thesis.pdf"),
            home,
            false
        ));
        assert!(!safety::is_safe_cleanup_path(
            Path::new("/home/tester/.config/google-chrome/Default/Login Data"),
            home,
            false
        ));
        assert!(!safety::is_safe_cleanup_path(
            Path::new("/home/tester/.cache/../.ssh/id_rsa"),
            home,
            false
        ));
        assert!(!safety::is_safe_cleanup_path(
            Path::new("/tmp/.X0-lock"),
            home,
            true
        ));
        assert!(safety::is_safe_cleanup_path(
            Path::new("/tmp/old-build-artifact.tmp"),
            home,
            true
        ));
    }

    #[test]
    fn chime_wav_header_and_duration_valid() {
        let wav = audio::synthesize_chime_wav();
        assert!(wav.len() > 140_000);
        assert_eq!(&wav[0..4], b"RIFF");
        assert_eq!(&wav[8..12], b"WAVE");
        assert_eq!(&wav[36..40], b"data");
    }

    #[test]
    fn telemetry_reads_valid_ranges() {
        let st = telemetry::read_status();
        assert!(st.ram_total_mb > 256.0);
        assert!(st.ram_pct >= 0.0 && st.ram_pct <= 100.0);
        assert!(st.disk_total_gb > 1.0);
    }

    #[test]
    fn dry_run_clean_never_panics_and_json_is_valid() {
        let rep = cleaner::clean_selected(None, true);
        let s = json::clean_json(&rep);
        assert!(s.starts_with('{') && s.ends_with('}'));
        assert!(s.contains("\"freed_bytes\""));
    }

    #[test]
    fn protected_pid_cannot_be_stopped() {
        assert!(processes::stop_process_safely(1).is_err());
        assert!(processes::stop_process_safely(std::process::id()).is_err());
    }
}


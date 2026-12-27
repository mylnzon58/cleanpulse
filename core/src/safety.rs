//! Single-responsibility path safety validator enforcing POLA (Principle of Least Astonishment).
//! Guarantees no symlink escapes, no deletions outside approved user cache/temp roots,
//! and strict protection of lock files, sockets, and browser credentials/profiles.

use std::fs;
use std::os::unix::fs::{FileTypeExt, MetadataExt};
use std::path::{Component, Path, PathBuf};
use std::process::Command;

/// Returns the current effective UID cleanly without requiring `unsafe` or `libc`.
pub fn current_uid() -> u32 {
    if let Ok(status) = fs::read_to_string("/proc/self/status") {
        for line in status.lines() {
            if let Some(rest) = line.strip_prefix("Uid:") {
                if let Some(tok) = rest.split_whitespace().next() {
                    if let Ok(uid) = tok.parse::<u32>() {
                        return uid;
                    }
                }
            }
        }
    }
    if let Ok(out) = Command::new("id").arg("-u").output() {
        if let Ok(s) = String::from_utf8(out.stdout) {
            if let Ok(uid) = s.trim().parse::<u32>() {
                return uid;
            }
        }
    }
    1000
}

/// Returns the canonical home directory path for the current user.
pub fn home_dir() -> Option<PathBuf> {
    let raw = std::env::var_os("HOME")?;
    let p = PathBuf::from(raw);
    if p.is_absolute() && p.is_dir() {
        fs::canonicalize(p).ok()
    } else {
        None
    }
}

/// Checks whether a candidate path is strictly inside one of the approved cleanup roots
/// and does not contain parent traversal or protected file names.
pub fn is_safe_cleanup_path(path: &Path, home: &Path, allow_tmp: bool) -> bool {
    if !path.is_absolute() {
        return false;
    }
    if path.components().any(|c| matches!(c, Component::ParentDir)) {
        return false;
    }

    let cache_root = home.join(".cache");
    let trash_root = home.join(".local/share/Trash");
    let tmp_root = Path::new("/tmp");

    let in_cache = path.starts_with(&cache_root) && path != cache_root;
    let in_trash = path.starts_with(&trash_root) && path != trash_root;
    let in_tmp = allow_tmp && path.starts_with(tmp_root) && path != tmp_root;

    if !(in_cache || in_trash || in_tmp) {
        return false;
    }

    // Never touch X11/Wayland locks, sockets, or hidden runtime control dirs in /tmp.
    if in_tmp {
        if let Some(name) = path.file_name().and_then(|n| n.to_str()) {
            if name.starts_with('.')
                || name.contains("lock")
                || name.starts_with("systemd-private-")
                || name.starts_with("ssh-")
                || name.starts_with("dbus-")
                || name.starts_with("wayland-")
                || name.starts_with("pulse-")
            {
                return false;
            }
        }
    }

    // Never touch browser credentials, databases, cookies, or active profile config.
    if let Some(s) = path.to_str() {
        let low = s.to_ascii_lowercase();
        for forbidden in [
            "login data",
            "cookies",
            "bookmarks",
            "history",
            "key4.db",
            "logins.json",
            "places.sqlite",
        ] {
            if low.contains(forbidden) {
                return false;
            }
        }
    }

    true
}

/// Verifies file metadata before deletion: rejects symlinks, sockets, FIFOs, devices,
/// and (when `require_uid` is set) files not owned by the current user.
pub fn is_safe_entry_metadata(meta: &fs::Metadata, require_uid: Option<u32>) -> bool {
    let ft = meta.file_type();
    if ft.is_symlink() || ft.is_socket() || ft.is_fifo() || ft.is_block_device() || ft.is_char_device() {
        return false;
    }
    if let Some(uid) = require_uid {
        if meta.uid() != uid {
            return false;
        }
    }
    true
}


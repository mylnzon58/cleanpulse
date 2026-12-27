//! Safe filesystem scanner and cleaner operating strictly on declarative `CleanCategory` rules.
//! Enforces `safety` invariants on every visited entry (SRP + POLA).

use crate::rules::{build_categories, CleanCategory, RuleTarget};
use crate::safety::{current_uid, home_dir, is_safe_cleanup_path, is_safe_entry_metadata};
use std::collections::HashSet;
use std::fs;
use std::path::Path;
use std::time::{Duration, SystemTime};

#[derive(Debug, Clone)]
pub struct CategoryScan {
    pub id: &'static str,
    pub label: &'static str,
    pub description: &'static str,
    pub default_enabled: bool,
    pub bytes: u64,
    pub files: u64,
}

#[derive(Debug, Clone)]
pub struct ScanReport {
    pub total_bytes: u64,
    pub total_files: u64,
    pub categories: Vec<CategoryScan>,
}

#[derive(Debug, Clone)]
pub struct CleanReport {
    pub freed_bytes: u64,
    pub removed_files: u64,
    pub skipped_entries: u64,
    pub categories: Vec<CategoryScan>,
}

pub fn scan_all() -> ScanReport {
    let Some(home) = home_dir() else {
        return ScanReport { total_bytes: 0, total_files: 0, categories: Vec::new() };
    };
    let uid = current_uid();
    let cats = build_categories(&home);
    let mut out = Vec::with_capacity(cats.len());
    let mut total_bytes = 0u64;
    let mut total_files = 0u64;

    for cat in &cats {
        let (bytes, files) = scan_category(cat, &home, uid);
        total_bytes = total_bytes.saturating_add(bytes);
        total_files = total_files.saturating_add(files);
        out.push(CategoryScan {
            id: cat.id,
            label: cat.label,
            description: cat.description,
            default_enabled: cat.default_enabled,
            bytes,
            files,
        });
    }
    ScanReport { total_bytes, total_files, categories: out }
}

pub fn clean_selected(selected_ids: Option<&HashSet<String>>, dry_run: bool) -> CleanReport {
    let Some(home) = home_dir() else {
        return CleanReport {
            freed_bytes: 0,
            removed_files: 0,
            skipped_entries: 0,
            categories: Vec::new(),
        };
    };
    let uid = current_uid();
    let cats = build_categories(&home);
    let mut freed_bytes = 0u64;
    let mut removed_files = 0u64;
    let mut skipped_entries = 0u64;
    let mut summaries = Vec::with_capacity(cats.len());

    for cat in &cats {
        let run = match selected_ids {
            Some(set) => set.contains(cat.id),
            None => cat.default_enabled,
        };
        if !run {
            summaries.push(CategoryScan {
                id: cat.id,
                label: cat.label,
                description: cat.description,
                default_enabled: cat.default_enabled,
                bytes: 0,
                files: 0,
            });
            continue;
        }
        let mut cat_bytes = 0u64;
        let mut cat_files = 0u64;
        for target in &cat.targets {
            let (b, f, s) = clean_target(target, &home, uid, dry_run);
            cat_bytes = cat_bytes.saturating_add(b);
            cat_files = cat_files.saturating_add(f);
            skipped_entries = skipped_entries.saturating_add(s);
        }
        freed_bytes = freed_bytes.saturating_add(cat_bytes);
        removed_files = removed_files.saturating_add(cat_files);
        summaries.push(CategoryScan {
            id: cat.id,
            label: cat.label,
            description: cat.description,
            default_enabled: cat.default_enabled,
            bytes: cat_bytes,
            files: cat_files,
        });
    }

    CleanReport {
        freed_bytes,
        removed_files,
        skipped_entries,
        categories: summaries,
    }
}

fn scan_category(cat: &CleanCategory, home: &Path, uid: u32) -> (u64, u64) {
    let mut bytes = 0u64;
    let mut files = 0u64;
    for target in &cat.targets {
        let (b, f, _) = walk_target(target, home, uid, false);
        bytes = bytes.saturating_add(b);
        files = files.saturating_add(f);
    }
    (bytes, files)
}

fn clean_target(target: &RuleTarget, home: &Path, uid: u32, dry_run: bool) -> (u64, u64, u64) {
    walk_target(target, home, uid, !dry_run)
}

fn is_old_enough(meta: &fs::Metadata, min_age_secs: u64) -> bool {
    if min_age_secs == 0 {
        return true;
    }
    match meta.modified() {
        Ok(mtime) => SystemTime::now()
            .duration_since(mtime)
            .map(|d| d >= Duration::from_secs(min_age_secs))
            .unwrap_or(false),
        Err(_) => false,
    }
}

fn walk_target(target: &RuleTarget, home: &Path, uid: u32, delete: bool) -> (u64, u64, u64) {
    if !target.path.is_dir() {
        return (0, 0, 0);
    }
    let require_uid = if target.is_tmp_root { Some(uid) } else { None };
    let Ok(entries) = fs::read_dir(&target.path) else {
        return (0, 0, 0);
    };

    let mut bytes = 0u64;
    let mut files = 0u64;
    let mut skipped = 0u64;

    for ent in entries.flatten() {
        let p = ent.path();
        if !is_safe_cleanup_path(&p, home, target.is_tmp_root) {
            skipped += 1;
            continue;
        }
        let Ok(meta) = fs::symlink_metadata(&p) else {
            skipped += 1;
            continue;
        };
        if !is_safe_entry_metadata(&meta, require_uid) || !is_old_enough(&meta, target.min_age_secs) {
            skipped += 1;
            continue;
        }
        if meta.is_file() {
            let sz = meta.len();
            if delete {
                if fs::remove_file(&p).is_ok() {
                    bytes = bytes.saturating_add(sz);
                    files += 1;
                } else {
                    skipped += 1;
                }
            } else {
                bytes = bytes.saturating_add(sz);
                files += 1;
            }
        } else if meta.is_dir() {
            let (db, df, ds) = walk_subdir(&p, home, target.is_tmp_root, require_uid, delete, 0);
            bytes = bytes.saturating_add(db);
            files = files.saturating_add(df);
            skipped = skipped.saturating_add(ds);
            if delete {
                let _ = fs::remove_dir(&p);
            }
        }
    }

    (bytes, files, skipped)
}

fn walk_subdir(
    dir: &Path,
    home: &Path,
    allow_tmp: bool,
    require_uid: Option<u32>,
    delete: bool,
    depth: usize,
) -> (u64, u64, u64) {
    if depth > 24 {
        return (0, 0, 1);
    }
    let Ok(entries) = fs::read_dir(dir) else {
        return (0, 0, 1);
    };
    let mut bytes = 0u64;
    let mut files = 0u64;
    let mut skipped = 0u64;

    for ent in entries.flatten() {
        let p = ent.path();
        if !is_safe_cleanup_path(&p, home, allow_tmp) {
            skipped += 1;
            continue;
        }
        let Ok(meta) = fs::symlink_metadata(&p) else {
            skipped += 1;
            continue;
        };
        if !is_safe_entry_metadata(&meta, require_uid) {
            skipped += 1;
            continue;
        }
        if meta.is_file() {
            let sz = meta.len();
            if delete {
                if fs::remove_file(&p).is_ok() {
                    bytes = bytes.saturating_add(sz);
                    files += 1;
                } else {
                    skipped += 1;
                }
            } else {
                bytes = bytes.saturating_add(sz);
                files += 1;
            }
        } else if meta.is_dir() {
            let (db, df, ds) = walk_subdir(&p, home, allow_tmp, require_uid, delete, depth + 1);
            bytes = bytes.saturating_add(db);
            files = files.saturating_add(df);
            skipped = skipped.saturating_add(ds);
            if delete {
                let _ = fs::remove_dir(&p);
            }
        }
    }

    (bytes, files, skipped)
}

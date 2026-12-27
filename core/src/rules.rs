//! Declarative, normalized cleanup rules (DRY single source of truth).
//! Each category specifies safe, predictable targets (POLA) without touching user documents,
//! credentials, browser history, or active system locks.

use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone)]
pub struct RuleTarget {
    pub path: PathBuf,
    pub is_tmp_root: bool,
    pub min_age_secs: u64,
}

#[derive(Debug, Clone)]
pub struct CleanCategory {
    pub id: &'static str,
    pub label: &'static str,
    pub description: &'static str,
    pub default_enabled: bool,
    pub targets: Vec<RuleTarget>,
}

/// Builds the normalized list of safe Linux cleanup categories for the current user's `$HOME`.
pub fn build_categories(home: &Path) -> Vec<CleanCategory> {
    let cache = home.join(".cache");
    let mut browser_targets = Vec::new();

    // Chromium / Chrome / Brave cache subdirectories (strictly under ~/.cache, NEVER ~/.config)
    for base in [
        cache.join("google-chrome"),
        cache.join("chromium"),
        cache.join("BraveSoftware/Brave-Browser"),
        cache.join("vivaldi"),
        cache.join("microsoft-edge"),
    ] {
        if let Ok(entries) = fs::read_dir(&base) {
            for ent in entries.flatten() {
                let p = ent.path();
                if p.is_dir() {
                    for sub in ["Cache", "Code Cache", "GPUCache", "GrShaderCache", "ShaderCache"] {
                        let cand = p.join(sub);
                        if cand.is_dir() {
                            browser_targets.push(RuleTarget {
                                path: cand,
                                is_tmp_root: false,
                                min_age_secs: 0,
                            });
                        }
                    }
                }
            }
        }
        // Top-level shader/media cache inside browser cache root
        for sub in ["ShaderCache", "GrShaderCache", "GraphiteDawnCache"] {
            let cand = base.join(sub);
            if cand.is_dir() {
                browser_targets.push(RuleTarget {
                    path: cand,
                    is_tmp_root: false,
                    min_age_secs: 0,
                });
            }
        }
    }

    // Firefox cache2 directories under ~/.cache/mozilla/firefox/*
    let ff_base = cache.join("mozilla/firefox");
    if let Ok(entries) = fs::read_dir(&ff_base) {
        for ent in entries.flatten() {
            let cand = ent.path().join("cache2");
            if cand.is_dir() {
                browser_targets.push(RuleTarget {
                    path: cand,
                    is_tmp_root: false,
                    min_age_secs: 0,
                });
            }
        }
    }

    // Desktop & app caches (safe to regenerate automatically)
    let app_cache_names = [
        "thumbnails",
        "gnome-software",
        "gstreamer-1.0",
        "mesa_shader_cache",
        "radv_builtin_shaders",
        "fontconfig",
        "f3d",
        "pip",
        "typescript",
        "yarn",
        "pnpm",
        "npm",
    ];
    let app_targets: Vec<RuleTarget> = app_cache_names
        .iter()
        .map(|name| cache.join(name))
        .filter(|p| p.is_dir())
        .map(|path| RuleTarget {
            path,
            is_tmp_root: false,
            min_age_secs: 0,
        })
        .collect();

    // User-owned temporary files in /tmp (strictly older than 10 min, excluding sockets/locks)
    let tmp_targets = vec![RuleTarget {
        path: PathBuf::from("/tmp"),
        is_tmp_root: true,
        min_age_secs: 600,
    }];

    // Desktop Trash (files + metadata info)
    let trash_targets = vec![
        RuleTarget {
            path: home.join(".local/share/Trash/files"),
            is_tmp_root: false,
            min_age_secs: 0,
        },
        RuleTarget {
            path: home.join(".local/share/Trash/info"),
            is_tmp_root: false,
            min_age_secs: 0,
        },
    ];

    vec![
        CleanCategory {
            id: "browsers",
            label: "Caché de navegadores",
            description: "Caché web y shaders de Chrome, Brave, Firefox y Edge (no toca contraseñas ni sesiones)",
            default_enabled: true,
            targets: browser_targets,
        },
        CleanCategory {
            id: "apps",
            label: "Caché de sistema y apps",
            description: "Miniaturas, shaders gráficos, GNOME Software y cachés regenerables",
            default_enabled: true,
            targets: app_targets,
        },
        CleanCategory {
            id: "tmp",
            label: "Temporales (/tmp)",
            description: "Archivos temporales propios inactivos (+10 min), protegiendo sockets y locks",
            default_enabled: true,
            targets: tmp_targets,
        },
        CleanCategory {
            id: "trash",
            label: "Papelera",
            description: "Vacía archivos eliminados en la papelera del usuario",
            default_enabled: true,
            targets: trash_targets,
        },
    ]
}

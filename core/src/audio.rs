//! Pure-Rust harmonic audio synthesizer for the cleaning completion chime.
//! Generates a crisp, warm 44.1 kHz 16-bit stereo PCM WAV (ascending glass-bell major-9th chord)
//! with zero external audio crates or static asset files, and plays asynchronously via PipeWire/Pulse.

use std::f64::consts::PI;
use std::fs;
use std::path::PathBuf;
use std::process::{Command, Stdio};

const SAMPLE_RATE: u32 = 44_100;
const CHANNELS: u16 = 2;
const DURATION_SECS: f64 = 0.85;

/// Synthesizes a clean, soothing ascending crystal chime (C5 -> E5 -> G5 -> B5 -> D6) as WAV bytes.
pub fn synthesize_chime_wav() -> Vec<u8> {
    let total_frames = (SAMPLE_RATE as f64 * DURATION_SECS) as usize;
    let mut left = vec![0.0f64; total_frames];
    let mut right = vec![0.0f64; total_frames];

    // Gentle ascending major-9th bell arpeggio: (freq_hz, start_sec, amp, decay_rate, pan [-1..1])
    let notes: [(f64, f64, f64, f64, f64); 5] = [
        (523.25, 0.00, 0.24, 5.8, -0.25), // C5
        (659.25, 0.07, 0.22, 5.5, -0.10), // E5
        (783.99, 0.14, 0.24, 5.2, 0.05),  // G5
        (987.77, 0.21, 0.20, 4.9, 0.18),  // B5
        (1174.66, 0.28, 0.26, 4.2, 0.00), // D6 sparkle resolve
    ];

    for (freq, start_s, amp, decay, pan) in notes {
        let start_idx = (start_s * SAMPLE_RATE as f64) as usize;
        let pan_l = ((1.0 - pan) * 0.5).sqrt();
        let pan_r = ((1.0 + pan) * 0.5).sqrt();

        for i in start_idx..total_frames {
            let t = (i - start_idx) as f64 / SAMPLE_RATE as f64;
            // Fast, click-free 6 ms rise + warm exponential bell decay
            let attack = (t / 0.006).min(1.0);
            let env = attack * (-decay * t).exp();
            // Fundamental + soft 2nd & subtle 3rd overtone for clean glassy bell timbre
            let w = 2.0 * PI * freq * t;
            let sample = amp
                * env
                * (0.76 * w.sin()
                    + 0.18 * (2.0 * w).sin() * (-2.0 * t).exp()
                    + 0.06 * (3.0 * w).sin() * (-5.0 * t).exp());
            left[i] += sample * pan_l;
            right[i] += sample * pan_r;
        }
    }

    // Gentle tail fade-out on final 40 ms so playback ends seamlessly with zero pop
    let fade_frames = (0.04 * SAMPLE_RATE as f64) as usize;
    let fade_start = total_frames.saturating_sub(fade_frames);
    for i in fade_start..total_frames {
        let k = (total_frames - i) as f64 / fade_frames as f64;
        left[i] *= k;
        right[i] *= k;
    }

    encode_pcm16_wav(&left, &right)
}

fn encode_pcm16_wav(left: &[f64], right: &[f64]) -> Vec<u8> {
    let frames = left.len().min(right.len());
    let data_bytes = (frames * CHANNELS as usize * 2) as u32;
    let mut out = Vec::with_capacity(44 + data_bytes as usize);

    out.extend_from_slice(b"RIFF");
    out.extend_from_slice(&(36 + data_bytes).to_le_bytes());
    out.extend_from_slice(b"WAVE");

    out.extend_from_slice(b"fmt ");
    out.extend_from_slice(&16u32.to_le_bytes()); // PCM chunk size
    out.extend_from_slice(&1u16.to_le_bytes()); // PCM format
    out.extend_from_slice(&CHANNELS.to_le_bytes());
    out.extend_from_slice(&SAMPLE_RATE.to_le_bytes());
    let byte_rate = SAMPLE_RATE * CHANNELS as u32 * 2;
    out.extend_from_slice(&byte_rate.to_le_bytes());
    out.extend_from_slice(&(CHANNELS * 2).to_le_bytes()); // block align
    out.extend_from_slice(&16u16.to_le_bytes()); // bits per sample

    out.extend_from_slice(b"data");
    out.extend_from_slice(&data_bytes.to_le_bytes());

    for i in 0..frames {
        let l = (left[i].tanh().clamp(-0.98, 0.98) * 32767.0) as i16;
        let r = (right[i].tanh().clamp(-0.98, 0.98) * 32767.0) as i16;
        out.extend_from_slice(&l.to_le_bytes());
        out.extend_from_slice(&r.to_le_bytes());
    }
    out
}

/// Ensures the synthesized WAV exists in XDG runtime/cache and plays it asynchronously.
pub fn play_clean_chime() -> Result<PathBuf, String> {
    let dir = std::env::var_os("XDG_RUNTIME_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/tmp"));
    let wav_path = dir.join("cleanpulse-chime.wav");
    if !wav_path.exists() {
        let wav = synthesize_chime_wav();
        fs::write(&wav_path, wav).map_err(|e| format!("No se pudo escribir WAV: {e}"))?;
    }

    for player in ["pw-play", "paplay", "aplay"] {
        if Command::new(player)
            .arg(&wav_path)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .is_ok()
        {
            return Ok(wav_path);
        }
    }
    Err("No se encontró reproductor de audio (pw-play / paplay / aplay)".into())
}


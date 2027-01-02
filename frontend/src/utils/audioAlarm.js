/**
 * Browser Web Audio API alarm synthesizer for DriveGuard AI driver warnings.
 * Works completely offline without external MP3 assets and is fully user-controllable.
 */
let sharedAudioCtx = null;
let lastPlayedAt = 0;

function getAudioContext() {
  if (typeof window === "undefined") return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!sharedAudioCtx) {
    sharedAudioCtx = new Ctx();
  }
  if (sharedAudioCtx.state === "suspended") {
    sharedAudioCtx.resume().catch(() => {});
  }
  return sharedAudioCtx;
}

export function playAudioAlarm({ level = "warning", volume = 0.65, muted = false, cooldownMs = 1800 } = {}) {
  if (muted || volume <= 0) return false;
  const nowMs = Date.now();
  if (cooldownMs > 0 && nowMs - lastPlayedAt < cooldownMs) return false;

  const ctx = getAudioContext();
  if (!ctx) return false;
  lastPlayedAt = nowMs;

  const gainLevel = Math.min(1, Math.max(0.05, Number(volume)));
  const t0 = ctx.currentTime;

  const playBeep = (startOffset, duration, freq, wave = "sine") => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = wave;
    osc.frequency.setValueAtTime(freq, t0 + startOffset);
    gain.gain.setValueAtTime(0.0001, t0 + startOffset);
    gain.gain.exponentialRampToValueAtTime(gainLevel * 0.45, t0 + startOffset + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + startOffset + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t0 + startOffset);
    osc.stop(t0 + startOffset + duration + 0.02);
  };

  if (level === "critical") {
    // Urgent alternating dual-tone siren burst
    playBeep(0.0, 0.16, 980, "sawtooth");
    playBeep(0.18, 0.16, 740, "sawtooth");
    playBeep(0.36, 0.16, 980, "sawtooth");
    playBeep(0.54, 0.22, 1180, "sawtooth");
  } else {
    // Warning double pulse chime
    playBeep(0.0, 0.15, 720, "triangle");
    playBeep(0.2, 0.18, 540, "triangle");
  }
  return true;
}

export function resetAlarmCooldown() {
  lastPlayedAt = 0;
}

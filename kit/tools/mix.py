"""Level-locked mix: python3 mix.py voice.mp3 music.wav sfx.wav  ->  mix_raw.wav (then finish.sh)
Music = exactly 50 % of the voice's gated RMS (-6 dB). SFX = 50 % or less, peaks capped at 0.7x voice peak.
One linear gain only; no ducking or compression."""
import sys, subprocess, wave, numpy as np
SR = 48000
def load(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768
def grms(x, thr_db=-40):
    blk = int(0.05 * SR); m = len(x) // blk
    if m == 0: return 1e-9
    r = np.sqrt(np.mean(x[:m * blk].reshape(m, blk) ** 2, 1))
    g = r[r > 10 ** (thr_db / 20) * (np.max(np.abs(x)) + 1e-12)]
    return float(np.sqrt(np.mean(g ** 2))) if len(g) else 1e-9
v, mu, sx = (load(a) for a in sys.argv[1:4])
n = len(v); mu = np.pad(mu, (0, max(0, n - len(mu))))[:n]; sx = np.pad(sx, (0, max(0, n - len(sx))))[:n]
vr = grms(v)
if np.any(mu): mu *= 0.5 * vr / grms(mu)
if np.any(sx):
    sx *= 0.5 * vr / grms(sx)
    cap = 0.7 * np.max(np.abs(v))
    if np.max(np.abs(sx)) > cap: sx *= cap / np.max(np.abs(sx))
db = lambda a: 20 * np.log10(a / vr)
print(f"music vs voice: {db(grms(mu)):.1f} dB | sfx vs voice: {db(grms(sx)) if np.any(sx) else float('-inf'):.1f} dB")
mix = v + mu + sx
mix /= max(1.0, np.max(np.abs(mix)) / 0.98)
with wave.open('mix_raw.wav', 'wb') as f:
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((mix * 32767).astype(np.int16).tobytes())

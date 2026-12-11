import numpy as np, subprocess, wave

SR = 48000
FPS = 30
dur = 832 / FPS
n = int(dur * SR)


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def env(length, a=0.005, d=0.25):
    t = np.arange(length) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def tone(freq, length, kind='pluck', d=0.25):
    t = np.arange(length) / SR
    if kind == 'pluck':
        s = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t) + 0.12 * np.sign(np.sin(2 * np.pi * freq * t))
    else:
        s = np.sin(2 * np.pi * freq * t)
    return s * env(length, d=d)


def put(buf, sig, t0, g=1.0):
    i = int(t0 * SR)
    if i >= len(buf): return
    sig = sig[:len(buf) - i]
    buf[i:i + len(sig)] += sig * g


# ---------- music: bouncy pluck loop, 112 bpm ----------
music = np.zeros(n, np.float32)
beat = 60 / 112
notes = [261.6, 329.6, 392.0, 440.0, 392.0, 329.6, 293.7, 329.6]
bass = [130.8, 130.8, 174.6, 196.0]
k = 0
t = 0.0
while t < dur:
    put(music, tone(notes[k % 8] * (2 if (k // 16) % 2 else 1), int(0.4 * SR), d=0.18), t, 0.35)
    if k % 2 == 0:
        put(music, tone(bass[(k // 8) % 4], int(0.5 * SR), kind='sine', d=0.3), t, 0.6)
        # soft kick
        L = int(0.15 * SR); tt = np.arange(L) / SR
        put(music, np.sin(2 * np.pi * (90 - 300 * tt) * tt) * np.exp(-tt / 0.06), t, 0.5)
    if k % 4 == 2:  # shaker
        L = int(0.06 * SR)
        put(music, np.random.default_rng(k).normal(0, 1, L) * env(L, d=0.02), t, 0.12)
    k += 1; t += beat / 2


def cut(buf, a, b, fade=0.05):  # silence a..b seconds with short fades
    ia, ib, fl = int(a * SR), int(b * SR), int(fade * SR)
    buf[ia:ib] *= 0
    buf[max(0, ia - fl):ia] *= np.linspace(1, 0, ia - max(0, ia - fl))
    buf[ib:ib + fl] *= np.linspace(0, 1, len(buf[ib:ib + fl]))


cut(music, 178 / FPS, 205 / FPS)       # beat of silence on "nada"
cut(music, 812 / FPS, dur + 1, 0.02)   # stop on the spoiler payoff

# ---------- sfx ----------
sfx = np.zeros(n, np.float32)
rng = np.random.default_rng(1)


def boing(t0, f0=220, g=0.6):
    L = int(0.35 * SR); tt = np.arange(L) / SR
    fr = f0 * (1 + 0.6 * np.sin(2 * np.pi * 9 * tt) * np.exp(-tt / 0.15))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    put(sfx, np.sin(ph) * env(L, d=0.12), t0, g)


def pop(t0, g=0.6):
    L = int(0.08 * SR); tt = np.arange(L) / SR
    put(sfx, np.sin(2 * np.pi * (900 - 6000 * tt) * tt) * np.exp(-tt / 0.02), t0, g)


def whoosh(t0, length=0.5, g=0.5, up=True):
    L = int(length * SR); x = rng.normal(0, 1, L)
    from numpy.fft import rfft, irfft
    e = np.sin(np.linspace(0, np.pi, L)) ** 2
    # crude band sweep via moving average difference
    k1 = 30 if up else 8
    sm = np.convolve(x, np.ones(k1) / k1, 'same')
    put(sfx, sm * e * 3, t0, g)


def ding(t0, f=1320, g=0.4):
    L = int(0.8 * SR)
    put(sfx, tone(f, L, 'sine', d=0.3) + 0.4 * tone(f * 2.01, L, 'sine', d=0.2), t0, g)


def click(t0, g=0.5):
    L = int(0.03 * SR); put(sfx, rng.normal(0, 1, L) * env(L, a=0.0005, d=0.006), t0, g)


def slide_down(t0, length=0.9, g=0.35):
    L = int(length * SR); tt = np.arange(L) / SR
    fr = 900 * np.exp(-tt * 2.2)
    put(sfx, np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.minimum(1, (L - np.arange(L)) / (0.2 * SR)), t0, g)


F = lambda fr: fr / FPS
for fr in (236, 252, 268, 282): boing(F(fr) - 0.03, 260 + (fr % 3) * 40, 0.45)
pop(F(303)); whoosh(F(340), 0.6, 0.6); ding(F(392))
for fr in range(470, 572, 22): pop(F(fr), 0.25)
pop(F(527), 0.5)
slide_down(F(578)); click(F(604))
boing(F(658), 500, 0.3); boing(F(700), 180, 0.6)
whoosh(F(733), 0.4, 0.3)
for i in range(8): pop(F(812) + i * 0.035, 0.45)
L = int(0.6 * SR); tt = np.arange(L) / SR
put(sfx, np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 0.25), F(812), 0.6)  # low sting


def w(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((x * 32767).astype(np.int16).tobytes())


# ---------- mix: music at 50% of voice gated RMS, sfx <=50% with peaks capped ----------
voice = load('voice.wav')
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]


def grms(x, thr_db=-40):
    blk = int(0.05 * SR); m = len(x) // blk
    r = np.sqrt(np.mean(x[:m * blk].reshape(m, blk) ** 2, 1))
    g = r[r > 10 ** (thr_db / 20) * np.max(np.abs(x))]
    return np.sqrt(np.mean(g ** 2)) if len(g) else 1e-9


vr = grms(voice)
music *= 0.5 * vr / grms(music)
sfx *= 0.5 * vr / grms(sfx)
cap = 0.7 * np.max(np.abs(voice))
if np.max(np.abs(sfx)) > cap: sfx *= cap / np.max(np.abs(sfx))
db = lambda a, b: 20 * np.log10(a / b)
print(f"music vs voice: {db(grms(music), vr):.1f} dB | sfx vs voice: {db(grms(sfx), vr):.1f} dB")
mix = voice + music + sfx
mix /= max(1.0, np.max(np.abs(mix)) / 0.98)
w('mix.wav', mix)

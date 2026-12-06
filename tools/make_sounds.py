"""Synthesise the game's looping sounds (engines, thruster, sea, wash, wind, horns) as WAV files.
Every loop is built in the frequency domain or from whole cycles over the loop length, so it
repeats without a click. Run: python3 tools/make_sounds.py audio/"""
import sys, os, wave, numpy as np

SR = 22050
rng = np.random.default_rng(7)
OUT = sys.argv[1] if len(sys.argv) > 1 else "audio"
os.makedirs(OUT, exist_ok=True)


def save(name, x, peak=0.85):
    x = x - x.mean()
    x = x / (np.abs(x).max() + 1e-9) * peak
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def shape(x, bands, hp=0.0):
    """Circular filter: bands = [(centre Hz, width Hz, gain)], plus lowpass rolloff."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.zeros_like(f)
    for c, w, a in bands:
        g += a * np.exp(-0.5 * ((f - c) / w) ** 2)
    if hp:
        g = g / (1.0 + (hp / np.maximum(f, 1.0)) ** 4)
    return np.fft.irfft(X * g, len(x))


def noise(sec):
    return rng.standard_normal(int(SR * sec))


def periodic_lfo(n, cycles_list, amps):
    t = np.arange(n) / n
    y = np.zeros(n)
    for c, a in zip(cycles_list, amps):
        y += a * np.sin(2 * np.pi * c * t + rng.uniform(0, 6.28))
    return y


def engine(name, f0, sec, formants, pulse_decay, roughness, mech, whine=None, buzz=0.0, mech_level=0.3, hp=0.0):
    n = int(SR * sec)
    cycles = int(round(f0 * sec))
    period = n / cycles
    x = np.zeros(n)
    t = np.arange(int(period * 3))
    for k in range(cycles):
        a = 1.0 + roughness * rng.standard_normal()
        start = k * period + roughness * 0.08 * period * rng.standard_normal()
        p = a * np.exp(-t / (pulse_decay * SR)) * np.sin(2 * np.pi * t / (period * 0.5))
        idx = (np.arange(len(p)) + int(start)) % n
        np.add.at(x, idx, p)
    if buzz:
        ph = (np.arange(n) / period) % 1.0
        x += buzz * (np.sign(np.sin(2 * np.pi * ph)) * 0.5 + (ph - 0.5))
    body = shape(x, formants, hp)
    m = shape(noise(sec), [(c, w, a) for c, w, a in mech])
    env = 0.6 + 0.4 * np.abs(np.sin(np.pi * (np.arange(n) / period)))
    m = m / (m.std() + 1e-9) * body.std() * mech_level
    y = body + m * env
    if whine:
        fw, aw = whine
        fw = round(fw * sec) / sec
        y += aw * np.abs(body).mean() * np.sin(2 * np.pi * fw * np.arange(n) / SR) * (1 + 0.2 * periodic_lfo(n, [3, 5], [1, 0.5]))
    save(name, y)


# Phone speakers give little below ~150 Hz, so each engine's character sits in its harmonics.
# big slow two-stroke: deep, slow thump with a turbocharger hiss
engine("engine_slow", 12.5, 4.0, [(55, 30, 0.5), (200, 80, 1.0), (550, 200, 0.6)], 0.035, 0.15,
       [(250, 150, 0.5), (2400, 600, 0.15)], whine=(2900, 0.05), mech_level=0.15, hp=90)
# medium-speed diesel (tug, ferry, supply ship)
engine("engine_mid", 40.0, 2.0, [(110, 50, 0.4), (360, 140, 1.0), (1200, 400, 0.5)], 0.012, 0.12,
       [(600, 300, 0.5), (3000, 900, 0.12)], whine=(1700, 0.04), mech_level=0.2, hp=110)
# high-speed diesel (pilot boat, yachts, crew transfer, trawler)
engine("engine_fast", 62.0, 2.0, [(170, 80, 0.4), (600, 220, 1.0), (2000, 600, 0.45)], 0.007, 0.1,
       [(900, 400, 0.5), (3800, 900, 0.18)], whine=(3500, 0.06), hp=130)
# outboard: buzzy petrol V6
engine("engine_outboard", 75.0, 2.0, [(300, 150, 1.0), (900, 350, 0.8), (2600, 800, 0.4)], 0.004, 0.08,
       [(1500, 700, 0.5), (5000, 1500, 0.2)], buzz=0.25)

# bow thruster: churning water and a gearbox whine
n = SR * 3
churn = shape(noise(3), [(250, 150, 1.0), (700, 300, 0.5)]) * (1 + 0.3 * periodic_lfo(n, [5, 9], [1, 0.6]))
save("thruster", churn + 0.08 * np.abs(churn).mean() * np.sin(2 * np.pi * 620 * np.arange(n) / SR))

# sea around the ship: low swash rising and falling with the waves, small slaps on top
n = SR * 12
swell = 1.0 + 0.6 * periodic_lfo(n, [2, 3, 5], [1.0, 0.6, 0.3])
low = shape(noise(12), [(180, 160, 1.0), (600, 300, 0.4)]) * swell
slaps = np.zeros(n)
for _ in range(14):
    c = rng.integers(0, n); ln = int(SR * rng.uniform(0.15, 0.4))
    e = np.exp(-np.arange(ln) / (ln * 0.25)) * rng.uniform(0.5, 1.0)
    slaps[(np.arange(ln) + c) % n] += e
hi = shape(noise(12), [(1500, 900, 1.0), (4000, 1500, 0.4)]) * slaps
save("sea", low + 0.5 * hi * np.abs(low).mean() / (np.abs(hi).mean() + 1e-9))

# water rushing along the hull (louder with speed)
n = SR * 4
rush = shape(noise(4), [(500, 300, 0.7), (1600, 900, 1.0), (4500, 2000, 0.5)]) * (1 + 0.25 * periodic_lfo(n, [3, 7, 11], [1, 0.7, 0.4]))
save("wash", rush)

# wind: resonant gusty noise with a faint whistle in the rigging
n = SR * 10
gust = 1.0 + 0.7 * periodic_lfo(n, [1, 2, 3], [1.0, 0.5, 0.3])
w = shape(noise(10), [(350, 120, 1.0), (800, 250, 0.6), (2000, 600, 0.2)]) * gust
save("wind", w + 0.03 * np.abs(w).mean() * np.sin(2 * np.pi * 1210 * np.arange(n) / SR) * gust)


def horn(name, freqs, sec=1.0, bright=0.6):
    n = int(SR * sec)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for f in freqs:
        f = round(f * sec) / sec
        for h in range(1, 14):
            y += (bright ** (h - 1)) / h ** 0.3 * np.sin(2 * np.pi * f * h * t + 0.3 * h)
    y = np.tanh(y * 0.6)
    y += 0.02 * shape(noise(sec), [(f * 3, 200, 1.0) for f in freqs])
    save(name, y, 0.8)


horn("horn_ship", [110.0], bright=0.72)          # deep ship's whistle (sustain loop)
horn("horn_boat", [330.0, 415.0], bright=0.55)   # small craft two-tone horn

# button click
n = int(SR * 0.05)
c = np.exp(-np.arange(n) / (SR * 0.006)) * np.sin(2 * np.pi * 1800 * np.arange(n) / SR)
save("click", c, 0.5)
print("ok")

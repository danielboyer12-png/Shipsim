"""Tileable PBR textures for ship materials (base colour + normal), generated with numpy.
Run: python make_textures.py <out_dir>"""
import sys, os, numpy as np
from PIL import Image
OUT = sys.argv[1] if len(sys.argv) > 1 else 'textures'
os.makedirs(OUT, exist_ok=True)
N = 1024
rng = np.random.default_rng(7)

def fnoise(n=N, beta=2.0, seed=0):
    """Periodic fractal noise via FFT, 0..1."""
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f)
    k = np.sqrt(fx**2 + fy**2); k[0, 0] = 1
    spec = (r.normal(size=(n, n)) + 1j * r.normal(size=(n, n))) / k**(beta / 2)
    spec[0, 0] = 0
    img = np.real(np.fft.ifft2(spec))
    img -= img.min(); img /= img.max()
    return img

def streaks(n=N, count=140, seed=1, length=(0.05, 0.35)):
    """Vertical rust/grime runs, wrapping in both axes."""
    r = np.random.default_rng(seed)
    img = np.zeros((n, n))
    for _ in range(count):
        x = r.integers(0, n); y0 = r.integers(0, n)
        ln = int(r.uniform(*length) * n); w = r.integers(2, 9)
        strength = r.uniform(0.25, 1.0)
        ys = (y0 + np.arange(ln)) % n
        fade = np.linspace(1, 0, ln) ** 1.5 * strength
        for dx in range(-w, w + 1):
            img[ys, (x + dx) % n] += fade * np.exp(-(dx / (w * 0.6))**2)
    img = np.clip(img, 0, 1.5) / 1.5
    # soften
    from numpy.fft import fft2, ifft2
    f = np.fft.fftfreq(n); fx, fy = np.meshgrid(f, f)
    g = np.exp(-((fx**2) * 2e5 + (fy**2) * 2e4))
    return np.clip(np.real(ifft2(fft2(img) * g)), 0, 1)

def plates(n=N, cols=4, rows=2, seam=3):
    """Weld seams of steel plates (height map: 1 = plate, 0 = seam)."""
    h = np.ones((n, n))
    for i in range(cols):
        x = i * n // cols; h[:, max(0, x - seam):x + seam] = 0.0
    for j in range(rows):
        y = j * n // rows; h[max(0, y - seam):y + seam, :] = 0.0
    return h

def normal_from_height(h, strength=4.0):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    nz = np.ones_like(h)
    n = np.stack([-gx, gy, nz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)

def save_rgb(name, rgb):
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(f'{OUT}/{name}.png', optimize=True)

grime = fnoise(beta=2.2, seed=3)
fine = fnoise(beta=1.0, seed=4)
rust = streaks(seed=5)
rust_light = streaks(count=60, seed=6, length=(0.03, 0.15))
pl = plates()

def paint(color, rust_amt=0.35, grime_amt=0.12, chips=0.0):
    c = np.array(color)[None, None, :] * np.ones((N, N, 1))
    c *= (1 - grime_amt * (grime[..., None] - 0.5) * 2)
    c *= (1 - 0.04 * (fine[..., None] - 0.5))
    rust_col = np.array([0.35, 0.17, 0.08])
    a = (rust * rust_amt)[..., None]
    c = c * (1 - a) + rust_col * a
    if chips:
        mask = (fnoise(beta=0.8, seed=9) > 1 - chips)[..., None]
        c = np.where(mask, rust_col * 0.9, c)
    # darker weld seams
    c *= (0.85 + 0.15 * pl[..., None])
    return c

mats = {
    'hull_navy': paint([0.05, 0.09, 0.22], 0.35),
    'hull_red': paint([0.42, 0.08, 0.06], 0.1, 0.2),
    'boot_black': paint([0.04, 0.04, 0.045], 0.2),
    'house_white': paint([0.86, 0.86, 0.84], 0.22, 0.08),
    'funnel_yellow': paint([0.85, 0.58, 0.06], 0.15),
    'deck_green': paint([0.18, 0.28, 0.2], 0.0, 0.25, chips=0.04),
    'deck_grey': paint([0.32, 0.33, 0.33], 0.0, 0.25, chips=0.04),
    'steel_grey': paint([0.38, 0.39, 0.4], 0.25, 0.15),
    'winch_red': paint([0.55, 0.06, 0.05], 0.2, 0.12),
    'hull_green': paint([0.08, 0.24, 0.16], 0.35),
    'hull_container_red': paint([0.5, 0.09, 0.07], 0.35),
    'ferry_white': paint([0.92, 0.92, 0.9], 0.12, 0.06),
    'orange': paint([0.95, 0.4, 0.05], 0.05, 0.08),
    'pilot_black': paint([0.06, 0.065, 0.07], 0.15),
}
for k, v in mats.items():
    save_rgb(k, v)
# rubber: fine tyre-like noise, no plates
rub = 0.05 + 0.03 * fine + 0.02 * grime
save_rgb('rubber', np.stack([rub, rub, rub * 1.05], -1))
# normal maps
Image.fromarray(normal_from_height(pl * 0.6 + fine * 0.15 + grime * 0.1, 3.0)).save(f'{OUT}/steel_normal.png', optimize=True)
grip = fnoise(beta=0.3, seed=11)
Image.fromarray(normal_from_height(pl * 0.4 + grip * 0.5, 2.5)).save(f'{OUT}/deck_normal.png', optimize=True)
ribs = (np.sin(np.arange(N) / N * 2 * np.pi * 32) * 0.5 + 0.5)[None, :] * np.ones((N, 1))
Image.fromarray(normal_from_height(ribs * 0.5 + fine * 0.2, 3.0)).save(f'{OUT}/rubber_normal.png', optimize=True)
print('textures written to', OUT)

# ---- containers: corrugated side panels, 6 m per tile, ~22 corrugations
corr = (np.abs(np.sin(np.arange(N) / N * np.pi * 22)) ** 0.6)[None, :] * np.ones((N, 1))
frame = np.ones((N, N))
for x in (0, N // 2):  # 40 ft box ends every 6 m tile roughly (corner posts)
    frame[:, max(0, x - 6):x + 6] = 0.3
frame[:18, :] = 0.3; frame[-18:, :] = 0.3
cont_h = corr * frame
Image.fromarray(normal_from_height(cont_h * 0.6 + fine * 0.1, 4.0)).save(f'{OUT}/container_normal.png', optimize=True)
def cont(color, rust_amt=0.15):
    c = np.array(color)[None, None, :] * np.ones((N, N, 1))
    c *= (1 - 0.16 * (grime[..., None] - 0.5) * 2)
    c *= (0.82 + 0.18 * corr[..., None])
    c *= (0.85 + 0.15 * frame[..., None])
    a = (rust_light * rust_amt)[..., None]
    return c * (1 - a) + np.array([0.33, 0.17, 0.08]) * a
for k, col in {'cont_red': [0.55, 0.1, 0.07], 'cont_blue': [0.07, 0.2, 0.45], 'cont_green': [0.1, 0.35, 0.18],
               'cont_grey': [0.45, 0.46, 0.46], 'cont_white': [0.82, 0.82, 0.78], 'cont_orange': [0.85, 0.38, 0.06],
               'cont_teal': [0.05, 0.38, 0.42], 'cont_brown': [0.4, 0.22, 0.12]}.items():
    save_rgb(k, cont(col))
save_rgb('hull_white', paint([0.88, 0.88, 0.86], 0.18, 0.08))
save_rgb('hull_grey', paint([0.5, 0.52, 0.54], 0.1, 0.1))
save_rgb('hull_blue', paint([0.05, 0.16, 0.38], 0.25))
save_rgb('hatch_grey', paint([0.3, 0.32, 0.34], 0.3, 0.2, chips=0.03))
save_rgb('tube_orange', np.clip(paint([0.95, 0.42, 0.08], 0.0, 0.06) / (0.85 + 0.15 * pl[..., None]), 0, 1))
print('extra textures written')

# ---- teak deck: planks along u with black caulking seams, 6 m tile, ~42 planks
pl_n = 42
v = np.arange(N) / N * pl_n
seam = (np.abs(v - np.round(v)) < 0.06).astype(float)[:, None] * np.ones((1, N))
grain = fnoise(beta=1.2, seed=21)
grain = (grain + 0.5 * np.sin(np.arange(N)[None, :] / N * 2 * np.pi * 90 + grain * 8)) / 1.5
butt = np.zeros((N, N))
r_ = np.random.default_rng(3)
for i in range(pl_n):
    y0 = int(i * N / pl_n); y1 = int((i + 1) * N / pl_n)
    x = r_.integers(0, N)
    butt[y0:y1, x:x + 3] = 1
    butt[y0:y1, (x + N // 2) % N:(x + N // 2) % N + 3] = 1
teak = np.array([0.55, 0.38, 0.22])[None, None, :] * (0.8 + 0.25 * grain[..., None])
teak *= (1 - 0.2 * (grime[..., None] - 0.5))
dark = np.array([0.05, 0.04, 0.03])
mask = np.clip(seam + butt, 0, 1)[..., None]
save_rgb('deck_teak', (teak * (1 - mask) + dark * mask).transpose(1, 0, 2))
Image.fromarray(normal_from_height((1 - np.clip(seam + butt, 0, 1) * 0.8 + grain * 0.05).T, 2.0)).save(f'{OUT}/teak_normal.png', optimize=True)
save_rgb('hull_yacht', paint([0.03, 0.05, 0.12], 0.0, 0.03))
save_rgb('sail_cloth', np.clip(np.array([0.92, 0.91, 0.86])[None, None, :] * (0.95 + 0.05 * fine[..., None]), 0, 1))
save_rgb('hull_orange_red', paint([0.75, 0.16, 0.06], 0.25))
print('yacht textures written')

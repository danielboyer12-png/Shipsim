"""Bake the bundled regional water-colour map for the ship sim.

Input: ESA Ocean Colour CCI v6.0 monthly composites (Rrs 443/560/665 nm and Kd490) at
1/8 degree, from NOAA CoastWatch ERDDAP (dataset pmlEsaCCI60OceanColorMonthly).
Output: water_colour.webp, RGBA8 equirectangular (lon -180..180, lat 90..-90):
  RGB = the water's own body colour (sRGB), from its remote-sensing reflectance
  A   = light attenuation Kd490, log-encoded: kd = 0.015 * 10^(A/255 * 2.3)  (0.015..3 m^-1)
Gaps (cloud, ice, land masks) are filled from the nearest valid water.

Usage: python3 -I bake_water_colour.py <raw_dir> <out.webp> [months e.g. 01,02,03]
"""
import sys, glob, os
import numpy as np
from scipy.io import netcdf_file
from scipy import ndimage
from PIL import Image

raw, out = sys.argv[1], sys.argv[2]
months = sys.argv[3].split(",") if len(sys.argv) > 3 else None
files = sorted(glob.glob(os.path.join(raw, "*.nc")))
if months:
    files = [f for f in files if os.path.basename(f)[5:7] in months]
bands = ["Rrs_665", "Rrs_560", "Rrs_443", "kd_490"]
stacks = {b: [] for b in bands}
for f in files:
    nc = netcdf_file(f, "r", mmap=False)
    for b in bands:
        a = nc.variables[b][0].astype(np.float32)
        a[(np.abs(a) > 1e10) | ~np.isfinite(a)] = np.nan
        stacks[b].append(a)
    nc.close()
med = {b: np.nanmedian(np.stack(stacks[b]), axis=0) for b in bands}
valid = np.isfinite(med["Rrs_443"]) & np.isfinite(med["Rrs_560"]) & np.isfinite(med["kd_490"])
# fill every gap from the nearest valid pixel (wrapping in longitude)
h, w = valid.shape
pad = w // 8
vpad = np.concatenate([valid[:, -pad:], valid, valid[:, :pad]], axis=1)
_, (ii, jj) = ndimage.distance_transform_edt(~vpad, return_indices=True)
ii = ii[:, pad:pad + w]; jj = (jj[:, pad:pad + w] - pad) % w
for b in bands:
    a = med[b]
    a = np.where(np.isfinite(a), a, 0.0)
    filled = a[ii, jj]
    # soften the nearest-pixel fill (land, ice) so rivers and lakes get a smooth average
    soft = ndimage.gaussian_filter(filled, 6, mode=("nearest", "wrap"))
    med[b] = np.where(valid, filled, soft)

# Body colour: reflectance -> albedo (pi * Rrs), lifted slightly so it reads in a game palette.
rrs = np.stack([np.clip(med["Rrs_665"], 0, None), np.clip(med["Rrs_560"], 0, None),
                np.clip(med["Rrs_443"], 0, None)], axis=-1)
lin = np.pi * rrs * np.array([1.5, 1.7, 1.9])
# Sediment-laden water (high attenuation, strong red/green return) reads brown-green, not teal.
kd0 = np.clip(med["kd_490"], 0.015, 3.0)
silt = np.clip((np.log10(kd0) - np.log10(0.15)) / (np.log10(0.9) - np.log10(0.15)), 0, 1)[..., None]
mud = lin[..., 1:2] * np.array([0.95, 0.85, 0.5]) * 1.1
lin = lin * (1 - 0.55 * silt) + mud * 0.55 * silt
lin[..., 1] += 0.10 * lin[..., 2]            # forward scattering keeps clear water from going violet
lin = np.clip(lin, 0, 1)
srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
kd = np.clip(med["kd_490"], 0.015, 3.0)
a = np.log10(kd / 0.015) / 2.3
img = np.dstack([srgb, a]).clip(0, 1)
img = (img * 255 + 0.5).astype(np.uint8)
Image.fromarray(img, "RGBA").save(out, lossless=True, quality=100, method=6)
print(out, os.path.getsize(out), "bytes from", len(files), "months; valid", valid.mean())

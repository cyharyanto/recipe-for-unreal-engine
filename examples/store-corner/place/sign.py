"""Hand-painted trade board: cream letters on faded green, invented wording, paint worn off by weather."""

import numpy as np, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from kit.mesh import OUT

W, H = 2048, 210
r = np.random.default_rng(3)
S = 2
im = Image.new("RGB", (W * S, H * S), (38, 54, 46))
d = ImageDraw.Draw(im)
FONTS = ["/mnt/c/Windows/Fonts/georgiab.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]
FONT = next((f for f in FONTS if os.path.exists(f)), None)  # any bold serif on this computer; no font is part of this recipe


def text(t, size, cx, cy, sp):
    F = ImageFont.truetype(FONT, size * S) if FONT else ImageFont.load_default(size * S)
    w = sum(F.getlength(c) + sp * S for c in t) - sp * S
    x = cx * S - w / 2
    for c in t:
        d.text((x, cy * S + r.normal(0, 1.2)), c, font=F, fill=(214, 201, 168), anchor="lm")
        x += F.getlength(c) + sp * S


d.rectangle((14 * S, 14 * S, (W - 14) * S, (H - 14) * S), outline=(196, 180, 140), width=5 * S)
text("GENERAL  STORE", 128, W / 2, H / 2 - 4, 16)
im = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.7))
a = np.asarray(im).astype(float)


def nz(sx, sy):
    n = Image.fromarray((r.random((max(2, H // sy), max(2, W // sx))) * 255).astype("u1")).resize((W, H), Image.BICUBIC)
    return np.asarray(n) / 255.0


wear = 0.45 * nz(130, 9) + 0.35 * nz(18, 3) + 0.2 * nz(400, 60)
k = np.clip((wear - 0.56) * 4, 0, 1)[..., None]
a = a * (1 - k) + np.array([122, 108, 90]) * (0.8 + 0.3 * nz(60, 2)[..., None]) * k
a *= (0.7 + 0.45 * nz(300, 40))[..., None]
edge = np.minimum(np.arange(H), np.arange(H)[::-1])[:, None] / 30.0
a = a * np.clip(0.62 + 0.4 * edge, 0, 1)[..., None]
run = np.asarray(Image.fromarray((r.random((3, W // 9)) * 255).astype("u1")).resize((W, H), Image.BICUBIC)) / 255.0
a *= (1 - 0.28 * np.clip(run - 0.5, 0, 1) * 2)[..., None]
TEXTURES = os.path.join(OUT, "..", "textures")
os.makedirs(TEXTURES, exist_ok=True)
Image.fromarray(np.clip(a, 0, 255).astype("u1")).save(os.path.join(TEXTURES, "sign_Diffuse.png"))
print("sign painted")

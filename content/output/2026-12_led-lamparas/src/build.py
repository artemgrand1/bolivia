#!/usr/bin/env python3
"""Build 60 vertical videos for LED lamp ads. Usage: build.py [only_index]"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
CW, CH = 940, 1150          # media card
CX, CY = 70, 560
FPS, SHOT = 30, 3.0
SRC = os.environ.get("SRC", "/mnt/user-data/uploads")
DEMO = f"{SRC}/832ca59a-solidora-lamp-demo.mp4"
WORK = os.environ.get("WORK", "/tmp/lamps/work")
OUT = os.environ.get("OUT", "/tmp/lamps/out")
BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
XBOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
GOLD = (227, 196, 138)
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def font(path, size):
    return ImageFont.truetype(path if os.path.exists(path) else BOLD, size)

# ---------- static layers ----------
def make_static():
    bg = Image.new("RGB", (W, H), (9, 11, 16))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(9 + 8 * t), int(11 + 9 * t), int(16 + 16 * t)))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([CX - 120, CY + 150, CX + CW + 120, CY + CH - 100], fill=(40, 52, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    bg = Image.blend(bg, Image.eval(glow, lambda v: v), 0.35)
    # card shadow
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle([CX, CY + 18, CX + CW, CY + CH + 18], 40, fill=150)
    sh = sh.filter(ImageFilter.GaussianBlur(28))
    bg.paste((0, 0, 0), (0, 0), sh)
    bg.save(f"{WORK}/bg.png")
    m = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, CW - 1, CH - 1], 40, fill=255)
    m.save(f"{WORK}/mask.png")
    # CTA pill
    cta = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(cta)
    f = font(BOLD, 50)
    txt = "Lee la descripción  ↓"
    tw = d.textlength(txt, font=f)
    pw, ph = tw + 110, 108
    x0 = (W - pw) / 2
    d.rounded_rectangle([x0, 46, x0 + pw, 46 + ph], ph / 2, fill=GOLD + (255,))
    d.text((W / 2, 46 + ph / 2), txt, font=f, fill=(20, 20, 24), anchor="mm")
    cta.save(f"{WORK}/cta.png")

KICKERS = ["VENTA POR MAYOR", "PARA REVENDEDORES", "STOCK EN SANTA CRUZ", "LÁMPARA LED CON SENSOR"]

def make_title(i, title):
    im = Image.new("RGBA", (W, 560), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((64, 78), "SOLIDORA", font=font(XBOLD, 36), fill=(255, 255, 255))
    d.text((W / 2, 196), KICKERS[i % len(KICKERS)], font=font(SEMI, 32), fill=GOLD, anchor="mm")
    lines = title.split("|")
    size = 96
    while size > 50:
        f = font(XBOLD, size)
        if max(d.textlength(l, font=f) for l in lines) <= W - 110:
            break
        size -= 2
    f = font(XBOLD, size)
    lh = int(size * 1.15)
    y = 260 + (2 - len(lines)) * lh // 2
    for l in lines:
        d.text((W / 2, y + lh / 2), l, font=f, fill=(255, 255, 255), anchor="mm",
               stroke_width=0)
        y += lh
    p = f"{WORK}/title_{i:02d}.png"
    im.save(p)
    return p

# ---------- shots (card-sized clips) ----------
# demo video card region: x96 y356 w526 h748; cut to card aspect 526x644
VCROP = "crop=526:644:96:408"
VSHOTS = {  # name: (start, source_len)
    "v_sensor": (0.15, 3.0), "v_sensor2": (0.6, 3.0), "v_iman": (3.75, 2.85),
    "v_estante": (7.4, 3.0), "v_estante2": (8.5, 3.0), "v_usb": (12.2, 2.5),
}
IMGS = {  # name: (file, crop box l,t,r,b)
    "i_cocina": ("465cc509-image.jpg", None),
    "i_cajas": ("0b88c200-image.jpg", None),
    "i_kit": ("f7f258db-image.jpg", None),
    "i_sensor": ("75583dc4-image.jpg", (250, 420, 900, 1215)),
    "i_modos": ("13ff1288-image.jpg", (390, 600, 940, 1272)),
    "i_bateria": ("4bc4a9a1-image.jpg", (190, 340, 720, 988)),
    "i_luz": ("63261613-image.jpg", (40, 240, 760, 1120)),
}

def cover_crop(im, aw, ah):
    w, h = im.size
    r = aw / ah
    if w / h > r:
        nw = int(h * r); l = (w - nw) // 2
        return im.crop((l, 0, l + nw, h))
    nh = int(w / r); t = (h - nh) // 2
    return im.crop((0, t, w, t + nh))

def make_shots():
    n = int(FPS * SHOT)
    for name, (st, ln) in VSHOTS.items():
        out = f"{WORK}/{name}.mp4"
        if os.path.exists(out): continue
        speed = ln / SHOT
        run(["ffmpeg", "-y", "-ss", str(st), "-t", str(ln), "-i", DEMO, "-vf",
             f"{VCROP},setpts=PTS/{speed},scale={CW}:{CH}:flags=lanczos,fps={FPS},format=yuv420p",
             "-frames:v", str(n), "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast", out])
    for k, (name, (fn, box)) in enumerate(IMGS.items()):
        for zdir in ("in", "out"):
            out = f"{WORK}/{name}_{zdir}.mp4"
            if os.path.exists(out): continue
            im = Image.open(f"{SRC}/{fn}").convert("RGB")
            if box: im = im.crop(box)
            im = cover_crop(im, CW, CH).resize((CW * 2, CH * 2), Image.LANCZOS)
            p = f"{WORK}/{name}.png"; im.save(p)
            z = "min(1+0.0012*on,1.11)" if zdir == "in" else "max(1.11-0.0012*on,1)"
            run(["ffmpeg", "-y", "-loop", "1", "-i", p, "-vf",
                 f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={CW}x{CH}:fps={FPS},format=yuv420p",
                 "-frames:v", str(n), "-c:v", "libx264", "-crf", "16", "-preset", "fast", out])

VLIST = ["v_sensor", "v_iman", "v_estante", "v_usb", "v_sensor2", "v_estante2"]
ILIST = [f"{n}_{z}" for z in ("in", "out") for n in IMGS]

def shots_for(i):
    # 4 shots: video, image, video, image — rotated so neighbours differ
    return [VLIST[i % 6], ILIST[(i * 3) % 14], VLIST[(i + 3) % 6], ILIST[(i * 3 + 5) % 14]]

def build(i, item, music=None):
    title = make_title(i, item["t"])
    shots = shots_for(i)
    lst = f"{WORK}/list_{i:02d}.txt"
    with open(lst, "w") as fh:
        for s in shots: fh.write(f"file '{WORK}/{s}.mp4'\n")
    dur = SHOT * len(shots)
    out = f"{OUT}/{i + 1:02d}.mp4"
    fc = (f"[1:v]format=yuv420p[m];[2:v]alphaextract[a];"
          f"[1:v][2:v]alphamerge[card];"
          f"[0:v][card]overlay={CX}:{CY}[b1];"
          f"[b1][3:v]overlay=0:0[b2];"
          f"[4:v]format=rgba,fade=in:st=0.4:d=0.4:alpha=1[cta];"
          f"[b2][cta]overlay=0:1700:shortest=0,format=yuv420p[v]")
    fc = (f"[2:v]format=gray[mask];[1:v][mask]alphamerge[card];"
          f"[0:v][card]overlay={CX}:{CY}[b1];[b1][3:v]overlay=0:0[b2];"
          f"[4:v]format=rgba,fade=in:st=0.4:d=0.4:alpha=1[cta];"
          f"[b2][cta]overlay=0:1700,format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", "-loop", "1", "-t", str(dur), "-i", f"{WORK}/bg.png",
           "-f", "concat", "-safe", "0", "-i", lst,
           "-loop", "1", "-t", str(dur), "-i", f"{WORK}/mask.png",
           "-loop", "1", "-t", str(dur), "-i", title,
           "-loop", "1", "-t", str(dur), "-i", f"{WORK}/cta.png"]
    if music:
        off = (i * 7.3) % max(1, music[1] - dur - 1)
        cmd += ["-ss", f"{off:.2f}", "-i", music[0]]
        fc += f";[5:a]atrim=0:{dur},asetpts=PTS-STARTPTS,afade=in:d=0.6,afade=out:st={dur - 1.2}:d=1.2,volume=0.9[aout]"
    cmd += ["-filter_complex", fc, "-map", "[v]"]
    if music: cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "128k"]
    cmd += ["-t", str(dur), "-r", str(FPS), "-c:v", "libx264", "-crf", "24", "-preset", "medium",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    run(cmd)
    return out

if __name__ == "__main__":
    items = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "copy.json")))
    make_static(); make_shots()
    music = None
    if os.environ.get("MUSIC"):
        mus = os.environ["MUSIC"].split(",")
        durs = [float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", m],
                capture_output=True, text=True).stdout) for m in mus]
    only = [int(a) for a in sys.argv[1:]]
    for i, it in enumerate(items):
        if only and i not in only: continue
        if os.environ.get("MUSIC"):
            k = i % len(mus); music = (mus[k], durs[k])
        print(build(i, it, music), flush=True)

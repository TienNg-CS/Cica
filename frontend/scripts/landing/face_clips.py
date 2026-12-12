"""Make the landing-page hero clips (components/landing/FaceScanner.tsx) from the reference
screen recording of the hero, keeping its own scan animation.

    python scripts/landing/face_clips.py path/to/recording.mp4

The recording draws its scan boxes into the frames: dots blink, an L-shaped corner grows, the box
closes, then a label decodes inside. Those strokes are kept as they are (nothing is painted over
the skin), so nothing smears. Only the English label text is taken out (a few thin strokes); the
page writes its own label there in Vietnamese or English, following the recorded box positions.

Writes into public/landing/:
    face-hero.mp4          the whole hero moment forward then backward (loops without a jump):
                           clean face, scan, boxes appear one by one, then all of it in reverse
    face-hero.webp         its first frame (poster); face-hero-still.webp a settled frame
    face-hero-track.json   per-frame box rectangles (0..1 of the frame), used for the labels

The crop, timing and white point below fit that one recording (1390x786, hero after a reload at
2.0 s). Needs ffmpeg on PATH and: pip install numpy opencv-python-headless pillow
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[2] / "public" / "landing"

T0, T1 = 2.0, 6.6
CX, CY, CW, CH = 360, 54, 640, 696  # source rows 54..750
PAD_TOP = 104  # -> 640 x 800 (4:5)
FW, FH = CW, CH + PAD_TOP
OW, OH = 768, 960
WHITE_POINT = 251.0
STILL = 100  # settled frame for the reduced-motion poster
SETTLED = 84  # a frame with all three boxes closed, where box tracking starts
# The reference page fades the bottom of its photo into white with a linear gradient: fully
# visible above source row FADE_TOP, gone at FADE_END (measured from the darkest hair per row).
FADE_TOP, FADE_END, FADE_WHITE = 570.0, 798.0, 252.0
NAMES = ["oil", "lines", "pores"]  # forehead, eye, cheek


def read_frames(src):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(T0), "-t", str(T1 - T0), "-i", src,
         "-vf", f"crop={CW}:{CH}:{CX}:{CY}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, CH, CW, 3)


def thin_white(rgb, k=7, th=10, lo=165, smax=75):
    lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    tophat = lum - cv2.morphologyEx(lum, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
    return ((tophat > th) & (lum > lo) & (sat < smax)).astype(np.uint8), tophat, lum


def complete_boxes(rgb):
    """Boxes whose top and left lines are fully drawn (the reference draws those first, then the
    bottom and right lines grow in); the component's bounding box is then the box itself."""
    white, _, _ = thin_white(rgb, lo=150)
    hor = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((1, 15), np.uint8))
    ver = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((15, 1), np.uint8))
    lines = hor | ver
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(lines, np.ones((5, 5), np.uint8)))
    out = []
    for i in range(1, n):
        x, y, w, h, _ = stats[i]
        if not (40 <= w <= 150 and 40 <= h <= 150 and 0.7 <= w / h <= 1.4):
            continue
        x, y, w, h = x + 2, y + 2, w - 4, h - 4
        band = 3
        top = hor[max(y - band, 0):y + band, x:x + w].any(0).mean()
        lef = ver[y:y + h, max(x - band, 0):x + band].any(1).mean()
        if min(top, lef) > 0.85:
            out.append((float(x), float(y), float(w), float(h)))
    return out


def label_zone(box):
    x, y, w, h = box
    return int(x + 0.05 * w), int(y + 0.6 * h), int(x + 0.74 * w), int(y + h - 0.06 * h)


def label_mask(rgb, box):
    white, tophat, lum = thin_white(rgb, k=5, th=6, lo=140, smax=70)
    white &= (lum > cv2.blur(lum, (15, 15)) + 5).astype(np.uint8)
    x0, y0, x1, y1 = label_zone(box)
    m = np.zeros_like(white)
    m[y0:y1, x0:x1] = white[y0:y1, x0:x1]
    m[cv2.blur(lum, (9, 9)) < 150] = 0  # catchlights sit on a dark iris: keep them
    # leave the box's own border alone (it is kept)
    x, y, w, h = [int(round(v)) for v in box]
    m[y + h - 4:y + h + 4, :] = 0
    m[:, x - 4:x + 4] = 0
    return m


def hair_top(rgb):
    """First row of the hair mass. The reference's menu text slides in over the top rows in the
    first frames; its strokes are thin, so an opening removes them and only the hair is left."""
    lum = rgb.astype(np.int16).mean(2)
    d = (lum[:, 120:600] < 150).astype(np.uint8)
    d = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    r = np.nonzero(d.sum(1) > 3)[0]
    return int(r.min()) if len(r) else 0


def flatten_background(f):
    """The studio backdrop has a faint grey halo around the head; cut off at the frame edge it
    would show as a soft box on the page. Near-white, colourless pixels connected to the frame
    edge are lifted to pure white, each by its own brightness (no blur, so hair stays crisp)."""
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = f.max(axis=2) - f.min(axis=2)
    cand = ((lum > 232) & (sat < 16)).astype(np.uint8)
    _, lab = cv2.connectedComponents(cand, connectivity=4)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    bg = np.isin(lab, edge[edge > 0])
    w = np.clip((lum - 232) / 14, 0, 1) * np.clip((16 - sat) / 8, 0, 1) * bg
    return f + (255 - f) * w[..., None]


def unfade(f):
    """Undo the reference's bottom fade: seen = a*photo + (1-a)*white, so photo = (seen - (1-a)*white) / a.
    Noise grows as 1/a, so the boosted detail is softened a little where a is small."""
    y = np.arange(CH, dtype=np.float32) + CY
    a = np.clip(1 - (y - FADE_TOP) / (FADE_END - FADE_TOP), 0.2, 1)[:, None, None]
    out = (f - (1 - a) * FADE_WHITE) / a
    smooth = cv2.bilateralFilter(np.clip(out, 0, 255).astype(np.float32), 5, 18, 3)
    k = np.clip((1 / a - 1.4) / 2.5, 0, 0.7)
    return np.clip(out * (1 - k) + smooth * k, 0, 255)


def prepare(rgb):
    """Bottom fade undone, nav residue and headline glyphs to white, white point to 255, edges
    eased to white."""
    f = unfade(rgb.astype(np.float32))
    top = max(hair_top(rgb) - 4, 0)
    ramp = np.clip((np.arange(CH) - (top - 3)) / 3.0, 0, 1)[:, None, None]
    f = f * ramp + 255 * (1 - ramp)
    # the reference's headline sits left of the hair at source x < 380, y 380..560
    f[380 - CY:560 - CY, :380 - CX] = 255
    f = np.clip(f * (255.0 / WHITE_POINT), 0, 255)
    f = flatten_background(f)
    xs = np.arange(CW)
    side = np.clip(np.minimum(xs, CW - 1 - xs) / 8.0, 0, 1)[None, :, None]
    return f * side + 255 * (1 - side)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    OUT.mkdir(parents=True, exist_ok=True)
    frames = read_frames(sys.argv[1])
    n = len(frames)
    print("frames", n)

    # 1) closed boxes per frame -> three tracks by nearest neighbour from a settled reference frame
    det = [complete_boxes(f) for f in frames]
    ref = sorted(det[SETTLED], key=lambda b: b[1])
    assert len(ref) == 3, ref
    rest = sorted(ref[1:], key=lambda b: b[0])
    ref = [ref[0], rest[1], rest[0]]  # forehead, eye, cheek
    tracks = [[None] * n for _ in range(3)]
    for k in range(3):
        tracks[k][SETTLED] = ref[k]
    for direction in (1, -1):
        prev = list(ref)
        rng = range(SETTLED + 1, n) if direction == 1 else range(SETTLED - 1, -1, -1)
        for i in rng:
            for k in range(3):
                best, bd = None, 1e9
                for b in det[i]:
                    if abs(b[2] - prev[k][2]) > 0.12 * prev[k][2] or abs(b[3] - prev[k][3]) > 0.12 * prev[k][3]:
                        continue
                    d = abs(b[0] - prev[k][0]) + abs(b[1] - prev[k][1]) + abs(b[2] - prev[k][2])
                    if d < bd:
                        best, bd = b, d
                if best is not None and bd < 40:
                    tracks[k][i] = best
                    prev[k] = best
    for k in range(3):
        have = [i for i in range(n) if tracks[k][i] is not None]
        print(NAMES[k], "closed from frame", have[0], "count", len(have))

    # fill gaps after the first closed frame by linear interpolation
    first_closed = []
    for k in range(3):
        have = [i for i in range(n) if tracks[k][i] is not None]
        first_closed.append(have[0])
        arr = np.array([tracks[k][i] for i in have], np.float32)
        full = np.stack([np.interp(np.arange(n), have, arr[:, c]) for c in range(4)], 1)
        # gentle smoothing of jitter (detections are whole pixels)
        sm = full.copy()
        for i in range(n):
            lo, hi = max(have[0], i - 1), min(n, i + 2)
            if hi > lo:
                sm[i] = full[lo:hi].mean(0)
        for i in range(n):
            tracks[k][i] = tuple(sm[i]) if i >= have[0] else None

    # 2) label timing: amount of label ink in each box, frame by frame
    ink = np.zeros((3, n))
    for i in range(n):
        for k in range(3):
            if tracks[k][i] is not None:
                ink[k, i] = label_mask(frames[i], tracks[k][i]).sum()
    labels = []
    for k in range(3):
        full = np.median(ink[k, SETTLED - 20:])
        on = [i for i in range(n) if ink[k, i] > 0.12 * full]
        start = on[0] if on else first_closed[k]
        done = next((i for i in range(start, n) if ink[k, i] > 0.85 * full), start + 8)
        labels.append({"start": int(start), "done": int(done)})
        print(NAMES[k], "label ink from frame", start, "(FaceScanner LABEL_START is set by eye from this)")

    # 3) clean: labels out, page prep, top padding
    def finish(i):
        rgb = frames[i]
        m = np.zeros(rgb.shape[:2], np.uint8)
        for k in range(3):
            if tracks[k][i] is not None and i >= labels[k]["start"] - 1:
                m |= label_mask(rgb, tracks[k][i])
        m = cv2.dilate(m, np.ones((5, 5), np.uint8))
        clean = cv2.inpaint(rgb, m, 3, cv2.INPAINT_TELEA) if m.any() else rgb
        f = prepare(clean)
        canvas = np.full((FH, FW, 3), 255, np.float32)
        canvas[PAD_TOP:] = f
        big = cv2.resize(canvas, (OW, OH), interpolation=cv2.INTER_LANCZOS4)
        blur = cv2.GaussianBlur(big, (0, 0), 0.9)
        return np.clip(big * 1.18 - blur * 0.18 + 0.5, 0, 255).astype(np.uint8)

    cache = {}
    def get(i):
        if i not in cache:
            cache[i] = finish(i)
        return cache[i]

    def encode(name, order, gop):
        enc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", "30",
             "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-g", str(gop), "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(OUT / name)],
            stdin=subprocess.PIPE,
        )
        for i in order:
            enc.stdin.write(get(i).tobytes())
        enc.stdin.close()
        enc.wait()

    # the whole head movement, forward then back, so the loop never jumps
    order = list(range(n)) + list(range(n - 2, 0, -1))
    encode("face-hero.mp4", order, 60)
    Image.fromarray(get(0)).save(OUT / "face-hero.webp", quality=86, method=6)
    Image.fromarray(get(STILL)).save(OUT / "face-hero-still.webp", quality=86, method=6)

    def norm(b):
        if b is None:
            return None
        x, y, w, h = b
        return [round(x / FW, 4), round((y + PAD_TOP) / FH, 4), round(w / FW, 4), round(h / FH, 4)]

    track = {
        "fps": 30,
        "aspect": [FW, FH],
        "order": order,
        "still": STILL,
        "labels": labels,
        "boxes": [[norm(tracks[k][i]) for k in range(3)] for i in range(n)],
    }
    (OUT / "face-hero-track.json").write_text(json.dumps(track, separators=(",", ":")))
    print("clip frames", len(order))


if __name__ == "__main__":
    main()

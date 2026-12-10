"""Make the generated person blend into the CCTV frame: soften ONLY the edited region.
Edited region = pixels that differ from the source frame (dilated + feathered). Inside it:
Gaussian blur (sigma 1.0 at 1024 px width, scaled), local contrast pulled 10% toward the
neighbourhood mean, light sensor noise. Overlay bands (top 8% / bottom 10%) and the rest of the
image are untouched. Tuned visually against the original person's motion blur.
Usage: python3 tools/soften_edit.py <project_dir> <in_folder> <out_folder> [sigma=1.0] [contrast=0.9]"""
import cv2, numpy as np, os, sys, json

root, fin, fout = sys.argv[1], sys.argv[2], sys.argv[3]
SIG = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
CON = float(sys.argv[5]) if len(sys.argv) > 5 else 0.9
fin, fout = os.path.join(root, fin), os.path.join(root, fout)
os.makedirs(fout, exist_ok=True)
jobs = {j['id']: j for j in json.load(open(os.path.join(root, 'jobs.json')))}


def mask_of(gen, src):
    H, W = gen.shape[:2]
    d = cv2.absdiff(cv2.GaussianBlur(gen, (9, 9), 0), cv2.GaussianBlur(src, (9, 9), 0)).max(axis=2)
    d[: int(H * .08)] = 0; d[int(H * .9):] = 0
    m = (d > 30).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(m, np.ones((15, 15), np.uint8))


n = 0
for f in sorted(os.listdir(fin)):
    i = f[:-4]
    if not f.endswith('.png') or i not in jobs: continue
    gen = cv2.imread(os.path.join(fin, f)); H, W = gen.shape[:2]; k = W / 1024
    src = cv2.resize(cv2.imread(os.path.join(root, jobs[i]['frame'])), (W, H), interpolation=cv2.INTER_AREA)
    m = mask_of(gen, src)
    rng = np.random.default_rng(abs(hash(i)) % 2**32)
    b = cv2.GaussianBlur(gen, (0, 0), SIG * k).astype(np.float32)
    mean = cv2.GaussianBlur(b, (0, 0), 12 * k)
    b = mean + (b - mean) * CON
    b += rng.normal(0, 2.0, b.shape[:2])[..., None]
    fm = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 5 * k)
    fm[: int(H * .08)] = 0; fm[int(H * .9):] = 0          # never touch the burned-in overlays
    fm = fm[..., None]
    res = np.clip(gen * (1 - fm) + b * fm, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(fout, f), res); n += 1
print(n, 'images softened ->', fout)

"""Measure whether the edited person is sharper / higher-contrast than the CCTV background.
For each generated image: mask = region that differs from the source frame (the edited person);
ring = band around the mask (unchanged background).
sharp_ratio = (lapvar(gen,mask)/lapvar(src,mask)) / (lapvar(gen,ring)/lapvar(src,ring))
  -> >1 means the new person is crisper than the original person at that spot, after normalising
     for any global resampling difference.
contrast_ratio = std(gen,mask) / std(src,mask), likewise normalised by the ring.
Usage: python3 tools/sharpness_check.py <project_dir> [folder=generated/pass] > qa/sharpness.tsv"""
import cv2, numpy as np, os, sys, json

root = sys.argv[1]
folder = os.path.join(root, sys.argv[2] if len(sys.argv) > 2 else 'generated/pass')
jobs = {j['id']: j for j in json.load(open(os.path.join(root, 'jobs.json')))}


def edited_mask(gen, src):
    H, W = gen.shape[:2]
    d = cv2.absdiff(cv2.GaussianBlur(gen, (9, 9), 0), cv2.GaussianBlur(src, (9, 9), 0)).max(axis=2)
    d[: int(H * .08)] = 0; d[int(H * .9):] = 0
    m = (d > 40).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.dilate(m, np.ones((9, 9), np.uint8))
    cnt, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if cnt <= 1: return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (lab == k).astype(np.uint8)


def lapvar(g, m):
    l = cv2.Laplacian(g, cv2.CV_64F)
    return float(l[m > 0].var()) + 1e-6


print('id\tsharp_ratio\tcontrast_ratio\tarea')
for f in sorted(os.listdir(folder)):
    i = f[:-4]
    if not f.endswith('.png') or i not in jobs: continue
    gen = cv2.imread(os.path.join(folder, f))
    H, W = gen.shape[:2]
    src = cv2.resize(cv2.imread(os.path.join(root, jobs[i]['frame'])), (W, H), interpolation=cv2.INTER_AREA)
    m = edited_mask(gen, src)
    if m is None or m.sum() < 300:
        print(f'{i}\tnan\tnan\t0'); continue
    ring = cv2.dilate(m, np.ones((41, 41), np.uint8)) - cv2.dilate(m, np.ones((11, 11), np.uint8))
    gg, sg = cv2.cvtColor(gen, cv2.COLOR_BGR2GRAY), cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
    norm = lapvar(gg, ring) / lapvar(sg, ring)
    sr = lapvar(gg, m) / lapvar(sg, m) / norm
    cnorm = (gg[ring > 0].std() + 1e-6) / (sg[ring > 0].std() + 1e-6)
    cr = (gg[m > 0].std() + 1e-6) / (sg[m > 0].std() + 1e-6) / cnorm
    print(f'{i}\t{sr:.2f}\t{cr:.2f}\t{int(m.sum())}')

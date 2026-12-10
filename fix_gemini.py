"""Remove the Gemini sparkle watermark (bottom-right) by pasting back the source-frame patch with a feathered mask.
Applies to inbox images of size 1024x576 not yet listed in qa/gemini_fixed.txt.
Usage: python3 tools/fix_gemini.py <project_dir>"""
import cv2, numpy as np, os, sys, json
root = sys.argv[1]
inbox = os.path.join(root, 'generated/inbox')
done_f = os.path.join(root, 'qa/gemini_fixed.txt')
done = set(open(done_f).read().split()) if os.path.exists(done_f) else set()
jobs = {j['id']: j for j in json.load(open(os.path.join(root, 'jobs.json')))}
n = 0
for f in sorted(os.listdir(inbox)):
    i = f[:-4]
    if not f.endswith('.png') or i in done or i not in jobs: continue
    p = os.path.join(inbox, f); g = cv2.imread(p)
    if g is None: continue
    H, W = g.shape[:2]
    if abs(W / H - 16 / 9) > .05 or W > 1200: continue  # not a Gemini output
    s = cv2.resize(cv2.imread(os.path.join(root, jobs[i]['frame'])), (W, H), interpolation=cv2.INTER_AREA)
    x0, y0, x1, y1 = int(W * .855), int(H * .77), int(W * .97), int(H * .915)
    m = np.zeros((H, W), np.float32); m[y0:y1, x0:x1] = 1
    m = cv2.GaussianBlur(m, (21, 21), 0)[..., None]
    g = (g * (1 - m) + s * m).astype(np.uint8)
    cv2.imwrite(p, g); open(done_f, 'a').write(i + '\n'); n += 1
print('fixed', n)

"""Build QA sheets: for each generated image, crop the edited region (diff vs source frame) and show orig|gen side by side.
Usage: python3 -I qa_sheet.py <project_dir> <out_dir> [--all]
Images already listed in qa/reviewed.txt are skipped unless --all."""
import cv2, numpy as np, os, sys, json

root, out = sys.argv[1], sys.argv[2]
import subprocess; subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fix_gemini.py'), root], check=True)  # always strip Gemini sparkle first
os.makedirs(out, exist_ok=True)
inbox = os.path.join(root, 'generated/inbox')
reviewed_f = os.path.join(root, 'qa/reviewed.txt')
os.makedirs(os.path.dirname(reviewed_f), exist_ok=True)
reviewed = set(open(reviewed_f).read().split()) if os.path.exists(reviewed_f) and '--all' not in sys.argv else set()
jobs = {j['id']: j for j in json.load(open(os.path.join(root, 'jobs.json')))}

names = sorted(n for n in os.listdir(inbox) if n.endswith('.png') and n[:-4] in jobs and n[:-4] not in reviewed)
panels = []
for n in names:
    j = jobs[n[:-4]]
    gen = cv2.imread(os.path.join(inbox, n))
    src = cv2.imread(os.path.join(root, j['frame']))
    H, W = gen.shape[:2]
    srcr = cv2.resize(src, (W, H))
    d = cv2.absdiff(cv2.GaussianBlur(gen, (9, 9), 0), cv2.GaussianBlur(srcr, (9, 9), 0)).max(axis=2)
    d[: int(H * .08)] = 0; d[int(H * .9):] = 0          # ignore overlay bands
    m = (d > 40).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.dilate(m, np.ones((25, 25), np.uint8))
    cnt, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if cnt > 1:
        k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        x, y, w, h = stats[k, :4]
    else:
        x, y, w, h = W // 4, H // 2, W // 2, H // 2
    cx, cy = x + w // 2, y + h // 2
    s = max(w, h, 260) * 1.3
    x0, y0 = int(max(0, cx - s / 2)), int(max(0, cy - s / 2))
    x1, y1 = int(min(W, x0 + s)), int(min(H, y0 + s))
    a = cv2.resize(srcr[y0:y1, x0:x1], (420, 420)); b = cv2.resize(gen[y0:y1, x0:x1], (420, 420))
    full = cv2.resize(gen, (420 * 16 // 9, 420))
    p = np.hstack([a, b, full])
    cv2.putText(p, n[:-4], (5, 25), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 0, 255), 2)
    panels.append(p)

per = 4
for i in range(0, len(panels), per):
    chunk = panels[i:i + per]
    cv2.imwrite(os.path.join(out, f'qa_{i // per:03d}.jpg'), np.vstack(chunk), [cv2.IMWRITE_JPEG_QUALITY, 85])
open(os.path.join(out, 'batch.txt'), 'w').write('\n'.join(n[:-4] for n in names))
print(len(names), 'images ->', (len(panels) + per - 1) // per, 'sheets')

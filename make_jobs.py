"""Build jobs.json: one entry per (frame, variant) with the full prompt."""
import json, random, sys

random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 0)

HEAD = ("Edit this image (image generation). This is a real night-time CCTV still from a security camera mounted about 4-5 m high, "
        "looking down at roughly 35-40 degrees, over an outdoor fitness area and tiled walkway of an apartment complex. "
        "Edit ONLY the selected person. Everything else must stay identical: same framing, no crop, same 16:9 aspect ratio, "
        "same camera angle and lens distortion, same warm street-lamp lighting and white balance, same CCTV look (low resolution, "
        "slight blur, sensor noise, compression), same overlays exactly as they are (timestamp top-left, \"154.T1.S219.KHU VUI CHOI\" "
        "bottom-right), same tiles, lime-green fitness machines, plants, red fire hydrant, bench and all other people. "
        "Do not sharpen, upscale, beautify, add HDR or change colors.")
TAIL = ("The person must be anatomically correct: one head, two arms, two legs, natural joint angles, realistic proportions, "
        "and the same size in the frame as the original person at this distance. The body lies flat on the ground in full contact, "
        "seen from the camera's high-angle perspective (foreshortened correctly), with a soft contact shadow consistent with the "
        "overhead lamps. The person must have the same blur, noise and low detail as the rest of the CCTV frame, not sharper or "
        "cleaner. No extra people, no duplicated limbs, no melted or merged body parts. Do not change any other person in the image.")

TARGET = "the person lying on the ground who is closest to the camera (the lowest lying person in the frame)"

ORIENT = [
    "his head now points toward the camera (bottom of the frame) and his feet point away from the camera. His body axis is rotated about 180 degrees on the ground plane",
    "his body now lies across the walkway, parallel to the bottom edge of the frame, head on the left and feet on the right. His body axis is rotated about 90 degrees on the ground plane",
    "his body now lies across the walkway, parallel to the bottom edge of the frame, head on the right and feet on the left. His body axis is rotated about 90 degrees on the ground plane",
    "his body now lies diagonally, head pointing to the upper-left toward the planter edge and feet pointing to the lower-right. His body axis is rotated about 45 degrees on the ground plane",
    "his body now lies diagonally, head pointing to the lower-left and feet pointing to the upper-right toward the fitness equipment. His body axis is rotated about 135 degrees on the ground plane",
]
PEOPLE = [
    "a middle-aged woman, about 45, shoulder-length black hair, dark blue long-sleeve shirt, grey trousers, sneakers",
    "an elderly man, about 70, thin, short white hair, beige short-sleeve shirt, brown trousers, sandals",
    "a young woman, about 25, long black hair in a ponytail, pink T-shirt, light blue jeans, white sneakers",
    "a heavy-set man, about 40, short black hair, dark green polo shirt, khaki shorts, black slippers",
    "a teenage boy, about 15, black hoodie, black track pants, white sneakers",
    "an elderly woman, about 65, short grey hair, floral blouse, dark loose trousers, slippers",
    "a man, about 30, red T-shirt, dark jeans, black sneakers",
    "a woman, about 35, white long-sleeve shirt, black leggings, grey running shoes",
    "a man, about 50, slightly bald, striped grey shirt, black trousers, leather shoes",
    "a young man, about 20, yellow sports T-shirt, black shorts, flip-flops",
    "a delivery worker, about 30, green jacket, dark trousers, black shoes",
    "a woman, about 55, purple pyjama-style shirt and trousers, plastic slippers",
]
POSES = [
    "lying on his right side, curled up, knees pulled toward the chest, right arm under his head, left arm resting over his knees",
    "lying face down (prone), head turned to one side, both arms bent beside the head, legs straight",
    "lying on his back, arms spread out loosely to the sides, legs straight and slightly apart, as if collapsed",
    "lying on his left side, legs slightly bent and stacked, left arm stretched out above the head, right arm resting on the hip",
    "lying on his back, one knee raised with the foot flat on the ground, the other leg straight, arms resting on the stomach",
    "lying face down, one arm stretched forward, the other arm along the body, one knee bent out to the side (recovery-like position)",
    "lying on his back, both arms along the body, legs straight, completely still",
    "lying on his side in a fetal position, both hands near the face, knees bent",
]
FACE = ("Redraw only the head and face of the person lying on the ground closest to the camera. Keep the same body, clothes, pose "
        "and position. The face is turned slightly toward the camera, seen at a three-quarter angle from above. Show natural hair, "
        "visible ears, and simple but clear eyes, nose and mouth at normal CCTV resolution (small and slightly soft, but recognizable "
        "as a human face, not a smooth blank patch). Same lighting, noise and color as the rest of the image.")

def orient():
    o = random.choice(ORIENT)
    return "orient", (f"Change only the orientation of {TARGET}. Keep exactly the same pose, same clothes, same body size and the same spot "
                      f"on the ground. New orientation: {o} compared to the original, centered on the same position.")

def model():
    p = random.choice(PEOPLE)
    return "model", (f"Replace {TARGET} with a different person: {p}. Keep the exact same position, orientation, body size and pose as the "
                     "original person. The new person must be lit by the same warm street lamps as the original, with the same color cast, "
                     "shadows, noise and blur, so they look captured by this same CCTV camera, not pasted in.")

def pose():
    p = random.choice(POSES)
    return "pose", (f"Change only the pose of {TARGET}. Same person, same clothes, same location and same body size. New pose: {p}. "
                    "The head stays at roughly the same spot as the original head.")

def face():
    return "face", FACE

SKIP = {37, 38, 39, 40, 41, 67, 68, 69, 70, 94, 95, 96, 97, 100}
frames = [i for i in range(1, 105) if i not in SKIP]
jobs = []
for f in frames:
    variants = [orient(), model(), pose(), random.choice([model, pose, orient])()]
    if f % 2 == 0:
        variants.append(face())
    for k, (kind, body) in enumerate(variants):
        jobs.append({"id": f"f{f:04d}_{kind}_{k}", "frame": f"frames/frame_{f:04d}.jpg", "kind": kind,
                     "prompt": f"{HEAD} {body} {TAIL}"})
json.dump(jobs, open("jobs.json", "w"), indent=1, ensure_ascii=False)
print(len(frames), "frames,", len(jobs), "jobs")

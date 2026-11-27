H"" "
City Medic - Doctor Drive
A pseudo-3D ambulance driving game built with Python and Tkinter.
Name: Fosu Estella   | Index No: 2526405123
"""

import ctypes
import math
import os
import random
import struct
import tempfile
import tkinter as tk
import wave

try:
    import winsound
except Exception:                       # Non-Windows systems simply run silently
    winsound = None

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ---------------- View and road constants ----------------

FOCAL = 430
CAM_H = 1.25
HALF = 6.0            # half road width in world units
NEAR = 1.6
FAR = 260
STEP = 3.0
LANES = (-4.0, 0.0, 4.0)

WIDTH = 0
HEIGHT = 0
HORIZON = 0

DIST = 0.0
SPEED = 0.0
STEER = 0.0
PLAYER_X = 0.0
SCORE = 0
LIVES = 3
DELIVERED = 0
LEVEL = 1
CARRYING = False
RUNNING = False
PAUSED = False
INVINCIBLE = 0
TICK = 0
LOOP_ID = None
HELD = set()
HIGH_SCORE_FILE = "medic_highscore.txt"

SOUND_DIR = os.path.join(tempfile.gettempdir(), "city_medic_sounds")
SOUND_FILES = {}
SOUND_RESTORE_ID = None
MUTED = False

TRAFFIC = []
SCENERY = []
PATIENT = None
HOSPITAL_MARK = None

BUILDING_COLOURS = ["#4F6D8A", "#6A5C8C", "#8C5C6E", "#4C7C76", "#8A6C4F", "#A97C63"]
CAR_COLOURS = ["#FF4D8D", "#3D5AFE", "#FF9100", "#00E5A8", "#B388FF",
               "#C6FF00", "#FF6E6E", "#18FFFF", "#FFD54F"]


# ---------------- Small helpers ----------------

def clamp(value, low, high):
    return min(max(value, low), high)


def shade(colour, factor):
    r, g, b = int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)
    return "#%02X%02X%02X" % (min(255, int(r * factor)),
                              min(255, int(g * factor)),
                              min(255, int(b * factor)))


def level_for(delivered):
    return delivered // 3 + 1


def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, "r") as file:
            return int(file.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def save_high_score(value):
    with open(HIGH_SCORE_FILE, "w") as file:
        file.write(str(value))


# ---------------- Synthesised sound ----------------

SAMPLE_RATE = 22050


def _tone(freq, duration, volume=0.2, harmonic=0.0, attack=0.01, release=0.04):
    samples = []
    count = int(SAMPLE_RATE * duration)
    for i in range(count):
        t = i / SAMPLE_RATE
        env = min(1.0, t / attack) if attack else 1.0
        if release:
            env *= min(1.0, (duration - t) / release)
        value = volume * math.sin(2 * math.pi * freq * t)
        if harmonic:
            value += volume * harmonic * math.sin(2 * math.pi * freq * 2 * t)
        samples.append(value * max(0.0, env))
    return samples


def _chirp(start, end, duration, volume=0.22):
    samples = []
    count = int(SAMPLE_RATE * duration)
    for i in range(count):
        t = i / SAMPLE_RATE
        phase = 2 * math.pi * (start * t + (end - start) * t * t / (2 * duration))
        env = min(1.0, t / 0.02, (duration - t) / 0.06)
        samples.append(volume * math.sin(phase) * max(0.0, env))
    return samples


def _engine_loop():
    samples = []
    for i in range(SAMPLE_RATE):                 # 1 second, seamless
        t = i / SAMPLE_RATE
        samples.append(0.16 * math.sin(2 * math.pi * 55 * t) +
                       0.09 * math.sin(2 * math.pi * 83 * t) +
                       0.05 * math.sin(2 * math.pi * 110 * t))
    return samples


def _siren_loop():
    samples = []
    for i in range(SAMPLE_RATE * 2):             # two 1-second halves
        t = i / SAMPLE_RATE
        half = t % 1.0
        freq, local = (700.0, half) if half < 0.5 else (900.0, half - 0.5)
        value = 0.20 * math.sin(2 * math.pi * freq * local) + \
                0.05 * math.sin(2 * math.pi * freq * 2 * local)
        fade = min(1.0, t / 0.02, (2.0 - t) / 0.02)
        samples.append(value * max(0.0, fade))
    return samples


def _deliver_chime():
    samples = []
    for freq in (523.25, 659.25, 783.99):
        samples.extend(_tone(freq, 0.18, volume=0.18, harmonic=0.25, release=0.05))
        samples.extend([0.0] * int(SAMPLE_RATE * 0.03))
    samples.extend(_tone(1046.5, 0.22, volume=0.16, harmonic=0.2, release=0.08))
    return samples


def _crash_sound():
    rng = random.Random(9)
    samples = []
    for i in range(int(SAMPLE_RATE * 0.42)):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 11)
        value = 0.26 * rng.uniform(-1, 1) + 0.18 * math.sin(2 * math.pi * 72 * t)
        samples.append(value * env)
    return samples


def _start_sound():
    return _tone(196.0, 0.18, volume=0.14, harmonic=0.3, release=0.05) + \
           _chirp(110, 220, 0.35, volume=0.18)


def _over_sound():
    return _chirp(440, 180, 0.70, volume=0.20) + \
           [0.0] * int(SAMPLE_RATE * 0.05) + \
           _tone(220.0, 0.25, volume=0.15, release=0.08)


def _write_wav(name, samples):
    path = os.path.join(SOUND_DIR, name + ".wav")
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for sample in samples:
            value = int(max(-1.0, min(1.0, sample)) * 28000)
            frames.extend(struct.pack("<h", value))
        wav.writeframes(frames)
    return path


def build_sounds():
    """Create all audio locally so the game needs no downloads or licence."""
    if SOUND_FILES or winsound is None:
        return
    try:
        os.makedirs(SOUND_DIR, exist_ok=True)
        SOUND_FILES.update({
            "engine": _write_wav("engine", _engine_loop()),
            "siren": _write_wav("siren", _siren_loop()),
            "pickup": _write_wav("pickup", _chirp(660, 1180, 0.34)),
            "deliver": _write_wav("deliver", _deliver_chime()),
            "crash": _write_wav("crash", _crash_sound()),
            "start": _write_wav("start", _start_sound()),
            "over": _write_wav("over", _over_sound()),
        })
    except Exception:
        SOUND_FILES.clear()


def _play_sound(name, loop=False):
    if winsound is None or MUTED or name not in SOUND_FILES:
        return
    flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
    if loop:
        flags |= winsound.SND_LOOP
    try:
        winsound.PlaySound(SOUND_FILES[name], flags)
    except Exception:
        pass


def stop_all_sounds():
    if winsound is None:
        return
    try:
        winsound.PlaySound(None, winsound.SND_PURGE | winsound.SND_NODEFAULT)
    except Exception:
        pass


def start_ambient():
    _play_sound("engine", loop=True)


def restore_ambient():
    global SOUND_RESTORE_ID
    SOUND_RESTORE_ID = None
    if RUNNING and not PAUSED:
        start_ambient()


def play_effect(name, milliseconds):
    """Play a one-shot sound, then bring the engine loop back."""
    global SOUND_RESTORE_ID
    if winsound is None or MUTED or name not in SOUND_FILES:
        return
    if SOUND_RESTORE_ID is not None:
        try:
            root.after_cancel(SOUND_RESTORE_ID)
        except Exception:
            pass
    stop_all_sounds()
    _play_sound(name)
    SOUND_RESTORE_ID = root.after(milliseconds, restore_ambient)


def road_center(z):
    """A gentle bend that is always zero at the driver's position."""
    return 2.4 * (math.sin((DIST + z) / 55) - math.sin(DIST / 55))


def project(x, z, y=0.0):
    z = max(z, NEAR * 0.75)
    scale = FOCAL / z
    return (WIDTH / 2 + (x - PLAYER_X) * scale,
            HORIZON + (CAM_H - y) * scale)


def flat(points):
    return [c for point in points for c in point]


# ---------------- World objects ----------------

def make_scenery():
    SCENERY.clear()
    for i in range(16):
        side = -1 if i % 2 == 0 else 1
        SCENERY.append({
            "z": 14 + i * 16,
            "side": side,
            "type": random.choice(("building", "building", "tree", "light", "sign")),
            "w": random.uniform(4, 9),
            "h": random.uniform(5, 15),
            "colour": random.choice(BUILDING_COLOURS),
        })


def make_traffic():
    TRAFFIC.clear()
    for _ in range(5 + LEVEL):
        TRAFFIC.append({
            "z": random.uniform(60, 240),
            "x": random.choice(LANES),
            "pace": random.uniform(1.0, 2.4),
            "colour": random.choice(CAR_COLOURS),
        })


def new_patient():
    global PATIENT
    PATIENT = {"z": 120.0, "x": random.choice(LANES)}


def new_hospital():
    global HOSPITAL_MARK
    HOSPITAL_MARK = {"z": 140.0, "x": 4.0}


# ---------------- Drawing ----------------

def draw_background():
    canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#2E6B4A", tags="bg")
    sky_top = (22, 52, 96)
    sky_low = (240, 165, 108)
    for i in range(10):
        t = i / 9
        colour = "#%02X%02X%02X" % tuple(int(sky_top[c] * (1 - t) + sky_low[c] * t)
                                          for c in range(3))
        y1 = HORIZON * i / 10
        y2 = HORIZON * (i + 1) / 10 + 1
        canvas.create_rectangle(0, y1, WIDTH, y2, fill=colour, outline="", tags="bg")
    canvas.create_oval(WIDTH - 330, HORIZON - 190, WIDTH - 190, HORIZON - 50,
                       fill="#FFE1A0", outline="", tags="bg")

    # Skyline silhouette on the horizon
    rng = random.Random(11)
    x = -20
    while x < WIDTH + 20:
        w = rng.randint(55, 130)
        h = rng.randint(28, 95)
        canvas.create_rectangle(x, HORIZON - h, x + w, HORIZON + 2,
                                fill="#1D2A47", outline="", tags="bg")
        for wy in range(int(HORIZON - h + 12), int(HORIZON - 6), 16):
            for wx in range(int(x + 10), int(x + w - 8), 18):
                if rng.random() < 0.45:
                    canvas.create_rectangle(wx, wy, wx + 6, wy + 6,
                                            fill="#FFD98A", outline="", tags="bg")
        x += w + rng.randint(2, 14)


def draw_road():
    segments = int((FAR - NEAR) / STEP)
    for i in range(segments - 1, -1, -1):
        z1 = NEAR + i * STEP
        z2 = z1 + STEP
        c1 = road_center(z1)
        c2 = road_center(z2)
        asphalt = "#333948" if (i + int(DIST / STEP)) % 2 == 0 else "#2D3341"

        l1 = project(c1 - HALF, z1)
        r1 = project(c1 + HALF, z1)
        r2 = project(c2 + HALF, z2)
        l2 = project(c2 - HALF, z2)
        canvas.create_polygon(flat((l1, r1, r2, l2)), fill=asphalt,
                              outline="", tags="dyn")

        # Kerbs and sidewalks
        for side in (-1, 1):
            a = project(c1 + side * HALF, z1)
            b = project(c1 + side * (HALF + 2.0), z1)
            c = project(c2 + side * (HALF + 2.0), z2)
            d = project(c2 + side * HALF, z2)
            canvas.create_polygon(flat((a, b, c, d)),
                                  fill="#8D95A8" if i % 2 else "#798298",
                                  outline="", tags="dyn")

        # Lane markings
        if i % 3 != 0:
            for lane_edge in (-2.0, 2.0):
                a = project(c1 + lane_edge - 0.10, z1)
                b = project(c1 + lane_edge + 0.10, z1)
                c = project(c2 + lane_edge + 0.10, z2)
                d = project(c2 + lane_edge - 0.10, z2)
                canvas.create_polygon(flat((a, b, c, d)),
                                      fill="#E8C85A", outline="", tags="dyn")

        # Solid edge lines
        for side in (-1, 1):
            a = project(c1 + side * (HALF - 0.25), z1)
            b = project(c1 + side * (HALF - 0.05), z1)
            c = project(c2 + side * (HALF - 0.05), z2)
            d = project(c2 + side * (HALF - 0.25), z2)
            canvas.create_polygon(flat((a, b, c, d)),
                                  fill="#D9DEE8", outline="", tags="dyn")


def draw_building(obj, z):
    base_x = road_center(z) + obj["side"] * (HALF + 3.0)
    x1, x2 = base_x - obj["w"] / 2, base_x + obj["w"] / 2
    h = obj["h"]
    p1, p2 = project(x1, z, 0), project(x2, z, 0)
    p3, p4 = project(x2, z, h), project(x1, z, h)
    canvas.create_polygon(flat((p1, p2, p3, p4)), fill=obj["colour"],
                          outline="#151B2B", width=2, tags="dyn")
    # Roof edge and windows
    canvas.create_line(*p4, *p3, fill=shade(obj["colour"], 1.3),
                       width=2, tags="dyn")
    if z < 90:
        rows, cols = 3, 3
        for r in range(rows):
            for c in range(cols):
                wx = x1 + obj["w"] * (c + 0.6) / (cols + 0.2)
                wy = h * (r + 0.7) / (rows + 0.2)
                q1 = project(wx - 0.35, z, wy)
                q2 = project(wx + 0.35, z, wy)
                q3 = project(wx + 0.35, z, wy + 0.7)
                q4 = project(wx - 0.35, z, wy + 0.7)
                lit = ((r + c + int(obj["z"])) % 3 != 0)
                canvas.create_polygon(flat((q1, q2, q3, q4)),
                                      fill="#FFE08A" if lit else "#1A2438",
                                      outline="", tags="dyn")


def draw_tree(obj, z):
    x = road_center(z) + obj["side"] * (HALF + 2.4)
    base = project(x, z, 0)
    top = project(x, z, 3.0)
    canvas.create_line(*base, *top, fill="#6D4C41", width=max(2, int(180 / z)),
                       tags="dyn")
    crown = project(x, z, 5.0)
    r = max(3, FOCAL * 1.7 / z)
    canvas.create_oval(crown[0] - r, crown[1] - r,
                       crown[0] + r, crown[1] + r,
                       fill="#2E9E63", outline="#1B6E43", width=2, tags="dyn")


def draw_light(obj, z):
    x = road_center(z) + obj["side"] * (HALF + 1.0)
    base = project(x, z, 0)
    top = project(x, z, 5.0)
    canvas.create_line(*base, *top, fill="#4A5368", width=max(2, int(120 / z)),
                       tags="dyn")
    arm = project(x - obj["side"] * 1.2, z, 5.0)
    canvas.create_line(*top, *arm, fill="#4A5368", width=2, tags="dyn")
    r = max(2, FOCAL * 0.45 / z)
    canvas.create_oval(arm[0] - r, arm[1] - r, arm[0] + r, arm[1] + r,
                       fill="#FFE8A8", outline="", tags="dyn")


def draw_sign(obj, z):
    x = road_center(z) + obj["side"] * (HALF + 1.6)
    base = project(x, z, 0)
    top = project(x, z, 3.2)
    canvas.create_line(*base, *top, fill="#7A849C", width=2, tags="dyn")
    if z < 100:
        canvas.create_rectangle(top[0] - 26, top[1] - 16,
                                top[0] + 26, top[1] + 4,
                                fill="#103A6B", outline="#FFFFFF", width=2, tags="dyn")
        canvas.create_text(top[0], top[1] - 6, text="CITY MEDIC",
                           fill="#FFFFFF", font=("Segoe UI", max(6, int(120 / z))),
                           tags="dyn")


def draw_car(car, z):
    x = car["x"]
    body = car["colour"]
    p1 = project(x - 1.25, z, 0.25)
    p2 = project(x + 1.25, z, 0.25)
    p3 = project(x + 1.15, z, 1.5)
    p4 = project(x - 1.15, z, 1.5)
    canvas.create_polygon(flat((p1, p2, p3, p4)), fill=body,
                          outline="#0B0F1B", width=2, tags="dyn")
    w1 = project(x - 0.85, z, 0.85)
    w2 = project(x + 0.85, z, 0.85)
    w3 = project(x + 0.75, z, 1.42)
    w4 = project(x - 0.75, z, 1.42)
    canvas.create_polygon(flat((w1, w2, w3, w4)),
                          fill="#16263D", outline="#0B0F1B", width=1, tags="dyn")
    if z < 95:
        for side in (-1, 1):
            a = project(x + side * 0.95 - 0.22, z, 0.45)
            b = project(x + side * 0.95 + 0.22, z, 0.45)
            c = project(x + side * 0.95 + 0.22, z, 0.68)
            d = project(x + side * 0.95 - 0.22, z, 0.68)
            canvas.create_polygon(flat((a, b, c, d)),
                                  fill="#FF2D55", outline="", tags="dyn")


def draw_marker(mark, colour, text):
    if not mark:
        return
    z = mark["z"]
    x = mark["x"]
    pulse = 1.0 + 0.12 * math.sin(TICK * 0.35)
    p = project(x, z, 2.2 * pulse)
    r = max(6, FOCAL * 1.3 / z)
    canvas.create_oval(p[0] - r, p[1] - r, p[0] + r, p[1] + r,
                       fill=colour, outline="#FFFFFF", width=3, tags="dyn")
    canvas.create_text(p[0], p[1], text=text, fill="#FFFFFF",
                       font=("Segoe UI", max(8, int(150 / z)), "bold"), tags="dyn")
    if z < 90:
        canvas.create_text(p[0], p[1] - r - 14, text=text,
                           fill=colour, font=("Segoe UI", 12, "bold"), tags="dyn")


def draw_cockpit():
    # Hood and windshield frame
    canvas.create_polygon([WIDTH / 2 - 300, HEIGHT, WIDTH / 2 + 300, HEIGHT,
                           WIDTH / 2 + 205, HEIGHT - 230, WIDTH / 2 - 205, HEIGHT - 230],
                          fill="#E8F1FF", outline="#9FB8D8", width=3, tags="dyn")
    canvas.create_line(WIDTH / 2, HEIGHT - 220, WIDTH / 2, HEIGHT - 60,
                       fill="#FF2D55", width=14, tags="dyn")
    canvas.create_line(WIDTH / 2 - 60, HEIGHT - 140, WIDTH / 2 + 60, HEIGHT - 140,
                       fill="#FF2D55", width=14, tags="dyn")

    # Dashboard
    canvas.create_polygon([0, HEIGHT, WIDTH, HEIGHT, WIDTH - 60, HEIGHT - 150,
                           60, HEIGHT - 150],
                          fill="#151A26", outline="#0B0F1B", width=3, tags="dyn")
    canvas.create_rectangle(0, HEIGHT - 160, WIDTH, HEIGHT - 145,
                            fill="#232B3C", outline="", tags="dyn")

    # Mirrors
    for mx in (40, WIDTH - 40):
        canvas.create_rectangle(mx - 78, HEIGHT - 330, mx + 78, HEIGHT - 250,
                                fill="#1C2434", outline="#0B0F1B", width=3, tags="dyn")
        canvas.create_line(mx - 60, HEIGHT - 300, mx - 20, HEIGHT - 270,
                           fill="#4A5368", width=2, tags="dyn")
        canvas.create_line(mx + 60, HEIGHT - 300, mx + 20, HEIGHT - 270,
                           fill="#4A5368", width=2, tags="dyn")

    # Steering wheel, rotated by the steering input
    cx, cy, radius = WIDTH / 2, HEIGHT - 35, 118
    canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                       fill="#1A1F2E", outline="#3A4358", width=10, tags="dyn")
    angle = STEER * 0.55
    for spoke in (-1.0, 0.0, 1.0):
        a = angle + spoke * 2.09
        ex, ey = cx + math.cos(a) * (radius - 12), cy + math.sin(a) * (radius - 12)
        canvas.create_line(cx, cy, ex, ey, fill="#3A4358", width=9, tags="dyn")
    canvas.create_oval(cx - 22, cy - 22, cx + 22, cy + 22,
                       fill="#2A3246", outline="#00E5FF", width=2, tags="dyn")
    canvas.create_text(cx, cy, text="MEDIC", fill="#00E5FF",
                       font=("Segoe UI", 8, "bold"), tags="dyn")


def draw_hud():
    canvas.create_rectangle(18, 16, 475, 108, fill="#0B0F2B", outline="#00E5FF",
                            width=2, stipple="gray50", tags="dyn")
    canvas.create_text(32, 32, text=f"SCORE {SCORE}    BEST {HIGH_SCORE}",
                       fill="#D6FFF5", font=("Consolas", 19, "bold"), anchor="nw", tags="dyn")
    canvas.create_text(32, 66, text=f"DELIVERED {DELIVERED}   LEVEL {LEVEL}   "
                                    f"{'♥ ' * LIVES}",
                       fill="#FFD166", font=("Consolas", 16, "bold"), anchor="nw", tags="dyn")

    canvas.create_rectangle(WIDTH - 430, 16, WIDTH - 18, 108,
                            fill="#0B0F2B", outline="#00E5FF", width=2,
                            stipple="gray50", tags="dyn")
    canvas.create_text(WIDTH - 32, 32, text=f"{int(SPEED * 42)} km/h",
                       fill="#00E5FF", font=("Consolas", 22, "bold"), anchor="ne", tags="dyn")
    objective = ("HOSPITAL AHEAD - deliver the patient" if CARRYING
                 else "PATIENT AHEAD - get close and stop nearby")
    canvas.create_text(WIDTH - 32, 70, text=objective,
                       fill="#B6FF3C", font=("Segoe UI", 14), anchor="ne", tags="dyn")

    status = "MUTED  (M = sound)" if MUTED else "SOUND ON  (M = mute)"
    canvas.create_text(WIDTH / 2, 30, text=status, fill="#9AA7C7",
                       font=("Segoe UI", 12), tags="dyn")

    if abs(PLAYER_X) > HALF:
        canvas.create_text(WIDTH / 2, 150, text="OFF ROAD - STEER BACK!",
                           fill="#FF2D55", font=("Segoe UI", 24, "bold"), tags="dyn")


def show_message(title, subtitle):
    canvas.create_rectangle(WIDTH / 2 - 440, HEIGHT / 2 - 140,
                            WIDTH / 2 + 440, HEIGHT / 2 + 140,
                            fill="#0B1024", outline="#00E5FF", width=3, tags="message")
    canvas.create_text(WIDTH / 2, HEIGHT / 2 - 48, text=title, fill="#00E5FF",
                       font=("Segoe UI", 46, "bold"), tags="message")
    canvas.create_text(WIDTH / 2, HEIGHT / 2 + 48, text=subtitle, fill="#C7D0F0",
                       font=("Segoe UI", 19), tags="message")


def draw_all():
    canvas.delete("dyn")
    draw_road()
    objects = []
    for obj in SCENERY:
        if obj["z"] > NEAR + 1:
            objects.append((obj["z"], "scenery", obj))
    for car in TRAFFIC:
        if car["z"] > NEAR + 0.5:
            objects.append((car["z"], "car", car))
    if PATIENT and not CARRYING:
        objects.append((PATIENT["z"], "patient", PATIENT))
    if HOSPITAL_MARK and CARRYING:
        objects.append((HOSPITAL_MARK["z"], "hospital", HOSPITAL_MARK))
    objects.sort(key=lambda item: item[0], reverse=True)
    for z, kind, obj in objects:
        if kind == "scenery":
            if obj["type"] == "building":
                draw_building(obj, z)
            elif obj["type"] == "tree":
                draw_tree(obj, z)
            elif obj["type"] == "light":
                draw_light(obj, z)
            else:
                draw_sign(obj, z)
        elif kind == "car":
            draw_car(obj, z)
        elif kind == "patient":
            draw_marker(obj, "#FF2D55", "PATIENT")
        else:
            draw_marker(obj, "#B6FF3C", "HOSPITAL")
    draw_cockpit()
    draw_hud()


# ---------------- Game state ----------------

def update_world():
    global DIST, SPEED, STEER, PLAYER_X, SCORE, DELIVERED, LEVEL
    global CARRYING, INVINCIBLE, PATIENT, HOSPITAL_MARK

    target = 0
    if "left" in HELD:
        target -= 1
    if "right" in HELD:
        target += 1
    STEER += (target - STEER) * 0.16

    if "up" in HELD:
        SPEED += 0.32
    elif "down" in HELD:
        SPEED -= 0.75
    else:
        SPEED += (2.6 - SPEED) * 0.025
    SPEED = clamp(SPEED, 0.0, 6.0)
    if abs(PLAYER_X) > HALF:
        SPEED *= 0.95

    DIST += SPEED
    PLAYER_X = clamp(PLAYER_X + STEER * SPEED * 0.14, -HALF - 3, HALF + 3)
    if INVINCIBLE > 0:
        INVINCIBLE -= 1

    for obj in SCENERY:
        obj["z"] -= SPEED
        if obj["z"] < NEAR + 1:
            obj["z"] += 16 * 15
            obj["side"] = -obj["side"]
            obj["type"] = random.choice(("building", "building", "tree", "light", "sign"))
            obj["colour"] = random.choice(BUILDING_COLOURS)

    for car in TRAFFIC:
        car["z"] -= max(0.25, SPEED - car["pace"])
        if car["z"] < NEAR:
            car["z"] = random.uniform(180, 250)
            car["x"] = random.choice(LANES)
            car["colour"] = random.choice(CAR_COLOURS)

    if PATIENT and not CARRYING:
        PATIENT["z"] -= SPEED
        if PATIENT["z"] < 3.2 and abs(PLAYER_X - PATIENT["x"]) < 2.3:
            CARRYING = True
            SCORE += 5
            PATIENT = None
            new_hospital()
            play_effect("pickup", 420)
            root.after(480, lambda: play_effect("siren", 1800)
                       if RUNNING and CARRYING else None)
        elif PATIENT["z"] < NEAR:
            PATIENT["z"] = 110
            PATIENT["x"] = random.choice(LANES)

    if HOSPITAL_MARK and CARRYING:
        HOSPITAL_MARK["z"] -= SPEED
        if HOSPITAL_MARK["z"] < 3.4 and abs(PLAYER_X - HOSPITAL_MARK["x"]) < 2.8:
            CARRYING = False
            DELIVERED += 1
            SCORE += 20
            LEVEL = level_for(DELIVERED)
            HOSPITAL_MARK = None
            SPEED = min(SPEED, 1.2)
            make_traffic()
            new_patient()
            play_effect("deliver", 750)
        elif HOSPITAL_MARK["z"] < NEAR:
            HOSPITAL_MARK["z"] = 130

    for car in TRAFFIC:
        if NEAR < car["z"] < 3.4 and abs(PLAYER_X - car["x"]) < 2.0:
            if lose_life():
                car["z"] = random.uniform(180, 250)
            return


def start_game(event=None):
    global DIST, SPEED, STEER, PLAYER_X, SCORE, LIVES, DELIVERED, LEVEL
    global CARRYING, RUNNING, PAUSED, INVINCIBLE, TICK, LOOP_ID, HOSPITAL_MARK
    global SOUND_RESTORE_ID
    if LOOP_ID is not None:
        root.after_cancel(LOOP_ID)
    if SOUND_RESTORE_ID is not None:
        root.after_cancel(SOUND_RESTORE_ID)
    SOUND_RESTORE_ID = None
    DIST, SPEED, STEER, PLAYER_X = 0.0, 2.6, 0.0, 0.0
    SCORE, LIVES, DELIVERED, LEVEL = 0, 3, 0, 1
    CARRYING, PAUSED, INVINCIBLE, TICK = False, False, 0, 0
    RUNNING = True
    HELD.clear()
    play_effect("start", 700)
    make_scenery()
    make_traffic()
    new_patient()
    HOSPITAL_MARK = None
    canvas.delete("message")
    draw_all()
    LOOP_ID = root.after(30, game_loop)


def lose_life():
    global LIVES, INVINCIBLE
    if INVINCIBLE > 0:
        return True
    LIVES -= 1
    INVINCIBLE = 50
    if LIVES <= 0:
        game_over()
        return False
    play_effect("crash", 420)
    return True


def game_over():
    global RUNNING, HIGH_SCORE, LOOP_ID
    RUNNING = False
    if LOOP_ID is not None:
        root.after_cancel(LOOP_ID)
    if SOUND_RESTORE_ID is not None:
        root.after_cancel(SOUND_RESTORE_ID)
    stop_all_sounds()
    _play_sound("over")
    if SCORE > HIGH_SCORE:
        HIGH_SCORE = SCORE
        save_high_score(HIGH_SCORE)
        show_message("NEW HIGH SCORE!",
                     f"Patients delivered: {DELIVERED}   Score: {SCORE}\nSpace = drive again")
    else:
        show_message("GAME OVER",
                     f"Patients delivered: {DELIVERED}   Score: {SCORE}\nSpace = drive again")


def game_loop():
    global TICK, LOOP_ID
    if not RUNNING or PAUSED:
        return
    TICK += 1
    update_world()
    if not RUNNING:
        return
    draw_all()
    LOOP_ID = root.after(30, game_loop)


# ---------------- Controls ----------------

KEY_MAP = {
    "Left": "left", "a": "left", "A": "left",
    "Right": "right", "d": "right", "D": "right",
    "Up": "up", "w": "up", "W": "up",
    "Down": "down", "s": "down", "S": "down",
}


def key_down(event):
    key = KEY_MAP.get(event.keysym)
    if key and RUNNING and not PAUSED:
        HELD.add(key)


def key_up(event):
    key = KEY_MAP.get(event.keysym)
    if key:
        HELD.discard(key)


def toggle_pause(event=None):
    global PAUSED, LOOP_ID
    if not RUNNING:
        return
    PAUSED = not PAUSED
    if PAUSED:
        HELD.clear()
        root.after_cancel(LOOP_ID)
        stop_all_sounds()
        show_message("PAUSED", "Press P to continue driving")
    else:
        canvas.delete("message")
        start_ambient()
        LOOP_ID = root.after(30, game_loop)


def sound_siren(event=None):
    if RUNNING and not PAUSED:
        play_effect("siren", 2000)


def toggle_mute(event=None):
    global MUTED
    MUTED = not MUTED
    stop_all_sounds()
    if not MUTED and RUNNING and not PAUSED:
        start_ambient()


def quit_game(event=None):
    root.destroy()


# ---------------- Build window ----------------

root = tk.Tk()
root.title("City Medic - Doctor Drive")
root.configure(bg="#0B0F2B")
root.attributes("-fullscreen", True)

WIDTH = root.winfo_screenwidth()
HEIGHT = root.winfo_screenheight()
HORIZON = int(HEIGHT * 0.42)
HIGH_SCORE = load_high_score()

canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#0B0F2B",
                   highlightthickness=0)
canvas.pack()

draw_background()
make_scenery()
make_traffic()
build_sounds()
show_message("CITY MEDIC - DOCTOR DRIVE",
             "Left/Right or A/D to steer   Up/W to accelerate   Down/S to brake\n"
             "Pick up patients, deliver them to the hospital, dodge traffic.\n"
             "H = siren   M = mute   P = pause   Press Space to start")

for key in ("Left", "Right", "Up", "Down", "a", "d", "w", "s", "A", "D", "W", "S"):
    root.bind(f"<KeyPress-{key}>", key_down)
    root.bind(f"<KeyRelease-{key}>", key_up)
root.bind("<space>", start_game)
root.bind("p", toggle_pause)
root.bind("P", toggle_pause)
root.bind("h", sound_siren)
root.bind("H", sound_siren)
root.bind("m", toggle_mute)
root.bind("M", toggle_mute)
root.bind("<Escape>", quit_game)

root.mainloop()

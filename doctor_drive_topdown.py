"""
City Medic - Doctor Drive
A detailed San Andreas-inspired city driving game built with Python and Tkinter.
Name: Fosu Estella   | Index No: 2526405123
"""

import ctypes
import math
import random
import tkinter as tk

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ---------------- City layout ----------------

CITY_TOP = 118
ROAD_W = 90
ROAD_H = 80
VROADS = [160, 520, 880, 1240, 1600]
HROADS = [250, 470, 690, 910]

BUILDINGS = []
PATIENTS = []
TRAFFIC = []
HOSPITAL_BAY = (1060, 910)  # ambulance bay on the road below the hospital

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

PLAYER_X = 880
PLAYER_Y = 690
PLAYER_DIR = "right"
ELAPSED = 0.0

TIER_COLOURS = ["#4F6D8A", "#6A5C8C", "#8C5C6E", "#4C7C76", "#8A6C4F"]
HOUSE_COLOURS = ["#B37A5B", "#D0A478", "#7C9A82", "#A98BA6", "#BFA36F"]
TRAFFIC_COLOURS = ["#FF4D8D", "#3D5AFE", "#FF9100", "#00E5A8", "#B388FF",
                   "#C6FF00", "#FF6E6E", "#18FFFF", "#FFD54F"]


# ---------------- Pure logic ----------------

def clamp(value, low, high):
    return min(max(value, low), high)


def shade(colour, factor):
    r, g, b = int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)
    r = min(255, max(0, int(r * factor)))
    g = min(255, max(0, int(g * factor)))
    b = min(255, max(0, int(b * factor)))
    return f"#{r:02X}{g:02X}{b:02X}"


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


def blocked(x, y, radius=15):
    """True if a point overlaps a building or leaves the city area."""
    if x < 18 or x > WIDTH - 18 or y < CITY_TOP + 18 or y > CITY_BOTTOM - 18:
        return True
    for x1, y1, x2, y2 in BUILDINGS:
        nx, ny = clamp(x, x1, x2), clamp(y, y1, y2)
        if (x - nx) ** 2 + (y - ny) ** 2 < radius ** 2:
            return True
    return False


def random_road_point(avoid_x, avoid_y, min_distance=180):
    for _ in range(80):
        if random.random() < 0.5:
            x, y = random.choice(VROADS), random.randint(CITY_TOP + 40, CITY_BOTTOM - 40)
        else:
            x, y = random.randint(40, WIDTH - 40), random.choice(HROADS)
        if ((x - avoid_x) ** 2 + (y - avoid_y) ** 2) ** 0.5 < min_distance:
            continue
        if ((x - HOSPITAL_BAY[0]) ** 2 + (y - HOSPITAL_BAY[1]) ** 2) ** 0.5 < 140:
            continue
        return x, y
    return VROADS[-1], HROADS[0]


# ---------------- Realistic street details ----------------

def draw_crosswalk(cx, cy):
    """Zebra crossings and stop lines around an intersection."""
    for side in (-1, 1):
        for i in range(6):
            sx = cx + side * (ROAD_W / 2 + 8) + side * i * 9
            canvas.create_rectangle(sx - 3, cy - ROAD_H / 2 + 5,
                                    sx + 3, cy + ROAD_H / 2 - 5,
                                    fill="#D9DEE8", outline="", tags="bg")
        sx = cx + side * (ROAD_W / 2 + 62)
        canvas.create_line(sx, cy - ROAD_H / 2 + 4, sx, cy + ROAD_H / 2 - 4,
                           fill="#E8ECF4", width=3, tags="bg")

        for i in range(6):
            sy = cy + side * (ROAD_H / 2 + 8) + side * i * 8
            canvas.create_rectangle(cx - ROAD_W / 2 + 5, sy - 3,
                                    cx + ROAD_W / 2 - 5, sy + 3,
                                    fill="#D9DEE8", outline="", tags="bg")
        sy = cy + side * (ROAD_H / 2 + 52)
        canvas.create_line(cx - ROAD_W / 2 + 4, sy, cx + ROAD_W / 2 - 4, sy,
                           fill="#E8ECF4", width=3, tags="bg")


def draw_traffic_signal(x, y, vertical=False):
    canvas.create_line(x, y, x, y - 46, fill="#3B4358", width=4, tags="bg")
    canvas.create_rectangle(x - 8, y - 72, x + 8, y - 44,
                            fill="#151A26", outline="#0B0F1B", width=2, tags="bg")
    for i, colour in enumerate(("#FF3B5C", "#FFD166", "#39D98A")):
        cy = y - 66 + i * 9
        canvas.create_oval(x - 4, cy - 3, x + 4, cy + 3,
                           fill=colour if (i == 0 and not vertical) or
                                         (i == 2 and vertical) else "#2A3040",
                           outline="", tags="bg")


def draw_streetlight(x, y):
    canvas.create_line(x, y, x, y - 58, fill="#4A5368", width=3, tags="bg")
    canvas.create_line(x, y - 58, x + 16, y - 62, fill="#4A5368", width=3, tags="bg")
    canvas.create_oval(x + 10, y - 66, x + 24, y - 56,
                       fill="#FFE8A8", outline="#B99C55", width=1, tags="bg")
    canvas.create_oval(x + 2, y - 74, x + 32, y - 44,
                       fill="#FFE8A8", outline="", stipple="gray25", tags="bg")


def draw_tree(x, y, rng, palm=False):
    canvas.create_oval(x - 16, y + 6, x + 18, y + 14,
                       fill="#1B2A25", outline="", tags="bg")
    if palm:
        canvas.create_line(x, y + 6, x + 5, y - 44, fill="#8B5E3C", width=6, tags="bg")
        for a in range(0, 360, 45):
            px = x + 5 + 30 * math.cos(math.radians(a))
            py = y - 44 + 13 * math.sin(math.radians(a))
            canvas.create_line(x + 5, y - 44, px, py, fill="#2E9E63", width=5, tags="bg")
        canvas.create_oval(x - 3, y - 50, x + 13, y - 38,
                           fill="#7A5230", outline="", tags="bg")
    else:
        canvas.create_rectangle(x - 4, y - 8, x + 4, y + 8,
                                fill="#6D4C41", outline="", tags="bg")
        for dx, dy, r, c in ((-13, -10, 16, "#237A4E"), (10, -12, 17, "#2E9E63"),
                             (0, -24, 18, "#43C47A"), (-5, -4, 14, "#1F6B45")):
            canvas.create_oval(x + dx - r, y + dy - r, x + dx + r, y + dy + r,
                               fill=c, outline="#1B6E43", width=1, tags="bg")


# ---------------- Buildings and districts ----------------

def draw_building(x1, y1, x2, y2, colour, rng, tall=False, label=None):
    shadow = 8 if tall else 5
    canvas.create_rectangle(x1 + shadow, y1 + shadow, x2 + shadow, y2 + shadow,
                            fill="#11162A", outline="", tags="bg")
    canvas.create_rectangle(x1, y1, x2, y2, fill=colour,
                            outline="#20263A", width=2, tags="bg")
    canvas.create_rectangle(x2 - 13, y1, x2, y2,
                            fill=shade(colour, 0.72), outline="", tags="bg")
    canvas.create_rectangle(x1, y1, x2, y1 + 9,
                            fill=shade(colour, 1.18), outline="", tags="bg")

    rows = max(1, int((y2 - y1 - 16) // 26))
    cols = max(1, int((x2 - x1 - 18) // 26))
    for r in range(rows):
        for c in range(cols):
            wx = x1 + 10 + c * 26
            wy = y1 + 14 + r * 26
            if wx + 14 > x2 - 14 or wy + 11 > y2 - 10:
                continue
            canvas.create_rectangle(wx - 1, wy - 1, wx + 15, wy + 12,
                                    fill="#1A2438", outline="", tags="bg")
            lit = rng.random() < (0.62 if tall else 0.4)
            canvas.create_rectangle(wx, wy, wx + 13, wy + 10,
                                    fill=("#FFE08A" if lit else "#22334E"),
                                    outline="", tags="bg")
            if lit:
                canvas.create_line(wx + 1, wy + 10, wx + 9, wy + 1,
                                   fill="#FFF6D0", width=1, tags="bg")

    # Rooftop plant and signage
    canvas.create_rectangle(x1 + 12, y1 + 10, x1 + 42, y1 + 28,
                            fill="#2C344A", outline="#1A2133", width=1, tags="bg")
    if rng.random() < 0.5:
        canvas.create_oval(x2 - 42, y1 + 10, x2 - 12, y1 + 30,
                           fill="#39425C", outline="#26304A", width=2, tags="bg")
    if label and x2 - x1 > 100:
        canvas.create_rectangle(x1 + 12, y2 - 30, x2 - 14, y2 - 10,
                                fill="#10162B", outline="#00E5FF", width=1, tags="bg")
        canvas.create_text((x1 + x2) / 2, y2 - 20, text=label,
                           fill="#00E5FF", font=("Segoe UI", 9, "bold"), tags="bg")

    BUILDINGS.append((x1, y1, x2, y2))


def draw_house(x1, y1, x2, y2, colour, rng):
    BUILDINGS.append((x1 + 4, y1 + 4, x2 - 4, y2 - 4))
    canvas.create_rectangle(x1 + 6, y1 + 6, x2 + 6, y2 + 6,
                            fill="#131A2A", outline="", tags="bg")
    canvas.create_rectangle(x1 + 6, y1 + 20, x2 - 6, y2 - 6,
                            fill=colour, outline="#3A3242", width=2, tags="bg")
    canvas.create_polygon(x1, y1 + 22, (x1 + x2) / 2, y1 + 2, x2, y1 + 22,
                          fill="#7C4A52", outline="#4A2B31", width=2, tags="bg")
    canvas.create_rectangle((x1 + x2) / 2 - 10, y2 - 24,
                            (x1 + x2) / 2 + 10, y2 - 6,
                            fill="#5B4637", outline="#3A2E26", width=1, tags="bg")
    for wx in (x1 + 12, x2 - 30):
        canvas.create_rectangle(wx, y1 + 32, wx + 18, y1 + 50,
                                fill="#BFE9F5", outline="#FFFFFF", width=1, tags="bg")
        canvas.create_line(wx + 9, y1 + 32, wx + 9, y1 + 50,
                           fill="#FFFFFF", width=1, tags="bg")
    canvas.create_rectangle(x1 + 2, y2 - 8, x2 - 2, y2 - 2,
                            fill="#9E9382", outline="", tags="bg")
    for fx in range(int(x1) + 4, int(x2), 16):
        canvas.create_line(fx, y2 - 8, fx, y2 - 2, fill="#D8C9AC", width=1, tags="bg")
    if rng.random() < 0.5:
        draw_tree(x1 + 14, y2 - 26, rng)


def draw_hospital(x1, y1, x2, y2):
    canvas.create_rectangle(x1 + 8, y1 + 8, x2 + 8, y2 + 8,
                            fill="#10162A", outline="", tags="bg")
    canvas.create_rectangle(x1 + 6, y1 + 6, x2 - 6, y2 - 6,
                            fill="#E8F1FF", outline="#8FA8C8", width=3, tags="bg")
    canvas.create_rectangle(x1 + 16, y1 + 18, x2 - 16, y2 - 34,
                            fill="#FFFFFF", outline="#B9CBE4", width=2, tags="bg")
    for wx in range(int(x1 + 26), int(x2 - 26), 26):
        canvas.create_rectangle(wx, y1 + 28, wx + 14, y1 + 44,
                                fill="#9FC5E8", outline="#FFFFFF", width=1, tags="bg")
    # Red cross sign
    canvas.create_line((x1 + x2) / 2 - 26, y1 + 66, (x1 + x2) / 2 + 26, y1 + 66,
                       fill="#FF2D55", width=11, tags="bg")
    canvas.create_line((x1 + x2) / 2, y1 + 40, (x1 + x2) / 2, y1 + 92,
                       fill="#FF2D55", width=11, tags="bg")
    # Entrance canopy and bays
    canvas.create_rectangle(x1 + 30, y2 - 46, x2 - 30, y2 - 30,
                            fill="#C9D9ED", outline="#7E98B8", width=2, tags="bg")
    for bx in range(int(x1 + 40), int(x2 - 40), 26):
        canvas.create_line(bx, y2 - 8, bx + 14, y2 - 8,
                           fill="#F4D35E", width=2, tags="bg")
    # Helipad
    hx, hy = (x1 + x2) / 2 + 40, (y1 + y2) / 2 + 10
    canvas.create_oval(hx - 40, hy - 40, hx + 40, hy + 40,
                       fill="#DCE8F7", outline="#3D5AFE", width=4, tags="bg")
    canvas.create_oval(hx - 30, hy - 30, hx + 30, hy + 30,
                       fill="", outline="#3D5AFE", width=2, tags="bg")
    canvas.create_text(hx, hy, text="H", fill="#3D5AFE",
                       font=("Segoe UI", 30, "bold"), tags="bg")
    canvas.create_text((x1 + x2) / 2 - 20, y2 - 18, text="CITY HOSPITAL",
                       fill="#2B4A73", font=("Segoe UI", 11, "bold"), tags="bg")
    BUILDINGS.append((x1 + 6, y1 + 6, x2 - 6, y2 - 6))


def draw_plaza(x1, y1, x2, y2, rng):
    canvas.create_rectangle(x1, y1, x2, y2, fill="#B9A98C",
                            outline="#8E7F66", width=2, tags="bg")
    for gx in range(int(x1) + 14, int(x2), 24):
        canvas.create_line(gx, y1 + 4, gx, y2 - 4, fill="#C9BA9C", width=1, tags="bg")
    for gy in range(int(y1) + 14, int(y2), 24):
        canvas.create_line(x1 + 4, gy, x2 - 4, gy, fill="#C9BA9C", width=1, tags="bg")
    fx, fy = (x1 + x2) / 2, (y1 + y2) / 2
    canvas.create_oval(fx - 42, fy - 42, fx + 42, fy + 42,
                       fill="#9BB4BF", outline="#E8F1F5", width=4, tags="bg")
    canvas.create_oval(fx - 26, fy - 26, fx + 26, fy + 26,
                       fill="#2AA7C6", outline="", tags="bg")
    canvas.create_line(fx, fy - 34, fx, fy + 34, fill="#DFF6FF", width=3, tags="bg")
    for tx, ty in ((x1 + 24, y1 + 26), (x2 - 24, y2 - 26)):
        draw_tree(tx, ty, rng)
    for bx in (x1 + 20, x2 - 46):
        canvas.create_rectangle(bx, fy + 52, bx + 26, fy + 58,
                                fill="#8B5E3C", outline="", tags="bg")
        canvas.create_rectangle(bx, fy + 42, bx + 26, fy + 48,
                                fill="#A4704A", outline="", tags="bg")
    canvas.create_text((x1 + x2) / 2, y1 + 14, text="CIVIC PLAZA",
                       fill="#5A4B32", font=("Segoe UI", 11, "bold"), tags="bg")


def draw_parking(x1, y1, x2, y2, rng):
    canvas.create_rectangle(x1, y1, x2, y2, fill="#3B4150",
                            outline="#69728C", width=2, tags="bg")
    for bx in range(int(x1) + 16, int(x2) - 20, 34):
        canvas.create_line(bx, y1 + 12, bx + 20, y1 + 12,
                           fill="#E8ECF4", width=2, tags="bg")
        canvas.create_line(bx, y2 - 12, bx + 20, y2 - 12,
                           fill="#E8ECF4", width=2, tags="bg")
        canvas.create_line(bx, y1 + 12, bx, y2 - 12,
                           fill="#E8ECF4", width=2, tags="bg")
        if rng.random() < 0.32:
            colour = rng.choice(TRAFFIC_COLOURS)
            canvas.create_rectangle(bx + 3, (y1 + y2) / 2 - 22,
                                    bx + 22, (y1 + y2) / 2 + 22,
                                    fill=colour, outline="#11162A", width=2, tags="bg")
            canvas.create_rectangle(bx + 6, (y1 + y2) / 2 - 14,
                                    bx + 19, (y1 + y2) / 2 - 4,
                                    fill="#16263D", outline="", tags="bg")
            BUILDINGS.append((bx + 3, (y1 + y2) / 2 - 22,
                              bx + 22, (y1 + y2) / 2 + 22))
    canvas.create_text((x1 + x2) / 2, y1 + 12, text="PARKING",
                       fill="#D9DEE8", font=("Segoe UI", 10, "bold"), tags="bg")


def draw_small_park(x1, y1, x2, y2, rng):
    canvas.create_rectangle(x1, y1, x2, y2, fill="#347E5B", outline="", tags="bg")
    for _ in range(60):
        gx, gy = rng.uniform(x1, x2), rng.uniform(y1, y2)
        canvas.create_line(gx, gy, gx + 2, gy - 3, fill="#41936B", width=1, tags="bg")
    canvas.create_line(x1 + 10, (y1 + y2) / 2, x2 - 10, (y1 + y2) / 2,
                       fill="#CBB68D", width=10, tags="bg")
    for tx, ty in ((x1 + 26, y1 + 30), (x2 - 26, y1 + 30),
                   (x1 + 26, y2 - 30), (x2 - 26, y2 - 30)):
        draw_tree(tx, ty, rng)
    canvas.create_text((x1 + x2) / 2, y1 + 14, text="GARDEN",
                       fill="#DFF6E6", font=("Segoe UI", 11, "bold"), tags="bg")


def draw_market(x1, y1, x2, y2, rng):
    canvas.create_rectangle(x1, y1, x2, y2, fill="#8B7F6B", outline="", tags="bg")
    for i in range(4):
        sx = x1 + 14 + i * ((x2 - x1 - 28) / 4)
        sy = (y1 + y2) / 2
        colour = rng.choice(("#FF4D8D", "#FFD166", "#00E5A8", "#3D5AFE"))
        canvas.create_rectangle(sx, sy - 26, sx + 46, sy + 22,
                                fill="#E8DCC0", outline="#5A4B32", width=2, tags="bg")
        canvas.create_polygon(sx - 4, sy - 26, sx + 50, sy - 26,
                              sx + 42, sy - 38, sx + 4, sy - 38,
                              fill=colour, outline="#FFFFFF", width=1, tags="bg")
        for line in range(3):
            canvas.create_line(sx, sy - 16 + line * 12, sx + 46, sy - 16 + line * 12,
                               fill="#C4B48F", width=1, tags="bg")
    canvas.create_text((x1 + x2) / 2, y1 + 14, text="OPEN MARKET",
                       fill="#FFF3B0", font=("Segoe UI", 11, "bold"), tags="bg")


def draw_block(x1, y1, x2, y2, rng):
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2

    # Paved sidewalk with slab joints
    canvas.create_rectangle(x1, y1, x2, y2, fill="#4A5168",
                            outline="#69728C", width=2, tags="bg")
    for gx in range(int(x1) + 14, int(x2), 26):
        canvas.create_line(gx, y1 + 3, gx, y2 - 3, fill="#5A627C", width=1, tags="bg")
    for gy in range(int(y1) + 14, int(y2), 26):
        canvas.create_line(x1 + 3, gy, x2 - 3, gy, fill="#5A627C", width=1, tags="bg")

    if x1 > 1640 and y1 > 700:                      # Beachside
        canvas.create_rectangle(x1, y1, x2, y2, fill="#E2C389", outline="", tags="bg")
        for _ in range(90):
            sx, sy = rng.uniform(x1, x2), rng.uniform(y1 + 70, y2)
            canvas.create_rectangle(sx, sy, sx + 2, sy + 2,
                                    fill="#CFAC72", outline="", tags="bg")
        for i, colour in enumerate(("#238FB8", "#269DC2", "#2AAACC", "#38B7D2")):
            canvas.create_rectangle(x1, y1 + i * 16, x2, y1 + (i + 1) * 16,
                                    fill=colour, outline="", tags="bg")
        for wave in range(5):
            canvas.create_arc(x1 + 15 + wave * 40, y1 + 4,
                              x1 + 90 + wave * 40, y1 + 26,
                              start=10, extent=150, style="arc",
                              outline="#BDECF7", width=2, tags="bg")
        for tx in range(int(x1) + 35, int(x2), 85):
            draw_tree(tx, y2 - 24, rng, palm=True)
        for ux in (x1 + 60, x2 - 70):
            canvas.create_polygon(ux - 24, y1 + 145, ux, y1 + 112, ux + 24, y1 + 145,
                                  fill="#FF4D8D", outline="#8C2547", width=1, tags="bg")
            canvas.create_line(ux, y1 + 112, ux, y1 + 158,
                               fill="#6D4C41", width=2, tags="bg")
        canvas.create_text(cx, cy + 24, text="BEACHSIDE",
                           fill="#6E5227", font=("Segoe UI", 13, "bold"), tags="bg")

    elif x2 < 210 and y1 > 450:                     # Riverside park
        canvas.create_rectangle(x1, y1, x2, y2, fill="#2F7D56", outline="", tags="bg")
        for _ in range(120):
            gx, gy = rng.uniform(x1, x2), rng.uniform(y1, y2)
            canvas.create_line(gx, gy, gx + 2, gy - 3,
                               fill="#3C9165", width=1, tags="bg")
        canvas.create_line(x1 + 18, y1 + 8, x1 + 36, y2 - 8,
                           fill="#CBB68D", width=12, tags="bg")
        canvas.create_oval(x1 + 52, cy - 32, x2 - 10, cy + 32,
                           fill="#2AA7C6", outline="#BDECF7", width=3, tags="bg")
        for r in (12, 20):
            canvas.create_oval(x1 + 52 + r, cy - 32 + r, x2 - 10 - r, cy + 32 - r,
                               fill="", outline="#7AD9EC", width=1, tags="bg")
        for tx, ty in ((x1 + 24, y1 + 40), (x2 - 26, y1 + 46),
                       (x1 + 26, y2 - 40), (x2 - 24, y2 - 40)):
            draw_tree(tx, ty, rng)
        for bx in (x1 + 62, x2 - 46):
            canvas.create_rectangle(bx, cy + 48, bx + 26, cy + 54,
                                    fill="#8B5E3C", outline="", tags="bg")
            canvas.create_rectangle(bx, cy + 38, bx + 26, cy + 44,
                                    fill="#A4704A", outline="", tags="bg")
        canvas.create_text(cx, y1 + 16, text="RIVERSIDE PARK",
                           fill="#DFF6E6", font=("Segoe UI", 10, "bold"), tags="bg")

    elif 920 < cx < 1200 and 700 < cy < 890:        # City hospital
        draw_hospital(x1, y1, x2, y2)

    elif cy >= 440 and rng.random() < 0.34:         # Open city spaces
        kind = rng.choice(("plaza", "parking", "market", "garden"))
        if kind == "plaza":
            draw_plaza(x1, y1, x2, y2, rng)
        elif kind == "parking":
            draw_parking(x1, y1, x2, y2, rng)
        elif kind == "market":
            draw_market(x1, y1, x2, y2, rng)
        else:
            draw_small_park(x1, y1, x2, y2, rng)

    elif cy < 440 and 550 < cx < 1600:              # Downtown towers
        count = 2 if x2 - x1 > 200 else 1
        width = (x2 - x1 - 24) / count
        labels = ("CITY MALL", "GRAND HOTEL", "OFFICES", "TOWER", "PLAZA")
        for i in range(count):
            bx1 = x1 + 14 + i * width
            draw_building(bx1, y1 + 12, bx1 + width - 16, y2 - 10,
                          rng.choice(TIER_COLOURS), rng, tall=True,
                          label=rng.choice(labels) if i == 0 else None)
        canvas.create_text(cx, y1 + 6, text="DOWNTOWN",
                           fill="#9AA7C7", font=("Segoe UI", 10, "bold"), tags="bg")

    elif cx < 550 and cy < 450:                     # Hillside homes
        count = 2
        width = (x2 - x1 - 24) / count
        for i in range(count):
            bx1 = x1 + 14 + i * width
            draw_house(bx1, y1 + 24, bx1 + width - 16, y2 - 14,
                       rng.choice(HOUSE_COLOURS), rng)
        canvas.create_text(cx, y1 + 8, text="HILLSIDE",
                           fill="#9AA7C7", font=("Segoe UI", 10, "bold"), tags="bg")

    else:                                           # Shops and apartments
        count = 2 if (x2 - x1 > 260 and rng.random() < 0.32) else 1
        width = (x2 - x1 - 24) / count
        labels = (None, "PHARMACY", "MARKET", "CAFE", "CLINIC")
        for i in range(count):
            bx1 = x1 + 14 + i * width
            draw_building(bx1, y1 + 12, bx1 + width - 16, y2 - 10,
                          rng.choice(TIER_COLOURS), rng,
                          label=rng.choice(labels) if i == 0 else None)


def build_city():
    canvas.delete("bg", "dyn", "message")
    BUILDINGS.clear()

    # Asphalt base with subtle grain
    canvas.create_rectangle(0, CITY_TOP, WIDTH, CITY_BOTTOM,
                            fill="#2A2F3D", outline="", tags="bg")
    noise = random.Random(42)
    for _ in range(1500):
        nx, ny = noise.uniform(0, WIDTH), noise.uniform(CITY_TOP, CITY_BOTTOM)
        canvas.create_rectangle(nx, ny, nx + 2, ny + 2,
                                fill="#32394B", outline="", tags="bg")

    # Roads, curbs, centre lines
    for x in VROADS:
        canvas.create_rectangle(x - ROAD_W / 2, CITY_TOP,
                                x + ROAD_W / 2, CITY_BOTTOM,
                                fill="#303647", outline="", tags="bg")
        for edge in (-1, 1):
            canvas.create_line(x + edge * (ROAD_W / 2 - 2), CITY_TOP,
                               x + edge * (ROAD_W / 2 - 2), CITY_BOTTOM,
                               fill="#79839B", width=3, tags="bg")
        for y in range(CITY_TOP + 12, CITY_BOTTOM, 62):
            canvas.create_line(x, y, x, y + 28, fill="#E8C85A", width=2, tags="bg")
    for y in HROADS:
        canvas.create_rectangle(0, y - ROAD_H / 2, WIDTH, y + ROAD_H / 2,
                                fill="#303647", outline="", tags="bg")
        for edge in (-1, 1):
            canvas.create_line(0, y + edge * (ROAD_H / 2 - 2),
                               WIDTH, y + edge * (ROAD_H / 2 - 2),
                               fill="#79839B", width=3, tags="bg")
        for x in range(16, WIDTH, 62):
            canvas.create_line(x, y, x + 28, y, fill="#E8C85A", width=2, tags="bg")

    # Crossings, signals and street lighting
    for x in VROADS:
        for y in HROADS:
            draw_crosswalk(x, y)
            draw_traffic_signal(x + ROAD_W / 2 + 10, y - ROAD_H / 2 - 4, vertical=True)
            draw_traffic_signal(x - ROAD_W / 2 - 10, y + ROAD_H / 2 + 4, vertical=False)
    for x in VROADS:
        for y in range(CITY_TOP + 150, CITY_BOTTOM, 270):
            draw_streetlight(x + ROAD_W / 2 - 5, y)
    for y in HROADS:
        for x in range(120, WIDTH, 330):
            draw_streetlight(x, y + ROAD_H / 2 - 5)

    rng = random.Random(7)
    x_edges = [0]
    for x in VROADS:
        x_edges += [x - ROAD_W / 2, x + ROAD_W / 2]
    x_edges += [WIDTH]
    y_edges = [CITY_TOP]
    for y in HROADS:
        y_edges += [y - ROAD_H / 2, y + ROAD_H / 2]
    y_edges += [CITY_BOTTOM]

    for i in range(0, len(x_edges) - 1, 2):
        for j in range(0, len(y_edges) - 1, 2):
            draw_block(x_edges[i], y_edges[j], x_edges[i + 1], y_edges[j + 1], rng)

    canvas.create_rectangle(WIDTH - 210, CITY_TOP + 8, WIDTH - 12, CITY_TOP + 34,
                            fill="#10162B", outline="#00E5FF", width=1, tags="bg")
    canvas.create_text(WIDTH - 111, CITY_TOP + 21, text="LOS ACCRA  •  CITY MAP",
                       fill="#00E5FF", font=("Segoe UI", 11, "bold"), tags="bg")


# ---------------- Moving artwork ----------------

def draw_vehicle(x, y, horizontal, colour, ambulance=False, flash=False):
    w, h = (56, 30) if horizontal else (30, 56)
    x1, y1, x2, y2 = x - w / 2, y - h / 2, x + w / 2, y + h / 2

    canvas.create_rectangle(x1 + 3, y1 + 5, x2 + 3, y2 + 5,
                            fill="#0D1020", outline="", tags="dyn")
    canvas.create_rectangle(x1, y1, x2, y2, fill=colour,
                            outline="#0B0F1B", width=2, tags="dyn")
    canvas.create_rectangle(x1 + 4, y1 + 4, x2 - 4, y2 - 4,
                            fill="", outline=shade(colour, 1.25), width=1, tags="dyn")

    if horizontal:
        for wx in (x1 + 10, x2 - 20):
            canvas.create_rectangle(wx, y1 - 2, wx + 10, y1 + 3,
                                    fill="#151A26", outline="", tags="dyn")
            canvas.create_rectangle(wx, y2 - 3, wx + 10, y2 + 2,
                                    fill="#151A26", outline="", tags="dyn")
        canvas.create_rectangle(x1 + 16, y1 + 4, x2 - 16, y1 + 12,
                                fill="#16263D", outline="#0B0F1B", width=1, tags="dyn")
        canvas.create_rectangle(x1 + 16, y2 - 12, x2 - 16, y2 - 4,
                                fill="#16263D", outline="#0B0F1B", width=1, tags="dyn")
        canvas.create_rectangle(x2 - 4, y1 + 7, x2 + 2, y1 + 13,
                                fill="#FFF3B0", outline="", tags="dyn")
        canvas.create_rectangle(x2 - 4, y2 - 13, x2 + 2, y2 - 7,
                                fill="#FFF3B0", outline="", tags="dyn")
        canvas.create_rectangle(x1 - 2, y1 + 7, x1 + 3, y1 + 13,
                                fill="#FF2D55", outline="", tags="dyn")
        canvas.create_rectangle(x1 - 2, y2 - 13, x1 + 3, y2 - 7,
                                fill="#FF2D55", outline="", tags="dyn")
    else:
        for wy in (y1 + 10, y2 - 20):
            canvas.create_rectangle(x1 - 2, wy, x1 + 3, wy + 10,
                                    fill="#151A26", outline="", tags="dyn")
            canvas.create_rectangle(x2 - 3, wy, x2 + 2, wy + 10,
                                    fill="#151A26", outline="", tags="dyn")
        canvas.create_rectangle(x1 + 4, y1 + 16, x1 + 12, y2 - 16,
                                fill="#16263D", outline="#0B0F1B", width=1, tags="dyn")
        canvas.create_rectangle(x2 - 12, y1 + 16, x2 - 4, y2 - 16,
                                fill="#16263D", outline="#0B0F1B", width=1, tags="dyn")
        canvas.create_rectangle(x1 + 7, y2 - 4, x1 + 13, y2 + 2,
                                fill="#FFF3B0", outline="", tags="dyn")
        canvas.create_rectangle(x2 - 13, y2 - 4, x2 - 7, y2 + 2,
                                fill="#FFF3B0", outline="", tags="dyn")

    if ambulance:
        canvas.create_line(x - 10, y, x + 10, y, fill="#FF2D55", width=5, tags="dyn")
        canvas.create_line(x, y - 10, x, y + 10, fill="#FF2D55", width=5, tags="dyn")
        left_light = "#FF2D55" if flash else "#3A2030"
        right_light = "#3D5AFE" if flash else "#202A4A"
        canvas.create_oval(x - 9, y1 - 5, x - 1, y1 + 2,
                           fill=left_light, outline="", tags="dyn")
        canvas.create_oval(x + 1, y1 - 5, x + 9, y1 + 2,
                           fill=right_light, outline="", tags="dyn")


def draw_patient():
    if not PATIENTS:
        return
    x, y = PATIENTS[0]
    pulse = 23 + 4 * (TICK % 10) / 10
    canvas.create_oval(x - pulse - 5, y + 12, x + pulse + 5, y + 18,
                       fill="#1B1020", outline="", tags="dyn")
    canvas.create_oval(x - pulse, y - pulse, x + pulse, y + pulse,
                       fill="#FF2D55", outline="#FFFFFF", width=3, tags="dyn")
    canvas.create_line(x - 9, y, x + 9, y, fill="white", width=5, tags="dyn")
    canvas.create_line(x, y - 9, x, y + 9, fill="white", width=5, tags="dyn")
    canvas.create_text(x, y - 39, text="PATIENT", fill="#FFE08A",
                       font=("Segoe UI", 11, "bold"), tags="dyn")


def draw_hospital_marker():
    if not CARRYING:
        return
    x, y = HOSPITAL_BAY
    pulse = 46 + 6 * (TICK % 10) / 10
    canvas.create_oval(x - pulse, y - pulse, x + pulse, y + pulse,
                       fill="", outline="#B6FF3C", width=5, tags="dyn")
    canvas.create_text(x, y - 62, text="DELIVER HERE", fill="#B6FF3C",
                       font=("Segoe UI", 12, "bold"), tags="dyn")


def draw_all():
    canvas.delete("dyn")
    for car in TRAFFIC:
        draw_vehicle(car["x"], car["y"], car["horizontal"], car["colour"])
    draw_patient()
    draw_hospital_marker()
    flashing = (TICK // 6) % 2 == 0
    colour = "#F0F4FF" if not (INVINCIBLE > 0 and flashing) else "#FFB3C6"
    draw_vehicle(PLAYER_X, PLAYER_Y, PLAYER_DIR in ("left", "right"),
                 colour, ambulance=True, flash=flashing)
    update_hud()


# ---------------- Game state ----------------

def update_hud():
    hearts = "♥ " * LIVES
    objective = ("Patient on board - reach CITY HOSPITAL"
                 if CARRYING else "Pick up the patient marked on the map")
    hud.config(text=f"Score: {SCORE}   Best: {HIGH_SCORE}   Delivered: {DELIVERED}   "
                    f"Level: {LEVEL}   {hearts}")
    objective_label.config(text=objective)


def spawn_traffic():
    TRAFFIC.clear()
    for _ in range(9 + LEVEL * 2):
        horizontal = random.random() < 0.55
        if horizontal:
            x, y = random.randint(40, WIDTH - 40), random.choice(HROADS)
        else:
            x, y = random.choice(VROADS), random.randint(CITY_TOP + 40, CITY_BOTTOM - 40)
        TRAFFIC.append({
            "x": x, "y": y, "horizontal": horizontal,
            "direction": random.choice((-1, 1)),
            "speed": random.uniform(2.0, 3.6) + LEVEL * 0.25,
            "colour": random.choice(TRAFFIC_COLOURS),
        })


def move_traffic():
    for car in TRAFFIC:
        if car["horizontal"]:
            car["x"] += car["speed"] * car["direction"]
            if car["x"] < -40:
                car["x"] = WIDTH + 40
            elif car["x"] > WIDTH + 40:
                car["x"] = -40
        else:
            car["y"] += car["speed"] * car["direction"]
            if car["y"] < CITY_TOP - 40:
                car["y"] = CITY_BOTTOM + 40
            elif car["y"] > CITY_BOTTOM + 40:
                car["y"] = CITY_TOP - 40


def show_message(title, subtitle):
    canvas.create_rectangle(WIDTH // 2 - 430, HEIGHT // 2 - 130,
                            WIDTH // 2 + 430, HEIGHT // 2 + 130,
                            fill="#120A2A", outline="#00E5FF", width=3, tags="message")
    canvas.create_text(WIDTH // 2, HEIGHT // 2 - 45, text=title,
                       fill="#00E5FF", font=("Segoe UI", 46, "bold"), tags="message")
    canvas.create_text(WIDTH // 2, HEIGHT // 2 + 45, text=subtitle,
                       fill="#C7D0F0", font=("Segoe UI", 20), tags="message")


def start_game(event=None):
    global PLAYER_X, PLAYER_Y, PLAYER_DIR, SCORE, LIVES, DELIVERED, LEVEL
    global CARRYING, RUNNING, PAUSED, INVINCIBLE, TICK, LOOP_ID, ELAPSED
    if LOOP_ID is not None:
        root.after_cancel(LOOP_ID)
    PLAYER_X, PLAYER_Y = VROADS[2], HROADS[2]
    PLAYER_DIR = "right"
    SCORE, LIVES, DELIVERED, LEVEL = 0, 3, 0, 1
    CARRYING, PAUSED, INVINCIBLE, TICK = False, False, 0, 0
    ELAPSED = 0.0
    RUNNING = True
    HELD.clear()
    PATIENTS.clear()
    PATIENTS.append(random_road_point(PLAYER_X, PLAYER_Y))
    spawn_traffic()
    canvas.delete("message")
    draw_all()
    LOOP_ID = root.after(30, game_loop)


def lose_life():
    global LIVES, INVINCIBLE
    if INVINCIBLE > 0:
        return True
    LIVES -= 1
    INVINCIBLE = 45
    canvas.configure(bg="#FF2D55")
    root.after(130, lambda: canvas.configure(bg="#0B0F2B"))
    if LIVES <= 0:
        game_over()
        return False
    return True


def game_over():
    global RUNNING, HIGH_SCORE, LOOP_ID
    RUNNING = False
    if LOOP_ID is not None:
        root.after_cancel(LOOP_ID)
    if SCORE > HIGH_SCORE:
        HIGH_SCORE = SCORE
        save_high_score(HIGH_SCORE)
        show_message("NEW HIGH SCORE!",
                     f"Patients delivered: {DELIVERED}   Score: {SCORE}\nSpace = play again")
    else:
        show_message("GAME OVER",
                     f"Patients delivered: {DELIVERED}   Score: {SCORE}\nSpace = play again")
    update_hud()


def check_events():
    global CARRYING, SCORE, DELIVERED, LEVEL, INVINCIBLE
    if INVINCIBLE > 0:
        INVINCIBLE -= 1

    if not CARRYING and PATIENTS:
        px, py = PATIENTS[0]
        if (PLAYER_X - px) ** 2 + (PLAYER_Y - py) ** 2 < 38 ** 2:
            CARRYING = True
            SCORE += 5
            PATIENTS.clear()

    if CARRYING:
        hx, hy = HOSPITAL_BAY
        if (PLAYER_X - hx) ** 2 + (PLAYER_Y - hy) ** 2 < 58 ** 2:
            CARRYING = False
            DELIVERED += 1
            SCORE += 20
            LEVEL = level_for(DELIVERED)
            spawn_traffic()
            PATIENTS.append(random_road_point(PLAYER_X, PLAYER_Y))

    for car in TRAFFIC:
        w, h = (56, 30) if car["horizontal"] else (30, 56)
        if (abs(PLAYER_X - car["x"]) < (w + 26) / 2 and
                abs(PLAYER_Y - car["y"]) < (h + 26) / 2):
            return lose_life()
    return True


def move_player():
    global PLAYER_X, PLAYER_Y, PLAYER_DIR
    speed = 6.5
    dx = dy = 0
    if "left" in HELD:
        dx -= speed
    if "right" in HELD:
        dx += speed
    if "up" in HELD:
        dy -= speed
    if "down" in HELD:
        dy += speed
    if dx and not blocked(PLAYER_X + dx, PLAYER_Y):
        PLAYER_X += dx
        PLAYER_DIR = "right" if dx > 0 else "left"
    if dy and not blocked(PLAYER_X, PLAYER_Y + dy):
        PLAYER_Y += dy
        PLAYER_DIR = "down" if dy > 0 else "up"
    PLAYER_X = clamp(PLAYER_X, 20, WIDTH - 20)
    PLAYER_Y = clamp(PLAYER_Y, CITY_TOP + 20, CITY_BOTTOM - 20)


def game_loop():
    global TICK, LOOP_ID, ELAPSED
    if not RUNNING or PAUSED:
        return
    TICK += 1
    ELAPSED += 0.03
    move_player()
    move_traffic()
    if not check_events():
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
        show_message("PAUSED", "Press P to continue your round")
    else:
        canvas.delete("message")
        LOOP_ID = root.after(30, game_loop)


def sound_horn(event=None):
    try:
        import winsound
        winsound.Beep(880, 90)
    except Exception:
        pass


def quit_game(event=None):
    root.destroy()


# ---------------- Build window ----------------

root = tk.Tk()
root.title("City Medic - Doctor Drive")
root.configure(bg="#0B0F2B")
root.attributes("-fullscreen", True)

screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()
WIDTH = screen_w
HEIGHT = screen_h
CITY_BOTTOM = HEIGHT - 72
HIGH_SCORE = load_high_score()

tk.Label(root, text="CITY MEDIC", font=("Segoe UI", 30, "bold"),
         fg="#00E5FF", bg="#0B0F2B").pack(pady=(4, 0))

hud = tk.Label(root, text="", font=("Consolas", 18, "bold"),
               fg="#D6FFF5", bg="#0B0F2B")
hud.pack()

objective_label = tk.Label(root, text="", font=("Segoe UI", 13),
                           fg="#FFD166", bg="#0B0F2B")
objective_label.pack(pady=(0, 4))

canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#0B0F2B",
                   highlightthickness=0)
canvas.pack()

tk.Label(root, text="WASD / Arrows = drive    Space = start    P = pause    H = siren    Esc = exit",
         font=("Segoe UI", 13), fg="#9AA7C7", bg="#0B0F2B").pack(pady=3)

build_city()
update_hud()
show_message("CITY MEDIC - DOCTOR DRIVE",
             "Pick up patients, deliver them to City Hospital, dodge traffic.\n"
             "Downtown, Riverside Park, Hillside and Beachside await.\n"
             "Press Space to start")

for key in ("Left", "Right", "Up", "Down", "a", "d", "w", "s", "A", "D", "W", "S"):
    root.bind(f"<KeyPress-{key}>", key_down)
    root.bind(f"<KeyRelease-{key}>", key_up)
root.bind("<space>", start_game)
root.bind("p", toggle_pause)
root.bind("P", toggle_pause)
root.bind("h", sound_horn)
root.bind("H", sound_horn)
root.bind("<Escape>", quit_game)

root.mainloop()

"""
City Medic - Doctor Drive
A San Andreas-inspired city driving game built with Python and Tkinter.
Name: Fosu Estella   | Index No: 2526405123
"""

import ctypes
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
TRAFFIC_COLOURS = ["#FF4D8D", "#3D5AFE", "#FF9100", "#00E5A8", "#B388FF",
                   "#C6FF00", "#FF6E6E", "#18FFFF", "#FFD54F"]


# ---------------- Pure logic ----------------

def clamp(value, low, high):
    return min(max(value, low), high)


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
        nx = clamp(x, x1, x2)
        ny = clamp(y, y1, y2)
        if (x - nx) ** 2 + (y - ny) ** 2 < radius ** 2:
            return True
    return False


def random_road_point(avoid_x, avoid_y, min_distance=180):
    """Pick a spot on a road, away from the player and the hospital."""
    for _ in range(80):
        if random.random() < 0.5:
            x = random.choice(VROADS)
            y = random.randint(CITY_TOP + 40, CITY_BOTTOM - 40)
        else:
            x = random.randint(40, WIDTH - 40)
            y = random.choice(HROADS)
        if ((x - avoid_x) ** 2 + (y - avoid_y) ** 2) ** 0.5 < min_distance:
            continue
        if ((x - HOSPITAL_BAY[0]) ** 2 + (y - HOSPITAL_BAY[1]) ** 2) ** 0.5 < 140:
            continue
        return x, y
    return VROADS[-1], HROADS[0]


# ---------------- Static city artwork ----------------

def draw_tree(x, y, palm=False):
    if palm:
        canvas.create_line(x, y, x + 4, y - 42, fill="#8B5E3C", width=6, tags="bg")
        for a in range(0, 360, 45):
            import math
            x2 = x + 4 + 26 * math.cos(math.radians(a))
            y2 = y - 42 + 12 * math.sin(math.radians(a))
            canvas.create_line(x + 4, y - 42, x2, y2, fill="#2E9E63", width=5, tags="bg")
    else:
        canvas.create_rectangle(x - 3, y - 6, x + 3, y + 10,
                                fill="#6D4C41", outline="", tags="bg")
        canvas.create_oval(x - 15, y - 24, x + 15, y + 4,
                           fill="#2E9E63", outline="#1B6E43", width=2, tags="bg")
        canvas.create_oval(x - 10, y - 32, x + 10, y - 10,
                           fill="#43C47A", outline="", tags="bg")


def draw_building(x1, y1, x2, y2, colour, rng, tall=False):
    BUILDINGS.append((x1, y1, x2, y2))
    canvas.create_rectangle(x1 + 3, y1 + 4, x2 + 3, y2 + 4,
                            fill="#101424", outline="", tags="bg")
    canvas.create_rectangle(x1, y1, x2, y2, fill=colour,
                            outline="#1B2033", width=3, tags="bg")
    canvas.create_rectangle(x1 + 5, y1 + 5, x2 - 5, y2 - 5,
                            fill="", outline="#FFFFFF", width=1, tags="bg")
    rows = max(1, int((y2 - y1) // 26))
    cols = max(1, int((x2 - x1) // 26))
    for r in range(rows):
        for c in range(cols):
            wx = x1 + 10 + c * 26
            wy = y1 + 10 + r * 26
            if wx + 12 > x2 - 8 or wy + 9 > y2 - 8:
                continue
            lit = rng.random() < (0.55 if tall else 0.38)
            canvas.create_rectangle(wx, wy, wx + 13, wy + 9,
                                    fill=("#FFE08A" if lit else "#1A2438"),
                                    outline="", tags="bg")
    if rng.random() < 0.5:
        canvas.create_rectangle(x1 + 10, y1 + 10, x1 + 34, y1 + 18,
                                fill="#26324A", outline="", tags="bg")


def draw_block(x1, y1, x2, y2, rng):
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    canvas.create_rectangle(x1, y1, x2, y2, fill="#39405C",
                            outline="#4B5474", width=2, tags="bg")

    if x1 > 1640 and y1 > 700:                      # Beachside
        canvas.create_rectangle(x1, y1, x2, y2, fill="#E8C98F",
                                outline="", tags="bg")
        canvas.create_rectangle(x1, y1, x2, y1 + 70, fill="#1F9FC4",
                                outline="", tags="bg")
        for k in range(3):
            canvas.create_line(x1 + 15, y1 + 18 + k * 18,
                               x2 - 15, y1 + 14 + k * 18,
                               fill="#8FE3F2", width=3, tags="bg")
        for tx in range(int(x1) + 40, int(x2), 90):
            draw_tree(tx, y2 - 28, palm=True)
        canvas.create_text(cx, cy + 8, text="BEACHSIDE",
                           fill="#7A5A2E", font=("Segoe UI", 13, "bold"), tags="bg")

    elif x2 < 210 and y1 > 450:                     # Riverside park
        canvas.create_rectangle(x1, y1, x2, y2, fill="#2F7D56",
                                outline="", tags="bg")
        canvas.create_rectangle(x1 + 20, y1 + 10, x1 + 38, y2 - 10,
                                fill="#CBB68D", outline="", tags="bg")
        canvas.create_oval(x1 + 55, cy - 30, x2 - 12, cy + 30,
                           fill="#2AA7C6", outline="#8FE3F2", width=2, tags="bg")
        for tx in (x1 + 20, x2 - 25):
            draw_tree(tx, y1 + 45)
            draw_tree(tx, y2 - 45)
        canvas.create_text(cx, y1 + 18, text="RIVERSIDE PARK",
                           fill="#DFF6E6", font=("Segoe UI", 10, "bold"), tags="bg")

    elif 920 < cx < 1200 and 700 < cy < 890:        # City hospital
        canvas.create_rectangle(x1 + 6, y1 + 6, x2 - 6, y2 - 6,
                                fill="#E8F1FF", outline="#9FB8D8", width=3, tags="bg")
        canvas.create_rectangle(x1 + 14, y1 + 14, x2 - 14, y2 - 40,
                                fill="#FFFFFF", outline="#B9CBE4", width=2, tags="bg")
        canvas.create_line(cx - 30, y1 + 50, cx + 30, y1 + 50,
                           fill="#FF2D55", width=10, tags="bg")
        canvas.create_line(cx, y1 + 20, cx, y1 + 80,
                           fill="#FF2D55", width=10, tags="bg")
        canvas.create_oval(cx - 45, cy + 4, cx + 45, cy + 84,
                           fill="#DCE8F7", outline="#3D5AFE", width=4, tags="bg")
        canvas.create_text(cx, cy + 44, text="H",
                           fill="#3D5AFE", font=("Segoe UI", 34, "bold"), tags="bg")
        canvas.create_text(cx, y2 - 20, text="CITY HOSPITAL",
                           fill="#2B4A73", font=("Segoe UI", 12, "bold"), tags="bg")
        BUILDINGS.append((x1 + 6, y1 + 6, x2 - 6, y2 - 6))

    elif cy < 440 and 550 < cx < 1600:              # Downtown towers
        count = 3 if x2 - x1 > 200 else 2
        width = (x2 - x1 - 18) / count
        for i in range(count):
            bx1 = x1 + 9 + i * width
            draw_building(bx1, y1 + 12, bx1 + width - 8, y2 - 10,
                          rng.choice(TIER_COLOURS), rng, tall=True)
        canvas.create_text(cx, y1 + 6, text="DOWNTOWN",
                           fill="#9AA7C7", font=("Segoe UI", 10, "bold"), tags="bg")

    elif cx < 550 and cy < 450:                     # Hillside homes
        for i in range(3):
            bx1 = x1 + 10 + i * (x2 - x1 - 20) / 3
            draw_building(bx1, y1 + 20, bx1 + (x2 - x1 - 30) / 3, y2 - 12,
                          "#A97C63" if i % 2 == 0 else "#8EA36B", rng)
        canvas.create_text(cx, y1 + 8, text="HILLSIDE",
                           fill="#9AA7C7", font=("Segoe UI", 10, "bold"), tags="bg")

    else:                                           # Shops and apartments
        count = 2 if x2 - x1 > 220 else 1
        width = (x2 - x1 - 18) / count
        for i in range(count):
            bx1 = x1 + 9 + i * width
            draw_building(bx1, y1 + 12, bx1 + width - 8, y2 - 10,
                          rng.choice(TIER_COLOURS), rng)


def build_city():
    global CITY_BOTTOM, WIDTH, HEIGHT
    canvas.delete("bg", "dyn", "message")
    BUILDINGS.clear()

    canvas.create_rectangle(0, CITY_TOP, WIDTH, CITY_BOTTOM,
                            fill="#242A3E", outline="", tags="bg")

    for x in VROADS:
        canvas.create_rectangle(x - ROAD_W / 2, CITY_TOP,
                                x + ROAD_W / 2, CITY_BOTTOM,
                                fill="#2B3147", outline="", tags="bg")
        for y in range(CITY_TOP + 15, CITY_BOTTOM, 70):
            canvas.create_line(x, y, x, y + 34, fill="#F4D35E", width=2, tags="bg")
    for y in HROADS:
        canvas.create_rectangle(0, y - ROAD_H / 2,
                                WIDTH, y + ROAD_H / 2,
                                fill="#2B3147", outline="", tags="bg")
        for x in range(20, WIDTH, 70):
            canvas.create_line(x, y, x + 34, y, fill="#F4D35E", width=2, tags="bg")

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

    canvas.create_text(WIDTH - 120, CITY_TOP + 16, text="LOS ACCRA CITY",
                       fill="#00E5FF", font=("Segoe UI", 11, "bold"), tags="bg")


# ---------------- Moving artwork ----------------

def draw_vehicle(x, y, horizontal, colour, ambulance=False, flash=False):
    w, h = (54, 28) if horizontal else (28, 54)
    x1, y1, x2, y2 = x - w / 2, y - h / 2, x + w / 2, y + h / 2

    canvas.create_rectangle(x1 + 3, y1 + 5, x2 + 3, y2 + 5,
                            fill="#0D1020", outline="", tags="dyn")
    canvas.create_rectangle(x1, y1, x2, y2, fill=colour,
                            outline="#0D1020", width=2, tags="dyn")

    if horizontal:
        canvas.create_rectangle(x1 + 13, y1 + 4, x2 - 13, y1 + 11,
                                fill="#16263D", outline="", tags="dyn")
        canvas.create_rectangle(x1 + 13, y2 - 11, x2 - 13, y2 - 4,
                                fill="#16263D", outline="", tags="dyn")
        canvas.create_line(x1 + 6, y1 + 2, x1 + 6, y2 - 2,
                           fill="#FFE08A", width=3, tags="dyn")
        canvas.create_line(x2 - 6, y1 + 2, x2 - 6, y2 - 2,
                           fill="#FFE08A", width=3, tags="dyn")
    else:
        canvas.create_rectangle(x1 + 4, y1 + 13, x1 + 11, y2 - 13,
                                fill="#16263D", outline="", tags="dyn")
        canvas.create_rectangle(x2 - 11, y1 + 13, x2 - 4, y2 - 13,
                                fill="#16263D", outline="", tags="dyn")
        canvas.create_line(x1 + 2, y1 + 6, x2 - 2, y1 + 6,
                           fill="#FFE08A", width=3, tags="dyn")
        canvas.create_line(x1 + 2, y2 - 6, x2 - 2, y2 - 6,
                           fill="#FFE08A", width=3, tags="dyn")

    if ambulance:
        canvas.create_line(x - 9, y, x + 9, y, fill="#FF2D55", width=5, tags="dyn")
        canvas.create_line(x, y - 9, x, y + 9, fill="#FF2D55", width=5, tags="dyn")
        left_light = "#FF2D55" if flash else "#3A2030"
        right_light = "#3D5AFE" if flash else "#202A4A"
        canvas.create_oval(x - 8, y1 - 4, x - 1, y1 + 3,
                           fill=left_light, outline="", tags="dyn")
        canvas.create_oval(x + 1, y1 - 4, x + 8, y1 + 3,
                           fill=right_light, outline="", tags="dyn")


def draw_patient():
    if not PATIENTS:
        return
    x, y = PATIENTS[0]
    pulse = 22 + 4 * (TICK % 10) / 10
    canvas.create_oval(x - pulse, y - pulse, x + pulse, y + pulse,
                       fill="#FF2D55", outline="#FFFFFF", width=3, tags="dyn")
    canvas.create_line(x - 9, y, x + 9, y, fill="white", width=5, tags="dyn")
    canvas.create_line(x, y - 9, x, y + 9, fill="white", width=5, tags="dyn")
    canvas.create_text(x, y - 38, text="PATIENT", fill="#FFE08A",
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
        draw_vehicle(car["x"], car["y"], car["horizontal"],
                     car["colour"], ambulance=False)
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
    count = 9 + LEVEL * 2
    for _ in range(count):
        horizontal = random.random() < 0.55
        if horizontal:
            direction = random.choice((-1, 1))
            x = random.randint(40, WIDTH - 40)
            y = random.choice(HROADS)
        else:
            direction = random.choice((-1, 1))
            x = random.choice(VROADS)
            y = random.randint(CITY_TOP + 40, CITY_BOTTOM - 40)
        TRAFFIC.append({
            "x": x, "y": y, "horizontal": horizontal,
            "direction": direction, "speed": random.uniform(2.0, 3.6) + LEVEL * 0.25,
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
    global CARRYING, SCORE, DELIVERED, LEVEL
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
        w, h = (54, 28) if car["horizontal"] else (28, 54)
        if (abs(PLAYER_X - car["x"]) < (w + 26) / 2 and
                abs(PLAYER_Y - car["y"]) < (h + 26) / 2):
            return lose_life()
    return True


def move_player():
    global PLAYER_X, PLAYER_Y, PLAYER_DIR
    speed = 6.5
    dx = dy = 0
    if ("left" in HELD):
        dx -= speed
    if ("right" in HELD):
        dx += speed
    if ("up" in HELD):
        dy -= speed
    if ("down" in HELD):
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

title = tk.Label(root, text="CITY MEDIC", font=("Segoe UI", 30, "bold"),
                 fg="#00E5FF", bg="#0B0F2B")
title.pack(pady=(4, 0))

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

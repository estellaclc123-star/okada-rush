"""
Okada Rush - Weekend Lab (Python, Level 200)
Name: Fosu Estella   | Index No: 2526405123
"""

import random
import tkinter as tk
import ctypes

# Keep the window at its requested size on high-DPI displays.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

LANES = 9              # lanes across the road
ROWS = 15              # squares down the road
WIDTH = 0              # set from the screen size below
HEIGHT = 0             # set from the screen size below
CELL_W = 0.0           # lane width in pixels
CELL_H = 0.0           # row height in pixels
PLAYER_ROW = ROWS - 1  # the okada always rides on the bottom row
START_SPEED = 220      # milliseconds between ticks (smaller = faster)
SPAWN_EVERY = 3        # a new car appears every 3 ticks
START_LIVES = 3
HIGH_SCORE_FILE = "okada_highscore.txt"

# Challenge: Neon Accra night palette
CAR_COLOURS = ["#FF4D8D", "#3D5AFE", "#FF9100", "#00E5A8", "#B388FF",
               "#C6FF00", "#FF6E6E", "#18FFFF", "#FFD54F"]
KEYS = {"left": -1, "a": -1, "right": 1, "d": 1}


# ---------------- Logic functions (no GUI code here) ----------------

def move_down(items):
    """Return a new list with every (lane, row) moved one row down."""
    return [(lane, row + 1) for lane, row in items]


def on_road(items):
    """Keep only the items that are still on the road."""
    return [(lane, row) for lane, row in items if row < ROWS]


def clamp_lane(lane):
    """Keep a lane number between 0 and LANES - 1."""
    return min(max(lane, 0), LANES - 1)


def spawn_cars(count):
    """Return `count` new cars in different random lanes on row 0."""
    lanes = random.sample(range(LANES), count)
    return [(lane, 0) for lane in lanes]


def cars_per_spawn(level):
    """1 car per spawn at levels 1-2, 2 cars from level 3, 3 cars from level 6."""
    if level >= 6:
        return 3
    if level >= 3:
        return 2
    return 1


def level_for(score):
    """Level goes up every 10 points."""
    return score // 10 + 1


def speed_for(level):
    """Each level is 20 ms faster, but never faster than 70 ms."""
    return max(START_SPEED - (level - 1) * 20, 70)


def load_high_score():
    """Read the saved high score, or 0 if there is none yet."""
    try:
        with open(HIGH_SCORE_FILE, "r") as file:
            return int(file.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def save_high_score(score):
    """Write the new high score to the file."""
    with open(HIGH_SCORE_FILE, "w") as file:
        file.write(str(score))


# ---------------- Game state ----------------

player_lane = LANES // 2
cars = []
coins = []
score = 0
level = 1
lives = START_LIVES
tick = 0
high_score = load_high_score()
running = False
paused = False
loop_id = None


# ---------------- GUI event handlers ----------------

def draw_road():
    """Draw the dashed lane lines once, at the start."""
    for lane in range(1, LANES):
        x = lane * CELL_W
        for y in range(0, HEIGHT, 60):
            canvas.create_line(x, y, x, y + 30, fill="#7B61FF", width=3)


def update_labels():
    hearts = "♥ " * lives
    score_label.config(text=f"Score: {score}   Level: {level}   Best: {high_score}   {hearts}")


def shade(colour, factor):
    """Return a lighter or darker version of a #RRGGBB colour."""
    r = int(colour[1:3], 16)
    g = int(colour[3:5], 16)
    b = int(colour[5:7], 16)
    r = min(255, max(0, int(r * factor)))
    g = min(255, max(0, int(g * factor)))
    b = min(255, max(0, int(b * factor)))
    return f"#{r:02X}{g:02X}{b:02X}"


# Challenge: realistic car artwork (body shape, glass, wheels, mirrors and lights)
def draw_car(x, y, colour):
    """Draw a top-down car with a tapered body, glass, wheels and lights."""
    cw, ch = CELL_W, CELL_H
    w, h = cw * 0.58, ch * 0.94
    left = x + (cw - w) / 2
    top = y + (ch - h) / 2
    right, bottom = left + w, top + h
    tag = {"tags": "piece"}

    # Shadow underneath
    canvas.create_oval(left + 3, top + 7, right + 3, bottom + 7,
                       fill="#080A16", outline="", **tag)

    # Tyres visible at the sides
    for tx0, tx1, ty0, ty1 in (
        (left - 2, left + w * 0.12, top + h * 0.12, top + h * 0.32),
        (right - w * 0.12, right + 2, top + h * 0.12, top + h * 0.32),
        (left - 2, left + w * 0.12, top + h * 0.68, top + h * 0.88),
        (right - w * 0.12, right + 2, top + h * 0.68, top + h * 0.88),
    ):
        canvas.create_rectangle(tx0, ty0, tx1, ty1,
                                fill="#0C0E18", outline="", **tag)

    # Tapered body
    canvas.create_polygon(
        left + w * 0.10, top,
        right - w * 0.10, top,
        right, top + h * 0.18,
        right, bottom - h * 0.18,
        right - w * 0.10, bottom,
        left + w * 0.10, bottom,
        left, bottom - h * 0.18,
        left, top + h * 0.18,
        fill=colour, outline="#080A16", width=2, **tag)

    # Glossy roof panel
    canvas.create_polygon(
        left + w * 0.18, top + h * 0.26,
        right - w * 0.18, top + h * 0.26,
        right - w * 0.13, bottom - h * 0.24,
        left + w * 0.13, bottom - h * 0.24,
        fill=shade(colour, 1.28), outline="", **tag)

    # Rear window and windscreen
    canvas.create_polygon(
        left + w * 0.22, top + h * 0.08,
        right - w * 0.22, top + h * 0.08,
        right - w * 0.17, top + h * 0.27,
        left + w * 0.17, top + h * 0.27,
        fill="#141C30", outline="", **tag)
    canvas.create_polygon(
        left + w * 0.18, bottom - h * 0.30,
        right - w * 0.18, bottom - h * 0.30,
        right - w * 0.12, bottom - h * 0.10,
        left + w * 0.12, bottom - h * 0.10,
        fill="#1E3A55", outline="", **tag)

    # Door seam and mirrors
    canvas.create_line(left + w * 0.5, top + h * 0.28,
                       left + w * 0.5, bottom - h * 0.26,
                       fill=shade(colour, 0.65), width=1, **tag)
    for mx0, mx1 in ((left - w * 0.03, left + w * 0.08),
                     (right - w * 0.08, right + w * 0.03)):
        canvas.create_rectangle(mx0, top + h * 0.36, mx1, top + h * 0.46,
                                fill=shade(colour, 0.8), outline="", **tag)

    # Tail lights, headlights and grille
    for lx0, lx1 in ((left + w * 0.10, left + w * 0.28),
                     (right - w * 0.28, right - w * 0.10)):
        canvas.create_rectangle(lx0, top + h * 0.02, lx1, top + h * 0.09,
                                fill="#FF2D55", outline="", **tag)
        canvas.create_oval(lx0, bottom - h * 0.11, lx1, bottom + h * 0.02,
                           fill="#FFF3B0", outline="#FFD166", width=1, **tag)
    canvas.create_rectangle(left + w * 0.38, bottom - h * 0.08,
                            right - w * 0.38, bottom - h * 0.01,
                            fill="#0C0E18", outline="", **tag)


def draw():
    """Clear the old pieces, then draw cars, coins and the okada."""
    canvas.delete("piece", "message")

    for lane, row in coins:
        x, y = lane * CELL_W, row * CELL_H
        canvas.create_oval(x + CELL_W * 0.2, y + CELL_H * 0.2,
                           x + CELL_W * 0.8, y + CELL_H * 0.8,
                           fill="#FFD166", outline="#FF7B00", width=3, tags="piece")

    for lane, row in cars:
        draw_car(lane * CELL_W, row * CELL_H, CAR_COLOURS[lane % len(CAR_COLOURS)])

    x, y = player_lane * CELL_W, PLAYER_ROW * CELL_H
    canvas.create_rectangle(x + CELL_W * 0.18, y + CELL_H * 0.25,
                            x + CELL_W * 0.82, y + CELL_H * 0.95,
                            fill="#B6FF3C", outline="", tags="piece")
    canvas.create_oval(x + CELL_W * 0.2, y + CELL_H * 0.02,
                       x + CELL_W * 0.8, y + CELL_H * 0.45,
                       fill="#0B6E4F", outline="#E8FFB0", width=3, tags="piece")

    update_labels()


def show_message(title, subtitle):
    canvas.create_rectangle(40, HEIGHT // 2 - 120, WIDTH - 40, HEIGHT // 2 + 120,
                            fill="#120A2A", outline="", stipple="gray50", tags="message")
    canvas.create_text(WIDTH // 2, HEIGHT // 2 - 45, text=title, fill="#EAFFFF",
                       font=("Segoe UI", 44, "bold"), tags="message")
    canvas.create_text(WIDTH // 2, HEIGHT // 2 + 45, text=subtitle, fill="#C7D0F0",
                       font=("Segoe UI", 22), tags="message")


def start_game(event=None):
    global player_lane, cars, coins, score, level, lives, tick, running, paused, loop_id
    if loop_id is not None:
        root.after_cancel(loop_id)
    player_lane = LANES // 2
    cars = []
    coins = []
    score = 0
    level = 1
    lives = START_LIVES
    tick = 0
    running = True
    paused = False
    draw()
    loop_id = root.after(speed_for(level), game_loop)


def check_hits():
    """Handle the okada touching a car or a coin. Returns False if the game ended."""
    global coins, score, level
    me = (player_lane, PLAYER_ROW)
    if me in coins:
        coins.remove(me)
        score += 3
        level = level_for(score)
    if me in cars:
        cars.remove(me)
        return lose_life()
    return True


def game_loop():
    """One tick: move, remove, score, spawn, check hits, draw, schedule."""
    global cars, coins, score, level, tick, loop_id

    tick += 1
    moved = move_down(cars)
    cars = on_road(moved)

    dodged = len(moved) - len(cars)
    if dodged:
        score += dodged
        level = level_for(score)

    coins = on_road(move_down(coins))

    if tick % SPAWN_EVERY == 0:
        new_cars = spawn_cars(cars_per_spawn(level))
        cars.extend(new_cars)
        if random.random() < 0.25:
            used_lanes = [lane for lane, _ in new_cars]
            free_lanes = [lane for lane in range(LANES) if lane not in used_lanes]
            if free_lanes:
                coins.append((random.choice(free_lanes), 0))

    if not check_hits():
        return

    draw()
    loop_id = root.after(speed_for(level), game_loop)


def lose_life():
    """Take a life. Returns False if that was the last one."""
    global lives
    lives -= 1
    canvas.configure(bg="#FF2D55")
    root.after(120, lambda: canvas.configure(bg="#241734"))
    if lives <= 0:
        game_over()
        return False
    return True


def on_key(event):
    """Move the okada one lane left or right."""
    global player_lane
    step = KEYS.get(event.keysym.lower())
    if step is None or not running or paused:
        return
    player_lane = clamp_lane(player_lane + step)
    if check_hits():
        draw()


def on_space(event=None):
    if not running:
        start_game()


def toggle_pause(event=None):
    global paused, loop_id
    if not running:
        return
    paused = not paused
    if paused:
        root.after_cancel(loop_id)
        show_message("PAUSED", "Press P to continue")
    else:
        canvas.delete("message")
        loop_id = root.after(speed_for(level), game_loop)


def quit_game(event=None):
    root.destroy()


def game_over():
    global running, high_score
    running = False
    if loop_id is not None:
        root.after_cancel(loop_id)
    draw()
    if score > high_score:
        high_score = score
        save_high_score(high_score)
        show_message("NEW HIGH SCORE!", f"You scored {score}. Space = play again")
    else:
        show_message("GAME OVER", f"You scored {score}. Space = play again")
    update_labels()


# ---------------- Build the window ----------------

root = tk.Tk()
root.title("Okada Rush")
root.configure(bg="#0B0F2B")

# Challenge: full-screen scaling (road and drawings resize to the display)
screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()
root.geometry(f"{screen_w}x{screen_h}+0+0")
root.attributes("-fullscreen", True)

WIDTH = screen_w
HEIGHT = max(screen_h - 160, 300)
CELL_W = WIDTH / LANES
CELL_H = HEIGHT / ROWS

tk.Label(root, text="Okada Rush", font=("Segoe UI", 36, "bold"),
         fg="#00E5FF", bg="#0B0F2B").pack(pady=(10, 0))

score_label = tk.Label(root, text="", font=("Consolas", 20, "bold"), fg="#D6FFF5", bg="#0B0F2B")
score_label.pack(pady=(0, 8))

canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#241734", highlightthickness=0)
canvas.pack()

tk.Label(root, text="← → or A D = move    P = pause    Space = start    Esc = exit full screen",
         font=("Segoe UI", 16), fg="#9AA7C7", bg="#0B0F2B").pack(pady=8)

root.bind("<Key>", on_key)
root.bind("<space>", on_space)
root.bind("p", toggle_pause)
root.bind("P", toggle_pause)
root.bind("<Escape>", quit_game)

draw_road()
update_labels()
show_message("Okada Rush", "Press Space to start")

root.mainloop()

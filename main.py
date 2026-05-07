import asyncio
import random
import math
import pygame

# ==========================================================
# Game: "გამოიცანი რიცხვი" (Guess the Number)
# Single-file main.py, responsive for phone + desktop
# Web-ready with pygbag: async main + await asyncio.sleep(0)  [1](https://pygame-web.github.io/wiki/pygbag/)
# Resizable desktop window handling with VIDEORESIZE             [2](https://stackoverflow.com/questions/11603222/allowing-resizing-window-pygame)[3](https://www.pygame.org/docs/ref/display.html)
# ==========================================================

pygame.init()
pygame.display.set_caption("გამოიცანი რიცხვი | Guess the Number")

# ---------- Config ----------
RANGE_MIN = 10
RANGE_MAX = 25

FPS = 60
DESIGN_LANDSCAPE = (960, 540)
DESIGN_PORTRAIT = (540, 960)

# ---------- Theme ----------
C = {
    "bg1": (10, 18, 38),
    "bg2": (5, 8, 20),
    "card": (18, 28, 54),
    "card2": (24, 36, 70),
    "stroke": (70, 95, 150),
    "text": (236, 242, 255),
    "muted": (170, 185, 220),
    "accent": (96, 165, 250),
    "good": (34, 197, 94),
    "bad": (239, 68, 68),
    "warn": (245, 158, 11),
    "shadow": (0, 0, 0),
}

SAFE = 26

# ---------- Window ----------
screen = pygame.display.set_mode(DESIGN_LANDSCAPE, pygame.RESIZABLE)
clock = pygame.time.Clock()

# ---------- Helpers ----------
def clamp(v, a, b):
    return max(a, min(b, v))

def lerp(a, b, t):
    return a + (b - a) * t

def gradient_vertical(surf, top, bottom):
    w, h = surf.get_size()
    for y in range(h):
        t = y / max(1, h - 1)
        col = (
            int(lerp(top[0], bottom[0], t)),
            int(lerp(top[1], bottom[1], t)),
            int(lerp(top[2], bottom[2], t)),
        )
        pygame.draw.line(surf, col, (0, y), (w, y))

def rr(surf, rect, color, r=18, w=0):
    pygame.draw.rect(surf, color, rect, width=w, border_radius=r)

def shadow(surf, rect, r=18, off=(0, 8), a=90):
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    rr(s, pygame.Rect(0, 0, rect.w, rect.h), (*C["shadow"], a), r=r)
    surf.blit(s, (rect.x + off[0], rect.y + off[1]))

def compute_viewport(win, design):
    ww, wh = win
    dw, dh = design
    s = min(ww / dw, wh / dh)
    sw, sh = int(dw * s), int(dh * s)
    ox = (ww - sw) // 2
    oy = (wh - sh) // 2
    return ox, oy, s, sw, sh

def window_to_design(pos, viewport):
    ox, oy, s, sw, sh = viewport
    x, y = pos
    return (x - ox) / s, (y - oy) / s

def pick_design(win_size):
    ww, wh = win_size
    return DESIGN_PORTRAIT if wh > ww else DESIGN_LANDSCAPE

def get_fonts(design):
    # Slightly larger fonts on portrait for phones
    portrait = (design == DESIGN_PORTRAIT)
    bump = 1.18 if portrait else 1.0
    return {
        "title": pygame.font.SysFont("arial", int(40 * bump), bold=True),
        "h1": pygame.font.SysFont("arial", int(26 * bump), bold=True),
        "body": pygame.font.SysFont("arial", int(18 * bump)),
        "small": pygame.font.SysFont("arial", int(14 * bump)),
        "mono": pygame.font.SysFont("consolas", int(22 * bump), bold=True),
    }

def wrap(text, font, max_w):
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if font.size(t)[0] <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

class Button:
    def __init__(self, rect, label, kind="normal"):
        self.rect = rect
        self.label = label
        self.kind = kind
        self.hover = False
        self.disabled = False

    def draw(self, surf, font):
        bg = C["card2"] if self.kind == "normal" else C["accent"]
        st = C["stroke"]
        txt_col = C["text"]

        if self.disabled:
            bg = (42, 54, 78)
            st = (60, 72, 100)
            txt_col = (185, 195, 215)
        elif self.hover:
            bg = tuple(clamp(x + 10, 0, 255) for x in bg)

        shadow(surf, self.rect, r=16, off=(0, 6), a=80)
        rr(surf, self.rect, bg, r=16)
        rr(surf, self.rect, st, r=16, w=2)

        t = font.render(self.label, True, txt_col)
        surf.blit(t, t.get_rect(center=self.rect.center))

    def hit(self, pos):
        return (not self.disabled) and self.rect.collidepoint(pos)

# ---------- Fun particles (confetti) ----------
class Confetti:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        ang = random.uniform(-math.pi, math.pi)
        spd = random.uniform(3.0, 8.0)
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd - random.uniform(2.0, 6.0)
        self.g = random.uniform(0.18, 0.35)
        self.life = random.uniform(0.8, 1.6)
        self.size = random.randint(3, 6)
        self.col = random.choice([
            (96, 165, 250), (34, 197, 94), (239, 68, 68),
            (245, 158, 11), (168, 85, 247), (236, 242, 255)
        ])

    def update(self, dt):
        self.life -= dt
        self.vy += self.g * 60 * dt
        self.x += self.vx * 60 * dt
        self.y += self.vy * 60 * dt

    def draw(self, surf):
        if self.life <= 0:
            return
        pygame.draw.circle(surf, self.col, (int(self.x), int(self.y)), self.size)

# ---------- Game State ----------
def new_target():
    return random.randint(RANGE_MIN, RANGE_MAX)

state = "menu"  # menu, play
target = new_target()
input_text = ""     # user's typed digits
attempts = 0
message = "Enter a number, then press GUESS!"
hint = ""
shake_t = 0.0

# Stats (session)
stats = {
    "games": 0,
    "wins": 0,
    "total_attempts": 0,
    "best_attempts": None,  # lowest attempts to win
    "current_streak": 0,
    "best_streak": 0,
}
last_result = ""  # e.g., "Won in 3 attempts!"

confetti = []
stats_panel_open = True  # on portrait can toggle

# ---------- UI Layout (built every frame) ----------
design = DESIGN_LANDSCAPE
design_surf = pygame.Surface(design)
viewport = (0, 0, 1.0, design[0], design[1])

def reset_round():
    global target, input_text, attempts, message, hint, shake_t, confetti
    target = new_target()
    input_text = ""
    attempts = 0
    message = "Enter a number, then press GUESS!"
    hint = ""
    shake_t = 0.0
    confetti = []

def heat_hint(diff):
    # diff is abs(user-target)
    if diff == 0:
        return "🎉 Perfect!"
    if diff <= 1:
        return "🔥 BOILING hot!"
    if diff <= 2:
        return "🌶️ Hot!"
    if diff <= 4:
        return "🙂 Warm."
    if diff <= 7:
        return "🧊 Cold."
    return "❄️ Freezing!"

def validate_guess(txt):
    if not txt:
        return None
    try:
        n = int(txt)
        return n
    except:
        return None

def on_guess():
    global attempts, message, hint, shake_t, state, last_result, confetti
    global stats

    n = validate_guess(input_text)
    if n is None:
        message = "Please enter a valid number."
        hint = "Tip: Use the keypad or keyboard digits."
        shake_t = 0.35
        return

    if n < RANGE_MIN or n > RANGE_MAX:
        message = f"Out of range! Enter {RANGE_MIN} to {RANGE_MAX}."
        hint = "You can do it 😄"
        shake_t = 0.35
        return

    attempts += 1
    diff = abs(n - target)
    hint = heat_hint(diff)

    if n == target:
        # WIN
        stats["games"] += 1
        stats["wins"] += 1
        stats["total_attempts"] += attempts
        stats["current_streak"] += 1
        stats["best_streak"] = max(stats["best_streak"], stats["current_streak"])
        if stats["best_attempts"] is None or attempts < stats["best_attempts"]:
            stats["best_attempts"] = attempts

        last_result = f"Won in {attempts} attempt(s)!"
        message = f"✅ You got it! The number was {target}. {last_result}"
        # confetti burst in center
        cx, cy = design[0] // 2, int(design[1] * 0.38)
        confetti.extend([Confetti(cx, cy) for _ in range(120)])
    else:
        # not win
        if n < target:
            message = "⬆️ Too low! Try a bigger number."
        else:
            message = "⬇️ Too high! Try a smaller number."
        shake_t = 0.18

def on_new_game():
    # Starts a fresh round, streak resets? (We keep streak until you lose? In guessing game you don't really lose.
    # We'll keep streak until you press Reset Stats.
    reset_round()

def reset_stats():
    global stats, last_result
    stats = {
        "games": 0,
        "wins": 0,
        "total_attempts": 0,
        "best_attempts": None,
        "current_streak": 0,
        "best_streak": 0,
    }
    last_result = "Stats reset."

def update_layout():
    global design, design_surf, viewport
    design = pick_design(screen.get_size())
    design_surf = pygame.Surface(design)
    viewport = compute_viewport(screen.get_size(), design)

update_layout()

def draw_header(surf, fonts):
    w, h = surf.get_size()
    title = fonts["title"].render("გამოიცანი რიცხვი", True, C["text"])
    surf.blit(title, (SAFE, SAFE))

    sub = fonts["small"].render(f"Guess the number between {RANGE_MIN} and {RANGE_MAX}", True, C["muted"])
    surf.blit(sub, (SAFE, SAFE + title.get_height() + 6))

def draw_bubbles(surf, t):
    # subtle animated bubbles for fun
    w, h = surf.get_size()
    for i in range(16):
        x = (i * 73 + int(t * 40)) % (w + 120) - 60
        y = int((math.sin(t * 0.9 + i) * 0.5 + 0.5) * h * 0.9) + 20
        r = 10 + (i % 5) * 4
        col = (40, 60, 120, 55)
        s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
        pygame.draw.circle(s, col, (r+1, r+1), r)
        surf.blit(s, (x, y))

def build_ui(surf, fonts, dmouse):
    global stats_panel_open

    w, h = surf.get_size()
    portrait = (h > w)

    # Main card area
    main_w = w - SAFE*2
    main_h = int(h * (0.62 if portrait else 0.64))
    main_x = SAFE
    main_y = int(h * 0.16)
    main = pygame.Rect(main_x, main_y, main_w, main_h)

    # Stats panel
    stats_h = int(h * 0.18 if portrait else 0.20)
    stats = pygame.Rect(SAFE, main.bottom + 14, w - SAFE*2, stats_h)

    # In portrait: make stats collapsible
    toggle_btn = None
    if portrait:
        toggle_btn = Button(pygame.Rect(w - SAFE - 160, SAFE + 6, 160, 44),
                            "Stats: ON" if stats_panel_open else "Stats: OFF",
                            kind="normal")
        toggle_btn.hover = toggle_btn.rect.collidepoint(dmouse)

    # Draw cards
    shadow(surf, main, r=24, off=(0, 10), a=90)
    rr(surf, main, C["card"], r=24)
    rr(surf, main, C["stroke"], r=24, w=2)

    if (not portrait) or stats_panel_open:
        shadow(surf, stats, r=22, off=(0, 8), a=80)
        rr(surf, stats, C["card"], r=22)
        rr(surf, stats, C["stroke"], r=22, w=2)

    # Input display
    inp = pygame.Rect(main.x + 22, main.y + 22, main.w - 44, 90)
    rr(surf, inp, (12, 18, 40), r=18)
    rr(surf, inp, C["stroke"], r=18, w=2)

    # Optional shake effect on invalid/wrong
    dx = 0
    if shake_t > 0:
        dx = int(math.sin(pygame.time.get_ticks() * 0.05) * 6)

    label = fonts["small"].render("Your guess:", True, C["muted"])
    surf.blit(label, (inp.x + 16, inp.y + 12))
    shown = input_text if input_text else "—"
    val = fonts["mono"].render(shown, True, C["text"])
    surf.blit(val, (inp.x + 16 + dx, inp.y + 40))

    # Message area
    msg_rect = pygame.Rect(inp.x, inp.bottom + 14, inp.w, 90)
    rr(surf, msg_rect, (14, 22, 46), r=18)
    rr(surf, msg_rect, C["stroke"], r=18, w=2)

    mlines = wrap(message, fonts["body"], msg_rect.w - 24)
    y = msg_rect.y + 10
    for ln in mlines[:3]:
        t = fonts["body"].render(ln, True, C["text"])
        surf.blit(t, (msg_rect.x + 12, y))
        y += t.get_height() + 4

    if hint:
        ht = fonts["small"].render(hint, True, C["warn"])
        surf.blit(ht, (msg_rect.x + 12, msg_rect.bottom - ht.get_height() - 10))

    # Keypad
    # Layout: 3x4 (1-9, 0, back, clear) + GUESS + NEW
    pad_top = msg_rect.bottom + 16
    pad_h = main.bottom - pad_top - 16
    pad_rect = pygame.Rect(main.x + 22, pad_top, main.w - 44, pad_h)

    # Determine button sizes responsively
    gap = 12
    if portrait:
        cols = 3
        rows = 4
        bw = int((pad_rect.w - gap*(cols-1)) / cols)
        bh = int((pad_rect.h - gap*(rows+1)) / (rows + 1))  # +1 row for action buttons
    else:
        cols = 4
        rows = 3
        bw = int((pad_rect.w - gap*(cols-1)) / cols)
        bh = int((pad_rect.h - gap*(rows+1)) / (rows + 1))

    buttons = []

    # Numeric buttons
    nums = ["1","2","3","4","5","6","7","8","9","0"]
    if portrait:
        # 3 cols, 4 rows: 1-9 then 0 centered in last row
        positions = []
        k = 0
        for r in range(3):
            for c in range(3):
                positions.append((r,c, nums[k])); k += 1
        # row 3: [back, 0, clear]
        positions.append((3,0,"⌫"))
        positions.append((3,1,"0"))
        positions.append((3,2,"CLR"))
        for r, c, lab in positions:
            x = pad_rect.x + c*(bw+gap)
            y = pad_rect.y + r*(bh+gap)
            kind = "normal"
            buttons.append(Button(pygame.Rect(x, y, bw, bh), lab, kind=kind))

        # action row
        ay = pad_rect.y + 4*(bh+gap)
        guess_btn = Button(pygame.Rect(pad_rect.x, ay, int(pad_rect.w*0.62)-gap//2, bh), "GUESS ✅", kind="accent")
        new_btn = Button(pygame.Rect(pad_rect.x + int(pad_rect.w*0.62)+gap//2, ay, pad_rect.w - int(pad_rect.w*0.62)-gap//2, bh),
                         "NEW 🔄", kind="normal")
    else:
        # landscape: 4 cols, 3 rows: [1 2 3 back], [4 5 6 clr], [7 8 9 0]
        grid = [
            ["1","2","3","⌫"],
            ["4","5","6","CLR"],
            ["7","8","9","0"]
        ]
        for r in range(3):
            for c in range(4):
                lab = grid[r][c]
                x = pad_rect.x + c*(bw+gap)
                y = pad_rect.y + r*(bh+gap)
                buttons.append(Button(pygame.Rect(x, y, bw, bh), lab, kind="normal"))

        # action row
        ay = pad_rect.y + 3*(bh+gap)
        guess_btn = Button(pygame.Rect(pad_rect.x, ay, int(pad_rect.w*0.7)-gap//2, bh), "GUESS ✅", kind="accent")
        new_btn = Button(pygame.Rect(pad_rect.x + int(pad_rect.w*0.7)+gap//2, ay, pad_rect.w - int(pad_rect.w*0.7)-gap//2, bh),
                         "NEW 🔄", kind="normal")

    # Hover
    for b in buttons:
        b.hover = b.rect.collidepoint(dmouse)
    guess_btn.hover = guess_btn.rect.collidepoint(dmouse)
    new_btn.hover = new_btn.rect.collidepoint(dmouse)

    # Draw keypad buttons
    for b in buttons:
        b.draw(surf, fonts["h1"])
    guess_btn.draw(surf, fonts["h1"])
    new_btn.draw(surf, fonts["h1"])

    # Stats content
    stats_buttons = []
    if (not portrait) or stats_panel_open:
        g = stats_panel_rect = stats
        # Compute stats numbers
        games = stats_data["games"]
        wins = stats_data["wins"]
        win_rate = (wins / games * 100.0) if games > 0 else 0.0
        avg = (stats_data["total_attempts"] / wins) if wins > 0 else 0.0
        best = stats_data["best_attempts"] if stats_data["best_attempts"] is not None else "—"
        cs = stats_data["current_streak"]
        bs = stats_data["best_streak"]

        left = g.x + 18
        top = g.y + 14
        line1 = fonts["small"].render(f"Games: {games}    Wins: {wins}    Win rate: {win_rate:.0f}%", True, C["muted"])
        surf.blit(line1, (left, top))
        line2 = fonts["small"].render(f"Avg attempts (wins): {avg:.1f}    Best attempts: {best}    Streak: {cs} (best {bs})", True, C["muted"])
        surf.blit(line2, (left, top + 22))

        if last_result:
            lr = fonts["body"].render(f"Last: {last_result}", True, C["accent"])
            surf.blit(lr, (left, top + 50))

        # Reset stats button
        rb = Button(pygame.Rect(g.right - 160, g.y + 12, 148, 44), "Reset Stats", kind="normal")
        rb.hover = rb.rect.collidepoint(dmouse)
        rb.draw(surf, fonts["small"])
        stats_buttons.append(rb)

    # Toggle stats button (portrait)
    if toggle_btn:
        toggle_btn.draw(surf, fonts["small"])

    return buttons, guess_btn, new_btn, stats_buttons, toggle_btn

# Separate stats storage to avoid name collision with rect
stats_data = stats

# ---------- Input handlers ----------
def add_digit(d):
    global input_text
    # limit length to 2 digits (max 25)
    if len(input_text) >= 2:
        return
    input_text += d

def backspace():
    global input_text
    input_text = input_text[:-1]

def clear():
    global input_text
    input_text = ""

# ---------- Main loop ----------
async def main():
    global screen, state, shake_t, confetti, stats_panel_open
    global stats_data, stats, last_result

    t = 0.0
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        t += dt

        # Handle events
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False

            elif e.type == pygame.VIDEORESIZE:
                # recreate resizable window surface on size changes [2](https://stackoverflow.com/questions/11603222/allowing-resizing-window-pygame)[3](https://www.pygame.org/docs/ref/display.html)
                screen = pygame.display.set_mode(e.size, pygame.RESIZABLE)
                update_layout()

            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_RETURN:
                    on_guess()
                elif e.key == pygame.K_BACKSPACE:
                    backspace()
                elif e.key == pygame.K_DELETE:
                    clear()
                else:
                    # accept digit keys
                    if e.unicode.isdigit():
                        add_digit(e.unicode)

            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                mx, my = pygame.mouse.get_pos()
                ox, oy, s, sw, sh = viewport
                if not (ox <= mx <= ox + sw and oy <= my <= oy + sh):
                    continue
                dx, dy = window_to_design((mx, my), viewport)
                dpos = (dx, dy)

                # click will be handled after UI built (below), but we can store pos
                click_pos = dpos
                break
        else:
            click_pos = None

        # Update shake timer
        if shake_t > 0:
            shake_t = max(0.0, shake_t - dt)

        # Update confetti
        if confetti:
            for p in confetti[:]:
                p.update(dt)
                if p.life <= 0:
                    confetti.remove(p)

        # Render in design surface
        gradient_vertical(design_surf, C["bg1"], C["bg2"])
        draw_bubbles(design_surf, t)

        fonts = get_fonts(design)
        draw_header(design_surf, fonts)

        # Map mouse to design for hover
        mx, my = pygame.mouse.get_pos()
        ox, oy, s, sw, sh = viewport
        in_view = (ox <= mx <= ox + sw and oy <= my <= oy + sh)
        if in_view:
            dmouse = window_to_design((mx, my), viewport)
        else:
            dmouse = (-9999, -9999)

        # Build and draw UI
        buttons, guess_btn, new_btn, stats_buttons, toggle_btn = build_ui(design_surf, fonts, dmouse)

        # Draw confetti on top
        for p in confetti:
            p.draw(design_surf)

        # Click handling (after UI exists)
        if click_pos is not None:
            # toggle stats (portrait)
            if toggle_btn and toggle_btn.hit(click_pos):
                stats_panel_open = not stats_panel_open

            # stats reset
            for sb in stats_buttons:
                if sb.hit(click_pos):
                    reset_stats()

            # keypad buttons
            for b in buttons:
                if b.hit(click_pos):
                    if b.label.isdigit():
                        add_digit(b.label)
                    elif b.label == "⌫":
                        backspace()
                    elif b.label == "CLR":
                        clear()

            # action buttons
            if guess_btn.hit(click_pos):
                on_guess()
            if new_btn.hit(click_pos):
                on_new_game()

        # Present scaled to window
        win = screen
        win.fill((0, 0, 0))
        ox, oy, s, sw, sh = viewport
        scaled = pygame.transform.smoothscale(design_surf, (sw, sh))
        win.blit(scaled, (ox, oy))
        pygame.display.flip()

        # Required for pygbag (browser) cooperative loop [1](https://pygame-web.github.io/wiki/pygbag/)
        await asyncio.sleep(0)

# Run
asyncio.run(main())
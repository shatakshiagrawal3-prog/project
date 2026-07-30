"""
ZONE SURVIVAL - Graphical Edition (Pygame)
--------------------------------------------
BGMI-inspired mini battle royale: weapons, medkits, lootboxes,
multiple bots, and a shrinking safe zone. Fully offline, no internet
or game downloads needed once pygame is installed.

SETUP (one-time, ~14 MB library, not a game download):
    pip install pygame

RUN:
    python3 zone_survival_graphics.py

CONTROLS:
    W / A / S / D or Arrow keys = move (also sets facing direction)
    SPACE = fire equipped weapon in the direction you're facing
    ESC   = quit
    R     = restart after game over

HOW IT WORKS:
    - Walk over weapon crates to switch weapons (Pistol/Shotgun/Sniper).
    - Walk over medkits to heal.
    - Walk over lootboxes for a random weapon or big heal.
    - The blue-bordered safe zone shrinks over time. Staying outside
      it (red-tinted area) damages you every second.
    - Bots fight you and each other's timing works the same way -
      last one standing wins.
"""

import pygame
import random
import sys
import numpy as np

pygame.mixer.pre_init(44100, -16, 1, 512)
pygame.init()
pygame.mixer.init(44100, -16, 1, 512)

# ---------------- CONFIG ----------------
GRID_SIZE = 15
CELL = 50
WIDTH = GRID_SIZE * CELL
HUD_HEIGHT = 60
HEIGHT = GRID_SIZE * CELL + HUD_HEIGHT
FPS = 60

MOVE_COOLDOWN = 150        # ms between player moves
BOT_MOVE_COOLDOWN = 400    # ms between bot moves
SHRINK_INTERVAL = 8000     # ms between zone shrinks
ZONE_DAMAGE_INTERVAL = 1000
ZONE_DAMAGE = 6

NUM_BOTS = 6
NUM_WEAPON_PICKUPS = 6
NUM_MEDKITS = 5
NUM_LOOTBOXES = 4

# ---------------- COLORS ----------------
COL_BG = (18, 20, 24)
COL_GRID = (32, 36, 42)
COL_SAFE = (40, 60, 50)
COL_DANGER_TINT = (90, 20, 20)
COL_ZONE_LINE = (80, 200, 255)
COL_PLAYER = (60, 200, 255)
COL_BOT = (230, 70, 70)
COL_HP_BG = (60, 20, 20)
COL_HP_FG = (60, 220, 100)
COL_TEXT = (230, 230, 230)
COL_MEDKIT = (60, 220, 100)
COL_LOOTBOX = (200, 160, 60)
COL_WEAPON = {
    "Pistol": (200, 200, 200),
    "Shotgun": (255, 150, 60),
    "Sniper": (170, 100, 255),
}

WEAPON_STATS = {
    "Pistol":  {"damage": 15, "range": 4},
    "Shotgun": {"damage": 30, "range": 2},
    "Sniper":  {"damage": 50, "range": 8},
}

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Zone Survival - Chicken Dinner Edition")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 20)
big_font = pygame.font.SysFont("consolas", 42, bold=True)
small_font = pygame.font.SysFont("consolas", 16)


# ---------------- SOUND (synthesized, no external files needed) ----------------
SAMPLE_RATE = 44100
_mixer_info = pygame.mixer.get_init()
MIXER_CHANNELS = _mixer_info[2] if _mixer_info else 1


def _shape_for_mixer(data):
    """Match the array shape to whatever channel count the system mixer actually uses."""
    data = data.astype(np.int16)
    if MIXER_CHANNELS == 2:
        data = np.column_stack((data, data))
    return data


def make_tone(freq, duration, volume=0.4, wave="sine", fade_out=True, sweep_to=None):
    """Generate a short synthesized sound so the game needs zero audio assets."""
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    if sweep_to is not None:
        freqs = np.linspace(freq, sweep_to, n)
        phase = 2 * np.pi * np.cumsum(freqs) / SAMPLE_RATE
    else:
        phase = 2 * np.pi * freq * t

    if wave == "square":
        data = np.sign(np.sin(phase))
    elif wave == "noise":
        data = np.random.uniform(-1, 1, n)
    else:
        data = np.sin(phase)

    if fade_out:
        fade = np.linspace(1, 0, n) ** 1.5
        data = data * fade

    data = (data * volume * 32767)
    return pygame.sndarray.make_sound(_shape_for_mixer(data))


def make_sequence(notes, gap=0.02):
    """Chain several (freq, duration) tones into one sound (for win/lose jingles)."""
    chunks = []
    for freq, duration in notes:
        n = int(SAMPLE_RATE * duration)
        t = np.linspace(0, duration, n, endpoint=False)
        wave = np.sin(2 * np.pi * freq * t)
        fade = np.linspace(1, 0, n) ** 1.2
        chunks.append(wave * fade)
        chunks.append(np.zeros(int(SAMPLE_RATE * gap)))
    data = np.concatenate(chunks)
    data = data * 0.4 * 32767
    return pygame.sndarray.make_sound(_shape_for_mixer(data))


SOUNDS = {
    "shoot":    make_tone(700, 0.08, volume=0.3, wave="square", sweep_to=250),
    "hit":      make_tone(180, 0.12, volume=0.4, wave="noise"),
    "kill":     make_sequence([(500, 0.06), (800, 0.08)]),
    "hurt":     make_tone(120, 0.15, volume=0.4, wave="square", sweep_to=60),
    "pickup":   make_sequence([(600, 0.05), (900, 0.05)]),
    "medkit":   make_sequence([(500, 0.06), (700, 0.06), (900, 0.08)]),
    "lootbox":  make_sequence([(400, 0.05), (600, 0.05), (800, 0.05), (1000, 0.08)]),
    "shrink":   make_tone(150, 0.4, volume=0.35, wave="sine", sweep_to=90),
    "win":      make_sequence([(523, 0.12), (659, 0.12), (784, 0.12), (1047, 0.25)]),
    "lose":     make_sequence([(400, 0.15), (300, 0.15), (200, 0.3)]),
}


def play(sound_name):
    try:
        SOUNDS[sound_name].play()
    except Exception:
        pass  # never let audio issues crash the game


def cell_center(gx, gy):
    return gx * CELL + CELL // 2, gy * CELL + CELL // 2 + HUD_HEIGHT


class Entity:
    def __init__(self, gx, gy, hp=100):
        self.gx = gx
        self.gy = gy
        self.hp = hp
        self.max_hp = hp
        self.alive = True
        self.weapon = "Pistol"
        self.facing = (0, -1)


class Item:
    def __init__(self, gx, gy, kind, weapon_name=None):
        self.gx = gx
        self.gy = gy
        self.kind = kind  # "weapon", "medkit", "lootbox"
        self.weapon_name = weapon_name


def random_free_cell(occupied):
    while True:
        gx = random.randint(0, GRID_SIZE - 1)
        gy = random.randint(0, GRID_SIZE - 1)
        if (gx, gy) not in occupied:
            occupied.add((gx, gy))
            return gx, gy


def in_zone(gx, gy, zmin, zmax):
    return zmin <= gx <= zmax and zmin <= gy <= zmax


def spawn_world():
    occupied = set()
    px, py = random_free_cell(occupied)
    player = Entity(px, py, hp=100)

    bots = []
    for _ in range(NUM_BOTS):
        bx, by = random_free_cell(occupied)
        b = Entity(bx, by, hp=70)
        b.weapon = random.choice(list(WEAPON_STATS.keys()))
        bots.append(b)

    items = []
    for _ in range(NUM_WEAPON_PICKUPS):
        ix, iy = random_free_cell(occupied)
        items.append(Item(ix, iy, "weapon", random.choice(list(WEAPON_STATS.keys()))))
    for _ in range(NUM_MEDKITS):
        ix, iy = random_free_cell(occupied)
        items.append(Item(ix, iy, "medkit"))
    for _ in range(NUM_LOOTBOXES):
        ix, iy = random_free_cell(occupied)
        items.append(Item(ix, iy, "lootbox"))

    return player, bots, items


def draw_zone(zmin, zmax):
    overlay = pygame.Surface((WIDTH, HEIGHT - HUD_HEIGHT), pygame.SRCALPHA)
    overlay.fill((*COL_DANGER_TINT, 60))
    screen.blit(overlay, (0, HUD_HEIGHT))

    safe_rect = pygame.Rect(
        zmin * CELL, zmin * CELL + HUD_HEIGHT,
        (zmax - zmin + 1) * CELL, (zmax - zmin + 1) * CELL
    )
    safe_surface = pygame.Surface((safe_rect.width, safe_rect.height), pygame.SRCALPHA)
    safe_surface.fill((*COL_SAFE, 90))
    screen.blit(safe_surface, safe_rect.topleft)
    pygame.draw.rect(screen, COL_ZONE_LINE, safe_rect, 3)


def draw_grid_lines():
    for x in range(GRID_SIZE + 1):
        pygame.draw.line(screen, COL_GRID, (x * CELL, HUD_HEIGHT), (x * CELL, HEIGHT))
    for y in range(GRID_SIZE + 1):
        pygame.draw.line(screen, COL_GRID, (0, y * CELL + HUD_HEIGHT), (WIDTH, y * CELL + HUD_HEIGHT))


def draw_hp_bar(cx, cy, hp, max_hp, width=40):
    x = cx - width // 2
    y = cy - CELL // 2 - 10
    pygame.draw.rect(screen, COL_HP_BG, (x, y, width, 6))
    pygame.draw.rect(screen, COL_HP_FG, (x, y, int(width * max(hp, 0) / max_hp), 6))


def draw_player(player):
    cx, cy = cell_center(player.gx, player.gy)
    pygame.draw.circle(screen, COL_PLAYER, (cx, cy), CELL // 2 - 6)
    pygame.draw.circle(screen, (255, 255, 255), (cx, cy), CELL // 2 - 6, 2)
    fx, fy = player.facing
    pygame.draw.line(screen, (255, 255, 255), (cx, cy), (cx + fx * 16, cy + fy * 16), 3)
    draw_hp_bar(cx, cy, player.hp, player.max_hp)


def draw_bot(bot):
    if not bot.alive:
        return
    cx, cy = cell_center(bot.gx, bot.gy)
    pygame.draw.circle(screen, COL_BOT, (cx, cy), CELL // 2 - 8)
    draw_hp_bar(cx, cy, bot.hp, bot.max_hp)


def draw_item(item):
    cx, cy = cell_center(item.gx, item.gy)
    if item.kind == "weapon":
        color = COL_WEAPON[item.weapon_name]
        pygame.draw.rect(screen, color, (cx - 10, cy - 10, 20, 20), border_radius=4)
        label = small_font.render(item.weapon_name[0], True, (10, 10, 10))
        screen.blit(label, (cx - 5, cy - 8))
    elif item.kind == "medkit":
        pygame.draw.rect(screen, COL_MEDKIT, (cx - 10, cy - 10, 20, 20), border_radius=4)
        pygame.draw.line(screen, (255, 255, 255), (cx - 6, cy), (cx + 6, cy), 3)
        pygame.draw.line(screen, (255, 255, 255), (cx, cy - 6), (cx, cy + 6), 3)
    elif item.kind == "lootbox":
        pygame.draw.rect(screen, COL_LOOTBOX, (cx - 12, cy - 12, 24, 24), border_radius=3)
        pygame.draw.rect(screen, (255, 255, 255), (cx - 12, cy - 12, 24, 24), 2, border_radius=3)


def format_time(ms):
    total_sec = ms // 1000
    return f"{total_sec // 60:02d}:{total_sec % 60:02d}"


def draw_hud(player, bots_alive, next_shrink_ms, message, kills, elapsed_ms):
    pygame.draw.rect(screen, (10, 12, 15), (0, 0, WIDTH, HUD_HEIGHT))
    hp_text = font.render(f"HP: {player.hp}", True, COL_TEXT)
    wp_text = font.render(f"Weapon: {player.weapon}", True, COL_TEXT)
    kills_text = font.render(f"Kills: {kills}", True, (255, 210, 90))
    bots_text = font.render(f"Bots alive: {bots_alive}", True, COL_TEXT)
    shrink_text = font.render(f"Next shrink: {max(0, next_shrink_ms)//1000}s", True, COL_TEXT)
    time_text = small_font.render(format_time(elapsed_ms), True, COL_TEXT)

    screen.blit(hp_text, (10, 8))
    screen.blit(wp_text, (10, 32))
    screen.blit(kills_text, (170, 8))
    screen.blit(bots_text, (WIDTH - 220, 8))
    screen.blit(shrink_text, (WIDTH - 220, 32))
    screen.blit(time_text, (WIDTH // 2 - time_text.get_width() // 2, 32))
    if message:
        msg_surface = small_font.render(message, True, (255, 220, 120))
        screen.blit(msg_surface, (WIDTH // 2 - msg_surface.get_width() // 2, 8))


def try_move(entity, dx, dy):
    nx = max(0, min(GRID_SIZE - 1, entity.gx + dx))
    ny = max(0, min(GRID_SIZE - 1, entity.gy + dy))
    entity.gx, entity.gy = nx, ny
    if dx or dy:
        entity.facing = (dx, dy)


def line_of_shot(shooter, targets, weapon):
    """First target directly in the shooter's facing row/column, within range."""
    stats = WEAPON_STATS[weapon]
    fx, fy = shooter.facing
    best, best_dist = None, None
    for t in targets:
        if not t.alive:
            continue
        dx = t.gx - shooter.gx
        dy = t.gy - shooter.gy
        if fx != 0 and dy == 0 and dx * fx > 0:
            dist = abs(dx)
        elif fy != 0 and dx == 0 and dy * fy > 0:
            dist = abs(dy)
        else:
            continue
        if dist <= stats["range"] and (best_dist is None or dist < best_dist):
            best, best_dist = t, dist
    return best


def bot_ai(bot, player, zmin, zmax):
    if not bot.alive:
        return
    if not in_zone(bot.gx, bot.gy, zmin, zmax):
        center = (zmin + zmax) // 2
        dx = 1 if bot.gx < center else -1 if bot.gx > center else 0
        dy = 1 if bot.gy < center else -1 if bot.gy > center else 0
        try_move(bot, dx, dy)
        return

    dx = 1 if bot.gx < player.gx else -1 if bot.gx > player.gx else 0
    dy = 1 if bot.gy < player.gy else -1 if bot.gy > player.gy else 0

    if dx != 0 and dy != 0:
        bot.facing = random.choice([(dx, 0), (0, dy)])
    elif dx != 0:
        bot.facing = (dx, 0)
    elif dy != 0:
        bot.facing = (0, dy)

    target = line_of_shot(bot, [player], bot.weapon)
    if target and random.random() < 0.5:
        player.take_damage_applied = True
        dmg = WEAPON_STATS[bot.weapon]["damage"] // 2
        player.hp -= dmg
        if player.hp <= 0:
            player.hp = 0
            player.alive = False
        return

    if random.random() < 0.25:
        dx, dy = random.choice([(-1, 0), (1, 0), (0, -1), (0, 1)])
    try_move(bot, dx, dy)


def apply_damage(entity, dmg):
    entity.hp -= dmg
    if entity.hp <= 0:
        entity.hp = 0
        entity.alive = False


def handle_pickup(player, items, message_holder):
    for item in items[:]:
        if item.gx == player.gx and item.gy == player.gy:
            if item.kind == "weapon":
                player.weapon = item.weapon_name
                message_holder[0] = f"Picked up {item.weapon_name}!"
                play("pickup")
            elif item.kind == "medkit":
                player.hp = min(player.max_hp, player.hp + 35)
                message_holder[0] = "Used Medkit! +35 HP"
                play("medkit")
            elif item.kind == "lootbox":
                loot = random.choice(["weapon", "medkit"])
                if loot == "weapon":
                    wname = random.choice(list(WEAPON_STATS.keys()))
                    player.weapon = wname
                    message_holder[0] = f"Lootbox: got {wname}!"
                else:
                    player.hp = min(player.max_hp, player.hp + 40)
                    message_holder[0] = "Lootbox: got a Medkit! +40 HP"
                play("lootbox")
            items.remove(item)


def main():
    player, bots, items = spawn_world()
    zmin, zmax = 0, GRID_SIZE - 1

    last_player_move = 0
    last_bot_move = 0
    last_zone_damage = 0
    last_shrink = pygame.time.get_ticks()
    last_shot = 0
    message_holder = [""]
    message_timer = 0

    kills = 0
    start_time = pygame.time.get_ticks()
    end_time = None

    game_over = False
    win = False

    running = True
    while running:
        now = pygame.time.get_ticks()
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_r and game_over:
                    player, bots, items = spawn_world()
                    zmin, zmax = 0, GRID_SIZE - 1
                    last_shrink = pygame.time.get_ticks()
                    kills = 0
                    start_time = pygame.time.get_ticks()
                    end_time = None
                    game_over = False
                    win = False

        if not game_over:
            keys = pygame.key.get_pressed()
            if now - last_player_move > MOVE_COOLDOWN:
                dx = dy = 0
                if keys[pygame.K_w] or keys[pygame.K_UP]:
                    dy = -1
                elif keys[pygame.K_s] or keys[pygame.K_DOWN]:
                    dy = 1
                elif keys[pygame.K_a] or keys[pygame.K_LEFT]:
                    dx = -1
                elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                    dx = 1
                if dx or dy:
                    try_move(player, dx, dy)
                    handle_pickup(player, items, message_holder)
                    message_timer = now if message_holder[0] else message_timer
                    last_player_move = now

            if keys[pygame.K_SPACE] and now - last_shot > 300:
                target = line_of_shot(player, bots, player.weapon)
                if target:
                    play("shoot")
                    apply_damage(target, WEAPON_STATS[player.weapon]["damage"])
                    if not target.alive:
                        kills += 1
                        message_holder[0] = f"Bot eliminated! Kills: {kills}"
                        play("kill")
                    else:
                        message_holder[0] = f"Hit a bot! ({target.hp} HP left)"
                        play("hit")
                    message_timer = now
                last_shot = now

            if now - last_bot_move > BOT_MOVE_COOLDOWN:
                hp_before = player.hp
                for b in bots:
                    bot_ai(b, player, zmin, zmax)
                if player.hp < hp_before:
                    play("hurt")
                last_bot_move = now

            if now - last_zone_damage > ZONE_DAMAGE_INTERVAL:
                if not in_zone(player.gx, player.gy, zmin, zmax):
                    apply_damage(player, ZONE_DAMAGE)
                for b in bots:
                    if b.alive and not in_zone(b.gx, b.gy, zmin, zmax):
                        apply_damage(b, ZONE_DAMAGE)
                last_zone_damage = now

            if now - last_shrink > SHRINK_INTERVAL and zmax - zmin > 2:
                zmin += 1
                zmax -= 1
                last_shrink = now
                message_holder[0] = "Zone is shrinking!"
                message_timer = now
                play("shrink")

            if not player.alive and not game_over:
                game_over, win = True, False
                end_time = now
                play("lose")
            elif sum(b.alive for b in bots) == 0 and not game_over:
                game_over, win = True, True
                end_time = now
                play("win")

        # ---------------- DRAW ----------------
        screen.fill(COL_BG)
        draw_zone(zmin, zmax)
        draw_grid_lines()
        for item in items:
            draw_item(item)
        for b in bots:
            draw_bot(b)
        if player.alive:
            draw_player(player)

        msg = message_holder[0] if now - message_timer < 2500 else ""
        next_shrink_ms = SHRINK_INTERVAL - (now - last_shrink)
        elapsed_ms = (end_time if end_time else now) - start_time
        draw_hud(player, sum(b.alive for b in bots), next_shrink_ms, msg, kills, elapsed_ms)

        if game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))
            text = "CHICKEN DINNER!" if win else "YOU DIED"
            color = (255, 215, 0) if win else (255, 70, 70)
            surf = big_font.render(text, True, color)
            screen.blit(surf, (WIDTH // 2 - surf.get_width() // 2, HEIGHT // 2 - 60))

            stats = font.render(
                f"Kills: {kills}   Survived: {format_time(elapsed_ms)}",
                True, (255, 220, 150)
            )
            screen.blit(stats, (WIDTH // 2 - stats.get_width() // 2, HEIGHT // 2 - 5))

            sub = font.render("Press R to restart or ESC to quit", True, COL_TEXT)
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, HEIGHT // 2 + 30))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
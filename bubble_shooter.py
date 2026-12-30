import pygame
import random
import math
import sys

pygame.init()

# COSMIC BUBBLE SHOOTER
WIDTH, HEIGHT = 480, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("COSMIC BUBBLE SHOOTER")

clock = pygame.time.Clock()
FONT = pygame.font.SysFont("arial", 23, bold=True)
SMALL = pygame.font.SysFont("arial", 16, bold=True)
BIG = pygame.font.SysFont("arial", 38, bold=True)

BG = (5, 8, 30)
WHITE = (255, 255, 255)
GOLD = (255, 205, 40)
COLORS = [
    (255, 65, 75),
    (40, 150, 255),
    (40, 230, 120),
    (190, 75, 255),
    (255, 205, 35)
]

R = 17
DX = R * 2
DY = R * math.sqrt(3)
TOP = 100
COLS = 12
MAX_ROWS = 24
BOTTOM_LIMIT = HEIGHT - 125

# Grid: (row, col) -> color index
grid = {}
score = 0
level = 1
shots = 0
shots_without_match = 0

current = random.randrange(5)
next_color = random.randrange(5)

projectile = None
aim = (WIDTH / 2, HEIGHT / 2)
state = "menu"
particles = []
stars = [
    (random.randrange(WIDTH), random.randrange(HEIGHT),
     random.choice([1, 1, 2]))
    for _ in range(100)
]


def font_text(text, font, color, x, y, center=True):
    image = font.render(str(text), True, color)
    rect = image.get_rect()
    if center:
        rect.center = (int(x), int(y))
    else:
        rect.topleft = (int(x), int(y))
    screen.blit(image, rect)


def cell_pos(row, col):
    offset = R if row % 2 else 0
    return (
        12 + R + col * DX + offset,
        TOP + R + row * DY
    )


def neighbors(row, col):
    if row % 2 == 0:
        offsets = [
            (-1, -1), (-1, 0),
            (0, -1), (0, 1),
            (1, -1), (1, 0)
        ]
    else:
        offsets = [
            (-1, 0), (-1, 1),
            (0, -1), (0, 1),
            (1, 0), (1, 1)
        ]

    return [(row + dr, col + dc) for dr, dc in offsets]


def draw_bubble(x, y, color_id, radius=R):
    color = COLORS[color_id]

    pygame.draw.circle(screen, (15, 20, 45),
                       (int(x + 2), int(y + 3)), radius + 2)

    pygame.draw.circle(screen, color,
                       (int(x), int(y)), radius)

    pygame.draw.circle(
        screen,
        tuple(min(255, c + 45) for c in color),
        (int(x - radius * .28), int(y - radius * .30)),
        max(3, radius // 3)
    )

    pygame.draw.circle(
        screen, WHITE,
        (int(x), int(y)), radius, 1
    )


def create_level():
    global grid, shots, shots_without_match
    grid = {}
    shots = 0
    shots_without_match = 0

    rows = min(5 + level, 11)

    for row in range(rows):
        for col in range(COLS):
            # Leave some spaces to create a puzzle pattern.
            if random.random() < 0.13:
                continue

            # Golden snake-like winding path.
            if col == (row * 2 + 2) % COLS:
                color = 4
            else:
                color = random.randrange(5)

            grid[(row, col)] = color


def reset_game():
    global score, level, current, next_color
    global projectile, particles, state

    score = 0
    level = 1
    current = random.randrange(5)
    next_color = random.randrange(5)
    projectile = None
    particles = []

    create_level()
    state = "playing"


def flood_fill(start):
    if start not in grid:
        return []

    color = grid[start]
    queue = [start]
    visited = {start}

    while queue:
        cell = queue.pop(0)

        for nxt in neighbors(*cell):
            if nxt in grid and nxt not in visited:
                if grid[nxt] == color:
                    visited.add(nxt)
                    queue.append(nxt)

    return list(visited)


def floating_bubbles():
    attached = set()
    queue = [
        cell for cell in grid
        if cell[0] == 0
    ]

    attached.update(queue)

    while queue:
        cell = queue.pop(0)

        for nxt in neighbors(*cell):
            if nxt in grid and nxt not in attached:
                attached.add(nxt)
                queue.append(nxt)

    return [cell for cell in grid if cell not in attached]


def add_particles(x, y, color):
    for _ in range(12):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(40, 150)

        particles.append({
            "x": float(x),
            "y": float(y),
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
            "life": 0.6,
            "color": color
        })


def snap_bubble(x, y, color):
    global score, shots_without_match, state, current, next_color

    candidates = []

    for row in range(MAX_ROWS):
        for col in range(COLS):
            cell = (row, col)

            if cell not in grid:
                cx, cy = cell_pos(row, col)

                if cy < HEIGHT - 75:
                    distance = math.hypot(cx - x, cy - y)
                    candidates.append((distance, cell))

    if not candidates:
        return

    _, cell = min(candidates, key=lambda item: item[0])
    grid[cell] = color

    group = flood_fill(cell)
    matched = False

    if len(group) >= 3:
        matched = True

        for item in group:
            bx, by = cell_pos(*item)
            add_particles(bx, by, COLORS[grid[item]])
            del grid[item]

        score += len(group) * 10

        # Remove bubbles no longer connected to ceiling.
        dropped = floating_bubbles()

        for item in dropped:
            bx, by = cell_pos(*item)
            add_particles(bx, by, COLORS[grid[item]])
            del grid[item]

        score += len(dropped) * 20

    if matched:
        shots_without_match = 0
    else:
        shots_without_match += 1

    # Ceiling drops every six shots without a match.
    if shots_without_match >= 6:
        shift_ceiling()
        shots_without_match = 0

    # Check win.
    if not grid:
        state = "win"
        return

    # Check lose.
    if any(cell_pos(*c)[1] + R >= BOTTOM_LIMIT for c in grid):
        state = "gameover"
        return

    # Prepare next shot.
    current = next_color
    next_color = random.randrange(5)


def shift_ceiling():
    global grid, state

    new_grid = {}

    for (row, col), color in grid.items():
        new_row = row + 1

        if new_row >= MAX_ROWS:
            state = "gameover"
            return

        new_grid[(new_row, col)] = color

    grid = new_grid

    if any(cell_pos(*c)[1] + R >= BOTTOM_LIMIT for c in grid):
        state = "gameover"


def find_aim(point):
    x, y = point
    origin = (WIDTH / 2, HEIGHT - 75)

    dx = x - origin[0]
    dy = y - origin[1]

    angle = math.atan2(dy, dx)

    # Do not aim below the cannon.
    angle = max(-math.pi + .20, min(-.20, angle))

    return angle


def trajectory(angle):
    x = WIDTH / 2
    y = HEIGHT - 75

    vx = math.cos(angle)
    vy = math.sin(angle)

    points = []

    for _ in range(180):
        x += vx * 5
        y += vy * 5

        if x <= R or x >= WIDTH - R:
            vx *= -1

        points.append((int(x), int(y)))

        if y <= TOP:
            break

        for cell in grid:
            bx, by = cell_pos(*cell)

            if math.hypot(x - bx, y - by) <= R * 2:
                return points

    return points


def shoot(angle):
    global projectile, shots

    if projectile is not None:
        return

    projectile = {
        "x": WIDTH / 2,
        "y": HEIGHT - 75,
        "vx": math.cos(angle) * 520,
        "vy": math.sin(angle) * 520,
        "color": current
    }

    shots += 1


def update_projectile(dt):
    global projectile, state

    if projectile is None:
        return

    p = projectile

    p["x"] += p["vx"] * dt
    p["y"] += p["vy"] * dt

    if p["x"] <= R:
        p["x"] = R
        p["vx"] *= -1

    if p["x"] >= WIDTH - R:
        p["x"] = WIDTH - R
        p["vx"] *= -1

    collision = p["y"] <= TOP + R

    if not collision:
        for cell in grid:
            bx, by = cell_pos(*cell)

            if math.hypot(p["x"] - bx, p["y"] - by) <= R * 2:
                collision = True
                break

    if collision:
        snap_bubble(p["x"], p["y"], p["color"])
        projectile = None

    elif p["y"] >= HEIGHT:
        snap_bubble(p["x"], p["y"], p["color"])
        projectile = None


def draw_background():
    screen.fill(BG)

    for x, y, size in stars:
        pygame.draw.circle(
            screen,
            (90, 120, 180),
            (x, y),
            size
        )

    # Subtle cosmic glow.
    pygame.draw.circle(
        screen, (12, 17, 48),
        (WIDTH // 2, 250), 210
    )


def draw_grid():
    for cell, color in grid.items():
        x, y = cell_pos(*cell)
        draw_bubble(x, y, color)


def draw_particles(dt):
    for p in particles[:]:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["life"] -= dt

        if p["life"] <= 0:
            particles.remove(p)
        else:
            pygame.draw.circle(
                screen,
                p["color"],
                (int(p["x"]), int(p["y"])),
                max(1, int(4 * p["life"]))
            )


def draw_game():
    draw_background()

    font_text("COSMIC BUBBLE SHOOTER", SMALL,
              GOLD, WIDTH / 2, 25)

    font_text("SCORE: " + str(score), FONT,
              WHITE, 85, 60)

    font_text("LEVEL: " + str(level), FONT,
              WHITE, WIDTH - 90, 60)

    # Bottom danger line.
    pygame.draw.line(
        screen, (255, 70, 70),
        (0, BOTTOM_LIMIT),
        (WIDTH, BOTTOM_LIMIT), 2
    )

    draw_grid()

    # Aim trajectory.
    if projectile is None and state == "playing":
        points = trajectory(aim[1])

        for i, point in enumerate(points[::4]):
            pygame.draw.circle(
                screen, (180, 210, 255),
                point, 2
            )

    # Cannon.
    cx, cy = WIDTH / 2, HEIGHT - 75

    pygame.draw.circle(screen, (35, 50, 100),
                       (int(cx), int(cy)), 32)

    pygame.draw.circle(screen, GOLD,
                       (int(cx), int(cy)), 32, 3)

    draw_bubble(cx, cy, current, 19)

    # Next bubble preview.
    font_text("NEXT", SMALL, WHITE, WIDTH - 62, HEIGHT - 115)
    draw_bubble(WIDTH - 62, HEIGHT - 75, next_color, 15)

    if projectile:
        draw_bubble(
            projectile["x"],
            projectile["y"],
            projectile["color"]
        )

    draw_particles(clock.get_time() / 1000)

    pygame.draw.rect(
        screen, (40, 70, 120),
        (10, HEIGHT - 28, WIDTH - 20, 8),
        border_radius=4
    )


def button(rect, text, color):
    pygame.draw.rect(screen, color, rect, border_radius=15)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=15)
    font_text(text, FONT, WHITE,
              rect.centerx, rect.centery)


def draw_overlay(title, subtitle):
    draw_game()

    pygame.draw.rect(
        screen, (8, 12, 38),
        (25, HEIGHT / 2 - 110, WIDTH - 50, 220),
        border_radius=22
    )

    pygame.draw.rect(
        screen, GOLD,
        (25, HEIGHT / 2 - 110, WIDTH - 50, 220),
        2, border_radius=22
    )

    font_text(title, BIG, GOLD, WIDTH / 2, HEIGHT / 2 - 55)
    font_text(subtitle, SMALL, WHITE, WIDTH / 2, HEIGHT / 2)

    button(
        pygame.Rect(WIDTH / 2 - 105, HEIGHT / 2 + 35, 210, 55),
        "PLAY AGAIN",
        (25, 120, 90)
    )


def main():
    global state, aim, current, next_color, level

    running = True

    while running:
        dt = min(clock.tick(60) / 1000, 0.04)

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.VIDEORESIZE:
                # Keep the layout based on the initial canvas.
                screen = pygame.display.set_mode(
                    event.size, pygame.RESIZABLE
                )

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state == "playing":
                        state = "pause"
                    else:
                        running = False

                elif event.key == pygame.K_SPACE and state == "playing":
                    if projectile is None:
                        shoot(find_aim(aim))

            elif event.type == pygame.MOUSEMOTION:
                if state == "playing" and projectile is None:
                    aim = event.pos

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    pos = event.pos

                    if state == "menu":
                        reset_game()

                    elif state in ("win", "gameover"):
                        if HEIGHT / 2 + 10 < pos[1] < HEIGHT / 2 + 110:
                            if state == "win":
                                level += 1
                            reset_game()

                    elif state == "pause":
                        state = "playing"

                    elif state == "playing":
                        if pos[1] < HEIGHT - 145 and projectile is None:
                            aim = pos
                            shoot(find_aim(pos))

                        elif pos[1] >= HEIGHT - 145 and projectile is None:
                            # Swap current and next bubble.
                            current, next_color = next_color, current

        if state == "playing":
            update_projectile(dt)

        if state == "menu":
            draw_background()
            font_text("COSMIC", BIG, GOLD, WIDTH / 2, 260)
            font_text("BUBBLE SHOOTER", FONT, WHITE,
                      WIDTH / 2, 310)
            font_text("SPACE PUZZLE GAME", SMALL,
                      (100, 190, 255), WIDTH / 2, 355)

            button(
                pygame.Rect(WIDTH / 2 - 105, 440, 210, 65),
                "START GAME",
                (20, 130, 85)
            )

            font_text("TAP TO PLAY", SMALL, WHITE,
                      WIDTH / 2, 550)

        elif state == "playing":
            draw_game()

        elif state == "pause":
            draw_overlay("PAUSED", "TAP TO CONTINUE")

        elif state == "win":
            draw_overlay("LEVEL CLEAR!", "Great shooting!")

        elif state == "gameover":
            draw_overlay("GAME OVER", "Try again!")

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()

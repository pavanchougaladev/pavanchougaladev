#!/usr/bin/env python3
"""Generate a looping Mario-style GIF from a GitHub user's real contribution calendar.

GitHub Actions provides GITHUB_TOKEN and GITHUB_USERNAME. The local preview mode is
used only to create a clearly-labelled starter animation for the repository bundle.
"""
from __future__ import annotations

import json
import math
import os
import random
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

API_URL = "https://api.github.com/graphql"
OUTPUT = Path("assets/mario-contribution.gif")
WIDTH, HEIGHT = 1280, 430
FRAMES = 64
FRAME_DURATION_MS = 125
GRID_X, GRID_Y = 178, 205
CELL, GAP = 13, 4
STEP = CELL + GAP
GROUND_Y = 382

LEVEL_COLORS = {
    "NONE": "#203753",
    "FIRST_QUARTILE": "#176B4A",
    "SECOND_QUARTILE": "#159A62",
    "THIRD_QUARTILE": "#28C98B",
    "FOURTH_QUARTILE": "#B5F36D",
}

# Compact original pixel-art plumber sprite, drawn procedurally (no external assets).
SPRITE = [
    ".....RRRRRR......",
    "....RRRRRRRRRR...",
    "...RRRRRRRRRRRR..",
    "...DDDDSSSSS.....",
    "..DDS SSSSSSS....".replace(" ", ""),
    "..DSSSSSSSSSS....",
    "...DSSSDDDSS.....",
    "....DDDDDDDD.....",
    ".....BBBBBB......",
    "....BBBBYBBB.....",
    "...BBBBBBBBBB....",
    "..BBBBBBBBBBBB...",
    "..BBB..BBB.......",
    ".DDDD..DDDD......",
    ".DDDD..DDDD......",
]
SPRITE_COLORS = {
    "R": "#F02F45",  # cap and shirt
    "S": "#FFD0A6",  # face and hands
    "D": "#56352E",  # hair, moustache and shoes
    "B": "#2378E8",  # overalls
    "Y": "#FFE45C",  # buttons
}
SPRITE_SCALE = 4
SPRITE_W = max(map(len, SPRITE)) * SPRITE_SCALE
SPRITE_H = len(SPRITE) * SPRITE_SCALE


def fetch_contributions(username: str, token: str) -> tuple[list[list[dict[str, Any]]], int]:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionLevel
                contributionCount
                date
              }
            }
          }
        }
      }
    }
    """
    body = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "pavan-mario-contribution-game",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not retrieve the contribution calendar: {exc}") from exc

    if result.get("errors"):
        details = "; ".join(str(item.get("message", item)) for item in result["errors"])
        raise RuntimeError(f"GitHub GraphQL returned an error: {details}")

    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub could not find user @{username}.")

    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [week.get("contributionDays", []) for week in calendar.get("weeks", [])]
    if not weeks or any(len(week) != 7 for week in weeks):
        raise RuntimeError("GitHub returned an incomplete contribution calendar.")
    return weeks, int(calendar.get("totalContributions", 0))


def make_preview_calendar() -> tuple[list[list[dict[str, Any]]], int]:
    """Create a demo-only calendar for the bundled preview GIF."""
    rng = random.Random(20261231)
    weeks: list[list[dict[str, Any]]] = []
    total = 0
    for week_index in range(53):
        week = []
        for day_index in range(7):
            # Deterministic but varied patterns, explicitly labelled PREVIEW in the GIF.
            active = ((week_index * 3 + day_index * 5) % 11) < 5 or rng.random() < 0.16
            count = rng.randint(1, 13) if active else 0
            total += count
            level = "NONE" if count == 0 else (
                "FIRST_QUARTILE" if count <= 2 else
                "SECOND_QUARTILE" if count <= 5 else
                "THIRD_QUARTILE" if count <= 9 else "FOURTH_QUARTILE"
            )
            week.append({"contributionLevel": level, "contributionCount": count, "date": ""})
        weeks.append(week)
    return weeks, total


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in paths:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_cloud(draw: ImageDraw.ImageDraw, x: int, y: int, scale: int = 1) -> None:
    color = "#F4FBFF"
    draw.ellipse((x, y + 10 * scale, x + 42 * scale, y + 36 * scale), fill=color)
    draw.ellipse((x + 20 * scale, y, x + 65 * scale, y + 40 * scale), fill=color)
    draw.ellipse((x + 48 * scale, y + 12 * scale, x + 88 * scale, y + 39 * scale), fill=color)
    draw.rectangle((x + 18 * scale, y + 19 * scale, x + 68 * scale, y + 38 * scale), fill=color)


def draw_background(image: Image.Image, frame: int) -> None:
    draw = ImageDraw.Draw(image)
    # Bright blue gradient sky.
    for y in range(HEIGHT):
        t = y / HEIGHT
        rgb = (int(20 + 35 * t), int(105 + 95 * t), int(190 + 35 * t))
        draw.line((0, y, WIDTH, y), fill=rgb)

    # Small decorative stars stay clear of the headline.
    for x, y in [(55, 133), (520, 112), (870, 135), (1215, 105), (112, 177), (1015, 177)]:
        draw.ellipse((x, y, x + 4, y + 4), fill="#FFF3A6")

    clouds = [(80, 111), (420, 125), (790, 108), (1080, 128)]
    for index, (x, y) in enumerate(clouds):
        drift = int((frame * (0.38 + 0.08 * index)) % 42)
        draw_cloud(draw, x + drift, y, 1)

    # Distant hills.
    draw.ellipse((-120, 316, 280, 438), fill="#258B70")
    draw.ellipse((160, 326, 550, 444), fill="#2D9C68")
    draw.ellipse((470, 310, 850, 445), fill="#24896B")
    draw.ellipse((760, 322, 1160, 444), fill="#2B9B68")
    draw.ellipse((1020, 312, 1390, 445), fill="#238568")

    # Ground platform.
    draw.rectangle((0, GROUND_Y, WIDTH, HEIGHT), fill="#A94F3C")
    draw.rectangle((0, GROUND_Y, WIDTH, GROUND_Y + 10), fill="#74E05A")
    draw.rectangle((0, GROUND_Y + 10, WIDTH, GROUND_Y + 15), fill="#34894B")
    for x in range(0, WIDTH, 34):
        draw.rectangle((x + 4, GROUND_Y + 31, x + 18, GROUND_Y + 39), fill="#D47A4A")


def week_peak_row(week: list[dict[str, Any]]) -> int:
    active_rows = [row for row, day in enumerate(week) if day.get("contributionLevel") != "NONE"]
    return min(active_rows) if active_rows else 6


def draw_calendar(draw: ImageDraw.ImageDraw, weeks: list[list[dict[str, Any]]]) -> list[int]:
    grid_width = len(weeks) * STEP - GAP
    grid_height = 7 * STEP - GAP
    panel = (GRID_X - 18, GRID_Y - 34, GRID_X + grid_width + 18, GRID_Y + grid_height + 17)
    draw.rounded_rectangle(panel, radius=18, fill="#102D4C", outline="#70C9E8", width=2)

    labels_font = font(12, True)
    month_positions = [(0, "JAN"), (13, "APR"), (26, "JUL"), (39, "OCT")]
    for week_index, label in month_positions:
        if week_index < len(weeks):
            draw.text((GRID_X + week_index * STEP, GRID_Y - 25), label, font=labels_font, fill="#EAF8FF")

    peaks: list[int] = []
    for col, week in enumerate(weeks):
        peak = week_peak_row(week)
        peaks.append(peak)
        for row in range(7):
            day = week[row]
            level = day.get("contributionLevel", "NONE")
            color = LEVEL_COLORS.get(level, LEVEL_COLORS["NONE"])
            x = GRID_X + col * STEP
            y = GRID_Y + row * STEP
            # Contribution cells are drawn as game blocks.
            draw.rounded_rectangle((x, y, x + CELL, y + CELL), radius=3, fill=color)
            if level != "NONE":
                draw.rounded_rectangle((x + 2, y + 2, x + CELL - 2, y + 4), radius=1, fill="#FFFFFF")
    return peaks


def draw_coins(draw: ImageDraw.ImageDraw, weeks: list[list[dict[str, Any]]], progress: float, frame: int) -> None:
    total_weeks = max(1, len(weeks) - 1)
    for col, week in enumerate(weeks):
        row_candidates = [r for r, day in enumerate(week) if day.get("contributionLevel") == "FOURTH_QUARTILE"]
        if not row_candidates or col / total_weeks <= progress + 0.015:
            continue
        row = row_candidates[0]
        cx = GRID_X + col * STEP + CELL // 2
        cy = GRID_Y + row * STEP - 12
        pulse = 2 + abs((frame % 12) - 6) // 2
        draw.ellipse((cx - pulse, cy - 8, cx + pulse, cy + 8), fill="#FFD83D", outline="#B86A16", width=2)
        draw.line((cx, cy - 5, cx, cy + 5), fill="#FFF7B8", width=2)


def draw_mario(draw: ImageDraw.ImageDraw, x: int, y: int, frame: int) -> None:
    # Alternate two foot positions to create a running cycle.
    sprite = list(SPRITE)
    if frame % 8 in (2, 3, 6, 7):
        sprite[-2] = ".DDDD....DDDD...."
        sprite[-1] = ".DDDD....DDDD...."
    for row_index, row in enumerate(sprite):
        for col_index, pixel in enumerate(row):
            if pixel in SPRITE_COLORS:
                left = x + col_index * SPRITE_SCALE
                top = y + row_index * SPRITE_SCALE
                draw.rectangle(
                    (left, top, left + SPRITE_SCALE - 1, top + SPRITE_SCALE - 1),
                    fill=SPRITE_COLORS[pixel],
                )


def draw_pipe_and_castle(draw: ImageDraw.ImageDraw) -> None:
    # Green start pipe.
    draw.rectangle((30, GROUND_Y - 63, 80, GROUND_Y), fill="#16B95A", outline="#075D37", width=4)
    draw.rectangle((23, GROUND_Y - 68, 87, GROUND_Y - 52), fill="#46ED79", outline="#075D37", width=4)
    draw.rectangle((43, GROUND_Y - 46, 55, GROUND_Y - 5), fill="#0B8C43")

    # Finish flag.
    flag_x = 1161
    draw.rectangle((flag_x, 275, flag_x + 6, GROUND_Y), fill="#F7FBFF", outline="#21354B", width=1)
    draw.ellipse((flag_x - 7, 265, flag_x + 17, 289), fill="#FFE05C", outline="#9C5D14", width=2)
    draw.polygon([(flag_x + 5, 283), (flag_x - 36, 298), (flag_x + 5, 313)], fill="#FF4A70", outline="#8E2441")

    # Castle.
    x = 1190
    draw.rectangle((x, GROUND_Y - 63, 1270, GROUND_Y), fill="#F8A95E", outline="#703F3B", width=4)
    for offset in (0, 25, 50):
        draw.polygon([(x + offset - 4, GROUND_Y - 63), (x + offset + 10, GROUND_Y - 85), (x + offset + 24, GROUND_Y - 63)], fill="#F25F71", outline="#703F3B")
    draw.rectangle((x + 31, GROUND_Y - 34, x + 51, GROUND_Y), fill="#633C45")
    draw.rectangle((x + 9, GROUND_Y - 48, x + 22, GROUND_Y - 34), fill="#A8EBFF", outline="#633C45", width=2)
    draw.rectangle((x + 58, GROUND_Y - 48, x + 71, GROUND_Y - 34), fill="#A8EBFF", outline="#633C45", width=2)


def render_frame(
    frame: int,
    weeks: list[list[dict[str, Any]]],
    username: str,
    total_contributions: int,
    preview: bool = False,
) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#167FC2")
    draw_background(image, frame)
    draw = ImageDraw.Draw(image)

    title = font(25, True)
    subtitle = font(13, True)
    small = font(12, True)
    large = font(18, True)

    draw.text((GRID_X - 12, 25), f"{username.upper()}  |  MARIO CONTRIBUTION WORLD", font=title, fill="#FFFFFF", stroke_width=1, stroke_fill="#173D61")
    draw.text((GRID_X - 10, 66), "YOUR CONTRIBUTIONS TURN INTO A PLATFORM ADVENTURE", font=subtitle, fill="#E2F8FF")

    # Stats capsule.
    stats_text = f"{total_contributions:,} CONTRIBUTIONS"
    stats_box = (950, 23, 1242, 59)
    draw.rounded_rectangle(stats_box, radius=16, fill="#172F54", outline="#8DE7FF", width=2)
    draw.text((970, 33), stats_text, font=small, fill="#FFE77A")

    if preview:
        draw.rounded_rectangle((1020, 68, 1238, 96), radius=12, fill="#7B2E4D", outline="#FFC0D2", width=1)
        draw.text((1041, 75), "DEMO PREVIEW", font=small, fill="#FFFFFF")

    peaks = draw_calendar(draw, weeks)
    progress = frame / (FRAMES - 1)
    draw_coins(draw, weeks, progress, frame)

    # Decorative question blocks above the calendar.
    for index, x in enumerate((330, 610, 890)):
        bob = int(2 * math.sin((frame + index * 7) * math.pi / 16))
        y = 149 + bob
        draw.rectangle((x, y, x + 25, y + 25), fill="#F6B93B", outline="#985C20", width=3)
        draw.text((x + 8, y + 1), "?", font=font(19, True), fill="#FFFFFF", stroke_width=1, stroke_fill="#A85B18")

    # Mario follows the uppermost active contribution cell of each week.
    player_start = GRID_X - 63
    player_finish = GRID_X + (len(weeks) - 1) * STEP + 18
    player_x = int(player_start + progress * (player_finish - player_start))
    position = progress * max(1, len(weeks) - 1)
    left_week = min(int(position), len(peaks) - 1)
    right_week = min(left_week + 1, len(peaks) - 1)
    fraction = position - left_week
    left_y = GRID_Y + peaks[left_week] * STEP - SPRITE_H - 7
    right_y = GRID_Y + peaks[right_week] * STEP - SPRITE_H - 7
    route_y = left_y + (right_y - left_y) * fraction
    rise_jump = 17 * math.sin(math.pi * fraction) if right_y < left_y else 0
    bounce = abs((frame % 8) - 4) * 1.3
    player_y = int(route_y - rise_jump - bounce)
    draw_mario(draw, player_x, player_y, frame)

    draw_pipe_and_castle(draw)

    # Legend.
    draw.text((GRID_X, 355), "LESS", font=small, fill="#E4F7FF")
    legend_x = GRID_X + 47
    for index, color in enumerate(LEVEL_COLORS.values()):
        draw.rounded_rectangle((legend_x + index * 22, 355, legend_x + 16 + index * 22, 370), radius=3, fill=color)
    draw.text((legend_x + 125, 355), "MORE ACTIVITY", font=small, fill="#E4F7FF")

    if frame >= FRAMES - 8:
        draw.rounded_rectangle((505, 105, 785, 143), radius=15, fill="#17355C", outline="#FFE77A", width=2)
        draw.text((548, 113), "LEVEL COMPLETE!  +1 XP", font=large, fill="#FFE77A")

    return image


def save_gif(
    weeks: list[list[dict[str, Any]]],
    username: str,
    total_contributions: int,
    preview: bool = False,
) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frames = [
        render_frame(i, weeks, username, total_contributions, preview=preview)
        for i in range(FRAMES)
    ]
    palette_frames = [frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=256) for frame in frames]
    palette_frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=palette_frames[1:],
        duration=FRAME_DURATION_MS,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"Created {OUTPUT} ({len(frames)} frames, {len(weeks)} calendar weeks).")


def main() -> None:
    username = os.environ.get("GITHUB_USERNAME", "pavanchougaladev").strip()
    preview = os.environ.get("MARIO_DEMO_PREVIEW", "").lower() in {"1", "true", "yes"}
    if preview:
        weeks, total = make_preview_calendar()
        save_gif(weeks, username, total, preview=True)
        return

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        raise SystemExit("GITHUB_TOKEN is missing. Run this script through the included GitHub Actions workflow.")
    weeks, total = fetch_contributions(username, token)
    save_gif(weeks, username, total, preview=False)


if __name__ == "__main__":
    main()

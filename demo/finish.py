# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Captions a take: uv run demo/finish.py <take.mp4> <font folder> <output, without a suffix>

Writes an MP4 and a GIF. A new take needs its own times in SCENES.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CRUST, TEXT, MUTED, MAUVE, GREEN = "#181926", "#cad3f5", "#a5adcb", "#c6a0f6", "#a6da95"
WIDTH, HEIGHT, STRIP = 1600, 900, 90
CARD_SECONDS = 3.5

# When each caption starts, the keys it shows, and its text.
SCENES = [
    (0.0, "", "One command: a git worktree in its own tmux session"),
    (3.9, "", "Start Claude Code in it, as you always would"),
    (9.2, "prefix b", "The sidebar shows every agent's state, live"),
    (14.4, "", "One has a question, one is done, and the cards say why"),
    (18.2, "", "Sidebar closed? The status bar tells you instead"),
    (25.9, "prefix w", "Jump straight to the agent that needs you"),
    (30.9, "", "Answer, and Claude gets back to work"),
    (39.0, "prefix t", "Your tools in a popup, like lazygit"),
    (45.7, "", "Codex and Pi work too, side by side"),
]


def main() -> None:
    take, fonts, output = sys.argv[1], Path(sys.argv[2]), sys.argv[3]

    def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(fonts / f"FiraCodeNerdFont-{weight}.ttf", size)

    def strip(keys: str, text: str) -> Image.Image:
        image = Image.new("RGB", (WIDTH, STRIP), CRUST)
        draw = ImageDraw.Draw(image)
        words, cap = font("Medium", 32), font("Bold", 28)
        cap_width = draw.textlength(keys, cap) + 32 if keys else 0
        gap = 24 if keys else 0
        x = (WIDTH - cap_width - gap - draw.textlength(text, words)) / 2
        if keys:
            draw.rounded_rectangle((x, 20, x + cap_width, STRIP - 20), 10, fill=MAUVE)
            draw.text((x + cap_width / 2, STRIP / 2), keys, CRUST, cap, anchor="mm")
        draw.text((x + cap_width + gap, STRIP / 2), text, TEXT, words, anchor="lm")
        return image

    def card() -> Image.Image:
        image = Image.new("RGB", (WIDTH, HEIGHT + STRIP), CRUST)
        draw = ImageDraw.Draw(image)
        for y, text, colour, face in (
            (370, "tmuxkit", MAUVE, font("Bold", 120)),
            (490, "tmux for git worktrees and coding agents", MUTED, font("Regular", 36)),
            (620, "brew install wmxscott/tap/tmuxkit", GREEN, font("Medium", 40)),
        ):
            draw.text((WIDTH / 2, y), text, colour, face, anchor="mm")
        return image

    with tempfile.TemporaryDirectory() as folder:
        inputs, filters = ["-i", take], [f"[0]fps=30,pad={WIDTH}:{HEIGHT + STRIP}[v0]"]
        for number, (start, keys, text) in enumerate(SCENES, 1):
            path = f"{folder}/{number}.png"
            strip(keys, text).save(path)
            inputs += ["-i", path]
            filters.append(
                f"[v{number - 1}][{number}]overlay=0:{HEIGHT}:enable='gte(t,{start})'[v{number}]"
            )
        last = len(SCENES)
        card().save(f"{folder}/card.png")
        inputs += ["-loop", "1", "-framerate", "30", "-t", str(CARD_SECONDS)]
        inputs += ["-i", f"{folder}/card.png"]
        filters.append(f"[v{last}]setsar=1,format=yuv420p[main]")
        filters.append(f"[{last + 1}]setsar=1,format=yuv420p[card]")
        filters.append("[main][card]concat=n=2:v=1[out]")
        ffmpeg = ["ffmpeg", "-y", "-loglevel", "error"]
        encode = ["-map", "[out]", "-c:v", "libx264", "-crf", "20", "-movflags", "+faststart"]
        subprocess.run(
            [*ffmpeg, *inputs, "-filter_complex", ";".join(filters), *encode, f"{output}.mp4"],
            check=True,
        )
    shrink = (
        "fps=10,scale=1200:-1:flags=lanczos,split[a][b];"
        "[a]palettegen=max_colors=128:stats_mode=diff[p];"
        "[b][p]paletteuse=dither=none:diff_mode=rectangle"
    )
    subprocess.run([*ffmpeg, "-i", f"{output}.mp4", "-vf", shrink, f"{output}.gif"], check=True)


main()

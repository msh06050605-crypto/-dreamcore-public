"""Generate a dreamy starry night video from a still image."""
import random
import math
import subprocess
import tempfile
import os
from pathlib import Path
from PIL import Image, ImageDraw

# Settings
FPS = 30
DURATION = 8  # seconds
TOTAL_FRAMES = FPS * DURATION
OUTPUT_SIZE = (1920, 1080)

# Star settings
NUM_TWINKLE_STARS = 40
SHOOTING_STAR_CHANCE = 0.02  # per frame

# Sky region (only add stars in window/sky area)
# Based on image: sky is visible through window, upper portion
SKY_REGION = (380, 50, 1150, 480)  # (x1, y1, x2, y2) in 1536x1024 coords


def is_dark_pixel(img, x, y, threshold=60):
    """Check if pixel is dark enough to place a star."""
    try:
        r, g, b = img.getpixel((x, y))[:3]
        return max(r, g, b) < threshold
    except:
        return False


class TwinkleStar:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.base_brightness = random.randint(120, 255)
        self.speed = random.uniform(0.05, 0.15)
        self.phase = random.uniform(0, 2 * math.pi)
        self.size = random.choice([1, 1, 1, 2])

    def get_brightness(self, frame):
        val = math.sin(frame * self.speed + self.phase)
        brightness = int(self.base_brightness * (0.3 + 0.7 * (val * 0.5 + 0.5)))
        return max(0, min(255, brightness))


class ShootingStar:
    def __init__(self, sx, sy):
        self.sx = sx
        self.sy = sy
        angle = random.uniform(math.pi * 0.6, math.pi * 0.85)
        speed = random.uniform(8, 15)
        self.dx = math.cos(angle) * speed
        self.dy = math.sin(angle) * speed
        self.life = random.randint(10, 20)
        self.age = 0
        self.tail_len = random.randint(15, 30)

    def alive(self):
        return self.age < self.life

    def update(self):
        self.age += 1

    def draw(self, draw_ctx):
        progress = self.age / self.life
        alpha = int(255 * (1 - progress))
        cx = self.sx + self.dx * self.age
        cy = self.sy + self.dy * self.age
        tx = cx - self.dx * self.tail_len / 5
        ty = cy - self.dy * self.tail_len / 5
        draw_ctx.line([(tx, ty), (cx, cy)], fill=(255, 255, 255, alpha), width=1)


def main():
    img_path = Path(__file__).parent.parent / "workspace" / "video_clips" / "어두운 방에서 본 고요한 밤 거리.png"
    out_path = Path(__file__).parent.parent / "workspace" / "video_clips" / "dreamcore_clip_03.mp4"

    print("Loading image...")
    base_img = Image.open(img_path).convert("RGBA")
    base_img = base_img.resize(OUTPUT_SIZE, Image.LANCZOS)

    # Scale sky region to output size
    sx = OUTPUT_SIZE[0] / 1536
    sy = OUTPUT_SIZE[1] / 1024
    sky = (int(SKY_REGION[0]*sx), int(SKY_REGION[1]*sy),
           int(SKY_REGION[2]*sx), int(SKY_REGION[3]*sy))

    # Place twinkle stars in dark sky areas
    print("Placing stars...")
    stars = []
    attempts = 0
    while len(stars) < NUM_TWINKLE_STARS and attempts < 5000:
        x = random.randint(sky[0], sky[2])
        y = random.randint(sky[1], sky[3])
        if is_dark_pixel(base_img, x, y):
            stars.append(TwinkleStar(x, y))
        attempts += 1

    print(f"Placed {len(stars)} twinkling stars")

    shooting_stars = []

    # Generate frames
    tmp_dir = tempfile.mkdtemp()
    print(f"Generating {TOTAL_FRAMES} frames...")

    for f in range(TOTAL_FRAMES):
        frame = base_img.copy()
        overlay = Image.new("RGBA", OUTPUT_SIZE, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Draw twinkling stars
        for star in stars:
            b = star.get_brightness(f)
            color = (b, b, int(b * 0.95), b)
            if star.size == 1:
                draw.point((star.x, star.y), fill=color)
            else:
                draw.ellipse(
                    (star.x-1, star.y-1, star.x+1, star.y+1),
                    fill=color
                )

        # Spawn shooting stars
        if random.random() < SHOOTING_STAR_CHANCE:
            sx_pos = random.randint(sky[0], sky[2])
            sy_pos = random.randint(sky[1], int(sky[1] + (sky[3]-sky[1])*0.5))
            shooting_stars.append(ShootingStar(sx_pos, sy_pos))

        # Update and draw shooting stars
        for ss in shooting_stars[:]:
            ss.draw(draw)
            ss.update()
            if not ss.alive():
                shooting_stars.remove(ss)

        frame = Image.alpha_composite(frame, overlay)
        frame_rgb = frame.convert("RGB")
        frame_rgb.save(os.path.join(tmp_dir, f"frame_{f:04d}.png"))

        if (f + 1) % 30 == 0:
            print(f"  Frame {f+1}/{TOTAL_FRAMES}")

    # Encode with FFmpeg
    print("Encoding video...")
    subprocess.run([
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", os.path.join(tmp_dir, "frame_%04d.png"),
        "-c:v", "libx264", "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(out_path)
    ], check=True)

    # Cleanup temp frames
    for file in Path(tmp_dir).glob("*.png"):
        file.unlink()
    os.rmdir(tmp_dir)

    print(f"\nDone! Output: {out_path}")


if __name__ == "__main__":
    main()

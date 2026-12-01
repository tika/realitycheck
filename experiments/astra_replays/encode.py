"""Encode the Astra trial's saved 10 Hz camera frames with matched physics telemetry."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for name in ("/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def selection_crop(filename, pixels):
    """Magnify the model's chosen point and two axis endpoints on the original RGB."""
    center, first, second = [tuple(pixels[i:i + 2]) for i in (0, 2, 4)]
    with Image.open(filename) as frame:
        left = max(0, min(frame.width - 96, int(center[0]) - 48))
        top = max(0, min(frame.height - 54, int(center[1]) - 27))
        crop = frame.crop((left, top, left + 96, top + 54)).resize(
            (480, 270), Image.Resampling.NEAREST)
    def display(point):
        return ((point[0] - left + 0.5) * 5, (point[1] - top + 0.5) * 5)
    draw = ImageDraw.Draw(crop)
    draw.line((display(first), display(second)), fill="#ffcf5b", width=2)
    x, y = display(center)
    draw.ellipse((x - 9, y - 9, x + 9, y + 9), outline="#5ffff0", width=3)
    return crop


def encode(run, destination, label, rgb=None, pixels=None):
    report = json.loads((run / "result.json").read_text())
    trace = json.loads((run / "trace.json").read_text())
    count = (report["frames"] + 1) // 2
    size = (1440, 678)
    seconds = report["physics_dt"]
    out = destination.with_suffix(".tmp.mp4")
    command = [shutil.which("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1440x678",
               "-framerate", "10", "-i", "-", "-an", "-c:v", "libx264", "-preset",
               "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    header, normal, small = font(28), font(22), font(16)
    selected = selection_crop(rgb, pixels) if rgb else None
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for index in range(count):
            row = trace[(2 * index + 1) * 10 - 1]
            elapsed = row[0] - trace[0][0] + seconds
            img = Image.new("RGB", size, "#161e22")
            draw = ImageDraw.Draw(img)
            draw.text((18, 13), label, font=header, fill="white")
            for camera, title, xy, dims in [
                ("close", "Gripper detail", (0, 57), (960, 540)),
                ("orbit", "Workcell", (960, 57), (480, 270)),
                ("wrist", "Wrist camera", (960, 327), (480, 270)),
            ]:
                if selected is not None and camera == "orbit" and elapsed <= 3:
                    img.paste(selected, xy)
                    title = "Astra's grasp point and axis   /   right camera, 5×"
                else:
                    with Image.open(run / camera / f"{index:04}.jpg") as frame:
                        img.paste(frame.resize(dims, Image.Resampling.LANCZOS), xy)
                x, y = xy
                draw.rectangle((x, y, x + draw.textlength(title, font=small) + 20, y + 26), fill="#161e22")
                draw.text((x + 10, y + 4), title, font=small, fill="white")
            draw.text((18, 610), f"{elapsed:05.2f} s     {row[1].upper()}", font=normal, fill="white")
            draw.text((300, 610), f"Screw clearance   {row[2]*1000:.1f} mm", font=normal, fill="white")
            draw.text((720, 610), f"Pads touching   {row[3]}/2", font=normal, fill="white")
            draw.text((1020, 610), f"Continuous hold   {row[4]*seconds:.2f} s", font=normal, fill="white")
            draw.text((18, 646), "Pass condition    Both pads touching while the screw clears the table by 20 mm for 2 continuous seconds", font=small, fill="#cfdee1")
            process.stdin.write(img.tobytes())
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("Replay encoding failed")
    out.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("label")
    parser.add_argument("--rgb", type=Path)
    parser.add_argument("--pixels", nargs=6, type=float)
    args = parser.parse_args()
    if bool(args.rgb) != bool(args.pixels):
        parser.error("--rgb and --pixels must be supplied together")
    encode(args.run, args.output, args.label, args.rgb, args.pixels)

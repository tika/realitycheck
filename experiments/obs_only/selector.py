"""Qwen selects lettered crops from the entrant's right camera and goal frame."""

import base64
import hashlib
import io
import random
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from backends import backend
from proposals import candidates


def bgr(encoded):
    return cv2.imdecode(
        np.frombuffer(base64.b64decode(encoded), np.uint8), cv2.IMREAD_COLOR
    )


class Selector:
    def __init__(self):
        self.reader = backend()

    def choose(self, obs, parts):
        im = bgr(obs["images"]["right"])
        goal = bgr(obs["goal"]["right"])
        props = candidates(im, goal)
        random.Random(hashlib.sha256(im.tobytes()).hexdigest()).shuffle(props)
        if not props:
            return {}
        if len(props) == 1 and len(parts) == 1:
            return {parts[0]: props[0]}
        props = props[:16]
        cols = min(4, len(props))
        board = Image.new(
            "RGB", (160 * cols, 170 * ((len(props) + cols - 1) // cols)), "#263030"
        )
        src = Image.fromarray(im[:, :, ::-1])
        pen = ImageDraw.Draw(board)
        for i, item in enumerate(props):
            x, y, w, h = item["box"]
            side = max(w, h) * 1.45 + 10
            cx = x + w / 2
            cy = y + h / 2
            box = tuple(
                round(k)
                for k in (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
            )
            u = 160 * (i % cols) + 6
            v = 170 * (i // cols)
            board.paste(
                src.crop(box).resize((142, 142), Image.Resampling.BICUBIC), (u, v + 25)
            )
            pen.text(
                (u, v), chr(65 + i), font=ImageFont.load_default(size=22), fill="white"
            )
        buf = io.BytesIO()
        board.save(buf, "JPEG", quality=95)
        buf.seek(0)
        board = Image.open(buf).convert("RGB")
        names = {
            "small_bolt": "the smaller, slimmer of the two loose bolts, on its shaft",
            "nut": "the large loose hexagonal nut",
            "bolt": "the loose metal bolt shaft",
            "washer": "the loose circular washer",
        }
        picks = {}
        for part in parts:
            letters = ", ".join(chr(65 + i) for i in range(len(props)))
            prompt = f"These lettered crops show objects on a robot's table. Which crop shows {names[part]}? A bolt has a head and shaft, a nut has a thick hexagonal body with a hole, and a washer is a thin ring. Choose from {letters}. Answer with only the letter."
            picks[part] = props[self.reader.index(prompt, board, len(props))]
        return picks

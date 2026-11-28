"""Render a scored trajectory at real-time speed with the selected pixels and engine outcomes."""
import argparse
import json
from pathlib import Path
import subprocess

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from observe import ROOT, TabletopEnv

def font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf","DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path,size)
        except OSError:
            pass
    return ImageFont.load_default()

def render(folder):
    result=json.loads((folder/"result.json").read_text())
    task,seed=result["task"],result["seed"]
    env=TabletopEnv(task)
    env.render=False
    env.reset(seed)
    qpos=np.load(folder/"trajectory.npz")["qpos"]
    timeline=json.loads((folder/"timeline.json").read_text())
    title = "Bolt or washer to tray" if task=="bolt_to_tray" else "Bolt and nut to fixture"
    if result["mode"] == "noise":
        title = "Noise / Dust  ·  " + title
    picks=result["pixels"]
    shot=Image.open(ROOT/"starts"/f"{task}-{seed}-right.jpg").convert("RGB")
    if picks:
        draw=ImageDraw.Draw(shot)
        for pick in picks.values():
            assert pick["camera"]=="right"
            x,y=pick["uv"]
            draw.ellipse((x-8,y-8,x+8,y+8),outline="#ffcc4d",width=2)
    target=folder/"replay.mp4"
    temporary=folder/"replay.tmp.mp4"
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size","960x340",
         "-framerate","5","-i","-","-c:v","libx264","-preset","fast","-crf","21","-pix_fmt","yuv420p",
         "-movflags","+faststart",str(temporary)]
    a,b=font(20),font(16)
    try:
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            indices=list(range(0,len(qpos),4))
            if indices[-1]!=len(qpos)-1:
                indices.append(len(qpos)-1)
            for i in indices:
                env.data.qpos[:]=qpos[i]
                mujoco.mj_forward(env.model,env.data)
                front=Image.fromarray(env._grab(env.data,"right",(640,360))).resize((480,270))
                side=shot.resize((480,270)) if i<40 and picks else Image.fromarray(env._grab(env.data,"wrist",(640,360))).resize((480,270))
                img=Image.new("RGB",(960,340),"#152023")
                img.paste(front,(0,34)); img.paste(side,(480,34))
                draw=ImageDraw.Draw(img)
                draw.text((10,4),f"{title}   /   seed {seed}",font=a,fill="white")
                mode=result.get("selector", "Astra") + " selections" if i<40 and picks else "Wrist camera"
                draw.text((490,6),mode,font=b,fill="white")
                phase,goals,score=timeline[i-1] if i else ("start",0,0)
                if isinstance(phase,int):
                    phase=["approach","descend","close","lift","transfer","lower","release","retreat"][phase]
                status="complete" if i==len(qpos)-1 and result["success"] else "time limit" if i==len(qpos)-1 else str(phase).replace("_"," ")
                draw.text((10,311),f"{i/20:05.2f} s     {status}",font=b,fill="white")
                draw.text((490,311),f"Seated goals   {goals}/{len(result['goals'])}     Score   {score:.2f}",font=b,fill="white")
                enc.stdin.write(img.tobytes())
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("FFmpeg failed")
        temporary.replace(target)
    finally:
        env.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("folder",type=Path,nargs="+")
    for folder in p.parse_args().folder:
        render(folder)

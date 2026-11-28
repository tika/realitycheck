import time, glob, json, numpy as np, torch
from PIL import Image, ImageDraw
from transformers import Sam3Processor, Sam3Model
t0=time.time()
proc=Sam3Processor.from_pretrained("/w/sam3"); model=Sam3Model.from_pretrained("/w/sam3").eval()
print(f"load {time.time()-t0:.1f}s", flush=True)
PROMPTS=["bolt","hex nut","washer"]
COL={"bolt":(255,0,0),"hex nut":(0,255,0),"washer":(255,255,0)}
res={}
for f in sorted(glob.glob("/f/s*_*.png")):
    img=Image.open(f).convert("RGB"); out_img=img.copy(); dr=ImageDraw.Draw(out_img); res[f]={}
    for p in PROMPTS:
        t=time.time()
        inp=proc(images=img, text=p, return_tensors="pt")
        with torch.no_grad(): out=model(**inp)
        r=proc.post_process_instance_segmentation(out, threshold=0.4, mask_threshold=0.5, target_sizes=inp.get("original_sizes").tolist())[0]
        boxes=r["boxes"].tolist(); scores=r["scores"].tolist()
        res[f][p]=[(round(s,2),[round(v) for v in b]) for s,b in zip(scores,boxes)]
        m=r["masks"]
        if len(m):
            over=np.array(out_img); mm=m.any(0).numpy()
            over[mm]=(0.5*over[mm]+0.5*np.array(COL[p])).astype(np.uint8); out_img=Image.fromarray(over); dr=ImageDraw.Draw(out_img)
        for s,b in zip(scores,boxes): dr.rectangle(b,outline=COL[p]); dr.text((b[0],b[1]-10),f"{p} {s:.2f}",fill=COL[p])
        print(f.split('/')[-1], p, f"{time.time()-t:.1f}s", res[f][p], flush=True)
    out_img.save(f.replace(".png","_sam3.jpg").replace("/f/","/f/out_"))
json.dump(res,open("/f/sam3_results.json","w"))

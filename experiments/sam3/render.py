import rollout, numpy as np, os, json
from PIL import Image
from fixture_expert import INIT, FixtureExpert
from rc_engine.schema import JointDelta
os.makedirs("/tmp/frames", exist_ok=True)
env=rollout.get_env("bolt_and_nut_to_fixture"); env.render=True
meta={}
for seed in (100,103,105):
    obs=env.reset(seed); x=FixtureExpert(env, INIT)
    for name,img in obs.images.items():
        Image.fromarray(img).save(f"/tmp/frames/s{seed}_{name}.png")
    meta[seed]={k:env.part_pose(k)[0].round(4).tolist() for k in ("small_bolt","large_bolt","nut")}
    print(seed, {k:v.shape for k,v in obs.images.items()})
json.dump(meta,open("/tmp/frames/meta.json","w"))
os._exit(0)

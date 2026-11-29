"""Read-only diagnostic for e11c on the 16 public fixture starts."""

import json
import os
import sys
from pathlib import Path

import modal

ENGINE_SRC = os.environ["RC_DIAG_ENGINE"] if modal.is_local() else "/engine"
POOL_SRC = os.environ["RC_DIAG_POOL"] if modal.is_local() else "/pool"
REPO_PF_SRC = os.environ["RC_DIAG_POLICY"] if modal.is_local() else "/repo_pf"
WEIGHTS_SRC = os.environ["RC_DIAG_WEIGHTS"] if modal.is_local() else "/weights"
PRACTICE_SRC = os.environ["RC_DIAG_PRACTICE"] if modal.is_local() else "/practice_pr20"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2")
    .pip_install("torch==2.14.1", "torchvision==0.29.1")
    .pip_install(
        "mujoco==4.0.1",
        "numpy==2.2.6",
        "pillow==13.0.0",
        "ultralytics==8.4.216",
        "opencv-python-headless==4.13.0.92",
        "scipy==1.18.1",
    )
    .env({
        "YOLO_OFFLINE": "1",
        "YOLO_CONFIG_DIR": "/tmp/ultralytics",
        "OMP_NUM_THREADS": "2",
        "RC_WEIGHTS_DIR": "/weights",
        "NVIDIA_DRIVER_CAPABILITIES": "all",
        "MUJOCO_GL": "egl",
    })
    .add_local_dir(f"{ENGINE_SRC}/rc_engine", "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(POOL_SRC, "/pool")
    .add_local_dir(f"{REPO_PF_SRC}/policy", "/repo_pf/policy", ignore=["__pycache__"])
    .add_local_dir(
        f"{REPO_PF_SRC}/rc_sdk/rc_sdk" if Path(f"{REPO_PF_SRC}/rc_sdk/rc_sdk").is_dir() else f"{REPO_PF_SRC}/rc_sdk",
        "/repo_pf/rc_sdk",
        ignore=["__pycache__"],
    )
    .add_local_dir(WEIGHTS_SRC, "/weights")
    .add_local_dir(PRACTICE_SRC, "/practice_pr20")
)

app = modal.App("jooncodex-e11c-held-diag", image=image)

@app.cls(gpu="A10G", cpu=4, memory=12288, timeout=360, max_containers=14, scaledown_window=20)
class Bench:

    @modal.enter()
    def load(self):
        sys.path[:0] = ["/repo_pf", "/engine"]
        import torch
        from policy.posefit_policy import PoseFitPolicy
        self.gpu = torch.cuda.get_device_name()
        self.policy = PoseFitPolicy()
        self.policy.load()

    @modal.method()
    def run(self, j):
        import time, math, numpy as np
        os.environ["RC_SAFETY_STOP"]="enforce"
        from collections import Counter
        from rc_engine.tasks import builtin_catalog
        from rc_engine.packs import load_packs
        from rc_engine.schema import encode_proprio, parse_action, _jpeg_b64

        prof, task = j["profile"], j["task"]
        practice = prof == "practice_pr20"
        catalog = builtin_catalog()
        load_packs("/practice_pr20" if practice else "/pool/"+prof, catalog)
        env = catalog.make(task)
        try:
            env.configure_episode("three_view", None, None)
            raw = env.reset(j["seed"], options={} if practice else {"profile":"eval"})
            env.render = False
            instr = env.spec.sentence()
            static = {"schema_version":3, "task_id":env.spec.policy_task_id(), "instruction":instr,
                      "goal":env.spec.episode_goal.jpeg(90), "episode_id":f"{task}-{prof}-{j['seed']}"}
            sizes = {c.name:(c.width,c.height) for c in env.spec.cameras}
            class Images(dict):
                def __missing__(self, name):
                    nonlocal render_sec
                    tr=time.perf_counter()
                    frame = env._grab(env.data, name, sizes[name])
                    self[name] = _jpeg_b64(frame,90)
                    render_sec+=time.perf_counter()-tr
                    return self[name]
            times=[]; stages=Counter(); trace=[]; calls=0; last_stage=None; last_sample=-30
            while True:
                render_sec=0.0
                t=time.perf_counter()
                response=self.policy.act({**static, "step":env.step_count, "proprio":encode_proprio(raw), "images":Images()})
                times.append(time.perf_counter()-t-render_sec)
                calls+=1
                ctrl=self.policy._ctrl
                stage=ctrl.stage if ctrl else "survey"
                if ctrl:
                    pe=self.policy._env
                    if not trace:
                        est,truth=pe.fixture_pose,env.fixture_pose
                        trace.append(dict(fixture_est=[est.x,est.y,est.yaw],fixture_true=[truth.x,truth.y,truth.yaw],
                             xy_mm=1000*math.hypot(est.x-truth.x,est.y-truth.y),
                             yaw_deg=math.degrees(math.atan2(math.sin(est.yaw-truth.yaw),math.cos(est.yaw-truth.yaw)))))
                    held=pe._held_part
                    if held and env.step_count-last_sample>=5:
                        last_sample=env.step_count
                        kind=pe._parts[held].part.part_id
                        names=[name for name,tp in env._parts.items() if tp.part.part_id==kind]
                        est=pe.part_pose(held)[0]
                        if len(names)==1:
                            truth=env.part_pose(names[0])[0]
                            # Use the same physical hand frame at the same observation instant.
                            # The policy can already have rolled its hand prediction ahead during a turn.
                            live_R=env.data.site_xmat[env.tip].reshape(3,3)
                            live_p=env.data.site_xpos[env.tip]
                            p_local, r_local=pe._held_local
                            aligned=live_p+live_R@p_local
                            local_truth=live_R.T@(truth-live_p)
                            err=(aligned-truth)*1000
                            tip=None
                            if kind.startswith("bolt"):
                                offset=pe._parts[held].part.tip_x
                                aligned_tip=aligned+live_R@r_local[:,0]*offset
                                tip=float(np.linalg.norm(aligned_tip-env.bolt_points(names[0])["tip"])*1000)
                            trace.append(dict(step=env.step_count,stage=stage,part=kind,delta_mm=err.tolist(),
                                         hand_truth_minus_est_mm=((local_truth-p_local)*1000).tolist(),
                                         z=float(truth[2]),grip=float(raw.gripper),xy_mm=float(np.linalg.norm(err[:2])),
                                         xyz_mm=float(np.linalg.norm(err)),tip_mm=tip))
                for action in parse_action(response):
                    result=env.step(action)
                    raw=result.obs
                    stages[stage]+=1
                    if result.done:break
                if result.done:break
            ev=env.last_eval
            return {**j,"slice_profile":prof,"backend":"egl","gpu":self.gpu,"steps":env.step_count,"success":bool(result.success),
                    "score":round(float(result.score),2),"trace":trace,"quality":result.quality,"protective_stop":env.protective_stop,
                    "safety_peaks":dict(env.safety_peaks),"over_real_arm_limit":["tcp_force_n"] if env.safety_peaks["tcp_force_n"]>150 else [],
                    "stages":dict(stages),"goals":ctrl.goals if ctrl else [], "failures":ctrl.failures if ctrl else [],
                    "retries":ctrl.retries if ctrl else 0, "goals_met":[bool(g.met) for g in ev.goals],
                    "instruction":instr,"max_act_s":max(times),"act_s":sum(times),"calls":calls}
        finally:
            env.close()

@app.local_entrypoint()
def main():
    root=Path(__file__).parent
    jobs=[dict(task="bolt_and_nut_to_fixture",seed=900+i,profile="practice_pr20" if i<8 else "eval") for i in range(16)]
    path=root/"aligned.jsonl"
    done={r["seed"] for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open("a",buffering=1) as f:
        for row in Bench().run.map([j for j in jobs if j["seed"] not in done],order_outputs=False,return_exceptions=True):
            if isinstance(row,BaseException):print("ERROR",repr(row),flush=True);continue
            f.write(json.dumps(row)+"\n");print("row",row["seed"],row["trace"][0],flush=True)

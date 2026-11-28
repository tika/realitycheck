from __future__ import annotations

import json
import math
from pathlib import Path

from modal_rc.common import PART_CLASSES, app
from modal_rc.datagen import generate_sim_shard, label_real_with_sam, write_data_yaml
from modal_rc.eval_harness import eval_policy_run
from modal_rc.train_yolo import train_yolo_seg


@app.local_entrypoint()
def pipeline_main(
    seeds: int = 120,
    shards: int = 8,
    extra_arm_poses: int = 1,
    epochs: int = 30,
    base_model: str = "yolo11s-seg.pt",
    run_sam_real: bool = False,
    run_eval: bool = True,
) -> None:
    per_shard = math.ceil(seeds / shards)
    args = [
        (i, i * per_shard, min(per_shard, max(0, seeds - i * per_shard)), 10, extra_arm_poses)
        for i in range(shards)
    ]
    args = [a for a in args if a[2] > 0]

    sam_call = label_real_with_sam.spawn(max_frames=60) if run_sam_real else None

    print(f"[pipeline] Launching {len(args)} parallel Modal L4 workers for {seeds} seeds x 4 scenes...")
    results = list(generate_sim_shard.starmap(args))
    total_train = sum(r["saved"]["train"] for r in results)
    total_val = sum(r["saved"]["val"] for r in results)
    totals = {c: sum(r["class_counts"][c] for r in results) for c in PART_CLASSES}
    yaml_path = write_data_yaml.remote()
    print(f"[pipeline] Sim datagen complete: train={total_train}, val={total_val}, yaml={yaml_path}")
    print("[pipeline] Instance counts:", json.dumps(totals))

    print(f"[pipeline] Starting YOLO-seg training ({base_model}, {epochs} epochs) on Modal L40S...")
    train_res = train_yolo_seg.remote(
        base_model=base_model,
        epochs=epochs,
        batch=32,
        run_name="rc_yolo11s_seg",
    )
    print("[pipeline] Training complete:", json.dumps(train_res, indent=2))

    if run_eval:
        weights_dir = str(Path(train_res["best_pt"]).parent)
        print(f"[pipeline] Evaluating VisionIKPolicy on held-out seeds 200-203 with {weights_dir}...")
        eval_res = eval_policy_run.remote(
            run_name="vision_ik_v1",
            entry_point="modal_rc.vision_ik_policy:VisionIKPolicy",
            weights_dir=weights_dir,
            tasks=["bolt_to_tray", "bolt_and_nut_to_fixture"],
            seeds=[200, 201, 202, 203],
            max_steps=1200,
            record_video=True,
        )
        print(f"\n=== EVAL {eval_res['run_name']} | success={eval_res['success_rate']} | mean={eval_res['mean_score']} ===")
        for r in eval_res["rows"]:
            print(
                f"  {r['task_id']:24s} s={r['seed']} | ok={str(r['success']):5s} | "
                f"score={r['score']:6.2f} | steps={r['steps']:4d} | act={r['act_s']:5.2f}s | "
                f"goals={r['goals_met']}/{r['goals_total']} | video={r['video']}"
            )

    if sam_call is not None:
        try:
            sam_res = sam_call.get(timeout=600)
            print("[pipeline] SAM2 real-frame labeling complete:", sam_res)
        except Exception as exc:
            print(f"[pipeline] SAM2 real-frame labeling note: {exc}")

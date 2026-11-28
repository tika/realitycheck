# Packaging policy.groot_v1 for a judged submission

Entry point: `policy.groot_v1.policy:GrootPolicyV1` (it imports `policy.rc_v1.kinematics` and
`policy.rc_v1.strategy` for the safety filter, so ship `policy/rc_v1/` alongside it).

Weights (public, ungated Hugging Face model repo, mounted at `/weights`):

```
groot_v1/
  GR00T-N1.7-3B/          copy of the volume's /base/GR00T-N1.7-3B (config, safetensors, experiment_cfg, LICENSE)
  cosmos_proc/            copy of /base/cosmos_proc (nvidia/Cosmos-Reason2-2B processor + tokenizer files)
  finetune.safetensors    trainable parameters (bf16) from /ckpt/<run>/step_<n>/
  groot_v1.json           statistics + metadata from the same checkpoint folder
  LICENSE                 NVIDIA Open Model License (the text in GR00T-N1.7-3B/LICENSE)
  NOTICE                  "Licensed by NVIDIA Corporation under the NVIDIA Open Model License"
```

Model card must say "Built on NVIDIA Cosmos" (licence clause 3.2) and carry the NOTICE line (3.1).
Size: about 6.5 GB base + 3.2 GB fine-tune, well under the 100 GiB cap.

Runtime (measured on Modal L40S inside the judged image, offline): load about 60 s; with EXEC=8
(one model call per 8 steps) a 1200-step episode spends about 25 s in act(), inside the 60 s budget.
Set RC_GROOT_EXEC=16 to halve the model calls if a slower GPU is ever used.

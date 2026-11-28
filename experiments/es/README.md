# Evolution-strategies feasibility rig

Tunes a parameterised scripted pick-and-place (`controller.py`) on `bolt_to_tray` directly against engine
points with OpenAI-style ES (`es.py`). The controller reads true part poses from the sim, so it is a
data-generation expert and a test bed, not a submittable policy.

The engine runs in-process with cameras off (`env.render = False`): about 890 steps/s per core on CPU.

```sh
cd ~/repos/reality-check-practice/engine && uv sync          # engine deps (mujoco, numpy)
sudo apt-get install -y libosmesa6                          # mujoco imports a GL backend even headless
cd ~/repos/realitycheck/experiments/es
PY=~/repos/reality-check-practice/engine/.venv/bin/python
$PY rollout.py 8                                            # hand-tuned controller on seeds 0-7
$PY es.py --gens 25 --pop 8 --seeds 12 --workers 8 --out runs/hand_init
$PY es.py --set lift=0.20 hover=0.05 --out runs/bad_init    # start from broken parameters
```

`RC_ENGINE_SRC` overrides the engine source path.

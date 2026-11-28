"""Expected vs actual judged score, using the pack's own scorer (engine/rc_engine/score.py, engine-v2)."""
import math

T = 1200
def done(steps, q=1.0): return 70 + q * (5 + 10 * math.log2(T / steps))
def part(k, prog, n): return 15 / 0.7 * (0.7 * k + 0.2 * sum(prog)) / n
def total(p1, p2, h): return (p1 + p2 + 1.5 * sum(h)) / 8

print("completed, Q=1:", {s: round(done(s), 2) for s in (136, 150, 170, 300, 600)})
print("fixture nut only (n=2):", round(part(1, [0], 2), 2), "to", round(part(1, [1], 2), 2))
print("fixture bolt nudged, nothing placed:", round(part(0, [0.5, 0], 2), 2))

# Run #84: natalie/policy-v1 @155205b. Pre-submit belief: held-out tray 75/100 success, ~104 pts per success,
# failures run to 1200 steps with ~0-2 partial pts. Fixture held still. Hidden: no strategy.
succ_pts, fail_pts, p = 104.75, 1.0, 0.75
exp_tray = p * succ_pts + (1 - p) * fail_pts
exp84 = total(exp_tray, 0, [0] * 4)
print(f"\n#84 expected tray {exp_tray:.2f}, total {exp84:.2f} | actual tray 104.75, total {total(104.75,0,[0]*4):.2f}")
print(f"   P(4/4 at p=0.75) = {p**4:.2f}  -> we were lucky by ~{total(104.75,0,[0]*4)-exp84:+.2f} total")

# Run at 16:48: merged 2fcc089. Belief: tray 15/19 held-out, fixture nut-only partial when it runs first.
p = 15 / 19
exp_tray = p * succ_pts + (1 - p) * fail_pts
exp_fix = 8.0
for H in (0, 4, 8):
    print(f"16:48 merged: tray {exp_tray:.1f}, fixture {exp_fix}, hidden avg {H} -> total {total(exp_tray, exp_fix, [H]*4):.2f}")

# What the top 3 need (~67): perfect public tasks + hidden avg H
for target in (67.0, 71.4):
    H = (8 * target - 2 * 104) / 6
    print(f"to reach {target}: with both public at ~104, hidden avg needs {H:.1f} (~{(H-3)/101*100:.0f}% of hidden reps completed)")

"""Run the right-camera keypoint model in its own Python environment."""

import argparse
import base64
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "perception"))
    import chooser
    import torch

    torch.set_num_threads(2)
    model = chooser.load(args.weights)
    for line in sys.stdin:
        jpeg = base64.b64decode(line)
        print(json.dumps(chooser.predict(model, jpeg)), flush=True)


if __name__ == "__main__":
    main()

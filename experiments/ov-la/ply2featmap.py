#!/usr/bin/env python3
"""Convert ASCII PLY of feature points to flat OV featmap format.

Output format (one feature per line):
  id x y z

Usage:
  ply2featmap.py <input.ply> <output.txt>
"""
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    ply, out = sys.argv[1], sys.argv[2]

    points = []
    with open(ply) as f:
        in_header = True
        for line in f:
            line = line.rstrip()
            if in_header:
                if line == "end_header":
                    in_header = False
                continue
            parts = line.split()
            if len(parts) < 3:
                continue
            x, y, z = float(parts[0]), float(parts[1]), float(parts[2])
            points.append((x, y, z))

    Path(out).write_text(
        "# id x y z\n"
        + "\n".join(f"{i} {x:.6f} {y:.6f} {z:.6f}" for i, (x, y, z) in enumerate(points))
        + "\n"
    )
    print(f"wrote {len(points)} features -> {out}")


if __name__ == "__main__":
    main()

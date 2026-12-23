"""Build a portable Python zipapp and print its SHA-256 checksum."""
import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from saaya import __version__
from saaya.installer import package_program

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", nargs="?", type=Path,
                    default=Path("dist") / f"saaya-{__version__}.pyz")
args = parser.parse_args()
try:
    digest = package_program(args.output, portable=True)
except (ValueError, OSError, subprocess.SubprocessError) as exc:
    parser.error(str(exc))
print(f"{digest}  {args.output}")

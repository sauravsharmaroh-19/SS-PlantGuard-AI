"""Download official PlantVillage color images with Git sparse checkout.
Run on a computer with Git and internet access, not on Render.
"""
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
from urllib.request import urlopen
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/spMohanty/PlantVillage-Dataset.git"
LEAF_MAP_URL = "https://huggingface.co/datasets/mohanty/PlantVillage/resolve/main/leaf_grouping/leaf-map.json"

def run(*args):
    print("+", *map(str, args), flush=True)
    subprocess.run([str(x) for x in args], check=True)

def download(destination, revision=None):
    destination = destination.resolve()
    if not shutil.which("git"):
        raise RuntimeError("Git is required. Install Git for Windows, then reopen PowerShell.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        run("git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", REPO, destination)
    else:
        if not (destination / ".git").exists():
            raise RuntimeError(f"Destination already exists and is not a Git repository: {destination}. Choose another path.")
        origin = subprocess.check_output(["git", "-C", str(destination), "remote", "get-url", "origin"], text=True).strip()
        if origin.lower().rstrip("/").removesuffix(".git") != REPO.lower().removesuffix(".git"):
            raise RuntimeError("Existing repository has a different origin. Choose another destination.")
    if revision:
        if not re.fullmatch(r"[a-fA-F0-9]{40}", revision):
            raise ValueError("Revision must be a full 40-character Git commit hash.")
        current = subprocess.check_output(["git", "-C", str(destination), "rev-parse", "HEAD"], text=True).strip()
        if current.lower() != revision.lower():
            run("git", "-C", destination, "fetch", "--depth", "1", "origin", revision)
            run("git", "-C", destination, "checkout", "--detach", revision)
    if sys.platform == "win32":
        run("git", "-C", destination, "config", "core.longpaths", "true")
    run("git", "-C", destination, "sparse-checkout", "set", "raw/color", "leaf_grouping")
    color = destination / "raw" / "color"
    if not color.is_dir():
        raise RuntimeError("Color image directory is missing after checkout.")
    map_path = destination / "leaf_grouping" / "leaf-map.json"
    if not map_path.is_file():
        print("Downloading official leaf grouping metadata...", flush=True)
        map_path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(LEAF_MAP_URL, timeout=120) as response:
            payload = response.read(64 * 1024 * 1024 + 1)
        if len(payload) > 64 * 1024 * 1024:
            raise RuntimeError("Leaf map response is unexpectedly large.")
        data = json.loads(payload)
        if not isinstance(data, dict) or not data:
            raise RuntimeError("Unexpected leaf map format.")
        with map_path.open("xb") as file:
            file.write(payload)
    revision = subprocess.check_output(["git", "-C", str(destination), "rev-parse", "HEAD"], text=True).strip()
    print(f"Dataset directory: {color}\nLeaf map: {map_path}\nGit revision: {revision}")
    print("Download stage complete. Run training/prepare_data.py next.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=ROOT / "datasets" / "PlantVillage-Dataset")
    parser.add_argument("--revision", help="Optional exact source commit to match an existing manifest.")
    args = parser.parse_args()
    try:
        download(args.destination, args.revision)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        sys.exit(1)

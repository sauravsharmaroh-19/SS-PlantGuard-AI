"""Validate/deduplicate PlantVillage color data and build reproducible group-aware splits.

No training, image deletion or upload. Outputs a portable CSV manifest, ordered
class IDs, class counts, rejected images and split-quality report.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json
import random
import sys
import warnings
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ("train", "val", "test")
RATIOS = (0.70, 0.15, 0.15)
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
Image.MAX_IMAGE_PIXELS = 20_000_000

@dataclass(frozen=True)
class Record:
    path: str
    label: str
    digest: str
    dhash: int
    leaf: str
    mapped: bool

class UnionFind:
    def __init__(self, size):
        self.parents = list(range(size))
    def find(self, x):
        while self.parents[x] != x:
            self.parents[x] = self.parents[self.parents[x]]
            x = self.parents[x]
        return x
    def merge(self, a, b):
        a,b = self.find(a),self.find(b)
        if a != b:
            self.parents[max(a,b)] = min(a,b)

def catalog_labels(path=ROOT / "data" / "classes.json"):
    items = json.loads(path.read_text(encoding="utf-8"))
    labels = sorted(row["id"] for row in items)
    if len(labels) != 38 or len(set(labels)) != 38:
        raise ValueError("Invalid 38-class catalog")
    return labels

def source_directory(path):
    path = path.resolve()
    if (path / "raw" / "color").is_dir():
        path = path / "raw" / "color"
    elif (path / "color").is_dir():
        path = path / "color"
    if not path.is_dir() or path.name.casefold() in {"grayscale","segmented"}:
        raise ValueError("Select the original RGB color folder containing 38 class directories.")
    return path

def leaf_group(path, label, lookup):
    # The published mapping uses the normalized filename segment following
    # the UUID separator. Prefer explicitly matched physical-leaf metadata.
    key = path.stem.rsplit("___", 1)[-1].casefold().replace("_final_masked", "").split("copy", 1)[0].strip()
    matches = lookup.get(key, [])
    if isinstance(matches, str):
        matches = [matches]
    if not isinstance(matches, list):
        matches = []
    matches = [str(x) for x in matches if x]
    if len(matches) == 1:
        return "map:" + matches[0], True
    narrowed = [x for x in matches if label.casefold() in x.casefold()]
    if len(narrowed) == 1:
        return "map:" + narrowed[0], True
    # Fallback groups do not prove physical identity. Scope by class.
    return "fallback:" + label + ":" + (key or path.stem.casefold()), False

def fingerprints(path):
    with warnings.catch_warnings():
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        with Image.open(path) as im:
            if im.format not in {"JPEG","PNG","WEBP"} or getattr(im,"n_frames",1) != 1:
                raise ValueError("unsupported image format or animation")
            im.verify()
        with Image.open(path) as im:
            if im.width * im.height > Image.MAX_IMAGE_PIXELS:
                raise ValueError("image too large")
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            if min(rgb.size) < 64:
                raise ValueError("image below 64 pixels")
            digest = sha256(f"{rgb.width}x{rgb.height}:".encode()+rgb.tobytes()).hexdigest()
            pixels = rgb.convert("L").resize((9,8),Image.Resampling.LANCZOS).tobytes()
            dhash = 0
            for y in range(8):
                for x in range(8):
                    dhash=(dhash<<1)|int(pixels[y*9+x]>pixels[y*9+x+1])
            return digest,dhash

def split_groups(groups, seed):
    """Assign whole groups per class, approximate 70/15/15 by image count."""
    if len(groups) < 3:
        raise ValueError("Fewer than 3 independent groups; cannot form all splits.")
    rng = random.Random(seed)
    candidates = sorted(groups, key=lambda group: group[0].path)
    rng.shuffle(candidates)
    candidates.sort(key=len,reverse=True)
    total = sum(map(len,candidates))
    targets = [max(total*r,1) for r in RATIOS]
    counts=[0,0,0]
    out={name:[] for name in SPLITS}
    for i,group in enumerate(candidates):
        empty=[j for j in range(3) if not out[SPLITS[j]]]
        choices=empty if len(candidates)-i==len(empty) else range(3)
        idx=min(choices,key=lambda j:(((counts[j]+len(group)-targets[j])**2-(counts[j]-targets[j])**2)/targets[j],j))
        out[SPLITS[idx]].append(group)
        counts[idx]+=len(group)
    return out

def prepare(source, output, labels, lookup, seed=42, near_hamming=1, map_source=None):
    if near_hamming not in (0,1):
        raise ValueError("Near-Hamming threshold must be 0 or 1.")
    if output.exists():
        raise ValueError(f"Output exists: {output}. Choose a new output directory to avoid overwriting a previous split.")
    folders={p.name:p for p in source.iterdir() if p.is_dir()}
    missing=set(labels)-set(folders)
    unexpected=set(folders)-set(labels)
    if missing or unexpected:
        raise ValueError(f"Class directories do not exactly match the catalog. Missing: {sorted(missing)}; unexpected: {sorted(unexpected)}")
    records=[]; rejected=[]; scanned=0
    for label in labels:
        n=len(records)
        for path in sorted(folders[label].iterdir()):
            if path.is_symlink() or not path.is_file() or path.suffix.casefold() not in EXTENSIONS:
                continue
            scanned+=1
            rel=path.relative_to(source).as_posix()
            try:
                digest, dhash=fingerprints(path)
                group, mapped=leaf_group(path,label,lookup)
                records.append(Record(rel,label,digest,dhash,group,mapped))
            except (OSError,ValueError,SyntaxError,Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
                rejected.append((rel,label,"invalid_image",str(exc)))
            if scanned%2500==0:
                print(f"Validated {scanned:,} files...",flush=True)
        print(f"{label}: {len(records)-n:,} readable",flush=True)
    if not records:
        raise ValueError("No readable images found")

    # Exact decoded-pixel duplicates are checked across all classes.
    digest_groups=defaultdict(list)
    for i,r in enumerate(records):
        digest_groups[r.digest].append(i)
    conflicting=set()
    for indices in digest_groups.values():
        if len({records[i].label for i in indices})>1:
            conflicting.update(indices)
    for i in sorted(conflicting):
        r=records[i]; rejected.append((r.path,r.label,"conflicting_exact_duplicate","same decoded image in multiple classes"))
    allowed=[i for i in range(len(records)) if i not in conflicting]
    uf=UnionFind(len(records))
    by_leaf={}; by_digest={}; by_hash={}
    for i in allowed:
        r=records[i]
        # Map IDs may cross class boundaries; if they do, exclude ambiguous group below.
        if r.leaf in by_leaf: uf.merge(i,by_leaf[r.leaf])
        else: by_leaf[r.leaf]=i
        if r.digest in by_digest: uf.merge(i,by_digest[r.digest])
        else: by_digest[r.digest]=i
        # Similar hashes are grouped within class, not discarded.
        # This is a conservative heuristic, not exhaustive near-duplicate recognition.
        neighbors=[r.dhash]
        if near_hamming==1: neighbors += [r.dhash^(1<<bit) for bit in range(64)]
        for h in neighbors:
            same=by_hash.get((r.label,h))
            if same is not None: uf.merge(i,same)
        by_hash[(r.label,r.dhash)]=i

    components=defaultdict(list)
    for i in allowed: components[uf.find(i)].append(i)
    groups=defaultdict(list)
    for indices in components.values():
        if len({records[i].label for i in indices})>1:
            for i in indices:
                r=records[i]; rejected.append((r.path,r.label,"ambiguous_group","leaf metadata connects different classes"))
            continue
        seen=set(); group=[]
        for i in sorted(indices,key=lambda x:records[x].path):
            r=records[i]
            if r.digest in seen:
                rejected.append((r.path,r.label,"duplicate","same decoded pixels; first file retained"))
            else:
                seen.add(r.digest); group.append(r)
        if group: groups[group[0].label].append(group)

    assignments=[]; class_counts=[]
    for label in labels:
        if len(groups[label])<3:
            raise ValueError(f"{label}: only {len(groups[label])} independent groups after cleaning. Need at least 3.")
        split=split_groups(groups[label],seed)
        counts={}
        for name, assigned in split.items():
            for group in assigned:
                group_id=sha256("\n".join(sorted(x.path for x in group)).encode()).hexdigest()[:24]
                assignments.extend((name,r,group_id) for r in group)
            counts[name]=sum(map(len,assigned))
        class_counts.append({"class_id":label,"groups":len(groups[label]),**counts,"total":sum(counts.values())})

    # Never publish a manifest if a known leaf, group or exact digest crosses splits.
    for attr in ("digest","leaf"):
        bucket={}
        for split,r,_ in assignments:
            value=getattr(r,attr)
            if bucket.setdefault(value,split)!=split:
                raise RuntimeError(f"Leakage detected: {attr} appears in multiple splits.")
    group_splits={}
    for split,r,group in assignments:
        if group_splits.setdefault(group,split)!=split:
            raise RuntimeError("Leakage detected: group appears in multiple splits.")
    split_counts=Counter(split for split,_,_ in assignments)
    report={
        "source":str(source),"seed":seed,"class_count":len(labels),"input_images":scanned,
        "readable_images":len(records),"retained_images":len(assignments),"rejected_images":len(rejected),
        "rejection_reasons":dict(Counter(row[2] for row in rejected)),
        "leaf_map_source":map_source,"mapped_retained":sum(r.mapped for _,r,_ in assignments),
        "fallback_retained":sum(not r.mapped for _,r,_ in assignments),
        "near_hash_hamming":near_hamming,"split_counts":{name:split_counts[name] for name in SPLITS},
        "actual_ratios":{name:round(split_counts[name]/len(assignments),5) for name in SPLITS},
        "target_ratios":dict(zip(SPLITS,RATIOS)),"known_group_leakage":False,
        "limitations":"Approximate grouped split; metadata may be incomplete and perceptual hash does not catch all related or near-duplicate photos. Dataset is not real-world validation.",
        "classes":class_counts,
    }
    output.parent.mkdir(parents=True,exist_ok=True)
    output.mkdir()
    with (output/"manifest.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.writer(f); writer.writerow(["split","path","class_id","class_index","group_id","leaf_id","sha256_pixels","dhash","leaf_map_match"])
        indices={label:i for i,label in enumerate(labels)}
        for split,r,group in sorted(assignments,key=lambda x:(x[0],x[1].label,x[1].path)):
            writer.writerow([split,r.path,r.label,indices[r.label],group,r.leaf,r.digest,f"{r.dhash:016x}",int(r.mapped)])
    with (output/"rejected.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.writer(f); writer.writerow(["path","class_id","reason","detail"]); writer.writerows(rejected)
    with (output/"class_counts.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["class_id","groups","train","val","test","total"]); writer.writeheader(); writer.writerows(class_counts)
    (output/"labels.json").write_text(json.dumps(labels,indent=2)+"\n",encoding="utf-8")
    (output/"dataset_report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("\nDataset preparation complete:",output,flush=True)
    print(json.dumps({k:report[k] for k in ("input_images","retained_images","rejected_images","mapped_retained","fallback_retained","split_counts","actual_ratios","known_group_leakage")},indent=2),flush=True)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT/"datasets"/"PlantVillage-Dataset")
    parser.add_argument("--output",type=Path,default=ROOT/"datasets"/"prepared")
    parser.add_argument("--leaf-map",type=Path)
    parser.add_argument("--allow-filename-groups",action="store_true",help="Allow preparation without official leaf metadata; grouping reliability is lower.")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--near-hamming",type=int,choices=[0,1],default=1)
    args=parser.parse_args()
    source=source_directory(args.source)
    leaf_map=args.leaf_map or source.parent.parent/"leaf_grouping"/"leaf-map.json"
    lookup={}
    if leaf_map.is_file():
        lookup=json.loads(leaf_map.read_text(encoding="utf-8"))
        if not isinstance(lookup,dict) or not lookup: raise ValueError("Leaf map is empty or invalid")
    elif not args.allow_filename_groups:
        raise ValueError("Official leaf map not found. Run download_dataset.py or pass --leaf-map. Use --allow-filename-groups only if you accept weaker grouping.")
    else:
        print("WARNING: no leaf map; using filename groups and image hashes only.",flush=True)
    return prepare(source,args.output.resolve(),catalog_labels(),lookup,args.seed,args.near_hamming,str(leaf_map) if lookup else None)

if __name__=="__main__":
    try: main()
    except (ValueError,OSError,RuntimeError) as exc:
        print(f"Preparation failed: {exc}",file=sys.stderr)
        sys.exit(1)

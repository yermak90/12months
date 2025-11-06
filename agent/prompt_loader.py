from pathlib import Path
import yaml
from typing import Dict, List

def load_domain_pack(name: str) -> Dict:
    root = Path(__file__).resolve().parents[1] / "domains" / name
    
    # Load domain.yaml
    with open(root / "domain.yaml", "r", encoding="utf-8") as f:
        meta = yaml.safe_load(f)
    
    # Load system prompt
    system = (root / "system.md").read_text(encoding="utf-8")
    
    # Load few-shot examples
    fewshots = []
    fs_dir = root / "fewshot"
    if fs_dir.exists():
        for p in sorted(fs_dir.glob("*.md")):
            fewshots.append(p.read_text(encoding="utf-8"))
    
    return {
        "root": root,
        "meta": meta,
        "system": system,
        "fewshots": fewshots
    }
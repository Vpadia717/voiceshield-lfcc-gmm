"""Read labeled ASVspoof LA protocols and validate split membership."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import hashlib
from itertools import combinations

SPLITS = ("train", "dev", "eval")

@dataclass(frozen=True)
class ProtocolRecord:
    split: str
    speaker_id: str
    utterance_id: str
    attack_id: str
    label: str
    audio_path: Path

class DatasetLoader:
    def __init__(self, config):
        self.cfg = config.dataset
        self.root = Path(self.cfg.root)

    def protocol_path(self, split):
        if split not in SPLITS:
            raise ValueError(f"Unknown split: {split}")
        return self.root / self.cfg.protocol_dir / getattr(self.cfg, split + "_protocol")

    def load_protocol(self, split):
        protocol = self.protocol_path(split)
        audio_dir = self.root / getattr(self.cfg, split + "_audio_dir")
        records, seen = [], set()
        with protocol.open(encoding="utf-8-sig") as stream:
            for line_no, line in enumerate(stream, 1):
                parts = line.split()
                if not parts or parts[0].startswith("#"):
                    continue
                if len(parts) != 5 or parts[4] not in {"bonafide", "spoof"}:
                    raise ValueError(f"{protocol}:{line_no}: expected five fields with bonafide/spoof label; obtain a labeled CM key")
                speaker, uid, _, attack, label = parts
                if Path(uid).name != uid or "/" in uid or "\\" in uid or uid in {".", ".."}:
                    raise ValueError(f"{protocol}:{line_no}: invalid utterance ID")
                if uid in seen:
                    raise ValueError(f"{protocol}:{line_no}: duplicate utterance {uid}")
                seen.add(uid)
                path = audio_dir / (uid + ".flac")
                if not path.is_file():
                    raise FileNotFoundError(f"{protocol}:{line_no}: missing audio {path}")
                records.append(ProtocolRecord(split, speaker, uid, attack, label, path))
        if not records:
            raise ValueError(f"Empty protocol: {protocol}")
        return records

    def validate(self):
        splits = {s: self.load_protocol(s) for s in SPLITS}
        speakers = {s: {r.speaker_id for r in rows} for s, rows in splits.items()}
        ids = {s: {r.utterance_id for r in rows} for s, rows in splits.items()}
        overlap = {}
        for a, b in combinations(SPLITS, 2):
            common = ids[a] & ids[b]
            if common:
                raise ValueError(f"Overlapping utterance IDs in {a}/{b}: {sorted(common)[:5]}")
            overlap[f"{a}_{b}"] = sorted(speakers[a] & speakers[b])
        stats = {}
        for split, rows in splits.items():
            stats[split] = {
                "rows": len(rows),
                "labels": dict(Counter(r.label for r in rows)),
                "attacks": dict(Counter(r.attack_id for r in rows)),
                "speakers": len(speakers[split]),
                "protocol_sha256": hashlib.sha256(self.protocol_path(split).read_bytes()).hexdigest(),
            }
        return splits, {"splits": stats, "speaker_overlap": overlap,
                        "speaker_overlap_review": "Official LA splits are expected to be speaker-disjoint; review any nonempty overlap."}

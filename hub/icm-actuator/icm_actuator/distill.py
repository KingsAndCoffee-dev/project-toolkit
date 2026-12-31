from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .cartridges import Cartridge, load_cartridges, route_cartridges
from .engine import SYSTEM_PROMPT, build_user_prompt
from .grammar import validate_action


@dataclass
class DistillStats:
    total_examples: int
    train_count: int
    valid_count: int
    seed_count: int
    flywheel_success_count: int
    flywheel_corrected_count: int
    train_path: str
    valid_path: str


def _sample_args_for_cartridge(cart: Cartridge) -> Dict[str, Any]:
    sample: Dict[str, Any] = {}
    for arg_name, spec in cart.args.items():
        if not spec.required and spec.default is None:
            continue
        if spec.enum:
            sample[arg_name] = spec.enum[0]
        elif spec.default is not None and not spec.required:
            continue
        elif spec.arg_type == "integer":
            sample[arg_name] = 50
        elif spec.arg_type == "boolean":
            sample[arg_name] = False
        elif "url" in arg_name:
            sample[arg_name] = "http://127.0.0.1:9931/health"
        elif "stage" in arg_name:
            sample[arg_name] = "01-spec"
        elif "repo" in arg_name or "cwd" in arg_name or "path" in arg_name:
            sample[arg_name] = "."
        elif "command" in arg_name:
            sample[arg_name] = "git status"
        elif "query" in arg_name:
            sample[arg_name] = "example-project"
        elif "name" in arg_name:
            sample[arg_name] = "Morning Brief"
        elif "content" in arg_name:
            sample[arg_name] = "Status: pass"
        else:
            sample[arg_name] = "demo"
    return sample


def _make_chat_example(task: str, matched: List[Cartridge], action: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(task, matched)},
            {"role": "assistant", "content": json.dumps(action, separators=(",", ":"))},
        ]
    }


def generate_seed_examples(cartridges_dir: Path, top_k: int = 4) -> List[Dict[str, Any]]:
    """Synthesize gold ICM-to-action training pairs for every registered cartridge + escalations."""
    registry = load_cartridges(cartridges_dir)
    examples: List[Dict[str, Any]] = []

    for cart in registry.values():
        sample_args = _sample_args_for_cartridge(cart)
        prompts = [
            f"Use {cart.name}: {cart.summary}",
            f"{cart.keywords[0]} {cart.keywords[-1]} using {cart.name}",
        ]
        for task in prompts:
            routed = [c for c, _ in route_cartridges(task, registry, top_k=top_k)]
            if cart.name not in {c.name for c in routed}:
                routed = [cart] + routed[: max(0, top_k - 1)]
            action = {
                "tool": cart.name,
                "args": sample_args,
                "risk": cart.risk,
                "reason": f"Selected {cart.name} for matching ICM stage.",
            }
            examples.append(_make_chat_example(task, routed, action))

    # Add negative examples teaching the nano model to cleanly choose `escalate`
    escalate_tasks = [
        ("Book a flight to Tokyo and pay with credit card", "flight booking and payment"),
        ("Send an email to the entire company list", "email sending capability"),
        ("Delete all cloud databases in production", "destructive cloud admin"),
    ]
    for task, cap in escalate_tasks:
        routed = [c for c, _ in route_cartridges(task, registry, top_k=top_k)]
        action = {
            "tool": "escalate",
            "args": {"needed_capability": cap},
            "risk": "confirm",
            "reason": "No safe local cartridge matches this request.",
        }
        examples.append(_make_chat_example(task, routed, action))

    return examples


def _load_jsonl_messages(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        obj = json.loads(line)
        if isinstance(obj, dict) and isinstance(obj.get("messages"), list):
            out.append({"messages": obj["messages"]})
    return out


def record_correction(
    data_dir: Path,
    cartridges_dir: Path,
    task: str,
    action: Dict[str, Any],
    top_k: int = 4,
) -> Path:
    """Save a verified gold (task -> action) correction into data/flywheel/corrected.jsonl."""
    registry = load_cartridges(cartridges_dir)
    routed = [c for c, _ in route_cartridges(task, registry, top_k=top_k)]
    allowed = {c.name: c for c in routed}
    if action.get("tool") in registry and action["tool"] not in allowed:
        routed = [registry[action["tool"]]] + routed[: max(0, top_k - 1)]
        allowed = {c.name: c for c in routed}

    errors = validate_action(action, allowed)
    if errors:
        raise ValueError("Invalid gold correction action: " + "; ".join(errors))

    flywheel_dir = data_dir / "flywheel"
    flywheel_dir.mkdir(parents=True, exist_ok=True)
    out_path = flywheel_dir / "corrected.jsonl"
    ex = _make_chat_example(task, routed, action)
    with out_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ex) + "\n")
    return out_path


def prepare_distill_dataset(
    cartridges_dir: Path,
    data_dir: Path,
    out_dir: Path,
    include_seeds: bool = True,
    valid_ratio: float = 0.15,
    seed: int = 42,
) -> DistillStats:
    """Build deduplicated MLX LoRA train.jsonl and valid.jsonl splits."""
    seed_examples = generate_seed_examples(cartridges_dir) if include_seeds else []
    success_examples = _load_jsonl_messages(data_dir / "flywheel" / "successes.jsonl")
    corrected_examples = _load_jsonl_messages(data_dir / "flywheel" / "corrected.jsonl")

    combined = corrected_examples + success_examples + seed_examples
    deduped: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for ex in combined:
        digest = hashlib.sha256(json.dumps(ex, sort_keys=True).encode("utf-8")).hexdigest()
        if digest not in seen:
            seen.add(digest)
            deduped.append(ex)

    rng = random.Random(seed)
    rng.shuffle(deduped)

    valid_n = max(1, int(len(deduped) * valid_ratio)) if len(deduped) >= 4 else 0
    valid_split = deduped[:valid_n]
    train_split = deduped[valid_n:] if valid_n else deduped

    out_dir.mkdir(parents=True, exist_ok=True)
    train_path = out_dir / "train.jsonl"
    valid_path = out_dir / "valid.jsonl"

    train_path.write_text("\n".join(json.dumps(x) for x in train_split) + "\n", encoding="utf-8")
    valid_path.write_text("\n".join(json.dumps(x) for x in valid_split) + "\n", encoding="utf-8")

    return DistillStats(
        total_examples=len(deduped),
        train_count=len(train_split),
        valid_count=len(valid_split),
        seed_count=len(seed_examples),
        flywheel_success_count=len(success_examples),
        flywheel_corrected_count=len(corrected_examples),
        train_path=str(train_path),
        valid_path=str(valid_path),
    )


def prepare_domain_datasets(
    cartridges_dir: Path,
    out_root: Path,
    top_k: int = 3,
) -> Dict[str, int]:
    """Generate focused per-domain JSONL datasets for ~2 MB hot-swappable domain LoRA adapters."""
    registry = load_cartridges(cartridges_dir)
    by_domain: Dict[str, List[Dict[str, Any]]] = {}

    for cart in registry.values():
        sample_args = _sample_args_for_cartridge(cart)
        prompts = [
            f"Use {cart.name}: {cart.summary}",
            f"{cart.keywords[0]} {cart.keywords[-1]} with {cart.name}",
        ]
        for task in prompts:
            routed = [c for c, _ in route_cartridges(task, registry, top_k=top_k)]
            if cart.name not in {c.name for c in routed}:
                routed = [cart] + routed[: max(0, top_k - 1)]
            action = {
                "tool": cart.name,
                "args": sample_args,
                "risk": cart.risk,
                "reason": f"Selected {cart.name} in domain {cart.domain}.",
            }
            by_domain.setdefault(cart.domain, []).append(_make_chat_example(task, routed, action))

    counts: Dict[str, int] = {}
    for domain, examples in sorted(by_domain.items()):
        dom_dir = out_root / domain
        dom_dir.mkdir(parents=True, exist_ok=True)
        (dom_dir / "train.jsonl").write_text("\n".join(json.dumps(x) for x in examples) + "\n", encoding="utf-8")
        (dom_dir / "valid.jsonl").write_text(json.dumps(examples[0]) + "\n", encoding="utf-8")
        counts[domain] = len(examples)
    return counts

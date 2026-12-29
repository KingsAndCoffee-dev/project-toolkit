from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cartridges import Cartridge
from .grammar import build_action_json_schema

SYSTEM_PROMPT = (
    "You are an ICM nano automation actuator. "
    "Output ONLY one JSON object matching the schema. "
    "Copy exact real file paths and values from TASK; never output placeholder words. "
    "If no tool fits, choose tool 'escalate'. Keep reason under 15 words."
)

_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_METAL_UNAVAILABLE = False
_PLACEHOLDER_VALS = {
    "",
    "path",
    "target_dir",
    "stage_dir",
    "repo_path",
    "demo",
    "icm_stage_dir",
    "string",
    "text",
    "value",
    "<real_path>",
    "<value>",
    "/target_dir:string",
    "file",
    "dir",
    "command",
    "url",
    "query",
}


@dataclass
class EngineResponse:
    action: Dict[str, Any]
    backend: str
    raw_text: str
    latency_ms: int = 0


def build_user_prompt(task: str, cartridges: List[Cartridge], include_done: bool = False) -> str:
    lines = ["TASK:", task.strip(), "", "TOOLS:"]
    for cart in cartridges:
        lines.append(cart.compact_spec())
    if include_done:
        lines.append("- done (risk=safe): Goal is complete and verified | args: summary=TEXT (req)")
    lines.append("- escalate (risk=confirm): Use only when no listed tool fits | args: needed_capability=TEXT (req)")
    return "\n".join(lines)


def _extract_json_object(text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"<think>.*?</think>", "", text.strip(), flags=re.DOTALL).strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        return json.loads(cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(cleaned[start : end + 1])
    raise ValueError(f"Could not locate JSON object in model output: {text[:200]!r}")


def has_placeholder_args(action: Dict[str, Any], cart: Optional[Cartridge]) -> bool:
    if cart is None or not isinstance(action.get("args"), dict):
        return False
    args = action["args"]
    for name, spec in cart.args.items():
        if spec.required and spec.arg_type == "string":
            val = str(args.get(name, "")).strip().lower()
            if val in _PLACEHOLDER_VALS or val.startswith("<") or ":string" in val:
                return True
    return False


def is_llama_server_alive(server_url: str, timeout: float = 0.5) -> bool:
    try:
        with _LOCAL_OPENER.open(server_url.rstrip("/") + "/health", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def llm_timeout() -> float:
    """Seconds to wait for a local model. A cold model on a slow GPU needs more than 30."""
    return float(os.environ.get("ICM_LLM_TIMEOUT") or 90)


def call_llama_server(
    task: str,
    cartridges: List[Cartridge],
    server_url: str = "http://127.0.0.1:9931",
    timeout: Optional[float] = None,
    include_done: bool = False,
) -> EngineResponse:
    t0 = time.monotonic()
    payload = {
        "model": "icm-nano",
        "temperature": 0.0,
        "max_tokens": 160,
        "cache_prompt": True,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(task, cartridges, include_done=include_done)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "icm_action",
                "strict": True,
                "schema": build_action_json_schema(cartridges, include_done=include_done),
            },
        },
    }
    req = urllib.request.Request(
        server_url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with _LOCAL_OPENER.open(req, timeout=timeout or llm_timeout()) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw = data["choices"][0]["message"]["content"]
    ms = int((time.monotonic() - t0) * 1000)
    return EngineResponse(action=_extract_json_object(raw), backend="llama-server", raw_text=raw, latency_ms=ms)


def _format_chatml_prompt(system_prompt: str, user_prompt: str) -> str:
    return (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )


def _run_llama_completion(resolved_bin: str, base_args: List[str], timeout: float) -> subprocess.CompletedProcess:
    global _METAL_UNAVAILABLE
    if _METAL_UNAVAILABLE:
        return subprocess.run([resolved_bin, "--device", "none"] + base_args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, check=False)
    proc = subprocess.run([resolved_bin] + base_args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        _METAL_UNAVAILABLE = True
        proc = subprocess.run([resolved_bin, "--device", "none"] + base_args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, check=False)
    return proc


def call_llama_cli(
    task: str,
    cartridges: List[Cartridge],
    model_path: Path,
    llama_bin: str = "llama-completion",
    lora_path: Optional[Path] = None,
    timeout: float = 60.0,
    include_done: bool = False,
) -> EngineResponse:
    t0 = time.monotonic()
    resolved_bin = shutil.which(llama_bin) or shutil.which("llama-cli") or llama_bin
    schema = build_action_json_schema(cartridges, include_done=include_done)
    full_prompt = _format_chatml_prompt(SYSTEM_PROMPT, build_user_prompt(task, cartridges, include_done=include_done))

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(schema, tf)
        schema_path = tf.name

    try:
        base_args = ["-m", str(model_path), "-no-cnv", "-p", full_prompt, "-jf", schema_path, "--no-display-prompt", "--temp", "0.0", "-c", "512", "-n", "160"]
        if lora_path and lora_path.exists():
            base_args.extend(["--lora", str(lora_path)])
        proc = _run_llama_completion(resolved_bin, base_args, timeout)
        if proc.returncode != 0:
            raise RuntimeError(f"llama-completion failed ({proc.returncode}): {proc.stderr[-300:]}")
        tag = f"llama-cli+lora({lora_path.stem})" if (lora_path and lora_path.exists()) else "llama-cli"
        return EngineResponse(action=_extract_json_object(proc.stdout), backend=tag, raw_text=proc.stdout, latency_ms=int((time.monotonic() - t0) * 1000))
    finally:
        try:
            os.unlink(schema_path)
        except OSError:
            pass


def _extract_path_hint(task: str, default: str = ".") -> str:
    quoted = re.search(r"['\"]([^'\"]+)['\"]", task)
    if quoted and any(ch in quoted.group(1) for ch in ("/", "\\", ".")):
        return quoted.group(1)
    win_match = re.search(r"[A-Za-z]:\\[^\s'\"]+", task)
    if win_match:
        return win_match.group(0)
    path_match = re.search(r"(?:~|\.|/)?[A-Za-z0-9_.\-/]+(?:/[A-Za-z0-9_.\-]+|\.[a-zA-Z0-9]{1,8})", task)
    return path_match.group(0) if path_match else default


def _heuristic_args(top: Cartridge, task: str) -> Optional[Dict[str, Any]]:
    lower = task.lower()
    ex = top.executor
    if ex == "file_list":
        return {"path": _extract_path_hint(task, ".")}
    if ex == "file_read":
        return {"path": _extract_path_hint(task, "README.md")}
    if ex == "file_write":
        m = re.search(r"(?:with content|saying|text)\s+['\"]([^'\"]+)['\"]", task, re.IGNORECASE)
        return {"path": _extract_path_hint(task, "output.txt"), "content": m.group(1) if m else task}
    if ex == "git":
        mode = next((m for m in ("diff", "log", "branch", "status") if m in lower), "status")
        return {"repo_path": _extract_path_hint(task, "."), "mode": mode}
    if ex == "shell":
        m = re.search(r"`([^`]+)`", task) or re.search(r"(?:run|exec|command)\s+(.+)$", task, re.IGNORECASE)
        return {"command": m.group(1).strip() if m else task.strip()}
    if ex == "http":
        m = re.search(r"https?://\S+", task)
        return {"url": m.group(0).rstrip(".,)"), "method": "POST" if "post" in lower else "GET"} if m else None
    if ex == "macos_open":
        return {"target": _extract_path_hint(task, ".")}
    if ex == "macos_shortcut":
        m = re.search(r"['\"]([^'\"]+)['\"]", task)
        return {"name": m.group(1) if m else task.strip()}
    if ex == "icm_check":
        return {"stage_dir": _extract_path_hint(task, "."), "status": "fail" if "fail" in lower else "pass", "summary": "Stage check recorded."}
    if ex == "template_cmd":
        return _heuristic_template_args(top, task, lower)
    return None


def _heuristic_template_args(top: Cartridge, task: str, lower: str) -> Dict[str, Any]:
    args: Dict[str, Any] = {}
    for arg_name, spec in top.args.items():
        if not spec.required:
            continue
        if spec.enum:
            args[arg_name] = next((e for e in spec.enum if e.lower() in lower), spec.enum[0])
        elif any(tok in arg_name for tok in ("path", "dir", "cwd", "project")):
            args[arg_name] = _extract_path_hint(task, ".")
        else:
            q = re.search(r"['\"]([^'\"]+)['\"]", task)
            args[arg_name] = q.group(1) if q else re.sub(r"^\s*research\s*:\s*", "", task, flags=re.I).strip()
    return args


def call_heuristic(task: str, cartridges: List[Cartridge]) -> EngineResponse:
    if not cartridges:
        action = {"tool": "escalate", "args": {"needed_capability": "No matching cartridge"}, "risk": "confirm", "reason": "No cartridge matched."}
        return EngineResponse(action=action, backend="heuristic", raw_text=json.dumps(action), latency_ms=0)
    next_match = re.search(r"^NEXT:\s*(.+)$", task, re.MULTILINE)
    focus = next_match.group(1).strip() if next_match else task
    top = cartridges[0]
    args = _heuristic_args(top, focus)
    if args is None:
        action = {"tool": "escalate", "args": {"needed_capability": f"Missing args for {top.name}"}, "risk": "confirm", "reason": "Cannot extract required args."}
        return EngineResponse(action=action, backend="heuristic", raw_text=json.dumps(action), latency_ms=0)
    action = {"tool": top.name, "args": args, "risk": top.risk, "reason": f"Matched {top.name} via Tier 0."}
    return EngineResponse(action=action, backend="heuristic", raw_text=json.dumps(action), latency_ms=0)


def _call_l2_fallback(
    task: str,
    cartridges: List[Cartridge],
    fallback_model_path: Any,
    l1_ms: int,
    prefix: str,
    include_done: bool = False,
) -> EngineResponse:
    if isinstance(fallback_model_path, str) and fallback_model_path.startswith("http"):
        l2 = call_llama_server(task, cartridges, server_url=fallback_model_path, include_done=include_done)
        l2.backend = f"cascade:{prefix}-server"
        l2.latency_ms += l1_ms
        return l2
    if isinstance(fallback_model_path, Path) and fallback_model_path.exists():
        l2 = call_llama_cli(task, cartridges, model_path=fallback_model_path, include_done=include_done)
        l2.backend = f"cascade:{prefix}({fallback_model_path.stem})"
        l2.latency_ms += l1_ms
        return l2
    raise RuntimeError("No valid L2 fallback configured")


def _infer_cascade(
    task: str,
    cartridges: List[Cartridge],
    model_path: Optional[Path],
    fallback_model_path: Any,
    lora_path: Optional[Path],
    server_url: str,
    include_done: bool = False,
) -> EngineResponse:
    top_cart = cartridges[0] if cartridges else None
    top_name = top_cart.name if top_cart else ""
    has_l2 = (isinstance(fallback_model_path, str) and fallback_model_path.startswith("http")) or (
        isinstance(fallback_model_path, Path) and fallback_model_path.exists()
    )

    use_srv = bool(server_url and is_llama_server_alive(server_url, timeout=0.15))
    if not use_srv and not (model_path and model_path.exists()):
        return call_heuristic(task, cartridges)

    try:
        l1 = (
            call_llama_server(task, cartridges, server_url=server_url, include_done=include_done)
            if use_srv
            else call_llama_cli(task, cartridges, model_path=model_path, lora_path=lora_path, include_done=include_done)
        )
        picked = l1.action.get("tool", "")
        bad_placeholder = has_placeholder_args(l1.action, top_cart)
        if (picked == top_name or (include_done and picked == "done")) and not bad_placeholder:
            l1.backend = "cascade:L1-server" if use_srv else f"cascade:L1({model_path.stem})"
            return l1
        if has_l2:
            tag = "L2-placeholder-fix" if bad_placeholder else "L2"
            return _call_l2_fallback(task, cartridges, fallback_model_path, l1.latency_ms, tag, include_done=include_done)
        l1.backend = "cascade:L1-server" if use_srv else f"cascade:L1({model_path.stem})"
        return l1
    except Exception:
        if has_l2:
            return _call_l2_fallback(task, cartridges, fallback_model_path, 0, "L2-rescue", include_done=include_done)
        raise


def infer_action(
    task: str,
    cartridges: List[Cartridge],
    backend: str = "auto",
    model_path: Optional[Path] = None,
    fallback_model_path: Any = None,
    lora_path: Optional[Path] = None,
    server_url: str = "http://127.0.0.1:9931",
    include_done: bool = False,
) -> EngineResponse:
    if backend == "heuristic":
        return call_heuristic(task, cartridges)
    if backend == "llama-server":
        return call_llama_server(task, cartridges, server_url=server_url, include_done=include_done)
    if backend == "llama-cli":
        if not model_path or not model_path.exists():
            raise FileNotFoundError(f"GGUF model not found: {model_path}")
        return call_llama_cli(task, cartridges, model_path=model_path, lora_path=lora_path, include_done=include_done)
    if backend == "cascade":
        return _infer_cascade(task, cartridges, model_path, fallback_model_path, lora_path, server_url, include_done=include_done)

    if is_llama_server_alive(server_url):
        return call_llama_server(task, cartridges, server_url=server_url, include_done=include_done)
    if model_path and model_path.exists() and (shutil.which("llama-completion") or shutil.which("llama-cli")):
        return call_llama_cli(task, cartridges, model_path=model_path, lora_path=lora_path, include_done=include_done)
    return call_heuristic(task, cartridges)

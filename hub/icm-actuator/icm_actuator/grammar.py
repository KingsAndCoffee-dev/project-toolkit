from __future__ import annotations

from typing import Any, Dict, List

from .cartridges import Cartridge


def _terminal_branch(tool_name: str, arg_name: str, risk_val: str) -> Dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["tool", "args", "risk", "reason"],
        "properties": {
            "tool": {"const": tool_name},
            "args": {
                "type": "object",
                "additionalProperties": False,
                "properties": {arg_name: {"type": "string", "minLength": 1, "maxLength": 120}},
                "required": [arg_name],
            },
            "risk": {"const": risk_val},
            "reason": {"type": "string", "minLength": 1, "maxLength": 120},
        },
    }


def build_action_json_schema(cartridges: List[Cartridge], include_done: bool = False) -> Dict[str, Any]:
    """Compile a strict per-request JSON Schema locking output to ONLY matched cartridges + escalate."""
    branches: List[Dict[str, Any]] = []
    for cart in cartridges:
        arg_props: Dict[str, Any] = {}
        arg_required: List[str] = []
        for arg_name, spec in cart.args.items():
            prop: Dict[str, Any] = {"type": spec.arg_type}
            if spec.enum:
                prop["enum"] = list(spec.enum)
            arg_props[arg_name] = prop
            if spec.required:
                arg_required.append(arg_name)
        branches.append({
            "type": "object",
            "additionalProperties": False,
            "required": ["tool", "args", "risk", "reason"],
            "properties": {
                "tool": {"const": cart.name},
                "args": {"type": "object", "additionalProperties": False, "properties": arg_props, "required": arg_required},
                "risk": {"type": "string", "enum": ["safe", "confirm"]},
                "reason": {"type": "string", "minLength": 1, "maxLength": 120},
            },
        })
    if include_done:
        branches.append(_terminal_branch("done", "summary", "safe"))
    branches.append(_terminal_branch("escalate", "needed_capability", "confirm"))
    return {"title": "ICMConstrainedAction", "oneOf": branches}


def build_action_gbnf(cartridges: List[Cartridge], include_done: bool = False) -> str:
    """Compile a compact GBNF grammar constraining tool names and top-level JSON structure."""
    tool_alts = [f'"\\"{c.name}\\""' for c in cartridges]
    if include_done:
        tool_alts.append('"\\"done\\""')
    tool_alts.append('"\\"escalate\\""')
    tool_rule = " | ".join(tool_alts)
    return "\n".join(
        [
            'root ::= "{" ws "\\"tool\\"" ws ":" ws tool-name "," ws "\\"args\\"" ws ":" ws json-obj "," ws "\\"risk\\"" ws ":" ws risk-val "," ws "\\"reason\\"" ws ":" ws json-str ws "}"',
            f"tool-name ::= {tool_rule}",
            'risk-val ::= "\\"safe\\"" | "\\"confirm\\""',
            'json-obj ::= "{" ws (pair ("," ws pair)*)? ws "}"',
            'pair ::= json-str ws ":" ws json-val',
            'json-val ::= json-str | json-int | json-bool',
            'json-str ::= "\\"" ([^"\\\\\\r\\n] | "\\\\" ["\\\\/bfnrt])* "\\""',
            'json-int ::= "-"? [0-9]+',
            'json-bool ::= "true" | "false"',
            'ws ::= [ \\t\\n]*',
        ]
    )


def validate_action(action: Dict[str, Any], allowed_cartridges: Dict[str, Cartridge]) -> List[str]:
    """Deterministic Python validation of a decoded nano-LLM action."""
    errors: List[str] = []
    if not isinstance(action, dict):
        return ["Action must be a JSON object"]

    for key in ("tool", "args", "risk", "reason"):
        if key not in action:
            errors.append(f"Missing required field: {key}")
    if errors:
        return errors

    tool = action["tool"]
    args = action["args"]
    if not isinstance(args, dict):
        errors.append("Field 'args' must be an object")
        return errors
    if action["risk"] not in ("safe", "confirm"):
        errors.append(f"Invalid risk value: {action['risk']!r}")
    if not isinstance(action["reason"], str) or not action["reason"].strip():
        errors.append("Field 'reason' must be a non-empty string")

    if tool == "escalate":
        if not isinstance(args.get("needed_capability"), str) or not args["needed_capability"].strip():
            errors.append("escalate requires non-empty string arg 'needed_capability'")
        return errors

    if tool == "done":
        if not isinstance(args.get("summary"), str) or not args["summary"].strip():
            errors.append("done requires non-empty string arg 'summary'")
        return errors

    if tool not in allowed_cartridges:
        errors.append(f"Tool {tool!r} is not in the allowed routed cartridges")
        return errors

    cart = allowed_cartridges[tool]
    for arg_name in args:
        if arg_name not in cart.args:
            errors.append(f"Unknown arg {arg_name!r} for tool {tool!r}")

    for arg_name, spec in cart.args.items():
        if spec.required and arg_name not in args:
            errors.append(f"Missing required arg {arg_name!r} for tool {tool!r}")
            continue
        if arg_name not in args:
            continue
        val = args[arg_name]
        if spec.arg_type == "string" and not isinstance(val, str):
            errors.append(f"Arg {arg_name!r} must be string")
        elif spec.arg_type == "integer" and (isinstance(val, bool) or not isinstance(val, int)):
            errors.append(f"Arg {arg_name!r} must be integer")
        elif spec.arg_type == "boolean" and not isinstance(val, bool):
            errors.append(f"Arg {arg_name!r} must be boolean")
        if spec.enum and val not in spec.enum:
            errors.append(f"Arg {arg_name!r} must be one of {spec.enum}")

    return errors

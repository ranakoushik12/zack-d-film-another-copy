"""Configuration and pure-Python YAML fallback loader."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - tested via fallback path
    yaml = None


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "":
        return ""
    if (val.startswith('"') and val.endswith('"')) or (
        val.startswith("'") and val.endswith("'")
    ):
        return val[1:-1]
    lower = val.lower()
    if lower in ("true", "yes"):
        return True
    if lower in ("false", "no"):
        return False
    if lower in ("null", "none", "~"):
        return None
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    try:
        if val.startswith(("0", "-0")) and len(val) > 1 and val[1].isdigit():
            return val
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        return val


def _split_key_value(content: str) -> Tuple[str, str, bool]:
    in_single = False
    in_double = False
    for idx, ch in enumerate(content):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(content) or content[idx + 1].isspace():
                key = content[:idx].strip().strip('"').strip("'")
                rest = content[idx + 1 :].strip()
                return key, rest, True
    return content, "", False


def _prepare_lines(text: str) -> List[Tuple[int, str]]:
    prepared: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_inline_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        prepared.append((indent, cleaned.lstrip(" ")))
    return prepared


def _parse_block(lines: List[Tuple[int, str]], index: int, base_indent: int) -> Tuple[Any, int]:
    if index >= len(lines):
        return {}, index
    _, first = lines[index]
    if first.startswith("- ") or first == "-":
        return _parse_list(lines, index, base_indent)
    return _parse_dict(lines, index, base_indent)


def _parse_list(lines: List[Tuple[int, str]], index: int, base_indent: int) -> Tuple[List[Any], int]:
    items: List[Any] = []
    n = len(lines)
    while index < n:
        indent, content = lines[index]
        if indent < base_indent:
            break
        if indent > base_indent:
            break
        if not (content.startswith("- ") or content == "-"):
            break
        after_dash = content[1:].strip()
        index += 1
        if after_dash == "":
            if index < n and lines[index][0] > indent:
                sub, index = _parse_block(lines, index, lines[index][0])
                items.append(sub)
            else:
                items.append(None)
            continue
        if after_dash in ("|", ">"):
            block_lines: List[str] = []
            if index < n and lines[index][0] > indent:
                block_indent = lines[index][0]
                while index < n and lines[index][0] >= block_indent:
                    block_lines.append(lines[index][1])
                    index += 1
            items.append("\n".join(block_lines))
            continue
        key, rest, is_kv = _split_key_value(after_dash)
        if is_kv:
            item_dict: Dict[str, Any] = {}
            if rest in ("|", ">"):
                block_lines = []
                if index < n and lines[index][0] > indent + 2:
                    block_indent = lines[index][0]
                    while index < n and lines[index][0] >= block_indent:
                        block_lines.append(lines[index][1])
                        index += 1
                item_dict[key] = "\n".join(block_lines)
            elif rest == "":
                if index < n and lines[index][0] > indent + 1:
                    sub, index = _parse_block(lines, index, lines[index][0])
                    item_dict[key] = sub
                else:
                    item_dict[key] = {}
            else:
                item_dict[key] = _parse_scalar(rest)
            if index < n and lines[index][0] > indent:
                sub_dict, index = _parse_dict(lines, index, lines[index][0])
                if isinstance(sub_dict, dict):
                    item_dict.update(sub_dict)
            items.append(item_dict)
        else:
            items.append(_parse_scalar(after_dash))
    return items, index


def _parse_dict(lines: List[Tuple[int, str]], index: int, base_indent: int) -> Tuple[Dict[str, Any], int]:
    mapping: Dict[str, Any] = {}
    n = len(lines)
    while index < n:
        indent, content = lines[index]
        if indent < base_indent:
            break
        if content.startswith("- "):
            break
        key, rest, is_kv = _split_key_value(content)
        if not is_kv:
            index += 1
            continue
        index += 1
        if rest in ("|", ">"):
            block_lines: List[str] = []
            if index < n and lines[index][0] > indent:
                block_indent = lines[index][0]
                while index < n and lines[index][0] >= block_indent:
                    block_lines.append(lines[index][1])
                    index += 1
            mapping[key] = "\n".join(block_lines)
        elif rest == "":
            if index < n and lines[index][0] > indent:
                sub, index = _parse_block(lines, index, lines[index][0])
                mapping[key] = sub
            else:
                mapping[key] = {}
        else:
            mapping[key] = _parse_scalar(rest)
    return mapping, index


def parse_yaml_text(text: str, force_fallback: bool = False) -> Dict[str, Any]:
    """Parse YAML text using PyYAML when installed, or the pure-Python fallback."""
    if yaml is not None and not force_fallback:
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    lines = _prepare_lines(text)
    if not lines:
        return {}
    parsed, _ = _parse_block(lines, 0, lines[0][0])
    if not isinstance(parsed, dict):
        raise ValueError("Top-level YAML document must be a mapping.")
    return parsed


def load_yaml_file(path: Path) -> Dict[str, Any]:
    """Load a YAML file and return a dictionary."""
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    return parse_yaml_text(path.read_text(encoding="utf-8"))


def get_studio_root() -> Path:
    """Resolve the 3D_STORY_STUDIO root directory."""
    env_root = os.environ.get("STUDIO_ROOT_DIR")
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent.parent


def load_studio_config(root: Path | None = None) -> Dict[str, Any]:
    """Load studio config.yaml."""
    studio_root = root or get_studio_root()
    return load_yaml_file(studio_root / "config.yaml")


def load_render_config(root: Path | None = None) -> Dict[str, Any]:
    """Load render.yml."""
    studio_root = root or get_studio_root()
    return load_yaml_file(studio_root / "render.yml")

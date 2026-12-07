#!/usr/bin/env python3
"""Scan the whole kit for skills and print the catalog as JSON for the calling agent."""

import json
import os
import re
import subprocess
from pathlib import Path

FRONTMATTER_PATTERN = re.compile(r"^---[ \t]*\n(.*?)\n---[ \t]*\n", re.DOTALL)
FIELD_PATTERN = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")
BLOCK_PATTERN = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*([|>][-+0-9]*)[ \t]*$")


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def parse_frontmatter(text):
    match = FRONTMATTER_PATTERN.match(text)
    if not match:
        return {}
    lines = match.group(1).splitlines()
    fields = {}
    index = 0
    while index < len(lines):
        line = lines[index]
        block = BLOCK_PATTERN.match(line)
        if block:
            key, style = block.group(1), block.group(2)
            parts = []
            index += 1
            while index < len(lines) and (not lines[index].strip() or lines[index][:1] in (" ", "\t")):
                parts.append(lines[index].strip())
                index += 1
            joiner = "\n" if style.startswith("|") else " "
            fields[key] = joiner.join(part for part in parts if part)
            continue
        field = FIELD_PATTERN.match(line)
        if field:
            value = field.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            fields[field.group(1)] = value
        index += 1
    return fields


def submodule_paths(kit):
    result = subprocess.run(
        ["git", "-C", str(kit), "config", "-f", ".gitmodules", "--get-regexp", "path$"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        return set()
    paths = set()
    for line in result.stdout.splitlines():
        _, _, value = line.partition(" ")
        paths.add(value.strip())
    return paths


PLUGIN_MANIFESTS = ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json")


def plugin_for(skill_dir, kit, cache):
    """Find the nearest enclosing plugin without treating prose references as ownership."""
    root = skill_dir
    while True:
        if root not in cache:
            cache[root] = None
            for manifest_name in PLUGIN_MANIFESTS:
                manifest = root / manifest_name
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(data, dict) or not isinstance(data.get("name"), str) or not data["name"].strip():
                    continue
                plugin = {
                    "name": data["name"],
                    "path": root.relative_to(kit).as_posix(),
                    "manifest": manifest.relative_to(kit).as_posix(),
                }
                if isinstance(data.get("version"), str):
                    plugin["version"] = data["version"]
                cache[root] = plugin
                break
        if cache[root] is not None:
            return {**cache[root], "skill_path": skill_dir.relative_to(root).as_posix()}
        if root == kit:
            return None
        root = root.parent


def iter_skill_mds(root):
    """Yield SKILL.md paths under root, following directory symlinks safely."""
    visited = set()
    try:
        st = os.stat(root)
        visited.add((st.st_dev, st.st_ino))
    except OSError:
        return
    found = []
    for current, dirnames, filenames in os.walk(root, followlinks=True):
        kept = []
        for name in sorted(dirnames):
            if name == ".git":
                continue
            child = os.path.join(current, name)
            try:
                child_st = os.stat(child)
            except OSError:
                continue
            key = (child_st.st_dev, child_st.st_ino)
            if key in visited:
                continue
            visited.add(key)
            kept.append(name)
        dirnames[:] = kept
        if "SKILL.md" in filenames:
            found.append(Path(current) / "SKILL.md")
    yield from sorted(found)


def has_symlink_component(target, root):
    current = target
    while current != root:
        if current.is_symlink():
            return True
        current = current.parent
    return False


def build_catalog(path):
    path = Path(path).resolve()
    skills_root = path / "skills"
    submodules = submodule_paths(path)
    plugin_cache = {}
    skills = []
    for skill_md in iter_skill_mds(path):
        skill_dir = skill_md.parent
        relative = skill_dir.relative_to(path).as_posix()
        parent = skill_dir.parent
        try:
            category = parent.relative_to(skills_root).as_posix()
        except ValueError:
            category = parent.relative_to(path).as_posix()
        if category == ".":
            category = ""
        fields = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        source_file = skill_dir / ".source.json"
        if any(relative == module or relative.startswith(module + "/") for module in submodules):
            form = "submodule"
        elif has_symlink_component(skill_dir, path):
            form = "symlink"
        elif source_file.is_file():
            form = "download"
        else:
            form = "dir"
        entry = {
            "name": fields.get("name", skill_dir.name),
            "category": category,
            "path": relative,
            "description": fields.get("description", ""),
            "form": form,
            "plugin": plugin_for(skill_dir, path, plugin_cache),
        }
        if source_file.is_file():
            try:
                source = json.loads(source_file.read_text(encoding="utf-8")).get("source")
                if isinstance(source, str) and source:
                    entry["source"] = source
            except (OSError, ValueError, TypeError):
                pass
        skills.append(entry)

    return {"kit": str(path), "skills": skills}


def main():
    config_path = Path.home() / ".agent-kit"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(config, dict) or not isinstance(config.get("path"), str) or not config["path"]:
            raise ValueError("path 必须是非空字符串")
        path = Path(config["path"]).expanduser()
    except (OSError, ValueError, TypeError) as exc:
        emit({"message": f"无法读取 ~/.agent-kit：{exc}；请执行 setup.md。"})
        return

    if not path.is_dir():
        emit({"message": f"未找到 kit 目录 {path}；请检查 ~/.agent-kit 配置。"})
        return
    emit(build_catalog(path))


if __name__ == "__main__":
    main()

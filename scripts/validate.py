#!/usr/bin/env python3
"""Validate the skill pack: Agent Skills frontmatter rules, file references,
shared sections that must stay identical, manifests and script syntax.

    python3 scripts/validate.py

Standard library only. Exits 1 when an error is found.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PATH_RE = re.compile(r"`((?:references|assets|scripts)/[^`\s]+)`")
SHARED_FILES = [("mobile-e2e/references/devices.md", "mobile-explore/references/devices.md")]

errors = []
warnings = []


def error(message):
    errors.append(message)


def warn(message):
    warnings.append(message)


def unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def parse_frontmatter(text, where):
    """Parse the small YAML subset used in SKILL.md frontmatter."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        error("%s: must start with a '---' frontmatter line" % where)
        return {}, text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        error("%s: frontmatter is not closed with '---'" % where)
        return {}, text
    data = {}
    current = None
    for number, line in enumerate(lines[1:end], 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  ") and current and isinstance(data.get(current), dict):
            key, sep, value = line.strip().partition(":")
            if not sep:
                error("%s line %d: expected 'key: value'" % (where, number))
                continue
            data[current][key.strip()] = unquote(value)
            continue
        key, sep, value = line.partition(":")
        if not sep or line[0] in " \t":
            error("%s line %d: unsupported frontmatter syntax: %r" % (where, number, line))
            continue
        key = key.strip()
        value = value.strip()
        if value in (">", ">-", "|", "|-"):
            error("%s line %d: write %r on one line (block scalars are not portable across agents)" % (where, number, key))
            continue
        if value == "":
            data[key] = {}
            current = key
        else:
            stripped = unquote(value)
            if stripped == value and ": " in value:
                error("%s line %d: quote the value of %r, it contains ': '" % (where, number, key))
            data[key] = stripped
            current = key
    return data, "\n".join(lines[end + 1:])


def ground_rules(body):
    match = re.search(r"^## Ground rules\n(.*?)(?=^## )", body, re.S | re.M)
    if not match:
        return None
    return [line for line in match.group(1).split("\n") if re.match(r"^\d+\. ", line)]


def check_skill(name):
    folder = os.path.join(SKILLS, name)
    path = os.path.join(folder, "SKILL.md")
    where = "skills/%s/SKILL.md" % name
    if not os.path.isfile(path):
        error("skills/%s: no SKILL.md" % name)
        return None
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    meta, body = parse_frontmatter(text, where)

    for key in meta:
        if key not in ALLOWED_KEYS:
            error("%s: unknown frontmatter key %r" % (where, key))
    skill_name = meta.get("name", "")
    if not isinstance(skill_name, str) or not NAME_RE.match(skill_name) or len(skill_name) > 64:
        error("%s: name must be 1-64 lowercase letters, digits and single hyphens" % where)
    if skill_name != name:
        error("%s: name %r does not match the folder name %r" % (where, skill_name, name))
    description = meta.get("description", "")
    if not isinstance(description, str) or not description.strip():
        error("%s: description is missing" % where)
    else:
        if len(description) > 1024:
            error("%s: description is %d characters, the limit is 1024" % (where, len(description)))
        if "<" in description or ">" in description:
            error("%s: description must not contain angle brackets" % where)
    compatibility = meta.get("compatibility")
    if compatibility is not None and (not isinstance(compatibility, str) or not 1 <= len(compatibility) <= 500):
        error("%s: compatibility must be 1-500 characters" % where)
    metadata = meta.get("metadata", {})
    if not isinstance(metadata, dict) or any(not isinstance(v, str) for v in metadata.values()):
        error("%s: metadata must map strings to strings" % where)

    body_lines = body.count("\n") + 1
    if body_lines > 500:
        error("%s: body has %d lines, keep it under 500" % (where, body_lines))

    mentioned = set()
    for ref in PATH_RE.findall(text):
        if "<" in ref or "*" in ref:
            continue
        ref = ref.rstrip("/.,")
        mentioned.add(ref)
        if not os.path.exists(os.path.join(folder, ref)):
            error("%s: refers to %s, which does not exist" % (where, ref))
    for sub in ("references",):
        subdir = os.path.join(folder, sub)
        if not os.path.isdir(subdir):
            continue
        for entry in sorted(os.listdir(subdir)):
            rel = "%s/%s" % (sub, entry)
            if rel not in mentioned:
                warn("%s: %s is never mentioned in SKILL.md" % (where, rel))
            full = os.path.join(subdir, entry)
            with open(full, encoding="utf-8") as handle:
                content = handle.read()
            if content.count("\n") > 300 and "## Contents" not in content:
                warn("skills/%s/%s: over 300 lines without a '## Contents' section" % (name, rel))
            for ref in PATH_RE.findall(content):
                if "<" in ref or "*" in ref:
                    continue
                if not os.path.exists(os.path.join(folder, ref.rstrip("/.,"))):
                    error("skills/%s/%s: refers to %s, which does not exist in this skill" % (name, rel, ref))

    scripts_dir = os.path.join(folder, "scripts")
    if os.path.isdir(scripts_dir):
        for entry in sorted(os.listdir(scripts_dir)):
            if entry.endswith(".py"):
                full = os.path.join(scripts_dir, entry)
                try:
                    with open(full, encoding="utf-8") as handle:
                        compile(handle.read(), full, "exec")
                except SyntaxError as exc:
                    error("skills/%s/scripts/%s does not compile: %s" % (name, entry, exc))

    rules = ground_rules(body)
    if rules is None:
        error("%s: no '## Ground rules' section" % where)
    return {"name": name, "version": metadata.get("version") if isinstance(metadata, dict) else None, "rules": rules}


def check_shared(skills):
    with_rules = [s for s in skills if s and s["rules"] is not None]
    if with_rules:
        reference = with_rules[0]
        if len(reference["rules"]) < 5:
            error("skills/%s/SKILL.md: the Ground rules list looks incomplete" % reference["name"])
        for skill in with_rules[1:]:
            if skill["rules"] != reference["rules"]:
                error(
                    "Ground rules differ between %s and %s; they must be identical in every skill"
                    % (reference["name"], skill["name"])
                )
    for left, right in SHARED_FILES:
        a, b = os.path.join(SKILLS, left), os.path.join(SKILLS, right)
        if not (os.path.isfile(a) and os.path.isfile(b)):
            error("shared file missing: %s or %s" % (left, right))
            continue
        with open(a, "rb") as fa, open(b, "rb") as fb:
            if fa.read() != fb.read():
                error("%s and %s must be identical (copy one over the other)" % (left, right))


def check_manifests(skills):
    versions = {s["version"] for s in skills if s}
    plugin_version = None
    for rel in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
        path = os.path.join(ROOT, rel)
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            error("%s: %s" % (rel, exc))
            continue
        if not data.get("name"):
            error("%s: missing name" % rel)
        if rel.endswith("plugin.json"):
            plugin_version = data.get("version")
        else:
            if not (data.get("owner") or {}).get("name"):
                error("%s: missing owner.name" % rel)
            plugins = data.get("plugins")
            if not isinstance(plugins, list) or not plugins:
                error("%s: plugins must be a non-empty list" % rel)
            else:
                for plugin in plugins:
                    if not plugin.get("name") or not plugin.get("source"):
                        error("%s: every plugin needs name and source" % rel)
    if len(versions) > 1:
        error("skills carry different metadata.version values: %s" % ", ".join(sorted(str(v) for v in versions)))
    elif plugin_version and versions and plugin_version not in versions:
        error("plugin.json version %s differs from the skills' version %s" % (plugin_version, ", ".join(map(str, versions))))


def main():
    if not os.path.isdir(SKILLS):
        print("no skills/ folder next to scripts/")
        return 1
    names = sorted(n for n in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, n)) and not n.startswith("."))
    skills = [check_skill(name) for name in names]
    check_shared(skills)
    check_manifests(skills)
    for message in warnings:
        print("warning: " + message)
    for message in errors:
        print("error: " + message)
    print("%d skill(s) checked: %d error(s), %d warning(s)" % (len(names), len(errors), len(warnings)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

# mobile-ship-skills: notes for coding agents

A pack of six Agent Skills (agentskills.io format) for testing, reviewing, building and releasing mobile apps. It is installed by other people into Claude Code, Codex and similar agents, so every file under `skills/` is a prompt that a model will follow literally. Treat edits to those files with the same care as code.

## Layout

```
skills/<name>/SKILL.md        loaded when the skill triggers; keep it short and procedural
skills/<name>/references/     per-stack detail, read only when needed
skills/<name>/assets/         templates
skills/<name>/scripts/        helper scripts (mobile-codemagic/scripts/codemagic.py)
scripts/validate.py           pack validator
tests/test_codemagic.py       tests for codemagic.py against a local stub of the Codemagic API v3
.claude-plugin/               Claude Code plugin and marketplace manifests
```

## Checks to run after every change

```bash
python3 scripts/validate.py
python3 -m unittest discover -s tests -v
```

Both must pass. CI (`.github/workflows/validate.yml`) runs the same commands, with and without PyYAML installed.

## Rules for changes

- **Each skill must work when installed alone.** Never refer from one skill to a file in another skill's folder. Refer to sibling skills by name only ("use the mobile-tests skill if it is installed").
- **The numbered "Ground rules" list is identical in all six `SKILL.md` files.** Change it in all six or not at all; the validator fails on drift. Skill-specific additions go in a paragraph after the list.
- **`references/devices.md` is shared** by `mobile-e2e` and `mobile-explore`. Edit one and copy it over the other.
- **Frontmatter:** `name` equals the folder name; `description` is one double-quoted line, at most 1024 characters, no angle brackets, and says both what the skill does and when to use it; `metadata.version` is the same in every skill and in `.claude-plugin/plugin.json`.
- **Size:** keep each `SKILL.md` body well under 500 lines and move detail into `references/`. A reference file over 300 lines needs a `## Contents` section.
- **Style:** English, imperative, and explain why a rule exists instead of shouting it. No all-caps MUST/NEVER walls.
- **Facts about tools go stale.** Before changing a command, flag, API field or YAML key, check the tool's current documentation (Codemagic docs and its OpenAPI schema at `https://codemagic.io/api/v3/schema`, docs.maestro.dev, the Patrol docs, Detox, Flutter, Xcode, Gradle). Do not write syntax from memory.
- **Behaviour the pack promises and must keep:** find, propose, wait; never weaken a check to make it pass; an explicit, fresh confirmation before anything is published; secrets only from environment variables.

## `codemagic.py`

- Standard library only, Python 3.8 or newer. PyYAML is optional and only improves the YAML inspection.
- The token is read from `CODEMAGIC_API_TOKEN` (or `CM_API_TOKEN`) and must never be printed, logged or written to disk. The tests assert this for every command.
- `start` must keep refusing (exit code 3) when the workflow publishes or when that cannot be determined, unless `--allow-publish` is passed. Do not add a way around it. In a git repository it judges the pushed file on the branch or tag being built, never the checked-out one.
- Redirects to another host are not followed, so the token header cannot leak.
- Exit codes are part of the interface: 0 ok, 1 build unsuccessful, 2 error, 3 publish refused, 4 still running.
- Every behaviour change needs a test in `tests/test_codemagic.py`.

## Releasing a new version

1. Bump `metadata.version` in all six `SKILL.md` files and `version` in `.claude-plugin/plugin.json`.
2. Add an entry to `CHANGELOG.md`.
3. Run the checks, commit, tag `vX.Y.Z`, push.

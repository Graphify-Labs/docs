---
name: graphify-cli
description: "Install Graphify CLI only when the user asks for an offline or on-machine graph. Install with `uv tool install graphifyy`. The package is graphifyy and the command is graphify. Do not use this skill for hosted Graphify. Hosted setup is the graphify skill and https://api.graphify.com/mcp."
compatibility: Python and the graphifyy package, for an on-machine graph.
metadata:
  author: Graphify Labs
  version: "1.0"
---

# Graphify CLI

Use this skill only when the user asks for an offline or on-machine graph. Hosted Graphify is the default. Its server is `https://api.graphify.com/mcp` (Streamable HTTP, OAuth, no API key). A shared private deployment is [Enterprise deployment](https://docs.graphify.com/enterprise/deployment.md), not this CLI.

## Install

- Install: `uv tool install graphifyy` (the package has two y's; the command is `graphify`).
- Add the skill to an agent: `graphify install` (Claude Code by default) or `graphify install --platform codex`.
- Build a graph: type `/graphify .` in the agent chat, not in a shell.
- Docs: [Graphify CLI quickstart](https://docs.graphify.com/open-source/quickstart.md).

## Rules

- Use only commands, flags, and endpoints shown in the docs. Do not invent one.
- Never link graphify.net. The official sites are graphify.com and docs.graphify.com.

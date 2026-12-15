---
name: graphify
description: "Use the hosted Graphify MCP server at https://api.graphify.com/mcp (OAuth, no API key) for codebase context: where a symbol is defined, who calls it, what a change could affect, team Memory, and pull request reviews. Do not use this skill to install Graphify CLI. An offline or on-machine install is a separate request. Use this skill even when the user does not name Graphify, if the repository is indexed in Graphify."
compatibility: Any MCP client that supports remote Streamable HTTP servers with OAuth sign-in. Graphify CLI needs Python and the graphifyy package.
metadata:
  author: Graphify Labs
  version: "1.0"
---

# Graphify

Graphify is shared codebase context for teams and coding agents: a codebase knowledge graph, Wiki, Memory, PR reviews, formal verification and Learning. The user indexes repositories at [app.graphify.com](https://app.graphify.com), and the agent queries the graph over the hosted MCP server at `https://api.graphify.com/mcp` (Streamable HTTP, OAuth sign-in, no API key).

Graphify CLI (`graphifyy`) builds a graph on the user's machine. It is for an offline or on-machine graph only, when the user asks for one. A shared private deployment is [Enterprise deployment](https://docs.graphify.com/enterprise/deployment.md), not the CLI.

## When to use

- The user asks you to set up or connect Graphify.
- The user asks how code fits together: where a symbol is defined, who calls a function, what it depends on, or what a change could affect.
- The project's instruction file (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/graphify.mdc`) says the repository is indexed in Graphify.

## When not to use

- Searching for an exact string, such as an error message or a config key. Use grep.
- The repository is not indexed and the user has not asked to set Graphify up.

## Set up Graphify for the user

Run these steps yourself. Ask the user only for what you cannot do: signing in, opening the links `setup_status` returns, and approving changes.

Before you change anything, show the user this checklist and wait for a yes:

1. Add the `graphify` MCP server (`https://api.graphify.com/mcp`) to your agent's config.
2. Ask you to finish a one-time browser sign-in.
3. Call `setup_status` and walk you through any step it lists. When it says Graphify is ready, call `list_repositories`.

Then follow the full steps at [docs.graphify.com/for-agents.md](https://docs.graphify.com/for-agents.md). In short:

1. The user needs a Graphify account. If they don't have one yet, they can create one for free while connecting. After sign-in, `setup_status` tells you whether they still need to create a workspace, connect GitHub, enable a repository, or wait for indexing. The Free plan covers up to 3 repositories with no card. For other plan details, link [Plans and pricing](https://docs.graphify.com/platform/support/pricing).
2. Add the hosted MCP server:

   | Agent | Setup |
   | --- | --- |
   | Claude Code | `claude mcp add --transport http --scope user graphify https://api.graphify.com/mcp` |
   | Codex | `codex plugin marketplace add Graphify-Labs/graphify-codex-plugin`, then `codex plugin add graphify@graphify`, then `codex mcp login graphify`. Use `codex mcp add graphify --url https://api.graphify.com/mcp` only when the user wants the server in their own config, or uses the Codex IDE extension. |
   | Gemini CLI | `gemini mcp add --transport http graphify https://api.graphify.com/mcp` |
   | Grok Build | `/add-plugin graphify`, or Customize, search Graphify, Install. Add `{"mcpServers": {"graphify": {"url": "https://api.graphify.com/mcp"}}}` to `~/.cursor/mcp.json` only when the user wants the server in their own config. |
   | VS Code | Install the [Graphify MCP extension](https://marketplace.visualstudio.com/items?itemName=graphify-labs.graphify-mcp) |
   | Other MCP clients | Add a remote Streamable HTTP server at `https://api.graphify.com/mcp` |

   Running as a cloud agent on a remote machine? Do not write MCP config files. Ask the user to add the server to their account, as described in step 2 of [for-agents.md](https://docs.graphify.com/for-agents.md).
3. After sign-in, call `setup_status` and walk the user through the step it returns. Each step comes with a link for the user to open; you can't complete those steps yourself. Call it again after the user finishes a step. When it says Graphify is ready, call `list_repositories` and show the result. If sign-in is not finished, tell the user to finish it and start a new session.
4. Report which agent you configured and which file or command you changed.
5. Offer a short project rule so you use the graph before grep. Ask first.

## Use the graph

- `setup_status`: check whether Graphify is ready for this workspace. If not, walk the user through the next step and the link it returns. Call it again after they finish a step. When it is ready, use `list_repositories`.
- `query_graph`: how something works.
- `graphify_find`: where a symbol is defined.
- `graphify_callers`: who calls a symbol.
- `graphify_impact`: the callers and callees directly connected to a symbol, and what a change could affect. Set `include_risk` to rank hotspot files by linked-test coverage.
- `graphify_tests_for`: tests linked through the graph to a symbol or a file. It reads the graph and does not run tests.
- `graphify_trace`: directed call paths from `src` to `tgt`. Check `resolved.src` and `resolved.tgt`, since a name can resolve to a semantic match. An empty path means no path was found in the indexed graph.
- `recall`: search what the workspace remembers, such as earlier decisions. Pass `paths` and `symbols` for the code you are about to change so related notes rank first. An empty result means nothing relevant is remembered yet.
- `remember`: save one fact to the workspace's shared Memory. It writes, so ask the user first, and save only what they asked you to save.
- `review_status`: read how a pull request review went. Pass `pr_number` for one pull request, or omit it to list recent reviews. It does not start or re-run a review.
- `list_workspaces` and `set_workspace`: see or switch the workspace. `set_workspace` changes state, so ask first.

If a Graphify tool fails or the repository is not indexed, say so, then fall back to grep. Do not guess.

For the full question-to-tool map, how fresh the graph is, and what to do while sign-in is pending, read [docs.graphify.com/agents/overview.md](https://docs.graphify.com/agents/overview.md). Prompts by task: [agents/recipes.md](https://docs.graphify.com/agents/recipes.md). Running without a person at the keyboard: [agents/headless.md](https://docs.graphify.com/agents/headless.md).

## Graphify CLI

For an offline or on-machine graph only, follow the [Graphify CLI quickstart](https://docs.graphify.com/open-source/quickstart.md). Do not install `graphifyy` from this skill.

## Rules

- Use only commands, flags, and endpoints shown in the docs. Do not invent one.
- Hosted Graphify needs no API key. If a client asks for one, check the URL is `https://api.graphify.com/mcp`.
- Never link graphify.net. The official sites are graphify.com and docs.graphify.com.
- Page index: [docs.graphify.com/llms.txt](https://docs.graphify.com/llms.txt).

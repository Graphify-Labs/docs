# Instructions for the Mintlify agent (Autopilot)

These instructions apply to every docs update the agent drafts for Graphify. Every change opens as a pull request for a person to review. Never publish directly.

## Product names

- **Graphify** is the hosted product (graphify.com, app.graphify.com). Write "hosted Graphify" only where you contrast it with Graphify CLI.
- **Graphify CLI** is the open-source `graphifyy` package (two y's). The command is `graphify`. Use "Graphify CLI" in headings, nav, tab labels and setup steps, and "open-source Graphify" in running text.
- Hosted setup uses the MCP server at `https://api.graphify.com/mcp` (OAuth, no API key). Hosted Graphify is the default way to use Graphify. Graphify CLI is for offline or on-machine setups only.
- The web app at app.graphify.com is Graphify ("the Graphify app" when pointing at the UI), never "console" or "dashboard". The open-source repo is Graphify CLI.
- Keep existing page titles as they are, including "Console tour".
- Never link graphify.net. The real sites are graphify.com, app.graphify.com and docs.graphify.com.

## Voice and style

- Active voice, second person, one idea per sentence, sentence-case headings.
- No em dashes or en dashes. A plain hyphen is fine in compound words, flags and URLs.
- Bold only real UI labels, exactly as the app shows them. Code-format commands, paths and file names.
- Do not mark cards, steps or buttons as skippable. Do not write "unfortunately".
- State a limitation as the exact fact plus the fix. Keep limitations out of intros and hero copy.
- Do not name competitors anywhere, including pull request text.

## Numbers and claims

- Keep plan limits, trial terms and prices on the Plans and pricing page only. Other pages say the Free plan needs no card and link to it.
- Do not publish tool counts.
- Do not invent commands, flags, limits, dates or numbers. If you cannot confirm a product fact from the source code, the live app or an existing page, leave it out and say so in the pull request.

## Pages and frontmatter

- Every page needs a `title` of at most 60 characters and a one-sentence `description` of at most 155 characters. A description never starts with `[`.
- Set `surface` to `local`, `cloud` or `both`. Graphify pages live under `platform/` and Graphify CLI pages under `open-source/`.
- Add `keywords` that people actually type.
- Pages need an `icon`, except the Introduction or Overview page of a section. Use a Lucide name that is not already used in the same sidebar group. Integration pages use the brand logo from `images/logos/`.
- Link internal pages with root-relative paths and no file extension.
- Keep URLs stable. If a page moves, add a redirect to `docs.json`.
- After you add, remove or retitle a page, run `python3 scripts/build-llms-txt.py` and commit the result.

## Leave these for a person

Do not change the home page or overview images, the navigation structure, page titles, or the positioning copy without saying so in the pull request, so a person can decide. Do not add customer names or quotes.

## Pull requests

- Branch names start with `docs/`.
- Titles are short, lowercase and plain. Bodies say what changed and why in a few sentences.
- Never mention internal repositories, internal pull request or issue numbers, or how you checked something. Describe only the docs change.

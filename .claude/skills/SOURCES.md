# Where these skills come from

These are copied from public GitHub repos, all MIT or Apache-2.0. Each skill keeps its own LICENSE file. Sample media were left out to keep the repo small: .git, images, videos, audio, and big pre-recorded voice JSON files. To get the full examples, clone the source repo.

| Folder | Source | What it does |
| --- | --- | --- |
| graphify | safishamsi/graphify | Builds a knowledge graph of a codebase. Its plugin hook, which runs `uvx` on every Read/Grep, was not installed |
| papercraft | xikhar/papercraft | Pop-up paper scenes, games and reels |
| vox-explainer | CK42BB/vox-explainer-skill | Vox-style explainer pipeline (needs an Atlas Cloud API key) |
| claude-drawing | cloveric/claude-drawing-skill | Illustration styles drawn in code (Python) |
| visualize | Aaryan1524/Visualize | Interactive 3D explainers and lessons (three.js) |
| cartoon-3d-short, captions, minecraft-shorts, minecraft-story | fahniazz/claude-shorts-skills | Cartoon/3D story shorts in Remotion, plus green-screen captions |
| find-skills | vercel-labs/skills | Finds and installs more skills (`npx skills`) |

Installed as plugins at project scope (see `.claude/settings.json`):
- claude-hud
- humanizer
- antialgorithm
- bang-motion
- ui-ux-pro-max
- context7
- scrolltide's ai-studio, components, shaders, sections and ui

## Exam (insatiable-taste "Other" scorecard), 2026-12-25

| Line | Score | Evidence |
| --- | --- | --- |
| Fit to request | 8 | Every new skill named in the 4 new videos and in the carousel's free items is installed or recorded below |
| Safety | 8 | Hooks and outbound hosts reviewed. gstack and the graphify hook were held back, and no secrets were added |
| Usable now | 7 | The skills load, but context7 needs mcp.context7.com allowed, and vox-explainer needs a paid key |
| Repo hygiene | 8 | 19 MB instead of 700 MB; media and .git removed; licences kept |
| Honesty | 9 | The limits are listed here and in the handover |

Average: 8.0. Lowest: 7. PASS.

Not installed:
- gstack: global install, about 120 MB. It sends code to Codex by default and auto-updates every session.
- Account-only tools from the carousel: Vercel, Sentry, Perplexity, Firecrawl, Apify, Gemini, Notion, Slack, Zapier, n8n and others.
- Ollama, Claude in Chrome: they need the user's own computer.

## Using find-skills in the cloud session

- Run it as `NODE_USE_ENV_PROXY=1 npx -y skills find "<topic>"`. Without the variable, Node's fetch skips the proxy and the search fails.
- skills.sh is allowed on the Default environment.
- Results are third-party repos. Before `npx skills add` with `-p`, which installs at project scope, read each one's SKILL.md, hooks and scripts, as was done for the skills above.

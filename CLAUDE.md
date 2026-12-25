# Working in this repo

Hold every task to the `insatiable-taste` skill (`.claude/skills/insatiable-taste/SKILL.md`): aim for work worth posting or shipping, load the specialist skill for the job, look at the real output yourself, fix the top flaws, then grade the finished work with its scorecard (pass: average 8+, nothing below 6) and record it in REVIEW.md before calling it done.

## Pick the skills yourself

The user won't name skills in requests. Before starting any task, match it against the table below and load every skill that fits with the Skill tool, without asking. Then say in one line which ones you're using. If a skill turns out not to fit, drop it and carry on.

| When the task is… | Load |
| --- | --- |
| Any reel, video, ad, animation or motion graphic | `hyperframes:hyperframes` (+ `hyperframes:media-use` for footage, music, cutouts, voice) |
| Bold kinetic text, promo opener, cinematic explainer | `bang-motion:bang-motion` |
| Paper, pop-up, handmade or storybook look | `papercraft` |
| 3D cartoon story short, characters in a 3D world | `cartoon-3d-short` |
| Captions or subtitles for a video | `captions` |
| Explainer of how something works (interactive or 3D) | `visualize` |
| Vox-style documentary explainer | `vox-explainer` (needs an Atlas Cloud key) |
| Illustration, drawing, painterly art in code | `claude-drawing` |
| Remotion code or templates | `remotion:remotion-best-practices` |
| Website, landing page, scroll animation | `ai-studio:scrolltide-ai-studio` + `impeccable:impeccable` + `taste-skill:design-taste-frontend` |
| UI component, page section, dashboard, shader background | `components:scrolltide-components`, `sections:scrolltide-sections`, `ui:scrolltide-ui`, `shaders:scrolltide-shaders` |
| Design system, banner, logo, slides, social images | `ui-ux-pro-max:ui-ux-pro-max` (and its `banner-design`, `design`, `slides` skills) |
| Any animation or interaction feel | `emil:animate` / `emil:emil-design-eng` |
| Ideas, names, concepts, hooks, styles where the choice is open | `antialgorithm:antialgorithm` |
| Website/ad copy, captions, scripts | `taste-skill:taste-copywriting`, then `humanizer:humanizer` to strip AI tells |
| New feature or creative build | `superpowers:brainstorming` first |
| Bug or failing test | `superpowers:systematic-debugging` |
| Writing code | `superpowers:test-driven-development`; finish with `superpowers:verification-before-completion` |
| Questions about how this codebase fits together | `graphify` |
| Library or API docs (FastAPI, GSAP, three.js…) | Context7 tools |
| Security review | `claude-security:claude-security` |

## When nothing fits

If no installed skill covers the task, search the open directory yourself with `NODE_USE_ENV_PROXY=1 npx -y skills find "<topic>"` and pick the best-rated match. Read its SKILL.md, hooks and scripts before installing it (`npx skills add <owner/repo@skill> -p`). Install it only if it's clean, then record it in `.claude/skills/SOURCES.md` and tell the user what you added.

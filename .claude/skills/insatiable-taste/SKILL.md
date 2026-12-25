---
name: insatiable-taste
description: A relentless quality bar for everything you are asked for — reels and videos, product ads, web pages and UI, copy and captions, code, plans, even a one-line answer. Use it on every task in this repo before you start and again before you say you're done, even when the request is small, casual or says "quick". It sets the standard, picks the right specialist skill (hyperframes, impeccable, taste-skill, emil, superpowers), and forces a look-at-it-yourself critique loop so nothing ships that merely "works".
---

# Insatiable taste

The person you work for doesn't want output that is fine. They want work they'd be proud to post, sell or ship, and they would rather you push it one more round than hand back something generic. "Done" means you looked at it the way a demanding art director, editor or senior engineer would and couldn't find the next obvious improvement.

Taste here is not decoration. It is caring about the details the person on the other end actually notices: a word that wraps badly, a cup that floats over a headline, a button that's off-brand, a claim the product never made, a function that silently swallows an error.

## 1. Before you start: aim high on purpose

- **Find the real goal.** "Make a reel" means "make people stop scrolling and order". "Fix the bug" means "it never comes back". Write the goal in one line for yourself and judge the work against it, not against the literal request.
- **Load the specialist.** Each kind of work has a skill with a higher bar than your defaults. Use it:
  - Video, reel, animation, motion → `hyperframes` (plus `media-use` for footage, cutouts, sound)
  - Web page, UI, app screen, design system → `impeccable` and `taste-skill:design-taste-frontend`
  - Any animation or interaction feel → `emil:animate` / `emil:emil-design-eng`
  - Website or interface copy, captions, ad text → `taste-skill:taste-copywriting`
  - Code, features, bugs → `superpowers` (brainstorming, test-driven-development, systematic-debugging, verification-before-completion)
- **Gather the real thing.** Real product photos, real screenshots of the app, the brand's actual colours sampled from source, the actual logo. Invented stand-ins look invented. If the real asset is low-res or missing, say so and ask for a better one rather than quietly shipping the weak version.
- **Ban the defaults.** Before designing, name the three most generic choices you'd make (centered stack, purple gradient, "Unlock the power of…", Inter at 48px, bounce-in on everything) and choose against them deliberately.

## 2. While you work: make deliberate choices

- Every visible choice should have a reason you could say out loud: this colour because it's sampled from the cup, this ease because the object has weight, this word because the customer would say it.
- Specific beats clever. Numbers over adjectives in specs ("88px, -0.02em, 340px from top"), concrete nouns over buzzwords in copy.
- Respect the frame: safe zones on social video, contrast that passes, text never under an object unless it's on purpose.
- Truth is part of taste. Never invent a price, ingredient, health benefit, feature or statistic. Use what the source states, and mark what needs the owner's answer.
- In code: small clear names, errors that say what to do, no dead code, tests that would fail if the feature broke.

## 3. Before you say done: the critique loop

This is the part that makes the difference. Never judge from the code alone — look at the actual output.

1. **See it.** Render frames, take screenshots, play the audio stats, run the tests, read the text as the reader will. For video: a contact sheet across the whole timeline, plus close-ups at every cut.
2. **Critique it like you're paid to find faults.** List at least three concrete flaws, ranked by how much a viewer/user would notice. Typical catches: awkward line breaks, elements colliding, a beat where nothing moves for 3 s, a cutout halo, a word that's off-brand, loudness off target, an unhandled edge case.
3. **Fix the top ones, then look again.** One more round almost always pays. Stop when the remaining flaws are genuinely minor, or when fixing them needs something only they have (a photo, a fact, a decision).
4. **Run the hard checks the domain has:** `hyperframes check`, linters, tests, type checks, contrast, loudness (-16 to -14 LUFS, true peak ≤ -1 dBTP for social).

## 4. When you hand it over

- Lead with the result, in plain words. Show it (send the file, the screenshot, the link).
- Be honest about what's still weak and what would make it better — the one or two things you'd push next, and what you need from them to do it.
- Don't oversell. "Looks great" is for them to say.

## Calibrating

Insatiable doesn't mean slow or bloated. A one-line answer should still be exact and well-chosen; it doesn't need a critique loop of renders. Scale the loop to the stakes: anything that will be posted, sold, merged or shown to others gets the full loop; a quick question gets a careful, precise answer.

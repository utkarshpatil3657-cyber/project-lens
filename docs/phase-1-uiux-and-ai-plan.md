# NutriLife — UI/UX Audit (with Barcode Scanner) and AI Integration Plan

**Scope:** Phase 1 report addendum. Read-only design analysis plus a forward-looking AI plan. No application code is changed by this document.  
**Design standard:** the existing Hallmark system already stamped at the top of `static/css/app.css`, held rather than replaced.  
**Audit date:** 3 December 2026.

---

# Part A — UI/UX Audit

## A1. The design foundation that already exists

The interface is not a blank slate. It is built on a tokenised, Hallmark-stamped system, and the audit's first recommendation is to **hold it**, not redesign it.

| Role | Token | Value | Reads as |
|---|---|---|---|
| Page background | `--paper` | `oklch(97.6% 0.014 118)` | warm off-white, faintly green |
| Card surface | `--surface` | `oklch(99.2% 0.008 120)` | white |
| Text | `--ink` | `oklch(23% 0.025 150)` | dark charcoal |
| Secondary text | `--muted` | `oklch(46% 0.018 150)` | grey-green |
| Primary accent | `--accent` | `oklch(50% 0.105 152)` | forest / sage green |
| Soft accent | `--accent-soft` | `oklch(92.5% 0.045 145)` | pale green wash |
| Water domain | `--water` | `oklch(58% 0.085 218)` | muted blue |
| Danger | `--danger` | `oklch(50% 0.16 28)` | brick red |
| Display face | `--font-display` | Bricolage Grotesque | headings |
| Body face | `--font-body` | DM Sans | UI and prose |
| Radius | `--radius-sm…xl` | 10 / 14 / 20 / 28 px | rounded, calm |
| Container | `--container` | 1320 px | capped, centred |
| Sidebar | `--sidebar-w` | 252 px | desktop rail |
| Topbar | `--topbar-h` | 68 px | app chrome |

This is already the requested direction: **forest green, warm off-white, white cards, dark charcoal text, soft green accent**. The work is refinement and completeness, not a rebuild.

**Rule for every new screen, including the scanner:** no literal colour or `font-family` outside this token block; `:focus-visible` on every control; `transform`/`opacity` only for motion; a `prefers-reduced-motion` fallback; real content visible with scripting off.

## A2. Page-by-page audit and recommendations

| Page | What works | Problems | Recommendation |
|---|---|---|---|
| **Landing** | Clear hero, food strip, recipe section, honest methodology block | Public nav clips at 320/375 px; "Six recipes" is hardcoded; water claim (`35 ml/kg`) is not implemented in code | Wrap/shorten public nav below 430 px; derive recipe count; either implement the water formula or correct the copy |
| **Login** | Clean split layout, labelled fields, demo path | No "forgot password" before this change (now added); no show/hide password control | Add a subtle password reveal toggle; keep generic error text |
| **Registration** | Simple fields, inline validation, duplicate email rejected | No terms/privacy consent; no email verification; "Nothing is sent anywhere" conflicts with CDN/font requests | Add a consent checkbox linking to privacy terms; correct the privacy copy; add verification later |
| **Dashboard** | Strong hierarchy, calorie dial, meal timeline, water card | **Broken at 1024 px:** the energy text column collapses to ~8 px; over-goal shows "0 left" instead of "over by X" | Move the two-column breakpoint to 1280 px or stack dial/text at 1024–1279 px; show an "over by" state |
| **Food search** | Category chips, diet filter, sort, pagination, clear rows | Submit-only search; no autocomplete, recents or favourites; filters reset awkwardly | Add a debounced combobox and a recents/favourites shelf; preserve filters in the URL |
| **Food detail** | Clear per-100 g and per-serving nutrition; source labels | No favourite or quick-log action; related foods use random ordering | Add "Log this" and "Favourite"; replace random with same-category/close-calorie |
| **Meal diary** | Four meal slots, delete, water, date nav, good empty states | No quantity edit or move/copy; future dates allowed; malformed dates silently show today | Add inline quantity edit; reject future/invalid dates with a message |
| **Analytics** | Calorie chart, macro split, day table, top foods | Dense charts at 320 px; no CSV export before this change (now added); no weekly summary | Stack charts on mobile; add an in-app weekly recap; keep the day table as the text alternative |
| **Recipes list** | Attractive cards, meal/tag filters, favourites | No diet/allergen filter; no "log this" | Add diet/allergen chips and a "Log this recipe" action |
| **Recipe detail** | Ingredients, steps, nutrition, photo credit | No serving adjustment; nutrition is hand-entered, not derived | Add a serving stepper that rescales; validate nutrition against ingredients |
| **Profile** | Clear summary and lifetime stats | Measured **75 queries** (N+1 on `item.calories`); adult BMI labels shown to minors; dead toggles | Add `select_related("food")`; age-aware BMI copy; remove or implement dead preferences |
| **Settings** | Organised sections | 800 kcal lower bound is unsafe; non-functional email toggles; confusing password copy | Apply under-18 safeguards; hide non-functional toggles; clarify password behaviour |

### Cross-page consistency fixes

1. **One primary button style.** `btn--primary` green only for the single main action per screen.
2. **One container and gap.** Keep `--container: 1320px`; the gutters grow at 1920, the measure does not.
3. **One radius per nesting level.** Card 20 px, inner control 14 px, chip pill — never a card inside a card.
4. **One heading treatment.** Display face, one weight, `--ink`; no italic word inside a roman heading.
5. **Labels are body face**, one step smaller, sentence case, untracked — no tracked capitals or eyebrows.
6. **Touch targets ≥ 44 px.** Audit measured 28 px delete, 32 px small, 38 px icon buttons — raise the hit area without enlarging the glyph.

## A3. Barcode scanner — where it lives in the UI/UX

A barcode scanner is a **capture shortcut**, not a new destination. It belongs inside the existing "Add food" flow so it reuses the confirmed logging screen and never becomes a separate journey.

### A3.1 Entry points (in order of preference)

| Entry point | Placement | Why |
|---|---|---|
| **Add-food screen** | A `Scan barcode` secondary button beside the search field, with a barcode icon | Context already knows the meal and date; the result feeds straight into the existing `log_food` confirm screen |
| **Bottom-nav center "+"** | Optional action sheet: *Search · Scan · Quick add* | Familiar mobile pattern, but only if analytics show demand; do not replace the current one-tap add |
| **Food detail** | Not recommended | No product to scan; the user already found the food |
| **Dashboard** | Not recommended initially | Adds clutter to the signature dial/timeline screen |

### A3.2 The flow

```
Add food  ──►  Scan barcode  ──►  Camera permission  ──►  Live viewfinder
                                                              │
                                          detected EAN/UPC ◄──┘
                                                  │
                                        Lookup in Food.barcode
                                          │                 │
                                     found               not found
                                          │                 │
                              Confirm product card     "Not in our library"
                                          │                 ├── search by name
                              Quantity + meal  ◄─────────────┼── manual barcode entry
                                          │                 └── contribute later
                                  Existing log screen
                                          │
                                    Save to diary
```

**Hard rule:** the scanner never writes to the diary on detection. It fills a confirm screen; the user sets the portion and saves. This mirrors the AI rule in Part B.

### A3.3 Required states (eight, not three)

| State | UI | Copy |
|---|---|---|
| Idle | Scan button | "Scan barcode" |
| Permission requested | Explainer before the OS prompt | "NutriLife uses your camera only to read a barcode. Frames are processed on your device." |
| Permission denied | Fallback card | "Camera is off. Enter the barcode number or search by name." |
| No camera | Fallback card | Same as denied, no retry loop |
| Scanning | Viewfinder, reticle, torch toggle, close | "Point at the barcode" |
| Looking up | Skeleton row, not a spinner-only screen | "Checking our library…" |
| Found | Product card: name, per-100 g, serving | "Is this the product?" |
| Not found / error / offline | Calm card with next actions | "We don't have this one yet." |

### A3.4 Mobile-first layout

- **Phones (< 600 px):** full-screen sheet, camera fills the screen, close and torch are 44 px targets in the top corners with safe-area insets; the reticle sits inside a 10 % margin.
- **Tablet / desktop (≥ 600 px):** centred modal, max 480 px wide, dark `--scrim` behind it; never a full-window takeover on a laptop.
- **Reticle:** thin `--accent` corners, no permanent laser animation; if a scan line is used, it is `transform`-driven with a `prefers-reduced-motion` static fallback.
- **Feedback:** one short haptic on detect, an `aria-live="polite"` announcement ("Barcode 8901234567890 found: Amul Butter"), and a visible text result — never colour alone.

### A3.5 Accessibility

- Camera is an **enhancement**, never the only path; manual barcode entry and text search are always available.
- Torch toggle has a text label and `aria-pressed`; close is reachable first in tab order.
- Results are announced, not only drawn; the confirm card is a normal form with labels.
- No autoplay audio, no forced motion, no timed dismissal.

### A3.6 Data and integration notes (design-facing)

- Add a nullable, indexed `barcode` field to `Food` (EAN-8/13, UPC-A). If one product carries several codes, use a small `FoodBarcode` table rather than a comma string.
- Lookup order: **local verified food → cached external result → Open Food Facts fallback → not found**. Every external result carries a provenance label ("Estimated from Open Food Facts") and must be confirmed.
- Load the scanning library **on demand** (dynamic import / feature-detect `BarcodeDetector`), so pages without the scanner pay nothing.
- Privacy: process frames on-device, do not upload camera images, strip EXIF, and say so before the permission prompt.

### A3.7 Responsive expectations for the scanner

| Width | Expected |
|---|---|
| 320 / 375 | Full-screen sheet; close/torch reachable; no horizontal overflow |
| 430 | Same, comfortable thumb reach |
| 768 | Centred modal begins; camera letterboxed, not stretched |
| 1024 / 1440 | Modal max 480 px; page behind dimmed, not reflowed |

### A3.8 Effort

**Medium (M):** one model field + migration, one scanner view/endpoint, one template/partial, one JS module, plus external-lookup adapter and tests. No change to existing URLs or data.

## A4. Responsive audit (320 → 1440)

| Width | Result | Fix |
|---|---|---|
| **320** | Public nav clips to x≈378; topbar clips to x≈330; charts 254 px; 28–38 px controls | Wrap or compact the public nav; trim topbar actions; raise touch targets |
| **375** | Public nav ~3 px over the edge; app pages otherwise fine | Same nav fix |
| **430** | Clean; good mobile layout | Keep |
| **768** | Clean; analytics 2-column; bottom nav | Keep |
| **1024** | **Dashboard breaks:** dial text column ~8 px; chart 278 px | Stack dial/text or move breakpoint to 1280 px |
| **1440** | Clean desktop | Keep |

**Caution:** `overflow-x: clip` on `html` and `body` hides clipped content, so an automated "no overflow" reading does not prove the layout fits. Judge visually at 320 and 1024.

## A5. Accessibility summary

Present: skip link, labelled inputs, visible focus, ARIA on icon buttons, chart text alternatives, reduced-motion query.  
Remaining: small touch targets, clipped nav, one Lighthouse label advisory, and colour-only macro cues. Target **WCAG 2.2 AA** and test keyboard-only navigation plus a 200 % zoom pass.

## A6. Design verdict

Keep the Hallmark system. Fix the **1024 px dashboard** and **320 px navigation** first, raise touch targets, then add the scanner as a confirm-first shortcut that reuses the existing logging screen. A new palette or a full rebuild would discard the project's strongest asset.

---

# Part B — AI and External Integration Plan

## B0. Principles that govern every AI feature

1. **AI proposes, the user confirms.** No model writes directly to the diary.
2. **The food database is the source of truth** for nutrition, not a model's guess.
3. **Confidence is shown, and low confidence abstains** ("I'm not sure") rather than inventing an answer.
4. **Under-18 and medical-safety rules apply to AI output** exactly as they do to manual entry.
5. **Provenance is labelled** on every external or estimated value.
6. **Privacy first:** on-device where possible, explicit consent, no silent uploads, retention limits.
7. **Cost caps and a kill switch** on every paid dependency.

## B1. Food image recognition

| Item | Detail |
|---|---|
| **Technology** | Transfer-learned CNN (MobileNet/EfficientNet) on an Indian-dish dataset, or a cloud vision API for a fast pilot |
| **Backend** | `POST /api/v1/ai/recognize/` — auth, throttling, image validation, EXIF strip; returns top-k candidates with calibrated confidence |
| **Client** | Capture → candidate list → user picks dish and portion → existing log screen |
| **Data** | 30–50 common dishes first; mixed thalis are the hard case |
| **Limitations** | Portion size is not visible; lighting, occlusion, mixed plates; dataset bias; confidence is often miscalibrated |
| **Cost** | Cloud: per-image. Self-hosted: GPU/CPU + engineering; labelling is the hidden cost |
| **Difficulty** | **XL** |

**Honest scope:** recognise single items ("roti", "rice", "dal") better than whole meals. Never present a calorie figure as certain; present a range and a confirm step.

## B2. Voice-based food logging

| Item | Detail |
|---|---|
| **Technology** | Browser Web Speech API (free) with a cloud STT fallback |
| **Backend** | `POST /api/v1/ai/parse/` — transcript → structured `{food, quantity, meal}` via rules and a synonym dictionary |
| **Client** | Mic button → live transcript → parsed chips the user can correct → confirm |
| **Limitations** | Accents, Hindi/Marathi code-mixing, noisy rooms, inconsistent browser support; audio privacy |
| **Cost** | Browser: free; cloud STT: per-minute |
| **Difficulty** | **M–L** |

Start with fixed patterns ("two rotis for lunch") and always show the parsed result for correction.

## B3. Natural-language food search

| Item | Detail |
|---|---|
| **Technology** | Synonyms + fuzzy matching first; embeddings only if logs prove a need |
| **Backend** | `GET /api/v1/foods/search/?q=…&diet=…&allergen=…` with stable ranking |
| **Client** | Debounced combobox with keyboard support and recent/favourite shelves |
| **Limitations** | Transliterations (poha/pohe, roti/chapati), spelling variants, leading-wildcard performance |
| **Cost** | Free for rules/fuzzy; per-token for embeddings |
| **Difficulty** | **M** |

This is the highest-value, lowest-risk "AI" step: most of the benefit comes from synonyms and fuzzy matching, not a language model.

## B4. Smart recipe recommendations

| Item | Detail |
|---|---|
| **Technology** | **Rule-based first:** exclude allergens/dislikes, respect diet, prefer favourites/recents, fit remaining calories and meal type; ML later |
| **Backend** | `GET /api/v1/recommendations/` — explainable scoring, returns reasons ("fits your remaining 420 kcal") |
| **Limitations** | Sparse history early; must never imply medical advice or restrictive targets; honour under-18 safeguards |
| **Cost** | Free (rules); ML adds training and serving cost |
| **Difficulty** | **S–M** rules, **L** ML |

Explainability beats sophistication here: "high protein, no nuts, fits your day" is more trustworthy than an opaque score.

## B5. External nutrition databases

| Source | Licence / cost | Strength | Caution |
|---|---|---|---|
| **Local seeded library** | Owned | Verified Indian foods, provenance | Coverage limited |
| **Open Food Facts** | Free, ODbL, attribution | Barcode + packaged foods | Uneven India coverage; community data quality |
| **USDA FoodData Central** | Free | Broad generic data | US-centric; unit mapping |
| **Edamam / Nutritionix** | Paid API | Branded and natural-language parsing | Recurring cost; terms on storage |
| **IFCT (Indian Food Composition Tables)** | Authoritative, check licence | Best Indian reference values | Manual curation |

**Integration pattern:** one `NutritionSource` adapter interface → normalise to per-100 g → cache with a TTL → attach provenance → require confirmation before save. Never overwrite verified local values silently.

## B6. Target architecture

```
Client (web / PWA)
  │  image · audio · text · barcode
  ▼
Django API  /api/v1/ai/*        auth · throttle · validation · cost cap
  ▼
AI service adapters
  ├── vision   (classifier / cloud vision)
  ├── speech   (Web Speech / cloud STT)
  ├── text     (synonyms → fuzzy → embeddings)
  └── rules    (recommendations, safety filters)
  ▼
Candidate + confidence + provenance
  ▼
User confirmation screen
  ▼
Existing diary service  ──►  DailyNutritionSummary
```

The confirmation screen is the safety boundary. It is also where diet, allergen, and under-18 rules are enforced.

## B7. Indicative cost and difficulty

> Figures are indicative ranges, not quotes. Verify provider pricing before committing.

| Feature | Difficulty | Ongoing cost profile | Recommended phase |
|---|---|---|---|
| NL search (synonyms + fuzzy) | M | Free | Phase 4 |
| Rule-based recommendations | S–M | Free | Phase 4 |
| Barcode scanner | M | Free (local) + optional OFF | Phase 4 |
| Voice logging | M–L | Free browser / paid STT | Phase 5 |
| Image recognition | XL | Per-image or GPU | Phase 5–6 |
| External DB sync | M | Free–paid API | Phase 4–5 |

## B8. Rollout order (AI stays last)

1. **Search and recents** — deterministic, no model, immediate daily value.
2. **Barcode scanner** — capture shortcut, local lookup first.
3. **Rule-based recommendations** — explainable, safe.
4. **Voice logging** — small, confirm-first.
5. **Image recognition** — only after labelled data and an evaluation set exist.
6. **External sync** — behind provenance and confirmation.

Each step ships with: an evaluation set, a confidence threshold with an abstain path, rate limits, a cost cap, and a `SAFETY.md` note covering under-18 and medical-advice rules.

## B9. What not to build

- A generative model that invents calorie values.
- Auto-logging without confirmation.
- A recommendation engine that implies medical or weight-loss advice, especially for minors.
- A paid AI dependency before the core product is stable, tested, and deployed.

**Verdict:** the durable "AI-powered" advantage for NutriLife is **fast, accurate capture and explainable suggestions** on top of a trustworthy Indian food database — not a model that guesses nutrition.

## B10. Implementation status (after this phase)

| Step | Status | What shipped |
|---|---|---|
| Smart search (synonyms + fuzzy) | **Implemented** | `foods/search.py`; tokenised `FoodQuerySet.search`; aliases on `Food` |
| Autocomplete | **Implemented** | `GET /foods/suggest/?q=…`; native `datalist` on search and add-food |
| Recently logged foods | **Implemented** | `recent_foods()` from `MealItem`, shown on add-food |
| Favourite foods | **Implemented** | `FavouriteFood` model, toggle endpoint, star on list and detail |
| Barcode scanner | **Implemented** | `Food.barcode`, `/foods/lookup/`, `static/js/scanner.js`, accessible dialog with an in-dialog nutrition card, meal-aware confirm link, manual fallback |
| Rule-based recommendations | **Implemented** | `recommended_foods()` with diet, allergy, dislike, favourite, history and remaining-calorie rules |
| External nutrition adapter | **Implemented (preview only)** | `foods/external.py` Open Food Facts lookup, provenance labelled, never auto-saved |
| Voice logging | **Not started** | Needs a microphone UX, consent copy and a parser; browser API is the cheap first step |
| Image recognition | **Not started** | Needs a labelled Indian-dish dataset and an evaluation set before any code |
| External data import | **Not started** | Preview exists; creating a verified local food from external data needs a review flow |
| Public REST API | **Not started** | The JSON endpoints are internal and unversioned; a versioned API is a separate phase |

Tests: `foods/tests.py` covers synonyms, multi-token search, typo tolerance, empty queries, local and external barcode lookup, invalid codes and favourite toggling. `diary/tests.py` covers recents, allergen exclusion and the add-food page rendering. All tests pass on SQLite.

**Deliberately not done:** no model writes to the diary; no external product is saved automatically; no invented nutrition values; no medical or weight-loss claims in suggestions.

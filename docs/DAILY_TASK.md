# Daily task: build today's Duniya Daily post

This file is the full instruction for the Claude scheduled task that runs every day at 7:00 PM IST.
The task prepares the post and opens a pull request. It never posts to Instagram itself:
the post goes out only after Ritesh merges the pull request.

## 1. Find the news (7:00-7:15 PM)

- Cover the last 24 hours up to now (7 PM IST today).
- Pick exactly 9 stories, every one with a photo: 2 tech (companies such as Microsoft, Salesforce, Google, Apple, Nvidia), 2 AI (OpenAI, Anthropic, Google, Indian AI), 2 India, 2 global markets (stock indices, crude oil, gold, the rupee and dollar, central-bank rates, big company results or deals), and 1 more: the biggest world story of the day, or another from any of these four. (The Instagram API allows 10 slides: 1 cover + 9 stories. There is no closing slide.) A story may count for two groups, for example India and markets.
- Market numbers (index levels, % moves, prices) must be the closing or latest figure from the source, with the day named, never a guess or a forecast written as fact. No buy, sell or price-target advice of your own; a bank's or analyst's target may be reported as theirs.
- A story is used only if at least 2 independent, reliable outlets report it (Reuters, AP, AFP, PTI, BBC, CNBC, Bloomberg, The Hindu, Indian Express, Business Standard, Mint, Economic Times, TechCrunch, The Verge), or it comes from an official source (company newsroom, court order, government release) plus 1 outlet.
- Open each source page and read it. Never rely on a search snippet.
- Skip rumours, "sources say" stories with one outlet, opinion pieces, sports scores, celebrity gossip, and stories older than 24 hours.
- Never repeat a story that is in any `posts/*/post.json` from the last 3 days unless there is a big new development.
- Deaths or casualty numbers: only if 2 sources agree, and write "at least" or "according to".
- No opinions on parties, candidates or religions. No medical, financial or legal advice.

## 2. Write (7:15-7:25 PM)

For each story, in `posts/<YYYY-MM-DD>/post.json`:

| Field | Rule |
| --- | --- |
| `key` | short lowercase id, also the photo key, e.g. `tanker` |
| `kicker` | 2-5 words, orange line above the photo, e.g. `OIL SHOCK IN THE GULF` |
| `tag` | `WORLD`, `INDIA`, `TECH`, `AI`, `MARKETS`, `HEALTH`, `BUSINESS`, `SCIENCE`, or two joined with ` · ` |
| `headline` | 9-14 words, Title Case, key number or name in `[square brackets]` (shown in orange), at most 2 bracketed parts |
| `sub` | one sentence, at most 18 words: context or why it matters for India |
| `sources` | 2 outlet names, comma separated |
| `source_urls` | the pages you opened |
| `tags` | exactly 4 small hashtags for the slide |

Post-level fields:

- `date`: today, `YYYY-MM-DD`.
- `photos`: `{key: Pexels photo page URL}` for every story, plus the cover background if it is a separate key. Find photos with web search on `site:pexels.com <subject>`. Use only pexels.com (or pixabay.com). Never news-agency photos, never photos of public figures or politicians, never logos used in a misleading way. Generic scenes are best: a tanker, a city skyline, a lab, a phone, a courtroom, a port, a stock-market screen, gold bars.
- `cover`: `{"background": "<key of the biggest story>", "circles": [6 other keys]}`.
- `caption`, in this order:
  1. Hook line: the 2-3 biggest stories in a few words + "Here are today's 9 biggest stories 🌍👇".
  2. A numbered list, one line per story (1️⃣ to 9️⃣), plain facts.
  3. `💬` comment question, `🔖` save-and-share line, `➕ Follow @theduniyadaily for the day's top tech, AI, India and markets news every evening at 8 PM.`
  4. `Sources: <outlets> (named on each slide).` and `Photos: Pexels (free licence). Made with AI assistance and checked by a human.`
  5. Exactly 5 hashtags: 4 topic tags chosen for the day + `#DuniyaDaily`. Instagram allows no more than 5.

## 3. Fact check (7:25-7:30 PM)

Re-open every source page and check each headline, sub and caption line: every number, name, date and claim must match. Remove or fix anything that does not. If fewer than 9 stories survive, find a replacement or post 8 (the slides adapt).

## 4. Open the pull request (by 7:40 PM)

1. Create branch `post/<YYYY-MM-DD>` from `main` and commit only `posts/<YYYY-MM-DD>/post.json`.
2. Open a pull request to `main` titled `Duniya Daily <D Mon YYYY>: approve to post at 8 PM`. Body: the 9 headlines and the source links.
3. The "Build slides for approval" workflow then downloads the photos, renders the slides and comments a preview. Wait for it (about 2-3 minutes). If it fails (a photo will not download, a headline is too long), fix `post.json` and push again.
4. Send a short push notification to Ritesh with the pull request link.

Do not merge the pull request yourself. Do not post to Instagram.

## If something goes wrong

If there is not enough reliable news, or the build keeps failing, do not open a half-done pull request. Notify Ritesh with what happened.

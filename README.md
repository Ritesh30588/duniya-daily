# Duniya Daily

Turns the day's top world, tech, AI and India news into a 10-slide Instagram carousel for
[@theduniyadaily](https://www.instagram.com/theduniyadaily/) and posts it **every evening at 8 PM IST**,
after you approve it with one tap on your phone.

Claude does the research, writing and fact-checking; GitHub Actions draws the slides and publishes through
the official Instagram API. Nothing is posted until you merge the day's pull request.

Example: [19 Dec 2026](https://www.instagram.com/p/DhIjcK2FtK-/) (`posts/2026-12-19/`).

## Flow

```mermaid
flowchart TD
    A["Claude scheduled task<br/>every day, about 7:00 PM IST"] --> B["Read docs/DAILY_TASK.md<br/>and the last 3 days of posts/"]
    B --> C["Research the last 24 hours<br/>about 3 world, 3 tech/AI, 3 India"]
    C --> D{"2+ reliable sources<br/>for each story?"}
    D -- No --> C
    D -- Yes --> E["Write post.json<br/>kicker, headline, sub, sources, tags, caption"]
    E --> F["Pick a free Pexels photo per story<br/>no agency photos, no public figures"]
    F --> G["Fact-check: reopen every source page"]
    G --> H{"9 stories survive?"}
    H -- "No, and no replacement" --> H2["Post 8, or open no PR<br/>and tell Ritesh why"]
    H -- Yes --> I["Test-render locally<br/>so no headline is too long"]
    I --> J["Push branch post/DATE<br/>and open a pull request"]
    J --> K["Build slides workflow<br/>download photos, render 10 slides"]
    K --> L["Preview comment on the PR<br/>slides + caption"]
    L --> M["Claude checks the rendered slides<br/>and fixes post.json if needed"]
    M --> N["Push notification to Ritesh<br/>with the PR link"]
    N --> O{"Ritesh merges the PR?"}
    O -- "Comments instead" --> E
    O -- "Before 8 PM" --> P["Publish at 8:00 PM"]
    O -- "8 to 9 PM" --> Q["Publish within about 15 min"]
    O -- "Not by 9 PM" --> X["Skip the day"]
    P --> S{"PAUSED file in the repo?"}
    Q --> S
    S -- Yes --> X2["Post nothing"]
    S -- No --> T["Instagram API: one container per slide,<br/>then the carousel, then publish"]
    T -- Success --> U["Save published.json<br/>link and time, on main"]
    T -- Failure --> V["Open a GitHub issue<br/>with the run log"]
```

## Features

- **One carousel a day**: a cover plus 9 story slides (10 is the Instagram API's limit), 1080x1350.
- **Human approval in one tap**: merging the pull request in the GitHub app is the approval. Not merged by 9 PM means nothing is posted.
- **Two-source rule**: a story is used only when 2 independent reliable outlets report it, or an official source plus 1 outlet. Sources are named on every slide and in the caption.
- **Fact-check pass**: every number, name and date is checked again against the source pages before the PR opens.
- **No repeats**: stories from the last 3 days are skipped unless there is a big new development.
- **Safe photos**: only Pexels or Pixabay, enforced in code. No news-agency photos, no photos of public figures.
- **Preview before posting**: the PR gets a comment with every slide and the exact caption.
- **Caption that drives engagement**: a hook, a numbered summary, a comment question, a save-and-share line, a follow line, and exactly 5 hashtags.
- **Archive**: every day's post, photos, slides, caption and Instagram link stay in `posts/<date>/`.
- **Stop switch**: an empty `PAUSED` file in the repository stops all posting.
- **Failure alerts**: a failed publish opens a GitHub issue with the log.

## Schedule (IST)

| Time | What happens | Where |
| --- | --- | --- |
| ~7:00 PM | Claude researches, writes and fact-checks 9 stories, then opens a PR | Claude scheduled task, [docs/DAILY_TASK.md](docs/DAILY_TASK.md) |
| ~7:40 PM | Photos downloaded, 10 slides rendered, preview commented on the PR | `.github/workflows/build-slides.yml` |
| ~7:45 PM | Push notification to you with the PR link | Claude app |
| Before 8:00 PM | **You merge the PR = approval** | GitHub app on your phone |
| 8:00 PM | Posted to Instagram | `.github/workflows/publish.yml` |
| 8:00-9:00 PM | A later merge is posted within about 15 minutes | same |
| 9:00 PM | Not merged = nothing is posted that day | same |

To ask for a change instead of approving, comment on the PR (for example "remove story 4").

## The carousel

| Slide | What it shows |
| --- | --- |
| 01, cover | Brand bar, the biggest story's photo as background, 6 other stories in round photo circles, date and "WHAT'S HAPPENING IN THE WORLD" |
| 02-10, stories | Brand bar, orange kicker, photo with `01/09` counter and topic pill, headline with the key number or name in orange, one-line "why it matters", 4 hashtags, source line, "SWIPE »" (the handle on the last one) |

Colours: navy `#0E1A33`, amber `#F5A524`, orange `#D9480F`. Fonts: Montserrat (headlines) and Inter (body).

## Set it up

You need a GitHub repository (this one), an Instagram professional account, a Meta app, and the Claude app.

### 1. Instagram account and token

1. Switch the Instagram account to a professional account (Creator or Business) and keep it public.
2. At <https://developers.facebook.com/apps>, create an app with **Instagram API with Unified Login**
   (or Instagram Login).
3. Create a never-expiring **system-user token** with `instagram_basic` and `instagram_content_publish`.
   With an Instagram Login token (starts with `IG`), set the repository variable `IG_API_HOST=graph.instagram.com`.

### 2. Repository secrets

Settings → Secrets and variables → Actions:

| Secret | What it is |
| --- | --- |
| `IG_ACCESS_TOKEN` | the token from step 1 |
| `IG_USER_ID` | the Instagram account ID (not the app ID). Run the **Check Instagram token** workflow to find it |

Run **Check Instagram token** once after adding or changing the token. It shows which accounts the token
reaches and your publishing quota.

### 3. The daily Claude task

Create a Claude scheduled task at **7:00 PM IST** (cron `CRON_TZ=Asia/Kolkata 58 18 * * *` gives it two
minutes' head start) that:

1. Attaches this repository with push access and reads [docs/DAILY_TASK.md](docs/DAILY_TASK.md) completely.
2. Writes `posts/<date>/post.json`, test-renders it with placeholder photos, and commits only `post.json`.
3. Pushes branch `post/<date>` and opens the PR through the REST API.
4. Waits for the build, looks at the rendered slides, and fixes anything wrong.
5. Sends you the PR link and the 9 headlines.

The task never merges and never posts. [docs/DAILY_TASK.md](docs/DAILY_TASK.md) is the single source of truth
for the content rules; change that file to change what the task does.

### 4. Test

1. Run **Build slides for approval** by hand with an existing date to check rendering.
2. Run **Publish to Instagram** by hand with a date to post it straight away, ignoring the time window.
   Leave a `PAUSED` file in place while testing if you don't want it to go out.

## How it works

### Choosing the news

Claude covers the 24 hours up to 7 PM IST and aims for about 3 world, 3 tech/AI and 3 India stories (a story
can be both). It opens and reads every source page, never a search snippet. Rumours, single-outlet
"sources say" stories, opinion, sports scores and celebrity gossip are skipped. Casualty numbers need 2
agreeing sources and are written as "at least" or "according to". No opinions on parties, candidates or
religions, and no medical, financial or legal advice.

### post.json

One file per day describes the whole post:

| Field | Rule |
| --- | --- |
| `key` | short id, also the photo's file name, e.g. `tanker` |
| `kicker` | 2-5 words in orange above the photo |
| `tag` | `WORLD`, `INDIA`, `TECH`, `AI`, `HEALTH`, `BUSINESS`, `SCIENCE`, or two joined with ` · ` |
| `headline` | 9-14 words, Title Case, at most 2 `[bracketed]` parts shown in orange |
| `sub` | one sentence, at most 18 words: context or why it matters for India |
| `sources`, `source_urls` | 2 outlet names, and the pages that were read |
| `tags` | 4 small hashtags for the slide |

Post-level: `date`, `photos` (`{key: Pexels URL}`), `cover` (`background` key + 6 `circles`) and `caption`.

### Slides

`generator/fetch_images.py` downloads each photo and refuses any host that isn't Pexels or Pixabay.
`generator/render.py` draws the cover and story slides with Cairo, writes `slides/01.jpg ...` and
`caption.txt`, and stops with an error if a headline doesn't fit or there are more than 10 slides.

### Publishing

`scripts/publish.py` runs from 8:00 to 9:00 PM IST every 15 minutes, and straight after a merge. It posts
today's folder only if it is on `main` and has no `published.json` yet. It creates one Instagram container per
slide from its `raw.githubusercontent.com` link, waits for each to finish processing, builds the carousel with
the caption, publishes it, and saves the link in `published.json`. It refuses a caption with more than 5
hashtags. If anything fails, the workflow opens a GitHub issue.

## Day to day

| Task | How |
| --- | --- |
| Approve today's post | Merge the PR in the GitHub app |
| Change something | Comment on the PR instead of merging |
| Skip a day | Don't merge, or close the PR |
| Pause all posting | Add an empty `PAUSED` file to the repo root; delete it to resume |
| Post a date right now | Actions → **Publish to Instagram** → Run workflow, with the date |
| Rebuild slides | Actions → **Build slides for approval** → Run workflow, with the date |
| Change the content rules | Edit [docs/DAILY_TASK.md](docs/DAILY_TASK.md) |
| Change the time | Edit the cron lines in `publish.yml` and the Claude task's schedule together |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| No PR by 7:45 PM | Check the Claude task's last run. With too little reliable news, the task sends a message instead of a half-done PR |
| Build failed on the PR | Usually a photo that won't download or a headline that's too long. Fix `post.json` and push |
| Merged but nothing posted | Was it merged after 9 PM? Is there a `PAUSED` file? Check the **Publish to Instagram** run and any new issue |
| `Cannot parse access token` | Token type and host don't match. `IG` tokens need `IG_API_HOST=graph.instagram.com` |
| `Container ... failed with status ERROR` | A slide isn't a valid JPEG or its link isn't public. Rebuild the slides |
| More than 5 hashtags | Instagram allows 5; trim the caption in `post.json` |

## Run the generator locally

```bash
pip install cairocffi pillow
python generator/fetch_images.py posts/2026-12-20
python generator/render.py posts/2026-12-20
```

Install the fonts in `fonts/` first so Cairo can find them.

## Project layout

| Path | Purpose |
| --- | --- |
| `docs/DAILY_TASK.md` | Full instructions for the daily Claude task |
| `posts/<date>/` | `post.json`, `img/`, `slides/`, `caption.txt`, `published.json` |
| `generator/fetch_images.py` | Downloads the Pexels/Pixabay photos |
| `generator/render.py` | Draws the cover and story slides, writes the caption |
| `scripts/publish.py` | Posts the carousel through the Instagram API |
| `.github/workflows/build-slides.yml` | Renders slides and comments the preview on each PR |
| `.github/workflows/publish.yml` | Posts between 8 and 9 PM IST |
| `.github/workflows/check-token.yml` | Checks the Instagram token and account ID |
| `brand/` | Logo script and profile picture |
| `fonts/` | Montserrat and Inter |

## Rules the content follows

- Only stories reported by at least 2 reliable, independent sources; sources named on every slide.
- Photos only from Pexels or Pixabay; no news-agency photos and no photos of public figures.
- Neutral wording, no opinions on parties or religions, no medical, financial or legal advice.
- At most 5 hashtags per post (Instagram's limit).
- AI-assisted and human-approved; stated on the cover and in every caption.

## Credits and licences

- Photos: Pexels and Pixabay free licences.
- Fonts: Montserrat and Inter, SIL Open Font License (`fonts/`).

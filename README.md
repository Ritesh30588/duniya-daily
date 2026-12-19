# Duniya Daily

Runs the Instagram news account [@theduniyadaily](https://www.instagram.com/theduniyadaily/) on tech, AI,
India and global markets news. Every day (IST):

- **4 image posts** at 8:00 AM, 11:00 AM, 2:00 PM and 5:00 PM, fully automatic.
- **The 8 PM carousel**: the day's top 9 stories on 10 slides, researched and fact-checked by Claude,
  posted after you approve it with one tap on your phone.
- **A 30-second Reel** at 9:30 PM, made from that carousel, with music.
- **Stories** at 10:00 AM: yesterday's image posts and carousel cover.

That is 6 tiles a day (4 posts, the carousel and the Reel): exactly two rows of the profile grid.
Everything runs on GitHub Actions and the official Instagram API. No phone or server is needed.

Example: [19 Dec 2026](https://www.instagram.com/p/DhIjcK2FtK-/) (`posts/2026-12-19/`).

## Flow

### 8 PM carousel (needs your approval)

```mermaid
flowchart TD
    A["Claude scheduled task<br/>every day, about 7:00 PM IST"] --> B["Read docs/DAILY_TASK.md<br/>and the last 3 days of posts/"]
    B --> C["Research the last 24 hours<br/>2 tech, 2 AI, 2 India, 2 markets, 1 world"]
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

### Image posts, Reel and Stories (automatic)

```mermaid
flowchart TD
    A["GitHub Actions schedule<br/>4 post times + 9:30 PM Reel + 10 AM Stories"] --> S{"Which job?"}
    S -- "10 AM Stories" --> T["Yesterday's image posts from Instagram<br/>+ the carousel cover, on a navy background"]
    S -- "9:30 PM Reel" --> R0{"Today's carousel published?"}
    R0 -- No --> X["Skip"]
    R0 -- Yes --> R1["Cover + first 4 story slides<br/>on a 1080x1920 frame"]
    M["Openverse<br/>a new CC0 / CC BY track"] --> R2
    R1 --> R2["30-second video<br/>next 4 transitions, music credited"]
    S -- "Image post" --> C["Read the news feeds<br/>(feeds.txt)"]
    C --> D["Filter and rank<br/>real news only, no repeats,<br/>slot's category preferred"]
    D --> E{"Fresh story found?"}
    E -- No --> X
    E -- Yes --> Q{"Groq key set?"}
    Q -- Yes --> W["Read the full article<br/>free AI writes headline, summary, caption"]
    W -- "Number not in the article" --> W2["Ask once more"]
    W2 -- "Fails again" --> F
    W -- Accepted --> PH
    W2 -- Accepted --> PH
    Q -- No --> F["Use the feed's title and excerpt"]
    F --> PH["Pexels photo<br/>(PEXELS_API_KEY)"]
    PH --> I["Draw the image<br/>cream or navy tile"]
    T --> P{"Publishing on?<br/>PUBLISH_ENABLED, no PAUSED"}
    R2 --> P
    I --> P
    P -- No --> Y["Keep the files as a run artifact<br/>for 3 days"]
    P -- Yes --> H["Host images on the media branch<br/>video uploads straight to Instagram"]
    H --> L["Wait for the slot time,<br/>publish on Instagram"]
    L -- Success --> N["Save the record and history on main"]
    L -- Failure --> Z["Open a GitHub issue"]
```

## Features

- **4 automatic image posts a day**, each from a different slot category: 8 AM markets, 11 AM tech, 2 PM AI, 5 PM India (a much bigger story from another category can still win).
- **News filter**: skips deals, gift guides, reviews, how-tos, questions, opinion and live blogs; ranks real news higher; never repeats a story used by a post or by the last 3 days' carousels.
- **Free AI writing** (Groq): reads the full article and writes the headline, summary and caption. Any number that isn't in the article gets the answer rejected.
- **Longer story in the caption**: the image shows the short version and says "Read more in the caption" when there is more.
- **Checkerboard grid**: image posts alternate cream and navy; the carousel cover is light and the Reel cover navy.
- **Reel every night**: 30 seconds, 41 transitions used in turn, different free music each time with the artist credited.
- **Morning Stories**: yesterday's posts, styled like posts shared to a Story.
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
| 8:00 AM | Image post (prefers markets news) | `.github/workflows/auto.yml` |
| 10:00 AM | Yesterday's image posts + carousel cover as Stories | same |
| 11:00 AM | Image post (prefers tech) | same |
| 2:00 PM | Image post (prefers AI) | same |
| 5:00 PM | Image post (prefers India) | same |
| ~7:00 PM | Claude researches, writes and fact-checks 9 stories, then opens a PR | Claude scheduled task, [docs/DAILY_TASK.md](docs/DAILY_TASK.md) |
| ~7:40 PM | Photos downloaded, 10 slides rendered, preview commented on the PR | `.github/workflows/build-slides.yml` |
| ~7:45 PM | Push notification to you with the PR link | Claude app |
| Before 8:00 PM | **You merge the PR = approval** | GitHub app on your phone |
| 8:00 PM | Posted to Instagram | `.github/workflows/publish.yml` |
| 8:00-9:00 PM | A later merge is posted within about 15 minutes | same |
| 9:00 PM | Not merged = nothing is posted that day | same |
| 9:30 PM | Reel from today's carousel (only if it was posted) | `.github/workflows/auto.yml` |

GitHub may start a scheduled run late; each run starts a few minutes early and waits for its slot. A run
more than 90 minutes late is skipped, not posted later. A post slot is also skipped when there is no fresh news.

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
| `GROQ_API_KEY` | free, from <https://console.groq.com/keys>. The AI writes the image posts' text. Without it the feed text is used |
| `PEXELS_API_KEY` | free, from <https://www.pexels.com/api/>. Photos for the image posts. Without it a globe graphic is drawn |
| `ANTHROPIC_API_KEY` | optional, paid: Claude writes the text instead of Groq. Leave it out to stay free |

Repository **variables** (same page, Variables tab):

| Variable | What it does |
| --- | --- |
| `PUBLISH_ENABLED` | **Safety switch** for the automatic posts, Reel and Stories: nothing is posted until it is `true` |
| `PUBLISH_POST`, `PUBLISH_REEL`, `PUBLISH_STORY` | set one to `false` to turn just that kind off |
| `IG_API_HOST` | `graph.instagram.com` for Instagram Login tokens (default `graph.facebook.com`) |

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

1. Actions → **Automatic posts, Reel and Stories** → Run workflow, with **dry run** ticked. Try `post`
   with each slot, `reel` (needs today's carousel) and `stories`. The files appear under the run's
   **Artifacts**; the log lists every story skipped and why. Dry runs save nothing.
2. When they look right, set the variable `PUBLISH_ENABLED=true`.
3. Run **Build slides for approval** by hand with an existing date to check rendering.
4. Run **Publish to Instagram** by hand with a date to post it straight away, ignoring the time window.
   Leave a `PAUSED` file in place while testing if you don't want it to go out.

## How it works

### Choosing the news

Claude covers the 24 hours up to 7 PM IST and picks 2 tech, 2 AI, 2 India, 2 global markets and 1 more (usually the biggest world story; a story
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

### Image posts

`scripts/auto.py post` reads `feeds.txt` (tech, AI, India and markets feeds), skips stories older than 18 hours
and filler (`FILLER_TITLE` in `newsbot/news.py`), and skips anything already used: earlier image posts
(`state/history.json`) and the last 3 days' carousels. The rest are ranked by how many outlets carry the story,
the slot's preferred category, news topics (`NEWS_TOPICS`), freshness and how much text the feed gives.

With `GROQ_API_KEY`, `newsbot/writer.py` reads the full article and asks the free model (`openai/gpt-oss-120b`,
change it with the `GROQ_MODEL` variable) for a kicker, headline, summary, caption text, photo search words and 4
hashtags. An answer with a number that isn't in the article is rejected and the model is asked once more; if that
fails too, the outlet's feed text is used. Paywalled pages aren't read. Mistakes are still possible, so look at
the posts now and then.

`newsbot/photos.py` finds a landscape Pexels photo without people for the AI's search words, and never reuses one of
the last 200. `newsbot/single.py` draws the 1080x1350 image. The caption has the full story, the outlet and the
article link (Instagram doesn't make it tappable), the photographer, a follow line and 5 hashtags; text over 2,200
characters is cut at the end of a sentence.

### Profile grid

The first image post of the day is cream, the next navy, and so on; the carousel cover is light and the Reel cover
navy. With 6 tiles a day the 3-wide grid forms a checkerboard. A skipped slot, posting by hand, deleting or pinning
can shift the pattern.

### Reel

`generator/reel.py` puts the carousel cover and the first 4 story slides on a 1080x1920 navy frame (so nothing sits
under Instagram's buttons), adds a slow zoom, and joins them with the next 4 effects from `TRANSITIONS`; the next
Reel carries on from there (`state/reel.json`), so all 41 are used over about 10 days. Music is an instrumental
CC0 or CC BY track from [Openverse](https://openverse.org) not used before, evened out in loudness. **Keep the credit
in the caption: CC BY requires it.** If fetching fails, a file from `assets/music/` is used, else the Reel is silent.
Nobody listens to a track before it is posted, so automated copyright claims are still possible. The video is uploaded
straight to Instagram (resumable upload).

### Stories

At 10 AM, yesterday's image posts are downloaded from Instagram and, with the carousel cover, placed on a navy
background with "YESTERDAY'S NEWS" above. Each Story is recorded in `stories/published.json`, so a rerun only shares
the ones that failed. Tapping a Story doesn't open the post: Instagram only allows that for posts shared in the app.

### Hosting

Instagram downloads each image from a public link. The workflow force-pushes the run's images to the `media`
branch (one commit, replaced every run) and passes their `raw.githubusercontent.com` links, so big files never pile
up in `main`. Only captions, records and history are saved on `main`.

### Publishing the carousel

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
| Change the carousel time | Edit the cron lines in `publish.yml` and the Claude task's schedule together |
| Change the post, Reel or Story times | Edit the cron lines and the `case` list in `auto.yml` together |
| Pause only the automatic posts | Set the variable `PUBLISH_ENABLED=false` |
| Turn one kind off | Set `PUBLISH_POST`, `PUBLISH_REEL` or `PUBLISH_STORY` to `false` |
| Turn fetched music off | Set the variable `MUSIC_FETCH=false` |
| Change the news sources | Edit `feeds.txt` (`<category> <RSS URL>` per line) |
| See why a slot was skipped | Open that run's log: every skipped story and the top 5 ranked are listed |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| No PR by 7:45 PM | Check the Claude task's last run. With too little reliable news, the task sends a message instead of a half-done PR |
| Build failed on the PR | Usually a photo that won't download or a headline that's too long. Fix `post.json` and push |
| Merged but nothing posted | Was it merged after 9 PM? Is there a `PAUSED` file? Check the **Publish to Instagram** run and any new issue |
| `Cannot parse access token` | Token type and host don't match. `IG` tokens need `IG_API_HOST=graph.instagram.com` |
| `Container ... failed with status ERROR` | A slide isn't a valid JPEG or its link isn't public. Rebuild the slides |
| More than 5 hashtags | Instagram allows 5; trim the caption in `post.json` |
| An image post slot posted nothing | Is `PUBLISH_ENABLED=true`? Check the run log for `Not enough fresh news` or a skipped late run |
| Posts have no photo | Add the `PEXELS_API_KEY` secret |
| Captions are the outlet's short excerpt | Add the `GROQ_API_KEY` secret; look for `[writer]` lines in the log |
| No Reel at 9:30 PM | The Reel needs today's carousel to be posted. Look for `[music]` lines if it has no music |
| Reel upload fails with an Instagram Login (`IG`) token | Resumable upload needs a Facebook-login token; use the system-user token |
| No Stories at 10 AM | They need posts from the day before |

## Run the generator locally

Needs Python 3.10+, FFmpeg for the Reel, and the fonts in `fonts/` installed.

```bash
pip install cairocffi pillow
python generator/fetch_images.py posts/2026-12-20        # carousel photos
python generator/render.py posts/2026-12-20              # carousel slides
python scripts/auto.py post --slot 1100                  # one image post from the live feeds
python scripts/auto.py post --slot 0800 --fixture samples/fixture.json   # from saved test stories
python scripts/auto.py reel --no-music                   # Reel from today's posted carousel
python scripts/auto.py stories                           # yesterday's posts as Stories
```

Local runs post nothing, but they do write `state/` history; delete it afterwards.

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
| `.github/workflows/auto.yml` | Image posts, Reel and Stories on schedule |
| `feeds.txt` | News feeds for the image posts |
| `newsbot/news.py` | Feeds, filter, ranking and no-repeat history |
| `newsbot/writer.py` | Reads the article and writes the text with the free AI model |
| `newsbot/photos.py`, `newsbot/single.py` | Pexels photo and the image post drawing |
| `generator/reel.py`, `generator/stories.py` | Reel video and Story images |
| `scripts/auto.py` | Builds an image post, the Reel or the Stories |
| `scripts/publish_media.py` | Posts an image, Reel or Stories through the Instagram API |
| `state/` | History of used stories, photos, music and the next Reel transition |
| `brand/` | Logo script and profile picture |
| `fonts/` | Montserrat and Inter |

## Rules the content follows

- Only stories reported by at least 2 reliable, independent sources; sources named on every slide.
- Photos only from Pexels or Pixabay; no news-agency photos and no photos of public figures.
- Neutral wording, no opinions on parties or religions, no medical, financial or legal advice.
- At most 5 hashtags per post (Instagram's limit).
- AI-assisted and human-approved; stated on the cover and in every caption.

## Credits and licences

- Photos: Pexels and Pixabay free licences; the photographer is named in each image post's caption.
- Music: CC0 or CC BY from Openverse, credited in each Reel's caption.
- Fonts: Montserrat and Inter, SIL Open Font License (`fonts/`).

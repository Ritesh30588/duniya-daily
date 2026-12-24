# Duniya Daily

Runs the Instagram news account [@theduniyadaily](https://www.instagram.com/theduniyadaily/) on tech, AI,
India and global markets news, **fully automatically**. Every day (IST):

- **6 image posts** at 10:00 AM, 11:30 AM, 1:00 PM, 2:30 PM, 4:00 PM and 6:00 PM.
- **The 8 PM carousel**: the day's top 9 stories on 10 slides.
- **Stories** just after 10:00 AM: yesterday's image posts and carousel cover.

That is 7 tiles a day. The Reel is no longer posted on schedule; it can still be made by hand from the Actions tab.

There is no approval step, and nothing is stored: each run makes its post, publishes it and throws the files
away. It runs on GitHub Actions with free services (Groq for the writing, Pixabay and Wikimedia Commons for photos,
Openverse and Wikimedia Commons for music) and the official Instagram API. No Claude subscription, phone, server or database is needed.

## Flow

```mermaid
flowchart TD
    A["GitHub Actions keep run, checks every 5 minutes (daily.yml)<br/>what is due now and not yet on Instagram?<br/>6 image posts · 8 PM carousel · 10 AM Stories"] --> Z0["Delete any temporary media<br/>left by an earlier run"]
    Z0 --> IG["Read the account's recent posts<br/>from Instagram"]
    IG --> S{"Which job?"}

    S -- "Image post" --> C["Read the news feeds (feeds.txt)"]
    S -- "8 PM carousel" --> C
    C --> D["Filter and rank<br/>no filler, nothing already posted"]
    D --> E{"Enough fresh news?<br/>1 for a post, 8+ for the carousel"}
    E -- No --> X["Skip this slot"]
    E -- Yes --> W["Free AI (Groq) reads each article<br/>writes headline, summary, caption"]
    W -- "Number not in the article" --> W2["Ask once more,<br/>else use the feed's text"]
    W --> PH["Photo per story: the article's own picture<br/>else Pixabay / Wikimedia Commons"]
    W2 --> PH
    PH --> G{"Post or carousel?"}
    G -- Post --> I["Draw the image<br/>cream or navy tile"]
    G -- Carousel --> K["Draw cover + 9 slides"]

    S -- "Reel (by hand only)" --> R0{"Today's carousel<br/>on Instagram?"}
    R0 -- No --> X
    R0 -- Yes --> R1["Download its cover + 4 slides"]
    M["Openverse or Wikimedia Commons<br/>a new free-licence track"] --> R2
    R1 --> R2["30-second video<br/>transitions + music"]

    S -- "10 AM Stories" --> T["Download yesterday's posts<br/>from Instagram, put each on navy"]

    I --> P{"PUBLISH_ENABLED = true<br/>and no PAUSED file?"}
    K --> P
    R2 --> P
    T --> P
    P -- No --> Y["Dry run: nothing posted<br/>(manual dry runs keep files 1 day)"]
    P -- Yes --> H["Images get a temporary public link<br/>(throwaway branch)"]
    H --> L["Wait for the slot time,<br/>publish on Instagram"]
    L --> DEL["Delete the temporary link<br/>and all files"]
    L -- Failure --> ISS["Open a GitHub issue with the log"]
```

## Features

- **Fully automatic**: no approval and no manual step.
- **Nothing stored**: no posts, images, history or database are kept. "Already posted" and "yesterday's posts" are read back from Instagram itself.
- **News mix**: image posts prefer markets (10 AM), tech (11:30 AM), nature, history and science (1 PM), AI (2:30 PM), everyday people in India (4 PM) and India news (6 PM); the carousel takes 2 tech, 2 AI, 2 India, 2 global markets and 1 world story.
- **News filter**: skips deals, gift guides, reviews, how-tos, questions, opinion and live blogs; ranks real news higher, stories carried by several outlets first; never repeats a story from the last 3 days' posts, or the same event twice in one carousel. The people and nature slots also skip unverified viral claims, party politics, and stories on religion, sexual violence or suicide.
- **Free AI writing** (Groq): reads the full article and writes the headline, summary and caption. Any number, year, date or quote that isn't in the article gets the answer rejected.
- **The story's own photo on every post and slide**: the picture from the news article, credited on the image ("Photo: Reuters"). If there isn't one, a free photo from Pixabay or Wikimedia Commons.
- **Longer story in the caption**: the image shows the short version and says "Read more in the caption" when there is more.
- **Checkerboard grid**: image posts and the carousel cover alternate cream and navy, each the opposite of the newest tile on the profile.
- **Reel on request** (Actions tab, not scheduled): 30 seconds, 41 transitions in turn, different free music each time with the artist credited.
- **Morning Stories**: yesterday's posts, styled like posts shared to a Story.
- **Safety switches**: nothing posts until `PUBLISH_ENABLED=true`; a `PAUSED` file stops everything; each kind can be turned off.
- **Failure alerts**: a failed run opens a GitHub issue with the log.

## Schedule (IST)

| Time | What is published |
| --- | --- |
| 10:00 AM | Image post (prefers markets news), then yesterday's image posts + carousel cover as Stories (normally 7) |
| 11:30 AM | Image post (prefers tech) |
| 1:00 PM | Image post (animals, nature, history or science) |
| 2:30 PM | Image post (prefers AI) |
| 4:00 PM | Image post (everyday people in India) |
| 6:00 PM | Image post (prefers India news) |
| 8:00 PM | Carousel: cover + 9 stories (the run starts at about 7:40 PM to prepare it) |

GitHub starts scheduled runs late, sometimes by hours, or skips them (on 20 December no scheduled run started for
over 3 hours). So one "keep" run stays up for about 5 hours, checks every 5 minutes, and then starts the next keep run
itself; the 15-minute cron only restarts this chain if it ever breaks. Each check works out what is due from the time of day and what is already on Instagram: a run that starts up to 25 minutes early waits
for the slot, and a missed slot is still posted about an hour late (carousel 2 hours, Stories 4 hours), then skipped. A slot is also
skipped if there isn't enough fresh news: 1 story for a post, 8 for the carousel.

## Set it up

### 1. Instagram token

1. The Instagram account must be a professional account (Creator or Business) and public.
2. At <https://developers.facebook.com/apps>, create an app with **Instagram API with Unified Login**.
3. Create a never-expiring **system-user token** with `instagram_basic` and `instagram_content_publish`.
   (An Instagram Login token starting with `IG` also works for images: set the variable
   `IG_API_HOST=graph.instagram.com`. Reels need the Facebook-login token.)

### 2. Keys

**Settings → Secrets and variables → Actions → Secrets.** Never paste keys into chats or commit them.

| Secret | Where to get it |
| --- | --- |
| `IG_ACCESS_TOKEN` | the token from step 1 |
| `IG_USER_ID` | the Instagram account ID (not the app ID). Run **Check Instagram token** to find it |
| `GROQ_API_KEY` | free: <https://console.groq.com/keys>. Without it the outlet's feed text is used |
| `PIXABAY_API_KEY` | free: sign up at <https://pixabay.com>, then copy the key shown on <https://pixabay.com/api/docs/>. Strongly recommended: without it photos come from Wikimedia Commons, which has fewer news-style photos |
| `PEXELS_API_KEY` | optional: only if you already have one |
| `ANTHROPIC_API_KEY` | optional and paid: Claude writes instead of Groq. Leave it out to stay free |

### 3. Test, then go live

1. **Actions → Duniya Daily → Run workflow**, with **dry run** ticked. Try `post` (each slot) and `carousel`;
   `reel` needs a carousel posted today and `stories` needs posts from yesterday. The files appear under the run's
   **Artifacts** for 1 day, and the log lists every story skipped and why.
2. When they look right, add the **variable** `PUBLISH_ENABLED` = `true`
   (**Settings → Secrets and variables → Actions → Variables**). From then on everything posts by itself.
3. To post one right away, run the workflow with **dry run** unticked.

## How it works

### Choosing the news

`newsbot/news.py` reads every feed in `feeds.txt` (tech, AI, India, markets and world), keeps stories under 18 hours
old (24 for the carousel), and drops filler (`FILLER_TITLE`) and anything similar to a caption line of the account's
posts from the last 3 days. The rest are ranked by how many outlets carry the story, the slot's preferred category,
news topics (`NEWS_TOPICS`: launches, AI, results, deals, regulation, security, markets...), freshness and how much
text the feed gives. Each run's log lists what was skipped and the top 5.

The carousel (`newsbot/carousel.py`) picks 2 tech, 2 AI, 2 India, 2 global markets and 1 world story, stories from
2 or more outlets first; a category short of news is filled from the best of the rest. The biggest story leads and
becomes the cover. With fewer than 8 usable stories there is no carousel that day.

### Writing

With `GROQ_API_KEY`, `newsbot/writer.py` reads the full article and asks the free model (`openai/gpt-oss-120b`;
change it with the `GROQ_MODEL` variable) for a kicker, headline, summary, caption text, photo search words, a hook line, a
question for the comments, search keywords and 3 story-specific hashtags. An answer with a number that isn't in the article is rejected and the model is asked once more; if that
fails too, the outlet's feed text is used. Paywalled pages aren't read. The AI isn't a human editor and can still get
things wrong, so look at the posts now and then; every image post's caption links the original article.

### Images

`newsbot/photos.py` uses each story's own picture: the article page's `og:image`, or the image in the feed, if it is
at least 700 pixels wide and landscape. It is credited on the image as "Photo: <outlet>" and in the caption. If there
is no usable article picture, it searches for the AI's photo words on Pixabay (`PIXABAY_API_KEY`; free, no credit
needed), then on Wikimedia Commons (public domain and CC, with the author credited in the caption), avoiding photos
that look like they show people. If nothing is found, a navy globe graphic is drawn instead.

**Copyright:** article pictures belong to the publisher or its photo agency (Reuters, AP, Getty...). Reusing them, even
with a credit, can bring copyright claims, removed posts or account restrictions on Instagram. To use only free photos,
set the variable `ARTICLE_PHOTOS=false`. `newsbot/single.py` draws the 1080x1350 image post and `generator/render.py` the carousel. The
bot reads the colour of the newest tile on the profile and draws the next one in the opposite colour, so the 3-wide
grid forms a checkerboard even after a skipped slot. Deleting or pinning a post can still shift the pattern.

### Reel

`generator/reel.py` uses today's carousel cover and first 4 slides, downloaded from Instagram, puts each on a
1080x1920 navy frame (so nothing sits under Instagram's buttons), adds a slow zoom, and joins them with 4 of the 41
effects in `TRANSITIONS` (the day of the year picks where to start, so all of them come round). Music is an
instrumental free-licence track from [Openverse](https://openverse.org) or Wikimedia Commons, not one used in the last 30 days' Reels,
evened out in loudness. **Keep the credit in the caption: CC BY requires it.** If fetching fails, a file from
`assets/music/` is used, else the Reel is silent. Nobody listens to a track before it is posted, so automated
copyright claims are still possible. The video is uploaded straight to Instagram.

### Stories

At 10 AM, yesterday's image posts and the carousel's cover are downloaded from Instagram, placed on a navy background
with a line above, and shared as Stories, oldest first. Tapping a Story doesn't open the post: Instagram's API has
no link sticker, so a button names the profile and the account is mentioned there.

### Nothing stored

Each run works in a temporary folder that is deleted at the end. Instagram's API can only take images from a public
link, so the images are pushed to a throwaway branch (`tmp-media-...`), published, and the branch is deleted straight
after; the next run also deletes any branch a failed run left behind. Nothing reaches `main`, and the posts' history
is the Instagram account itself. GitHub keeps each run's log (90 days by default), and manual dry runs keep their
files for 1 day.

## Day to day

| Task | How |
| --- | --- |
| Pause everything | Add an empty `PAUSED` file to the repo root, or set `PUBLISH_ENABLED=false`; undo to resume |
| Turn one kind off | Set the variable `PUBLISH_POST`, `PUBLISH_CAROUSEL`, `PUBLISH_REEL` or `PUBLISH_STORY` to `false` |
| Turn fetched music off | Set the variable `MUSIC_FETCH=false` |
| Post something now | Actions → **Duniya Daily** → Run workflow, dry run unticked |
| Change the news sources | Edit `feeds.txt` (`<category> <RSS URL>` per line) |
| Change the times | Edit `PLAN` and `AT` in `scripts/run.py` |
| See why a slot was skipped | Open that run's log |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| Nothing is posted | Is `PUBLISH_ENABLED` exactly `true`? Is there a `PAUSED` file? Check the latest **Duniya Daily** run and any new issue |
| `Cannot parse access token` | The token type and host don't match. `IG` tokens need `IG_API_HOST=graph.instagram.com` |
| Photos are often off-topic | Add the `PIXABAY_API_KEY` secret; Wikimedia Commons has fewer news-style photos |
| Captions are the outlet's short excerpt | Add the `GROQ_API_KEY` secret; look for `[writer]` lines in the log. On Groq's free plan the bot waits out rate limits, so the carousel takes a few minutes |
| No carousel | Look for `Only N usable stories` in the 7:40 PM run's log |
| No Reel | The Reel needs today's carousel on Instagram. Look for `[music]` lines if it has no music |
| Reel upload fails | Reels use resumable upload, which needs the Facebook-login (system-user) token |
| No Stories | They need posts from the day before |
| A `tmp-media-...` branch is left | It's deleted at the start of the next run, or delete it by hand |

## Customising

| Setting (repository variable) | Default | What it does |
| --- | --- | --- |
| `MAX_AGE_HOURS` | `18` | How old an image post's story can be |
| `REEL_STORY_COUNT` | `4` | Stories in the Reel (plus the cover) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | The free model that writes |
| `ARTICLE_PHOTOS` | `true` | Use each story's own picture; `false` uses only free-licence photos |
| `IG_API_HOST` | `graph.facebook.com` | `graph.instagram.com` for Instagram Login tokens |

Brand colours, fonts and layout are in `generator/render.py` (carousel) and `newsbot/single.py` (image posts).

## Run it on a computer

Needs Python 3.10+, FFmpeg, and the fonts in `fonts/` installed.

```bash
pip install cairocffi pillow
python scripts/run.py post --slot 1300 --dry-run --out out/post     # files in out/post, nothing posted
python scripts/run.py carousel --dry-run --out out/carousel
python scripts/run.py reel --dry-run --out out/reel                 # needs IG_ACCESS_TOKEN
python scripts/run.py stories --dry-run --out out/stories           # needs IG_ACCESS_TOKEN
```

## Project layout

| Path | Purpose |
| --- | --- |
| `.github/workflows/daily.yml` | The whole schedule: image posts, carousel, Reel and Stories |
| `.github/workflows/check-token.yml` | Checks the Instagram token and account ID |
| `scripts/run.py` | Makes one post and publishes it |
| `feeds.txt` | News feeds |
| `newsbot/news.py` | Feeds, filter and ranking |
| `newsbot/writer.py` | Reads the article and writes the text with the free AI model |
| `newsbot/photos.py` | The story's own picture, or a free photo (Pixabay, Wikimedia Commons) |
| `newsbot/single.py`, `generator/render.py` | Image post and carousel drawing |
| `newsbot/carousel.py` | Picks and writes the carousel's 9 stories |
| `generator/reel.py`, `generator/stories.py` | Reel video and Story images |
| `newsbot/ig.py` | Instagram API: read recent posts, publish |
| `newsbot/hosting.py` | Temporary public links for images |
| `posts/2026-12-19/` | The first carousel, from before posting went fully automatic |

## Rules the content follows

- Sources named on every slide and post; stories from several outlets preferred.
- Each story's own picture, credited to the outlet; otherwise free-licence photos, CC ones credited.
- Neutral wording, no opinions, no investment advice.
- At most 4 hashtags per post: up to 3 specific to the story (names, companies, places, events) plus #DuniyaDaily; generic tags like #News or #India are dropped.
- Captions start with a hook line, end with a question for the comments, and carry a [keyword line] for Instagram search.
- AI-assisted, stated in every caption.

## Credits and licences

- Photos: the news outlets' own pictures (credited on each image), or Pixabay / Wikimedia Commons free licences.
- Music: free licences from Openverse or Wikimedia Commons, credited in each Reel's caption.
- Fonts: Montserrat and Inter, SIL Open Font License (`fonts/`).

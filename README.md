# Duniya Daily

Automation and archive for the Instagram news account [@theduniyadaily](https://www.instagram.com/theduniyadaily/):
the day's top world, tech, AI and India stories as a carousel, every evening at 8 PM IST.

## How a day runs (IST)

| Time | What happens | Where |
| --- | --- | --- |
| 7:00 PM | Claude researches the last 24 hours, picks 9 stories with 2+ sources each, fact-checks them, and writes `posts/<date>/post.json` | Claude scheduled task ([docs/DAILY_TASK.md](docs/DAILY_TASK.md)) |
| ~7:40 PM | A pull request opens; the build workflow downloads Pexels photos, renders 10 slides (cover + 9 stories) and comments a preview | `.github/workflows/build-slides.yml` |
| Before 8:00 PM | **You merge the pull request in the GitHub app = approval** | your phone |
| 8:00 PM | Posted to Instagram through the official API | `.github/workflows/publish.yml` |
| 8:00-9:00 PM | A later merge is posted within about 15 minutes | same |
| 9:00 PM | Not merged = nothing is posted that day | same |

To ask for a change instead of approving, comment on the pull request.

## Archive

Every post lives in `posts/<YYYY-MM-DD>/`:

- `post.json`: stories, sources, photo links and caption
- `img/`: the free-licence photos used
- `slides/01.jpg ...`: the exact slides posted (1080x1350)
- `caption.txt`: the exact caption
- `published.json`: the Instagram link and time once posted

## Stop switch

Add an empty file named `PAUSED` to the repository root to stop all posting. Delete it to start again.

## One-time setup

Repository secrets (Settings → Secrets and variables → Actions):

| Secret | What it is |
| --- | --- |
| `IG_USER_ID` | optional; looked up from the token when missing |
| `IG_ACCESS_TOKEN` | a long-lived Instagram User access token with `instagram_business_basic` and `instagram_business_content_publish` |
| `GH_PAT` | a fine-grained token for this repository with "Secrets: Read and write", used only to refresh the Instagram token every 2 weeks |

## Rules the content follows

- Only stories reported by at least 2 reliable, independent sources; sources named on every slide.
- Photos only from Pexels or Pixabay; no news-agency photos and no photos of public figures.
- Neutral wording, no opinions on parties or religions, no medical, financial or legal advice.
- At most 5 hashtags per post (Instagram's limit).
- AI-assisted and human-approved; stated on the cover and in every caption.

## Run the generator locally

```
pip install cairocffi pillow
python generator/fetch_images.py posts/2026-12-20
python generator/render.py posts/2026-12-20
```

Fonts: Montserrat and Inter (SIL Open Font License), in `fonts/`.

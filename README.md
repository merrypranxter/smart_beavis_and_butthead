# Smart Beavis & Butt-Head

A retro, text-only blog where a **galaxy-brained** Beavis & Butt-Head sit in a
braintrust and argue about profoundly dumb questions in profoundly smart words.
Old-school MySpace / Angelfire vibes. No images anywhere — it's pure text art.

Each blog post is just a `.txt` file (a transcript exported from your COLLABOR8 AI
app). Drop a new `.txt` into `posts/`, and it shows up as a post. That's the whole
workflow.

---

## Add a new post (the only thing you need to know)

1. Save your COLLABOR8 transcript as a `.txt` file.
2. Name it like `YYYY-MM-DD-topic.txt` — for example `2026-08-01-cats-or-dogs.txt`.
   (The date at the front sets the post date and keeps the newest post on top.
   A date is optional but recommended.)
3. Put it in the **`posts/`** folder.
4. Commit / upload it (you can do this right here on GitHub — click **Add file →
   Upload files** — no need to touch any code).

The site rebuilds itself automatically and the new post goes live in about a
minute. Heh heh.

---

## The transcript format

The parser is lenient, but this is what it looks for (it matches what your app
already exports):

```
COLLABOR8 AI — Butts or Boobs?        <- line 1: the title (topic after the — )
Style: Braintrust Jam | Mode: ShootTheShit   <- optional: shown as little tags
Date: 2026-07-25                       <- optional: overrides the filename date

GENIUS BEAVIS                          <- an ALL-CAPS line = a new speaker turn
Heh heh... his whole speech goes here...

THE ERUDITE BUTTHEAD                   <- next ALL-CAPS line = next turn
Uh huh huh. His reply goes here...

FINAL CONSENSUS REPORT                 <- also just an ALL-CAPS header
#### **1. Strongest Shared Conclusions**   <- markdown works in here
*   **Point:** bullet lists, **bold**, *italics* all render.
```

Rules in plain English:
- **First line** is the title. Whatever comes after an `—` (em dash) becomes the
  short headline shown on the homepage.
- A **line in ALL CAPS** (with a blank line above it) starts a new speaker turn.
  `GENIUS BEAVIS`, `THE ERUDITE BUTTHEAD`, `THE GREAT CORNHOLIO`, and
  `FINAL CONSENSUS REPORT` each get their own color/avatar automatically.
- Inside a turn you can use light **Markdown**: `#### headings`, `*   bullets`,
  `**bold**`, `*italics*`, and `` `code` ``.
- Everything is text — no images, ever.

---

## Preview it on your own computer (optional)

You need Python 3 (no other installs — it's standard library only).

```bash
python3 build.py                 # builds the site into docs/
python3 -m http.server -d docs   # then open http://localhost:8000
```

---

## Putting it online (one-time setup)

The finished site is generated into the **`docs/`** folder, and a GitHub Action
rebuilds it automatically on every push. To publish it with **GitHub Pages**:

1. Go to the repo's **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **Deploy from a branch**.
3. Set the branch to **`claude/beavis-butthead-text-blog-mpuwik`** and the folder
   to **`/docs`**, then **Save**.
4. Wait a minute; your site appears at
   `https://<your-username>.github.io/smart_beavis_and_butthead/`.

> Later, if you merge this into your `main` branch, just re-point Pages at
> `main` + `/docs`.

**Prefer somewhere else?** The whole `docs/` folder is self-contained, so you can
drag-and-drop it onto a host like [Neocities](https://neocities.org) (extremely
on-theme) and it'll just work.

---

## What's in here

```
build.py                  the generator (pure Python, no dependencies)
posts/                    your .txt transcripts  <-- add posts here
assets/style.css          the retro-but-readable styling
assets/retro.js           visitor counter, guestbook, random button, chiptune
docs/                     the generated website (auto-built; served by Pages)
.github/workflows/        the action that rebuilds docs/ on push
```

## A couple of honest notes

- The **visitor counter** and **guestbook** are for fun and live only in *your own
  browser* (via `localStorage`). There's no server, and nothing is collected or
  sent anywhere.
- The **"play tunes"** button synthesizes a dumb little chiptune in your browser —
  no audio files, and it stays off until you click it.

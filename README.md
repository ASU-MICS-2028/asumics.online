# asumics.online

The homepage of the Ashesi MSc/MPhil Intelligent Computing Systems Class of 2028, live at https://asumics.online.

Everything on the page comes from the files in `data/`. A push to `main` rebuilds the page on the class Coolify. Every pull request is checked by GitHub Actions first.

## Changing your entry

Your entry is `data/people/<your-id>.json`, and it's yours. Edit it on GitHub (the pencil icon), then open a pull request. The check on the pull request tells you if something is wrong before anything goes live.

- Write in the third person, in plain English, and only claim what your own LinkedIn, site or GitHub backs up.
- No emails, phone numbers, birthdays or addresses. The build refuses anything that looks like an email or phone number.
- `areas` must come from the filters in `data/site.json` (`AI/ML`, `Software`, `Cloud`, `Security`, `Data`, `Research`).
- Your photo: add `static/people/<your-id>.jpg` (or `.png` / `.webp`), cropped square, about 400×400 and under 300 KB. Without one, the page uses your GitHub profile picture, and initials if that fails.
- Links must start with `https://`.

Publications, courses and groups are in `data/publications.json`, `data/courses.json` and `data/groups.json`. The section text, stats and programme are in `data/site.json`.

## Running it locally

```bash
python3 build.py            # check the data and build dist/
python3 build.py --check    # check only
python3 -m http.server -d dist 8000
```

It needs Python 3.9 or later and nothing else. On the server, the `Dockerfile` runs the same build and serves `dist/` with nginx. `src/` holds the page template, styles and the small script that runs the search, filters and profile pop-up.

`static/og.png` is the preview image link-sharing sites show. It was made once from the hero; remake it by hand if the hero changes.

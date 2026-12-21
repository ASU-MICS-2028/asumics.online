"""Build asumics.online from the files in data/ into dist/.

    python3 build.py          check the data and build dist/
    python3 build.py --check  check the data only

Standard library only. Any problem in the data stops the build with a list of what's wrong,
so a bad pull request fails CI instead of breaking the live page.
"""
import html, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA, SRC, DIST = ROOT / "data", ROOT / "src", ROOT / "dist"
PHOTOS = ROOT / "static" / "people"  # optional <id>.jpg/.png/.webp; served from /people/
PHOTO_TYPES, PHOTO_MAX_KB = {".jpg", ".jpeg", ".png", ".webp"}, 300
PUB_STATUSES = {None, "Accepted", "In preparation", "Dataset", "Conference paper"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
URL = re.compile(r"^(https://[^\s\"'<>]+|#[a-z0-9-]+)$")
SLUG = re.compile(r"^[a-z][a-z0-9-]*$")

errors = []


def need(cond, where, msg):
    if not cond:
        errors.append(f"{where}: {msg}")


def check_strings(obj, where):
    """No contact details anywhere in the data, whatever field they sneak into."""
    if isinstance(obj, str):
        for m in EMAIL.finditer(obj):
            # a URL path like github.com/@user is fine; an address is not
            if not obj[:m.start()].rstrip().endswith(("/", "=")):
                need(False, where, f"looks like an email address: {m.group()!r}")
        digits = [m.group() for m in PHONE.finditer(obj) if "http" not in obj and len(re.sub(r"\D", "", m.group())) >= 9]
        need(not digits, where, f"looks like a phone number: {digits}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_strings(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_strings(v, f"{where}[{i}]")


def is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


def load():
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))
    site = read(DATA / "site.json")
    people = []
    for f in sorted((DATA / "people").glob("*.json")):
        try:
            people.append((f, read(f)))
        except json.JSONDecodeError as e:
            need(False, f.name, f"not valid JSON ({e})")
    return site, people, read(DATA / "publications.json"), read(DATA / "courses.json"), read(DATA / "groups.json")


def validate(site, people, pubs, courses, groups):
    filters = site.get("filters", [])
    need(filters[:1] == ["All"], "site.json", 'filters must start with "All"')
    ids = set()
    for f, p in people:
        w = f"people/{f.name}"
        for k in ("id", "name", "github", "avatar", "focus", "one_liner"):
            need(isinstance(p.get(k), str) and p[k].strip(), w, f'"{k}" is missing or empty')
        pid = p.get("id", "")
        need(SLUG.match(pid or ""), w, '"id" must be lowercase letters, digits or dashes')
        need(f.stem == pid, w, f'file name must match "id" ({pid}.json)')
        need(pid not in ids, w, f'"id" {pid!r} is used twice')
        ids.add(pid)
        need(isinstance(p.get("areas"), list) and p["areas"], w, '"areas" needs at least one filter')
        for a in p.get("areas") or []:
            need(a in filters[1:], w, f'area {a!r} is not one of {filters[1:]}')
        need(p.get("track") in (None, "Cybersecurity"), w, '"track" must be null or "Cybersecurity"')
        need(is_str_list(p.get("profile")) and p["profile"], w, '"profile" must be a list of paragraphs')
        for k in ("now", "before", "education", "recognition"):
            need(is_str_list(p.get(k, None)), w, f'"{k}" must be a list of strings (can be empty)')
        need(URL.match(p.get("avatar", "")), w, '"avatar" must be an https URL')
        for i, l in enumerate(p.get("links") or []):
            need(isinstance(l, dict) and l.get("label") and URL.match(l.get("url", "")), w, f"links[{i}] needs a label and an https URL")
        need(p.get("note") is None or isinstance(p["note"], str), w, '"note" must be null or text')
        check_strings(p, w)
    for i, p in enumerate(pubs):
        w = f"publications.json[{i}]"
        for k in ("year", "title", "authors", "venue"):
            need(isinstance(p.get(k), str) and p[k].strip(), w, f'"{k}" is missing')
        need(URL.match(p.get("url", "")), w, '"url" must be https or a #section link')
        need(p.get("status") in PUB_STATUSES, w, f'"status" must be one of {sorted(s for s in PUB_STATUSES if s)} or null')
    for i, c in enumerate(courses):
        w = f"courses.json[{i}]"
        for k in ("code", "name", "summary"):
            need(isinstance(c.get(k), str) and c[k].strip(), w, f'"{k}" is missing')
        for j, l in enumerate(c.get("links") or []):
            need(l.get("label") and URL.match(l.get("url", "")), w, f"links[{j}] needs a label and an https URL")
    for i, g in enumerate(groups):
        w = f"groups.json[{i}]"
        need(isinstance(g.get("course"), str), w, '"course" is missing')
        for t in g.get("teams", []):
            need(t.get("name") and is_str_list(t.get("members")), w, "each team needs a name and members")
    for f in PHOTOS.glob("*"):
        if f.name.startswith("."):
            continue
        w = f"static/people/{f.name}"
        need(f.suffix.lower() in PHOTO_TYPES, w, f"photos must be one of {sorted(PHOTO_TYPES)}")
        need(f.stem in ids, w, f'"{f.stem}" is not anyone\'s id; name the photo after the id in data/people/')
        need(f.stat().st_size <= PHOTO_MAX_KB * 1000, w, f"photo is over {PHOTO_MAX_KB} KB; crop it square and save it at about 400x400")
    for name, obj in (("site.json", site), ("publications.json", pubs), ("courses.json", courses), ("groups.json", groups)):
        check_strings(obj, name)


# ---------- rendering ----------

e = lambda s: html.escape(str(s), quote=True)


def initials(name):
    caps = [w[0] for w in name.split() if w[:1].isupper()]
    return (caps[0] + caps[-1]) if len(caps) > 1 else "".join(caps)


def link(label, url, cls=""):
    ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return f'<a href="{e(url)}"{ext}{cls}>{e(label)}</a>'


def photo(p):
    """The photo in static/people/ if there is one, otherwise the GitHub profile picture."""
    local = [f for f in PHOTOS.glob(p["id"] + ".*") if f.suffix.lower() in PHOTO_TYPES]
    return f"/people/{local[0].name}" if local else p["avatar"]


def avatar(p, size):
    # Initials sit underneath; the photo covers them, and removes itself if it fails to load.
    return (f'<span class="av"><span aria-hidden="true">{e(initials(p["name"]))}</span>'
            f'<img src="{e(photo(p))}" alt="{e(p["name"])}" width="{size}" height="{size}" loading="lazy" decoding="async" '
            f'onerror="this.remove()"></span>')


def hero_net():
    pts = [(60, 70), (120, 40), (180, 95), (240, 50), (300, 85), (350, 35), (400, 80), (150, 150), (220, 140),
           (290, 160), (360, 130), (540, 60), (560, 170), (90, 130), (30, 190), (520, 210)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (2, 7), (7, 8), (8, 9), (9, 10), (10, 6), (4, 9),
             (13, 7), (0, 13), (13, 14), (6, 11), (11, 12), (10, 12), (12, 15), (3, 8)]
    lines = "".join(f'<line x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}"/>' for a, b in edges)
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#fff" stroke="none"/>' for x, y in pts)
    return lines + dots


def render(site, people, pubs, courses, groups):
    S = site["sections"]
    stats = "".join(f'<div><strong>{e(s["value"])}</strong>{e(s["label"])}</div>' for s in site["stats"])
    nav = "".join(f'<a href="{e(h)}">{e(t)}</a>' for t, h in site["nav"])
    chips = "".join(f'<button class="chip" type="button" aria-pressed="{str(a == "All").lower()}" data-a="{e(a)}">{e(a)}</button>'
                    for a in site["filters"])
    cards = "".join(
        f'<article class="p" id="p-{e(p["id"])}" data-id="{e(p["id"])}"><header>{avatar(p, 52)}'
        f'<div><h3>{e(p["name"])}</h3><div class="tag">{e(p["focus"])}</div></div></header>'
        f'<p class="one">{e(p["one_liner"])}</p>'
        f'<div class="tags">{"".join(f"<span>{e(a)}</span>" for a in p["areas"])}</div>'
        f'<button type="button" class="more" data-id="{e(p["id"])}">Read full profile</button></article>'
        for p in people)
    pub_rows = "".join(
        f'<div class="pub"><div class="y">{e(p["year"])}</div><div><h3>{link(p["title"], p["url"])}'
        + (f'<span class="st{" ip" if p["status"] == "In preparation" else ""}">{e(p["status"])}</span>' if p.get("status") else "")
        + f'</h3><p>{e(p["authors"])} · {e(p["venue"])}</p></div></div>'
        for p in pubs)
    course_rows = "".join(
        f'<div class="course"><div class="c">{e(c["code"])}<small>{e(c["name"])}</small></div><div><p>{e(c["summary"])}</p>'
        + (f'<div class="links">{"".join(link(l["label"], l["url"]) for l in c["links"])}</div>' if c.get("links") else "")
        + "</div></div>"
        for c in courses)
    group_cards = "".join(
        f'<div class="g"><h3>{e(g["course"])}</h3>'
        + "".join(f'<div><b>{e(t["name"])}</b> · {e(", ".join(t["members"]))}</div>' for t in g["teams"])
        + "</div>"
        for g in groups)
    conc = "".join(f'<div><h3>{e(c["name"])}</h3><p>{e(c["courses"])}</p></div>' for c in site["programme"]["concentrations"])

    # What the dialog and search need, embedded once. "</" is escaped so text can't close the script tag.
    client = [{k: p[k] for k in ("id", "name", "avatar", "focus", "one_liner", "profile", "now", "before",
                                 "education", "recognition", "links", "note", "areas")} | {"ini": initials(p["name"]), "avatar": photo(p)}
              for p in people]
    client_json = json.dumps(client, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    url = f'https://{site["domain"]}/'
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": site["title"],
          "itemListElement": [{"@type": "ListItem", "position": i + 1,
                               "item": {"@type": "Person", "name": p["name"], "url": f"{url}#{p['id']}",
                                        "sameAs": [l["url"] for l in p["links"] if l["url"].startswith("http")],
                                        "affiliation": {"@type": "CollegeOrUniversity", "name": "Ashesi University"}}}
                              for i, p in enumerate(people)]}
    ld_json = json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    out = (SRC / "template.html").read_text(encoding="utf-8")
    for k, v in {
        "TITLE": e(site["title"]), "TAGLINE": e(site["tagline"]), "URL": e(url),
        "STYLE": (SRC / "style.css").read_text(encoding="utf-8"), "SCRIPT": (SRC / "app.js").read_text(encoding="utf-8"),
        "NAV": nav, "STATS": stats, "NET": hero_net(), "CHIPS": chips, "CARDS": cards, "PUBS": pub_rows,
        "COURSES": course_rows, "GROUPS": group_cards, "CONC": conc,
        "CLASS_TITLE": e(S["class"]["title"]), "CLASS_LEAD": e(S["class"]["lead"]),
        "RESEARCH_TITLE": e(S["research"]["title"]), "RESEARCH_LEAD": e(S["research"]["lead"]),
        "WORK_TITLE": e(S["work"]["title"]), "WORK_LEAD": e(S["work"]["lead"]),
        "GROUPS_TITLE": e(S["groups"]["title"]), "GROUPS_LEAD": e(S["groups"]["lead"]),
        "PROGRAMME_TITLE": e(S["programme"]["title"]), "PROGRAMME_LEAD": e(site["programme"]["intro"]),
        "FOOTER": e(site["footer"]), "ORG": e(site["links"]["github_org"]), "PROGRAMME_URL": e(site["links"]["programme"]),
        "PEOPLE_JSON": client_json, "LD_JSON": ld_json,
    }.items():
        out = out.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_]+\}\}", out)
    need(not left, "src/template.html", f"placeholders with no value: {left}")
    return out


def main():
    site, people_files, pubs, courses, groups = load()
    validate(site, people_files, pubs, courses, groups)
    people = sorted((p for _, p in people_files), key=lambda p: p["name"].lower())
    if not errors:
        page = render(site, people, pubs, courses, groups)
    if errors:
        print("The data has problems:\n  " + "\n  ".join(errors), file=sys.stderr)
        sys.exit(1)
    print(f"ok: {len(people)} people, {len(pubs)} publications, {len(courses)} courses, {len(groups)} group sets")
    if "--check" in sys.argv:
        return
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "static", DIST)
    (DIST / "index.html").write_text(page, encoding="utf-8")
    url = f'https://{site["domain"]}/'
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {url}sitemap.xml\n")
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{url}</loc></url></urlset>\n')
    print(f"built {DIST}")


if __name__ == "__main__":
    main()

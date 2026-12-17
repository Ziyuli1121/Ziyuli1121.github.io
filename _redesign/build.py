"""Build the local redesign from the current website's content."""

import argparse
import fcntl
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path
from time import perf_counter
from urllib.parse import urljoin, urlsplit

import markdown
import yaml
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup
from PIL import Image, ImageOps
from pybtex.database import BibliographyData, Entry, Person, parse_string


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"
PAGES = ROOT / "_pages"
NAV = [("About", "/"), ("Portfolio", "/portfolio/"), ("Writing / Notes", "/blogs/")]


def frontmatter(path):
    source = path.read_text(encoding="utf-8")
    if source.startswith("---\n"):
        end = re.search(r"^---[ \t]*$", source[4:], re.MULTILINE)
        if end is None:
            raise ValueError(f"Unclosed front matter in {path}")
        header = source[4:4 + end.start()]
        return yaml.safe_load(header) or {}, source[4 + end.end():].lstrip("\n")
    return {}, source


def as_html(source):
    return Markup(markdown.markdown(source, extensions=["extra", "sane_lists"]))


def local_url(path):
    if urlsplit(str(path)).scheme or str(path).startswith("//"):
        return str(path)
    return "/" + str(path).lstrip("/")


def static_fragment(path, year):
    """Read the original Writing/poetry content while dropping the old presentation."""
    metadata, source = frontmatter(path)
    source = re.sub(r"""\{\{\s*(['"])([^'"]+)\1\s*\|\s*relative_url\s*\}\}""", r"\2", source)
    source = re.sub(r"""\{\{\s*site\.time\s*\|\s*date:\s*["']%Y["']\s*\|\s*minus:\s*(\d+)\s*\}\}""",
                    lambda match: str(year - int(match[1])), source)
    fragment = BeautifulSoup(as_html(source), "html.parser")
    for element in fragment.select("style, script, .interests-more > summary svg"):
        element.decompose()
    return metadata, fragment


def format_notes(writing):
    """Show a shared year once, keeping the full date in every row for screen readers."""
    section = writing.select_one(".notes-section")
    dates = section.select(".blogs-list th")
    parts = [re.fullmatch(r"(.+), (\d{4})", cell.get_text(strip=True)) for cell in dates]
    if not all(parts) or len({part[2] for part in parts}) != 1:
        return Markup(str(section))

    label = writing.new_tag("span", attrs={"class": "notes-year", "aria-hidden": "true"})
    label.string = parts[0][2]
    section.h2.insert_after(label)
    for cell, part in zip(dates, parts):
        cell.string = part[1]
        suffix = writing.new_tag("span", attrs={"class": "visually-hidden"})
        suffix.string = ", " + part[2]
        cell.append(suffix)
    return Markup(str(section))


def citation_text(key, entry, authors):
    """Keep site presentation fields and contribution markers out of exported citations."""
    keys = ("title", "journal", "booktitle", "year", "volume", "number", "pages",
            "publisher", "doi", "eprint", "archiveprefix", "primaryclass", "url")
    fields = {k: entry.fields[k] for k in keys if k in entry.fields}
    fields["title"] = "{" + fields["title"] + "}"
    citation = Entry(entry.type, fields=fields, persons={"author": [Person(a["name"]) for a in authors]})
    return BibliographyData(entries={key: citation}).to_string("bibtex").strip()


def publications(owner):
    _, source = frontmatter(ROOT / "_bibliography/papers.bib")
    result = []
    for key, entry in parse_string(source, "bibtex").entries.items():
        fields = entry.fields
        if fields.get("selected", "").lower() != "true":
            continue
        authors = []
        for person in entry.persons.get("author", []):
            parts = person.first_names + person.middle_names + person.prelast_names + person.last_names
            display = " ".join(parts)
            marks = re.search(r"[*∗†‡§¶‖]+$", display)
            name = display[:marks.start()] if marks else display
            if person.lineage_names:
                name += ", " + " ".join(person.lineage_names)
            authors.append(dict(name=name, mark=marks[0] if marks else "", own=name == owner))
        venue = fields.get("venue_display") or " ".join(filter(None, [
            fields.get("journal") or fields.get("booktitle"), fields.get("year")]))
        arxiv = fields.get("arxiv_url") or ("https://arxiv.org/abs/" + fields["arxiv"] if fields.get("arxiv") else "")
        paper_url = urljoin("/assets/html/", fields["html"]) if fields.get("html") else None
        doi = "https://doi.org/" + fields["doi"] if fields.get("doi") else None
        links = [(label, url) for label, url in [
            ("Paper", paper_url),
            ("arXiv", arxiv), ("Code", fields.get("code")), ("Project", fields.get("project")),
            ("PDF", fields.get("pdf")), ("DOI", doi if not paper_url else None)
        ] if url]
        preview = fields.get("preview", "")
        if preview and not urlsplit(preview).scheme and not preview.startswith("/"):
            preview = "/assets/img/publication_preview/" + preview
        result.append(dict(key=key, title=fields["title"], venue=venue, authors=authors, preview=preview,
                           url=paper_url or arxiv or fields.get("pdf") or doi, summary=fields.get("summary"),
                           diagram=fields.get("diagram"), bibtex=citation_text(key, entry, authors),
                           year=fields.get("year", ""), links=links))
    return sorted(result, key=lambda paper: paper["year"], reverse=True)


def news_items():
    items = []
    for path in (ROOT / "_news").glob("*.md"):
        meta, source = frontmatter(path)
        day = date.fromisoformat(str(meta["date"])[:10])
        body = as_html(source)
        title = meta.get("title")
        if not title or title == ".":
            title = day.strftime("%B %d, %Y").replace(" 0", " ")
        items.append(dict(day=day, title=title, body=body, inline=meta.get("inline", False),
                          url=meta.get("permalink") or f"/news/{path.stem}/"))
    return sorted(items, key=lambda item: item["day"], reverse=True)


def image_assets(url, output):
    if not url:
        return None
    url = local_url(url)
    if urlsplit(url).netloc:
        return dict(src=url, srcset="", width=None, height=None)
    original = ROOT / url.lstrip("/")
    digest = hashlib.sha256(original.read_bytes()).hexdigest()[:16]
    cache = HERE / ".image-cache"
    cache.mkdir(exist_ok=True)
    variants = []
    with Image.open(original) as image:
        photo = ImageOps.exif_transpose(image)
        for width in sorted({min(photo.width, limit) for limit in (320, 640, 1280)}):
            filename = f"{original.stem}-{digest}-{width}.webp"
            saved = cache / filename
            if not saved.is_file():
                thumb = photo.copy()
                thumb.thumbnail((width, photo.height), Image.Resampling.LANCZOS)
                thumb.save(saved, "WEBP", quality=86, method=4)
            shutil.copyfile(saved, output / "media" / filename)
            variants.append(f"/media/{filename} {width}w")
        return dict(src=url, srcset=", ".join(variants), width=photo.width, height=photo.height)


def xml_file(root, output):
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)


def render_site(output):
    config = yaml.safe_load((ROOT / "_config.yml").read_text())
    socials = yaml.safe_load((ROOT / "_data/socials.yml").read_text())
    cv = {section["title"]: section["contents"] for section in yaml.safe_load((ROOT / "_data/cv.yml").read_text())}
    person = {field["name"]: field["value"] for field in cv["General Information"]}
    name = person["Full Name"]
    origin = config["url"].rstrip("/")
    year = date.today().year
    email = person["Email"]
    contacts = [("email", f"Email {email}", f"mailto:{email}")]
    contacts.extend((label.lower(), label, base + socials[key]) for label, key, base in [
        ("GitHub", "github_username", "https://github.com/"),
        ("LinkedIn", "linkedin_username", "https://www.linkedin.com/in/"),
        ("X", "x_username", "https://x.com/"),
    ] if socials.get(key))
    cv_url = local_url(socials["cv_pdf"])
    home, bio = frontmatter(PAGES / "about.md")
    news = news_items()
    papers = publications(name)
    projects = cv["Projects"]
    writing_meta, writing = static_fragment(PAGES / "blogs.md", year)
    poem_meta, poem = static_fragment(PAGES / "kaili-blues-poetry.md", year)
    old_home = BeautifulSoup((ROOT / "_layouts/about.liquid").read_text(), "html.parser")
    visitor_map = config.get("visitor_map")
    quote = old_home.select_one(".clustrmaps-quote")

    shutil.copytree(HERE / "static", output / "static")
    (output / "media").mkdir()
    portrait = image_assets("/assets/img/" + home["profile"]["image"], output)
    for paper in papers:
        paper["image"] = image_assets(paper["preview"], output)
    for project in projects:
        project["picture"] = image_assets(project.get("image"), output)

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.globals.update(name=name, contacts=contacts, cv_url=cv_url, nav=NAV,
                       origin=origin, portrait=portrait, year=year, lang=config["lang"],
                       description="Ziyu Li is a PhD student at CUHK researching multimodal generative modeling and reinforcement learning.")
    env.filters["local_url"] = local_url
    routes = []
    assets = {"/assets/pdf/CV.source.json", "/assets/pdf/RESUME.pdf", "/RESUME.pdf", "/RESUME.markdown"}

    def page(url, template, title, active="/", **context):
        destination = output / url.lstrip("/")
        if url.endswith("/"):
            destination /= "index.html"
        destination.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template).render(url=url, title=title, active=active, **context)
        document = BeautifulSoup(html, "html.parser")
        for heading in document.select(".article > h1, .blog-title"):
            if heading.get_text(strip=True).startswith("《"):
                heading["class"] = [*heading.get("class", []), "opening-bracket"]
        external = config["external_links"]
        for anchor in document.select("a[href]"):
            link = urlsplit(anchor["href"])
            if external["enabled"] and link.scheme in ("http", "https") and link.hostname != urlsplit(origin).hostname:
                anchor["target"] = external["target"]
                anchor["rel"] = external["rel"].split()
        destination.write_text(str(document) + "\n", encoding="utf-8")
        routes.append(url)
        for element in document.select("[href], [src]"):
            link = urlsplit(element.get("href") or element.get("src") or "")
            if not link.netloc and link.path.startswith("/assets/"):
                assets.add(link.path)

    page("/", "home.html", "About", bio=as_html(bio), papers=papers, news=news,
         author_limit=config.get("max_author_limit") or 1000, quote=quote.get_text(strip=True) if quote else "",
         visitor_map=visitor_map)
    page("/portfolio/", "portfolio.html", "Portfolio", "/portfolio/", projects=projects, honors=cv["Honors and Awards"])
    page(writing_meta["permalink"], "writing.html", writing_meta["title"], "/blogs/",
         notes=format_notes(writing), interests=Markup(str(writing.select_one(".interests-section"))))
    page(poem_meta["permalink"], "article.html", poem_meta["title"], "/blogs/", body=Markup(str(poem)),
         parent=("Writing / Notes", "/blogs/"), content_lang="zh-Hans")
    page("/news/", "news.html", "News", news=news)
    for item in news:
        page(item["url"], "article.html", item["title"], body=item["body"], parent=("News", "/news/"), content_lang="en")
    for old, target in [("/projects/", "/portfolio/#projects"), ("/honor/", "/portfolio/#honors")]:
        page(old, "redirect.html", "Portfolio", target=target)
    page("/404.html", "not-found.html", "Page not found")
    if visitor_map:
        (output / "visitor-map.html").write_text(env.get_template("map.html").render(visitor_map=visitor_map), encoding="utf-8")

    (output / "robots.txt").write_text(f"User-agent: *\nDisallow:\n\nSitemap: {origin}/sitemap.xml\n")
    # The existing Atom subscription covers blog posts. Writing links and News are separate collections.
    feed = ET.Element("feed", xmlns="http://www.w3.org/2005/Atom")
    ET.SubElement(feed, "title").text = name
    ET.SubElement(feed, "id").text = origin + "/feed.xml"
    ET.SubElement(feed, "link", href=origin + "/feed.xml", rel="self")
    ET.SubElement(feed, "link", href=origin + "/")
    ET.SubElement(ET.SubElement(feed, "author"), "name").text = name
    posts = sorted((ROOT / "_posts").glob("*.md"), reverse=True)
    feed_dates = []
    for path in posts:
        meta, body = frontmatter(path)
        post_date, slug = path.stem[:10], path.stem[11:]
        url = meta.get("permalink") or f"/blog/{post_date[:4]}/{slug}/"
        page(url, "article.html", meta["title"], "/blogs/", body=as_html(body), parent=("Writing / Notes", "/blogs/"), content_lang=meta.get("lang", "en"))
        entry = ET.SubElement(feed, "entry")
        ET.SubElement(entry, "title").text = meta["title"]
        ET.SubElement(entry, "id").text = origin + url
        ET.SubElement(entry, "link", href=origin + url)
        updated = post_date + "T00:00:00Z"
        ET.SubElement(entry, "updated").text = updated
        ET.SubElement(entry, "content", type="html").text = str(as_html(body))
        feed_dates.append(updated)
    ET.SubElement(feed, "updated").text = max(feed_dates, default=datetime.fromtimestamp((PAGES / "about.md").stat().st_mtime, timezone.utc).isoformat())
    xml_file(feed, output / "feed.xml")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in [r for r in routes if r != "/404.html"] + ["/RESUME.pdf"]:
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = origin + url
    xml_file(sitemap, output / "sitemap.xml")
    for public_path in sorted(assets):
        target = output / public_path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / public_path.lstrip("/"), target)
    (output / ".nojekyll").touch()
    return len(routes)


def build():
    start = perf_counter()
    with (HERE / ".build.lock").open("a") as lock, tempfile.TemporaryDirectory(prefix=".build-", dir=HERE) as temporary:
        fcntl.flock(lock, fcntl.LOCK_EX)
        subprocess.run([sys.executable, str(ROOT / "bin/verify_cv.py")], check=True)
        stage = Path(temporary) / "site"
        stage.mkdir()
        count = render_site(stage)
        # Keep the served directory in place while installing the completed build.
        DIST.mkdir(exist_ok=True)
        subprocess.run(
            ["rsync", "-rc", "--delay-updates", "--delete-after", f"{stage}/", f"{DIST}/"],
            check=True,
        )
    print(f"Built {count} HTML pages in {perf_counter() - start:.2f}s → {DIST}", flush=True)


def serve(port):
    from werkzeug.exceptions import MethodNotAllowed, NotFound
    from werkzeug.security import safe_join
    from werkzeug.serving import run_simple
    from werkzeug.utils import redirect, send_from_directory
    from werkzeug.wrappers import Request

    @Request.application
    def preview(request):
        if request.method not in ("GET", "HEAD"):
            raise MethodNotAllowed(valid_methods=["GET", "HEAD"])
        path = request.path.lstrip("/")
        if request.path.endswith("/"):
            path += "index.html"
        else:
            index = safe_join(str(DIST), path, "index.html")
            if index and Path(index).is_file():
                query = "?" + request.query_string.decode("latin-1") if request.query_string else ""
                return redirect(request.path + "/" + query, code=308)
        try:
            # Conditional file responses support range requests for audio and PDFs.
            return send_from_directory(DIST, path, request.environ)
        except NotFound:
            response = send_from_directory(DIST, "404.html", request.environ, conditional=False)
            response.status_code = 404
            return response

    print(f"Local preview: http://127.0.0.1:{port}/", flush=True)
    run_simple("127.0.0.1", port, preview, threaded=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", type=int, metavar="PORT", help="Keep a local preview server open after building")
    args = parser.parse_args()
    build()
    if args.serve is not None:
        serve(args.serve)

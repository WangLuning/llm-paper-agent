import hashlib
import json
import re
import ssl
import urllib.request

import certifi

from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlsplit
from datetime import datetime, timedelta, timezone

from paper_agent.config import (
    HTTP_TIMEOUT_SECONDS,
    LOOKBACK_HOURS,
    SOURCE_CACHE_HOURS,
)

from paper_agent.database.db import (
    get_connection,
    init_database,
    get_analysis,
    get_classification,
    get_fresh_source_cache,
    get_paper_summary,
    save_source_cache,
)


ANTHROPIC_ENGINEERING = (
    "https://www.anthropic.com/engineering"
)

ANTHROPIC_RESEARCH = "https://www.anthropic.com/research"

ANTHROPIC_BASE = "https://www.anthropic.com"


def _fetch_html(url):

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 "
                "(Windows NT 10.0; Win64; x64)"
            )
        },
    )

    context = ssl.create_default_context(
        cafile=certifi.where()
    )

    with urllib.request.urlopen(
        request,
        context=context,
        timeout=HTTP_TIMEOUT_SECONDS,
    ) as response:

        return response.read().decode(
            "utf-8",
            errors="ignore",
        )


def _clean_text(text):

    return re.sub(
        r"\s+",
        " ",
        text,
    ).strip()


def _parse_article_metadata(url):

    html = _fetch_html(url)

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    title = ""

    if soup.title:

        title = soup.title.get_text(
            " ",
            strip=True,
        )

        title = re.sub(
            r"\s*\\\s*Anthropic$",
            "",
            title,
        ).strip()

    published_meta = soup.select_one('meta[property="article:published_time"]')
    date_node = soup.select_one("main time, article time, p[class*=date]")
    published = ""
    if published_meta:
        published = published_meta.get("content", "")
    if not published and date_node:
        published = date_node.get("datetime") or date_node.get_text(" ", strip=True)
    published = re.sub(r"^Published\s*", "", published, flags=re.IGNORECASE).strip()

    return title, published


def _article_urls(html, listing_url):
    soup = BeautifulSoup(html, "html.parser")
    prefixes = ("/engineering/",)
    if listing_url == ANTHROPIC_RESEARCH:
        prefixes = ("/research/", "/engineering/", "/news/")
    for link in soup.select("a[href]"):
        parsed = urlsplit(urljoin(listing_url, link["href"]))
        if parsed.netloc == urlsplit(ANTHROPIC_BASE).netloc and any(
            parsed.path.startswith(prefix) and parsed.path[len(prefix):].strip("/")
            for prefix in prefixes
        ):
            yield ANTHROPIC_BASE + parsed.path.rstrip("/")


def _published_datetime(value):
    try:
        published = datetime.fromisoformat(value)
    except ValueError:
        published = datetime.strptime(value, "%b %d, %Y")
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return published


def _fetch_listing(connection, listing_url):
    query_hash = hashlib.sha256(
        json.dumps([listing_url, LOOKBACK_HOURS, "v2"]).encode("utf-8")
    ).hexdigest()
    cached = get_fresh_source_cache(
        connection, "anthropic", query_hash, SOURCE_CACHE_HOURS
    )
    if cached is not None:
        return cached["data"]

    html = _fetch_html(listing_url)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=LOOKBACK_HOURS)
    posts = []
    metadata_failed = False
    for url in dict.fromkeys(_article_urls(html, listing_url)):
        try:
            title, published = _parse_article_metadata(url)
            if not title or not published or _published_datetime(published) < cutoff:
                continue
        except (OSError, ValueError) as error:
            print(f"  [WARN] Anthropic metadata failed for {url}: {error}")
            metadata_failed = True
            continue
        posts.append({
            "source": "anthropic",
            "source_id": url,
            "title": title,
            "summary": "",
            "published": published,
            "url": url,
        })

    if not metadata_failed:
        save_source_cache(connection, "anthropic", query_hash, posts)
    return posts


def fetch_anthropic():
    connection = get_connection()
    try:
        init_database(connection)
        posts = {}
        for listing_url in (ANTHROPIC_ENGINEERING, ANTHROPIC_RESEARCH):
            print(f"Fetching {listing_url}")
            try:
                for post in _fetch_listing(connection, listing_url):
                    posts[post["url"]] = post
            except OSError as error:
                print(f"  [WARN] Anthropic listing failed: {error}")
        return list(posts.values())
    finally:
        connection.close()


def fetch_blog_article(url):
    soup = BeautifulSoup(_fetch_html(url), "html.parser")
    article = soup.find("article") or soup.find("main")
    if article is None:
        return ""
    for element in article.select("nav, footer, script, style, aside"):
        element.decompose()
    return _clean_text(article.get_text(" ", strip=True))


def fetch_anthropic_article(url):
    return fetch_blog_article(url)


# Blog posts have no abstract; this much of the article is
# stored as the summary and shown to the classifier.
SUMMARY_CHARS = 4000


def _article_still_needed(connection, post):
    """
    The article text is only needed to classify a post or to
    analyze a relevant one. Once both are cached, skip the fetch.
    """

    classification = get_classification(
        connection,
        post["source"],
        post["source_id"],
    )

    if classification is None:
        return True

    if not classification.get("relevant"):
        return False

    return get_analysis(
        connection,
        post["source"],
        post["source_id"],
    ) is None


def prepare_blog_posts(connection, posts, fetch_article):
    """
    Fill in "text" and "summary" for each post, downloading the
    article only when it has not been fully processed before.
    """

    for post in posts:

        cached_summary = get_paper_summary(
            connection,
            post["source"],
            post["source_id"],
        ).strip()

        if cached_summary and not _article_still_needed(
            connection,
            post,
        ):
            print(
                f"[CACHED] blog article: {post['url']}"
            )

            post["summary"] = cached_summary
            post["text"] = ""

            continue

        try:
            post["text"] = fetch_article(
                post["url"]
            )

        except Exception as error:
            print(
                f"[WARN] Blog article failed: "
                f"{post['url']} - {error}"
            )

            post["text"] = ""

        post["summary"] = (
            (post.get("summary") or "").strip()
            or post["text"][:SUMMARY_CHARS]
            or cached_summary
        )

    return posts


def prepare_anthropic_posts(connection, posts):
    return prepare_blog_posts(connection, posts, fetch_anthropic_article)

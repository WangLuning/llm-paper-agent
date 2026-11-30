import hashlib
import json
import re
import ssl
import urllib.request

import certifi

from bs4 import BeautifulSoup
from html.parser import HTMLParser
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

ANTHROPIC_BASE = "https://www.anthropic.com"


class LinkParser(HTMLParser):

    def __init__(self):
        super().__init__()

        self.links = []

        self.current_href = None
        self.current_text = []

    def handle_starttag(self, tag, attrs):

        if tag != "a":
            return

        attrs = dict(attrs)

        href = attrs.get("href")

        if not href:
            return

        if "/engineering/" not in href:
            return

        self.current_href = href
        self.current_text = []

    def handle_data(self, data):

        if self.current_href is not None:
            self.current_text.append(data)

    def handle_endtag(self, tag):

        if tag != "a":
            return

        if self.current_href is None:
            return

        text = " ".join(
            self.current_text
        ).strip()

        self.links.append(
            (
                self.current_href,
                text,
            )
        )

        self.current_href = None
        self.current_text = []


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

    published = ""

    date_node = soup.find(
        "p",
        class_=re.compile(
            r"date"
        ),
    )

    if date_node:

        published = _clean_text(
            date_node.get_text(
                " ",
                strip=True,
            )
        )

        published = re.sub(
            r"^Published\s*",
            "",
            published,
            flags=re.IGNORECASE,
        )

    return title, published


def fetch_anthropic():

    print(
        "Fetching posts from Anthropic Engineering..."
    )
    
    query_config = {
        "source": "anthropic",
        "url": ANTHROPIC_ENGINEERING,
        "lookback_hours": LOOKBACK_HOURS,
    }

    query_hash = hashlib.sha256(
        json.dumps(
            query_config,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    connection = get_connection()
    init_database(connection)

    cached = get_fresh_source_cache(
        connection,
        "anthropic",
        query_hash,
        SOURCE_CACHE_HOURS,
    )

    if cached is not None:

        print(
            "Using cached Anthropic results "
            f"({cached['age'].total_seconds() / 3600:.1f}h old)"
        )

        connection.close()

        return cached["data"]

    html = _fetch_html(
        ANTHROPIC_ENGINEERING
    )

    parser = LinkParser()
    parser.feed(html)

    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=LOOKBACK_HOURS
    )

    posts = []
    seen = set()

    for href, _ in parser.links:

        if href.startswith("/"):

            url = (
                ANTHROPIC_BASE
                + href
            )

        else:

            url = href

        if url in seen:
            continue

        seen.add(url)

        try:

            title, published = (
                _parse_article_metadata(url)
            )

        except Exception as exc:

            print(
                f"  Warning: metadata failed "
                f"for {url}: {exc}"
            )

            continue

        if not title or not published:
            continue

        try:

            published_dt = datetime.strptime(
                published,
                "%b %d, %Y",
            ).replace(
                tzinfo=timezone.utc
            )

        except ValueError:

            print(
                f"  Warning: could not parse date "
                f"for {url}: {published}"
            )

            continue

        if published_dt < cutoff:
            continue

        posts.append({
            "source": "anthropic",
            "source_id": url,
            "title": title,
            "summary": "",
            "published": published,
            "url": url,
        })

    print(
        f"Anthropic posts fetched: {len(posts)}"
    )

    save_source_cache(
        connection,
        "anthropic",
        query_hash,
        posts,
    )

    connection.close()

    return posts


def fetch_anthropic_article(url):

    print(
        f"Fetching Anthropic article: {url}"
    )

    html = _fetch_html(url)

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = soup.find(
        "article"
    )

    if article is None:

        return _clean_text(
            soup.get_text(
                " ",
                strip=True,
            )
        )

    return _clean_text(
        article.get_text(
            " ",
            strip=True,
        )
    )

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


def prepare_anthropic_posts(connection, posts):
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
                f"[CACHED] Anthropic article: {post['url']}"
            )

            post["summary"] = cached_summary
            post["text"] = ""

            continue

        try:
            post["text"] = fetch_anthropic_article(
                post["url"]
            )

        except Exception as error:
            print(
                f"[WARN] Anthropic article failed: "
                f"{post['url']} - {error}"
            )

            post["text"] = ""

        post["summary"] = (
            (post.get("summary") or "").strip()
            or post["text"][:SUMMARY_CHARS]
            or cached_summary
        )

    return posts

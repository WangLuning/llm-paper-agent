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
    LOOKBACK_HOURS,
    SOURCE_CACHE_HOURS,
)

from paper_agent.database.db import (
    get_connection,
    init_database,
    get_source_cache,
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

    cached = get_source_cache(
        connection,
        "anthropic",
        query_hash,
    )

    if cached is not None:

        fetched_at = datetime.fromisoformat(
            cached["fetched_at"]
        )

        fetched_at = fetched_at.replace(
            tzinfo=timezone.utc
        )

        age = (
            datetime.now(timezone.utc)
            - fetched_at
        )

        if age < timedelta(
            hours=SOURCE_CACHE_HOURS
        ):

            print(
                "Using cached Anthropic results "
                f"({age.total_seconds() / 3600:.1f}h old)"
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
"""Collect first-party OpenAI posts from its official newsroom feed."""

import hashlib
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from paper_agent.config import LOOKBACK_HOURS, SOURCE_CACHE_HOURS
from paper_agent.database.db import get_fresh_source_cache, save_source_cache
from paper_agent.sources.anthropic import (
    _fetch_html,
    fetch_blog_article,
    prepare_blog_posts,
)

OPENAI_FEED = "https://openai.com/news/rss.xml"


def _parse_feed(xml, cutoff):
    channel = ElementTree.fromstring(xml).find("channel")
    if channel is None:
        raise ValueError("Expected an RSS channel")

    posts = {}
    for item in channel.findall("item"):
        title = item.findtext("title", "").strip()
        link = urlsplit(item.findtext("link", "").strip())
        if not title or link.scheme != "https" or link.netloc not in {
            "openai.com", "www.openai.com"
        }:
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", ""))
        except (ValueError, OverflowError):
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published < cutoff:
            continue

        url = "https://openai.com" + link.path.rstrip("/") + "/"
        summary = BeautifulSoup(
            item.findtext("description", ""), "html.parser"
        ).get_text(" ", strip=True)
        posts[url] = {
            "source": "openai",
            "source_id": url,
            "title": title,
            "summary": summary,
            "published": published.isoformat(),
            "url": url,
        }
    return list(posts.values())


def fetch_openai(connection):
    query_hash = hashlib.sha256(
        f"{OPENAI_FEED}:{LOOKBACK_HOURS}".encode("utf-8")
    ).hexdigest()
    cached = get_fresh_source_cache(
        connection, "openai", query_hash, SOURCE_CACHE_HOURS
    )
    if cached is not None:
        return cached["data"]

    print(f"Fetching {OPENAI_FEED}")
    cutoff = datetime.now(timezone.utc) - timedelta(hours=LOOKBACK_HOURS)
    try:
        posts = _parse_feed(_fetch_html(OPENAI_FEED), cutoff)
    except (OSError, ValueError, ElementTree.ParseError) as error:
        print(f"  [WARN] OpenAI feed failed: {error}")
        return []
    save_source_cache(connection, "openai", query_hash, posts)
    return posts


def prepare_openai_posts(connection):
    return prepare_blog_posts(connection, fetch_openai(connection), fetch_blog_article)

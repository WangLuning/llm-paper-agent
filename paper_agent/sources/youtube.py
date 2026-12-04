"""Find recent AI videos in lab, conference, and practitioner channel feeds."""

import os
import re

from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree

import requests

from paper_agent.config import HTTP_TIMEOUT_SECONDS, SOURCE_CACHE_HOURS
from paper_agent.database.db import get_fresh_source_cache, save_source_cache
from paper_agent.filtering.videos import screen_videos
from paper_agent.sources.anthropic import _fetch_html

CHANNELS = {
    "OpenAI": "UCXZCJLdBC09xxGZ6gcdrc6A",
    "Anthropic": "UCrDwWp7EBBv4NwvScIpBDOA",
    "Google DeepMind": "UCP7jMXSY2xbc3KCAE0MHQ-A",
    "AI Engineer": "UCLKPca3kwwd-B59HNr-_lvA",
    "Matt Pocock": "UCswG6FSbgZjbWtdf_hMLaow",
    "Stanford Engineering": "UCdKG2JnvPu6mY1NDXYFfN0g",
}
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id="
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
SEARCH_TOPICS = re.compile(
    r"\b(?:agentic search|deep research|agentic retrieval|search agents?|"
    r"research agents?|retrieval.augmented generation|grounded search)\b"
    r"|智能搜索|深度研究|检索增强|檢索增強",
    re.IGNORECASE,
)
AI_TOPICS = re.compile(
    r"\b(?:agentic|ai agents?|llm agents?|coding agents?|multi.agent|"
    r"model context protocol|mcp|large language models?|llms?|"
    r"machine learning|artificial intelligence|generative ai|"
    r"ai research|ai safety|ai coding|ai engineering|reasoning models?|agent skills?|"
    r"context engineering|harness engineering|agent harness(?:es)?|coding assistants?)\b"
    r"|人工智能|人工智慧|智能体|智慧體|大语言模型|大型語言模型|机器学习|機器學習",
    re.IGNORECASE,
)
VIDEO_LOOKBACK_DAYS = 14
MIN_SUBSCRIBERS = 10_000
MIN_VIEWS = 10_000
MIN_LIKES = 500

# Conservative lower bounds observed on the official YouTube channels.
KNOWN_SUBSCRIBERS = {
    "OpenAI": 5_000_000,
    "Google DeepMind": 900_000,
    "AI Engineer": 1_000_000,
    "Matt Pocock": 5_000_000,
    "Stanford Engineering": 1_000_000,
}


def _metadata_language(title):
    if re.search(r"[ぁ-ヿ가-힣]", title):
        return ""
    if len(re.findall(r"[一-鿿]", title)) >= 2:
        return "zh"
    if re.search(
        r"\b(?:the|a|an|with|how|what|why|are|is|our|your|for|of|to|"
        r"building|research|search|reasoning|learning|launch|agents)\b",
        title,
        re.IGNORECASE,
    ):
        return "en"
    return ""


def _youtube_api(resource, part, ids, api_key):
    response = requests.get(
        f"https://www.googleapis.com/youtube/v3/{resource}",
        params={"part": part, "id": ",".join(ids)},
        headers={"X-Goog-Api-Key": api_key},
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return {item["id"]: item for item in response.json()["items"]}


def _cached_api(connection, resource, part, ids, api_key):
    ids = sorted(ids)
    cache_key = f"{resource}:{part}:{','.join(ids)}"
    cached = get_fresh_source_cache(
        connection, "youtube_api", cache_key, SOURCE_CACHE_HOURS
    )
    if cached is not None:
        return cached["data"]
    data = _youtube_api(resource, part, ids, api_key)
    save_source_cache(connection, "youtube_api", cache_key, data)
    return data


def _qualify_videos(connection, videos):
    api_key = os.environ.get("YOUTUBE_API_KEY")
    channel_details = {}
    video_details = {}
    if api_key and videos:
        try:
            channel_details = _cached_api(
                connection, "channels", "statistics", CHANNELS.values(), api_key
            )
            video_details = _cached_api(
                connection, "videos", "snippet,statistics", videos, api_key
            )
        except (requests.RequestException, ValueError, KeyError):
            print("  [WARN] YouTube Data API unavailable; using public channel feed metadata.")

    for video in videos.values():
        detail = video_details.get(video["id"], {})
        snippet = detail.get("snippet", {})
        stats = detail.get("statistics", {})
        channel_stats = channel_details.get(
            CHANNELS[video["channel"]], {}
        ).get("statistics", {})
        subscribers = int(channel_stats.get(
            "subscriberCount", KNOWN_SUBSCRIBERS.get(video["channel"], 0)
        ))
        views = int(stats.get("viewCount", video["views"]))
        likes = int(stats.get("likeCount", 0))
        audio_language = snippet.get("defaultAudioLanguage", "")
        language = audio_language or snippet.get("defaultLanguage") or _metadata_language(video["title"])
        if language.lower().split("-")[0] not in {"en", "zh", "cmn", "yue"}:
            continue
        if subscribers >= MIN_SUBSCRIBERS or views >= MIN_VIEWS or likes >= MIN_LIKES:
            yield {
                **video,
                "description": snippet.get("description") or video.get("description", ""),
                "views": views,
                "likes": likes,
                "subscribers": subscribers,
                "subscriber_count_live": "subscriberCount" in channel_stats,
                "language_verified": bool(audio_language),
            }


def _parse_feed(xml, channel, cutoff):
    root = ElementTree.fromstring(xml)
    if root.tag != f"{{{NS['atom']}}}feed":
        raise ValueError("Expected a YouTube Atom feed")

    videos = []
    for entry in root.findall("atom:entry", NS):
        video_id = entry.findtext("yt:videoId", "", NS)
        title = entry.findtext("atom:title", "", NS).strip()
        if not title or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            continue
        try:
            published = datetime.fromisoformat(entry.findtext("atom:published", "", NS))
        except ValueError:
            continue
        if not published.tzinfo or published < cutoff:
            continue
        description = entry.findtext("media:group/media:description", "", NS)
        metadata = f"{title}\n{description}"
        search_match = bool(SEARCH_TOPICS.search(metadata))
        if not search_match and not AI_TOPICS.search(metadata):
            continue
        statistics = entry.find("media:group/media:community/media:statistics", NS)
        views = statistics.get("views", "0") if statistics is not None else "0"
        videos.append({
            "id": video_id,
            "title": title,
            "channel": channel,
            "published": published.isoformat(),
            "description": description,
            "views": int(views) if views.isdecimal() else 0,
        })
    return videos


def fetch_youtube_videos(connection):
    cutoff = datetime.now(timezone.utc) - timedelta(days=VIDEO_LOOKBACK_DAYS)
    videos = {}
    for channel, channel_id in CHANNELS.items():
        query_key = f"{channel_id}:{VIDEO_LOOKBACK_DAYS}d:v4"
        cached = get_fresh_source_cache(
            connection, "youtube", query_key, SOURCE_CACHE_HOURS
        )
        if cached is not None:
            entries = cached["data"]
        else:
            try:
                xml = _fetch_html(FEED_URL + channel_id)
                entries = _parse_feed(xml, channel, cutoff)
            except (OSError, ValueError, ElementTree.ParseError) as error:
                print(f"  [WARN] YouTube feed failed for {channel}: {error}")
                continue
            save_source_cache(connection, "youtube", query_key, entries)

        for video in entries:
            if datetime.fromisoformat(video["published"]) >= cutoff:
                videos[video["id"]] = video

    return sorted(
        screen_videos(connection, _qualify_videos(connection, videos)),
        key=lambda video: (
            video["search_match"],
            datetime.fromisoformat(video["published"]),
            video["views"],
            video["likes"],
        ),
        reverse=True,
    )

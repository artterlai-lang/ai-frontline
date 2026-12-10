#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""從 episodes.json 產生 Podcast RSS（feed.xml）與簡單首頁（index.html）。
用法：python3 build_feed.py <網站根目錄>
"""
import json, sys, html
from pathlib import Path
from email.utils import format_datetime
from datetime import datetime, timezone, timedelta

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
cfg = json.loads((root / "show.json").read_text(encoding="utf-8"))
eps = json.loads((root / "episodes.json").read_text(encoding="utf-8"))
base = cfg["base_url"].rstrip("/")
TW = timezone(timedelta(hours=8))
esc = lambda s: html.escape(s or "", quote=True)

def audio_url(e):
    """音檔網址：audio="release" 的集數指向 GitHub Releases 附件。
    EP1～EP15 是舊的 GitHub Pages 路徑，2026-12-10 起 mp3 已刪除（YouTube 已收錄，皓韋決定不留存）；
    RSS 項目仍保留，避免影響 YouTube 上已收錄的集數。"""
    if e.get("audio") == "release":
        return f"{cfg['release_base'].rstrip('/')}/ep-{e['id']}/{e['file']}"
    return f"{base}/audio/{e['file']}"

def rfc822(s):
    return format_datetime(datetime.fromisoformat(s).astimezone(TW))

eps = sorted(eps, key=lambda e: e["pub"], reverse=True)[: cfg.get("keep", 60)]
items = []
for e in eps:
    desc_html = "<p>" + "</p><p>".join(esc(p) for p in e["description"].split("\n") if p.strip()) + "</p>"
    if e.get("sources"):
        desc_html += "<p>資料來源：</p><ul>" + "".join(
            f'<li><a href="{esc(s["url"])}">{esc(s["title"])}</a></li>' for s in e["sources"]) + "</ul>"
    if e.get("verification"):
        desc_html += f"<p>{esc(e['verification'])}</p>"
    desc_html += f"<p>{esc(cfg['disclosure'])}</p>"
    items.append(f"""
    <item>
      <title>{esc(e['title'])}</title>
      <description><![CDATA[{desc_html}]]></description>
      <itunes:summary>{esc(e['description'])}</itunes:summary>
      <enclosure url="{esc(audio_url(e))}" length="{e['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">{esc(cfg['guid_prefix'])}-{e['id']}</guid>
      <pubDate>{rfc822(e['pub'])}</pubDate>
      <itunes:duration>{e['duration_sec']}</itunes:duration>
      <itunes:episode>{e['number']}</itunes:episode>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
      <itunes:image href="{base}/{e.get('cover') or 'cover.jpg'}"/>
    </item>""")

feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{esc(cfg['title'])}</title>
    <link>{base}/</link>
    <atom:link href="{base}/feed.xml" rel="self" type="application/rss+xml"/>
    <language>zh-tw</language>
    <description>{esc(cfg['description'])}</description>
    <itunes:summary>{esc(cfg['description'])}</itunes:summary>
    <itunes:author>{esc(cfg['author'])}</itunes:author>
    <itunes:owner><itunes:name>{esc(cfg['author'])}</itunes:name><itunes:email>{esc(cfg['email'])}</itunes:email></itunes:owner>
    <itunes:image href="{base}/cover.jpg"/>
    <image><url>{base}/cover.jpg</url><title>{esc(cfg['title'])}</title><link>{base}/</link></image>
    <itunes:category text="Technology"/>
    <itunes:category text="Education"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>episodic</itunes:type>
    <copyright>{esc(cfg['author'])}</copyright>{''.join(items)}
  </channel>
</rss>
"""
(root / "feed.xml").write_text(feed, encoding="utf-8")

def player(e):
    if e.get("audio") == "release":
        return f"<audio controls preload='none' src='{esc(audio_url(e))}'></audio>"
    return "<small>（音檔已下架，請到 YouTube「總務碎碎念」頻道收聽）</small>"

rows = "".join(
    f"<li><b>{esc(e['title'])}</b>（{e['pub'][:10]}）<br>{player(e)}</li>"
    for e in eps)
(root / "index.html").write_text(f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(cfg['title'])}</title>
<style>body{{font-family:-apple-system,"PingFang TC","Noto Sans TC",sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;color:#1b2430}}
img{{width:160px;border-radius:12px}}li{{margin:1.2rem 0}}audio{{width:100%}}</style>
<img src="cover.jpg" alt=""><h1>{esc(cfg['title'])}</h1><p>{esc(cfg['description'])}</p>
<p>RSS：<a href="feed.xml">{base}/feed.xml</a></p><ol>{rows}</ol><p><small>{esc(cfg['disclosure'])}</small></p></html>
""", encoding="utf-8")
print(f"feed.xml：{len(eps)} 集")

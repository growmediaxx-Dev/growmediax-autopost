"""GrowMediaX Instagram auto-post bot.

python main.py create            -> finds trends, writes the post with Claude, renders posts/<id>.jpg,
                                    and writes issue_body.md for the approval request
python main.py publish "<title>"  -> publishes the approved post (id taken from the issue title)
python main.py preview  -> renders a sample image without any API (design check)
"""
import datetime
import html
import json
import os
import pathlib
import re
import shutil
import sys
import time

import feedparser
import requests

ROOT = pathlib.Path(__file__).parent
POSTS = ROOT / "posts"
HISTORY = ROOT / "history.json"
QUEUE = ROOT / "queue"

FEEDS = {
    "Google Trends India": "https://trends.google.com/trending/rss?geo=IN",
    "Social Media Today": "https://www.socialmediatoday.com/feeds/news/",
    "Search Engine Land": "https://searchengineland.com/feed",
    "Meta Newsroom": "https://about.fb.com/feed/",
}

BRAND = """GrowMediaX is a digital & performance marketing agency in Jaipur, India.
Services: Meta Ads, Google Ads, Social Media Management, Reels, Branding, Websites.
Audience: Indian small-business owners, coaches, real estate, local brands.
Tagline: Marketing today for a bigger tomorrow. Voice: confident, simple, practical, no jargon."""

GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v21.0")


def now_ist():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)


# ---------- 1. Trends ----------
def collect_trends():
    items = []
    for source, url in FEEDS.items():
        try:
            feed = feedparser.parse(url, agent="Mozilla/5.0 GrowMediaX-bot")
            for e in feed.entries[:10]:
                title = (e.get("title") or "").strip()
                if title:
                    items.append(f"[{source}] {title}")
        except Exception as err:  # one bad feed should not stop the post
            print(f"Feed failed: {source}: {err}")
    print(f"Collected {len(items)} trend items")
    return items


# ---------- 2. Content with Claude ----------
def write_post(trends, history):
    from anthropic import Anthropic

    recent = [h["topic"] for h in history[-30:]]
    prompt = f"""{BRAND}

Today's trending items (news headlines and Google Trends India):
{chr(10).join(trends) or "(no feeds available today)"}

Topics already posted recently (do NOT repeat): {recent}

Pick ONE item that matters for marketers or business owners, or connect a general trending topic to a
practical marketing lesson. Never pick politics, religion, tragedies, crime or anything sensitive.
Do not invent statistics or facts that are not in the headline.
If nothing fits, write an evergreen Meta Ads / Instagram growth tip instead.

Reply with JSON only:
{{"topic": "short topic name",
  "source": "which feed it came from, or evergreen",
  "eyebrow": "2-3 words in caps, e.g. TREND ALERT or GROWTH TIP",
  "headline": "max 9 words, punchy",
  "highlight": "one word or short phrase copied exactly from the headline",
  "points": ["3 points, each max 14 words, practical"],
  "caption": "90-150 words, simple English, short lines, 2-4 emojis, ends with: DM us 'GROW' for a free strategy call",
  "hashtags": ["exactly 5 hashtags with # (Instagram allows max 5), always include #GrowMediaX"]}}"""

    client = Anthropic()
    msg = client.messages.create(
        model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5"),
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    post = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    post["points"] = post["points"][:3]
    post["hashtags"] = post["hashtags"][:5]
    return post


# ---------- 3. Design ----------
def render(post, out_path):
    from playwright.sync_api import sync_playwright

    headline = html.escape(post["headline"])
    hl = html.escape(post.get("highlight", ""))
    if hl and hl in headline:
        headline = headline.replace(hl, f"<span>{hl}</span>", 1)
    n = len(post["headline"])
    size = 100 if n <= 28 else 88 if n <= 42 else 74

    points = "".join(
        f'<div class="pt"><div class="num">{i:02d}</div><div class="txt">{html.escape(p)}</div></div>'
        for i, p in enumerate(post["points"], 1)
    )
    logo = (ROOT / "logo.svg").read_text()
    page = (
        (ROOT / "template.html").read_text()
        .replace("{{HEADSIZE}}", str(size))
        .replace("{{EYEBROW}}", html.escape(post.get("eyebrow", "TREND ALERT").upper()))
        .replace("{{HEADLINE}}", headline)
        .replace("{{POINTS}}", points)
        .replace("{{LOGO}}", logo)
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1080, "height": 1350})
        tab.set_content(page, wait_until="networkidle")
        tab.evaluate("document.fonts.ready")
        tab.screenshot(path=str(out_path), type="jpeg", quality=92)
        browser.close()
    print(f"Image saved: {out_path}")


def build_caption(post):
    tags = " ".join(t if t.startswith("#") else "#" + t for t in post["hashtags"][:5])  # Instagram max 5
    return f"{post['caption'].strip()}\n.\n.\n.\n{tags}"[:2200]


# ---------- 4. Instagram ----------
def publish(issue_title):
    m = re.search(r"\d{4}-\d{2}-\d{2}-\d{4}", issue_title)
    if not m:
        sys.exit("No post id found in the issue title")
    post_id = m.group(0)
    post_file = POSTS / f"{post_id}.json"
    if not post_file.exists():
        sys.exit(f"Post {post_id} not found")
    post = json.loads(post_file.read_text())
    if post.get("instagram_id"):
        sys.exit("This post is already published")
    repo = os.environ["GITHUB_REPOSITORY"]
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    image_url = f"https://raw.githubusercontent.com/{repo}/{branch}/posts/{post_id}.jpg"
    ig_id, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]

    r = requests.post(f"{GRAPH}/{ig_id}/media", data={
        "image_url": image_url, "caption": post["full_caption"], "access_token": token})
    r.raise_for_status()
    container = r.json()["id"]

    for _ in range(12):  # wait until Instagram has processed the image
        s = requests.get(f"{GRAPH}/{container}", params={
            "fields": "status_code", "access_token": token}).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            sys.exit(f"Instagram could not process the image: {s}")
        time.sleep(5)

    r = requests.post(f"{GRAPH}/{ig_id}/media_publish", data={
        "creation_id": container, "access_token": token})
    r.raise_for_status()
    post["instagram_id"] = r.json()["id"]
    post_file.write_text(json.dumps(post, indent=2, ensure_ascii=False))
    print(f"Published! Instagram post id: {post['instagram_id']}")


def next_queued(history):
    """Next ready-made poster from queue/captions.json that has not been used yet."""
    file = QUEUE / "captions.json"
    if not file.exists():
        return None
    used = {h.get("queue_image") for h in history}
    today = now_ist().strftime("%Y-%m-%d")
    ready = [i for i in json.loads(file.read_text())
             if i["image"] not in used and (QUEUE / i["image"]).exists()]
    # Festival posters have a "date" and go out only on that day (e.g. Christmas on 2026-12-25)
    for item in ready:
        if item.get("date") == today:
            return dict(item, source="festival poster", source_note="GrowMediaX queue")
    for item in ready:
        if not item.get("date"):
            return dict(item, source="ready-made poster", source_note="GrowMediaX queue")
    return None


def create():
    POSTS.mkdir(exist_ok=True)
    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    post_id = now_ist().strftime("%Y-%m-%d-%H%M")
    queued = next_queued(history)
    if queued:  # ready-made posters go first, one per day
        post = queued
        post["id"] = post_id
        post["full_caption"] = build_caption(post)
        shutil.copy(QUEUE / post["image"], POSTS / f"{post_id}.jpg")
    elif not os.environ.get("ANTHROPIC_API_KEY"):  # free mode: no AI key
        (ROOT / "issue_title.txt").write_text("Queue khatam: naye posters chahiye")
        (ROOT / "issue_body.md").write_text(
            "Saare ready posters post ho chuke hain.\n\n"
            "Claude chat se naye posters + captions banwaiye, unhe `queue/` folder mein daaliye "
            "aur `queue/captions.json` mein entry jodiye. Agle din se bot phir roz post karega.")
        print("Queue empty and no ANTHROPIC_API_KEY: asked for new posters")
        return
    else:       # queue finished: find a trend and design a new post
        post = write_post(collect_trends(), history)
        post["id"] = post_id
        post["full_caption"] = build_caption(post)
        render(post, POSTS / f"{post_id}.jpg")
    (POSTS / f"{post_id}.json").write_text(json.dumps(post, indent=2, ensure_ascii=False))
    history.append({"date": post_id, "topic": post["topic"], "queue_image": post.get("image")})
    HISTORY.write_text(json.dumps(history, indent=2, ensure_ascii=False))

    repo = os.environ.get("GITHUB_REPOSITORY", "OWNER/REPO")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    image_url = f"https://raw.githubusercontent.com/{repo}/{branch}/posts/{post_id}.jpg"
    body = f"""## Aaj ka Instagram post: approve karein?

**Topic:** {post['topic']}  ·  **Source:** {post.get('source', '-')}

![post]({image_url})

### Caption + hashtags
```
{post['full_caption']}
```

---
Neeche comment karke reply karein:
- `/approve` → Instagram par turant publish
- `/redo` → naya topic aur naya design banega
- `/reject` → aaj koi post nahi
"""
    (ROOT / "issue_body.md").write_text(body)
    (ROOT / "issue_title.txt").write_text(f"Approve post {post_id}: {post['topic']}"[:200])
    print("Created post", post_id, "-", post["topic"])


def preview():
    sample = {
        "eyebrow": "TREND ALERT",
        "headline": "Instagram now rewards saves over likes",
        "highlight": "saves",
        "points": [
            "Make posts people want to come back to, like checklists and tips.",
            "Add a clear 'Save this for later' line at the end of your caption.",
            "Track saves in Insights every week, not just likes and reach.",
        ],
    }
    render(sample, ROOT / "preview.jpg")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "create"
    if cmd == "publish":
        publish(sys.argv[2] if len(sys.argv) > 2 else "")
    else:
        {"create": create, "preview": preview}[cmd]()

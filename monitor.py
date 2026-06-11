"""
arXiv Research Paper Monitor — an autonomous agent
--------------------------------------------------
What it does, every time it runs:
  1. Queries the arXiv API for recent papers on YOUR topics
  2. Skips any paper it has already seen on previous runs (memory)
  3. Asks the LLM to summarize each new paper in plain English + why it matters
  4. Builds a digest and emails it to you
  5. Saves the new paper IDs so they are never sent twice

Why this is a real agent (not a chat wrapper):
  - It runs on a schedule without anyone pasting anything
  - It reads live external data (the arXiv API)
  - It remembers state across runs (seen_papers.json)
  - It takes an action on its own (sends an email)

Run it manually with:  python monitor.py
Schedule it (Windows Task Scheduler / cron) to run every morning.
"""

import os
import json
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import arxiv
import anthropic
from dotenv import load_dotenv

# Load secrets from a .env file (API key, email login). Keeps them out of the code.
load_dotenv()

# ============================================================================
# CONFIG — edit this section to make the agent yours
# ============================================================================

# The research topics to watch. Each becomes an arXiv search.
# Use quotes for exact phrases. Add or remove freely.
TOPICS = [
    '"image watermarking"',
    '"AI generated image detection"',
    '"content provenance"',
    '"deepfake detection"',
    '"digital watermarking"',
]

# How many of the newest papers to check per topic on each run.
MAX_RESULTS_PER_TOPIC = 10

# A plain-English description of what YOU actually care about. The agent uses
# this to score each paper's relevance, so it can filter out keyword matches
# that are not really in your area. Make this specific to your research.
MY_RESEARCH_FOCUS = (
    "Watermarking and provenance of AI-generated media: invisible/digital "
    "image watermarking, detecting AI-generated or deepfake images, content "
    "authenticity and provenance, and copyright protection of generative media."
)

# Only papers scoring at least this (out of 10) make it into the digest.
# Raise it for fewer, sharper results; lower it to see more.
RELEVANCE_THRESHOLD = 6

# The model used for summaries (fast + cheap, good for this).
MODEL = "claude-haiku-4-5"

# File where the agent remembers which papers it has already sent.
SEEN_FILE = "seen_papers.json"

# ============================================================================
# Secrets — these come from your .env file, never hard-code them
# ============================================================================
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
EMAIL_ADDRESS = os.environ.get("EMAIL_ADDRESS")          # your Gmail address
EMAIL_APP_PASSWORD = os.environ.get("EMAIL_APP_PASSWORD")  # Gmail App Password
EMAIL_TO = os.environ.get("EMAIL_TO", EMAIL_ADDRESS)       # where to send (defaults to yourself)


# ---------------------------------------------------------------------------
# Memory: load and save the set of paper IDs already seen
# ---------------------------------------------------------------------------
def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(sorted(seen), f, indent=2)


# ---------------------------------------------------------------------------
# Step 1: fetch recent papers from arXiv for all topics
# ---------------------------------------------------------------------------
def fetch_recent_papers():
    client = arxiv.Client()
    papers = {}  # keyed by short id so duplicates across topics collapse

    for topic in TOPICS:
        search = arxiv.Search(
            query=topic,
            max_results=MAX_RESULTS_PER_TOPIC,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
        for result in client.results(search):
            short_id = result.get_short_id()
            if short_id not in papers:
                papers[short_id] = {
                    "id": short_id,
                    "title": result.title.strip().replace("\n", " "),
                    "authors": ", ".join(a.name for a in result.authors[:5]),
                    "abstract": result.summary.strip().replace("\n", " "),
                    "url": result.entry_id,
                    "published": result.published.strftime("%Y-%m-%d"),
                    "matched_topic": topic,
                }
    return papers


# ---------------------------------------------------------------------------
# Step 2: score relevance AND summarize a paper in one LLM call
# ---------------------------------------------------------------------------
def score_and_summarize(client, paper):
    prompt = f"""You are helping a researcher triage new arXiv papers.

The researcher's focus is:
{MY_RESEARCH_FOCUS}

Judge how relevant the paper below is to that focus, then summarize it.

Return ONLY valid JSON (no markdown, no preamble) in exactly this shape:
{{
  "relevance": <integer 1-10, how relevant to the focus above>,
  "summary": "<2 short sentences, plain English, what the paper does>",
  "why": "<1 sentence on why it matters to this researcher, or why not>"
}}

Title: {paper['title']}
Abstract: {paper['abstract']}
"""
    msg = client.messages.create(
        model=MODEL,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Step 3: build the HTML digest (papers should already be sorted, best first)
# ---------------------------------------------------------------------------
def build_digest(papers):
    today = datetime.now().strftime("%d %B %Y")
    parts = [
        f"<h2>Weekly arXiv digest — {today}</h2>",
        f"<p>{len(papers)} relevant paper(s) this week, most relevant first.</p>",
        "<hr>",
    ]
    for p in papers:
        parts.append(f"<h3><a href='{p['url']}'>{p['title']}</a></h3>")
        parts.append(
            f"<p><b>Relevance: {p['relevance']}/10</b> &nbsp;|&nbsp; "
            f"<i>{p['authors']} — {p['published']}</i></p>"
        )
        parts.append(f"<p>{p['summary']}</p>")
        parts.append(f"<p><i>Why it matters: {p['why']}</i></p>")
        parts.append("<hr>")
    parts.append("<p style='color:#888'>Sent by your arXiv Research Monitor agent.</p>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Step 4: email the digest
# ---------------------------------------------------------------------------
def send_email(html_body, paper_count):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"arXiv digest: {paper_count} new paper(s) on your topics"
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = EMAIL_TO
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        server.send_message(msg)


# ---------------------------------------------------------------------------
# Main run
# ---------------------------------------------------------------------------
def main():
    if not ANTHROPIC_API_KEY:
        print("Missing ANTHROPIC_API_KEY. Add it to your .env file.")
        return

    print("Checking arXiv for new papers...")
    seen = load_seen()
    all_papers = fetch_recent_papers()

    # Keep only papers we have not sent before
    new_papers = [p for pid, p in all_papers.items() if pid not in seen]

    if not new_papers:
        print("No new papers since last run. Nothing to send.")
        return

    print(f"Found {len(new_papers)} new paper(s). Scoring relevance...")
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    for p in new_papers:
        try:
            result = score_and_summarize(client, p)
            p["relevance"] = int(result.get("relevance", 0))
            p["summary"] = result.get("summary", "")
            p["why"] = result.get("why", "")
        except Exception as e:
            # If scoring fails, give it a neutral score so it is not silently lost
            p["relevance"] = RELEVANCE_THRESHOLD
            p["summary"] = "(Could not summarize this one.)"
            p["why"] = f"(Scoring error: {e})"

    # Mark everything we looked at as seen, so we never reprocess it,
    # even the ones that did not clear the relevance bar.
    seen.update(p["id"] for p in new_papers)
    save_seen(seen)

    # Filter to only the relevant ones, ranked best first
    relevant = [p for p in new_papers if p["relevance"] >= RELEVANCE_THRESHOLD]
    relevant.sort(key=lambda p: p["relevance"], reverse=True)

    if not relevant:
        print(f"Looked at {len(new_papers)} new paper(s), none cleared the "
              f"relevance bar ({RELEVANCE_THRESHOLD}/10). Staying silent.")
        return

    print(f"{len(relevant)} paper(s) cleared the bar. Building digest...")
    digest = build_digest(relevant)

    # Always save a local copy so you can see output even before email is set up
    with open("latest_digest.html", "w", encoding="utf-8") as f:
        f.write(digest)
    print("Saved digest to latest_digest.html")

    # Email it, if email is configured
    if EMAIL_ADDRESS and EMAIL_APP_PASSWORD:
        try:
            send_email(digest, len(relevant))
            print(f"Emailed digest to {EMAIL_TO}")
        except Exception as e:
            print(f"Could not send email ({e}). The digest is still saved locally.")
    else:
        print("Email not configured. Skipping send (digest saved locally).")

    print("Done.")


if __name__ == "__main__":
    main()

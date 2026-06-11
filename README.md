# 📚 arXiv Research Paper Monitor (Agent)

An autonomous agent that watches arXiv for new papers on your research topics,
summarizes each one with an LLM, and emails you a digest. It remembers what it
has already sent, so you never see the same paper twice.

## Why this is a real agent (not a chat wrapper)

- **Runs on its own** on a schedule, with no one pasting anything in
- **Reads live external data** from the arXiv API
- **Remembers state** across runs (`seen_papers.json`) so it only sends new papers
- **Takes an action** by emailing you the digest

That combination (memory + scheduled run + acting on live data) is the line
between an agent and just asking a chatbot a question.

## How it works

1. Queries the arXiv API for the newest papers on your configured topics
2. Filters out any paper it has already seen on a previous run
3. Summarizes each new paper's abstract in plain English using the LLM
4. Builds an HTML digest and emails it to you
5. Saves the new paper IDs to its memory file

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your values:
   - `ANTHROPIC_API_KEY` from console.anthropic.com
   - `EMAIL_ADDRESS` your Gmail address
   - `EMAIL_APP_PASSWORD` a Gmail App Password (see below)
3. Edit the `TOPICS` list at the top of `monitor.py` to your research areas.

### Getting a Gmail App Password
Normal Gmail passwords don't work for scripts. In your Google Account:
Security > turn on 2-Step Verification > App passwords > generate one for
"Mail". Use that 16-character code as `EMAIL_APP_PASSWORD`.

## Run it

```
python monitor.py
```

The first run will email you a digest of recent papers and save the output to
`latest_digest.html`. Later runs only send papers it hasn't seen before.

## Make it autonomous (schedule it)

- **Windows (Task Scheduler):** create a Basic Task > trigger Daily at 8 AM >
  action: Start a program > program `python`, arguments `monitor.py`, and set
  "Start in" to this folder.
- **Mac/Linux (cron):** `crontab -e` then add:
  `0 8 * * * cd /path/to/this/folder && python monitor.py`

Now it runs every morning on its own. That is what makes it an agent.

## Tech stack

Python · arXiv API · Anthropic API · SMTP email

---

### For your CV / portfolio

> Built an autonomous **research-monitoring agent** (Python, arXiv API, LLM) that
> tracks new publications on chosen topics, summarizes them, and emails a daily
> digest, with persistent memory so each paper is reported only once.

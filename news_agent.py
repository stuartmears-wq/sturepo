#!/usr/bin/env python3
"""Daily AI & Tech News Digest Agent"""

import anthropic
import json
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

TOPICS = {
    "Agentic AI": "agentic AI agents autonomous AI workflows latest news",
    "Microsoft AI": "Microsoft Azure AI Copilot machine learning announcements",
    "AWS AI": "Amazon AWS AI machine learning Bedrock SageMaker news",
    "Google Cloud AI": "Google Cloud Vertex AI Gemini GCP machine learning updates",
    "Anthropic": "Anthropic Claude AI model releases research",
    "OpenAI": "OpenAI GPT model updates research announcements",
    "Mistral AI": "Mistral AI models releases updates",
}


def fetch_news_for_topic(client: anthropic.Anthropic, topic_name: str, search_query: str) -> list[dict]:
    prompt = f"""Search for 2-3 of the most recent and important news articles about: {search_query}

Focus on articles from the last 7 days. For each article:
1. Find the actual article URL
2. Read the article
3. Write a ~150 word summary covering the key points

Respond with ONLY a valid JSON array. Each object must have:
- "title": article title (string)
- "date": publication date like "May 24, 2025" (string, or "" if unknown)
- "source": publisher name like "TechCrunch" (string)
- "url": full article URL (string)
- "summary": approximately 150 word summary (string)

Return only the JSON array, no other text."""

    messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]

    for _ in range(5):  # max 5 iterations for pause_turn
        response = client.messages.create(
            model="claude-opus-4-7",
            max_tokens=8000,
            tools=[{"type": "web_search_20260209", "name": "web_search"}],
            messages=messages,
        )
        if response.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": response.content})
            continue
        break

    for block in response.content:
        if block.type == "text" and block.text.strip():
            text = block.text.strip()
            start = text.find('[')
            end = text.rfind(']')
            if start != -1 and end > start:
                try:
                    articles = json.loads(text[start:end + 1])
                    if isinstance(articles, list):
                        return articles
                except json.JSONDecodeError:
                    pass
            try:
                articles = json.loads(text)
                if isinstance(articles, list):
                    return articles
            except json.JSONDecodeError:
                pass
    return []


def generate_html_email(all_articles: dict[str, list[dict]], date_str: str) -> str:
    total = sum(len(articles) for articles in all_articles.values())
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Daily AI &amp; Tech News Digest — {date_str}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
          background: #f5f5f5; color: #333; margin: 0; padding: 0; }}
  .wrapper {{ max-width: 680px; margin: 0 auto; background: #ffffff; }}
  .header {{ background: #0f172a; color: white; padding: 32px 40px; }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 24px; font-weight: 700; }}
  .header p {{ margin: 0; color: #94a3b8; font-size: 14px; }}
  .content {{ padding: 32px 40px; }}
  .section {{ margin-bottom: 40px; }}
  .section-title {{ font-size: 18px; font-weight: 700; color: #0f172a;
                    border-bottom: 2px solid #3b82f6; padding-bottom: 8px; margin-bottom: 20px; }}
  .article {{ margin-bottom: 24px; padding: 20px; background: #f8fafc;
              border-radius: 8px; border-left: 4px solid #3b82f6; }}
  .article-title {{ margin: 0 0 6px 0; font-size: 15px; font-weight: 600; }}
  .article-title a {{ color: #1d4ed8; text-decoration: none; }}
  .article-meta {{ font-size: 12px; color: #64748b; margin-bottom: 10px; }}
  .article-summary {{ font-size: 14px; line-height: 1.7; color: #475569; margin: 0; }}
  .footer {{ background: #f8fafc; border-top: 1px solid #e2e8f0; padding: 24px 40px;
             font-size: 12px; color: #94a3b8; text-align: center; }}
</style>
</head>
<body>
<div class="wrapper">
  <div class="header">
    <h1>AI &amp; Tech News Digest</h1>
    <p>{date_str} &bull; {total} article{'s' if total != 1 else ''} across {len(all_articles)} topics</p>
  </div>
  <div class="content">
"""
    for topic_name, articles in all_articles.items():
        html += f'    <div class="section">\n'
        html += f'      <h2 class="section-title">{topic_name}</h2>\n'
        if not articles:
            html += '      <p style="color:#94a3b8;font-style:italic;font-size:14px;">No recent articles found.</p>\n'
        else:
            for article in articles:
                title = article.get('title', 'Untitled').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
                url = article.get('url', '#')
                date = article.get('date', '')
                source = article.get('source', '')
                summary = article.get('summary', 'No summary available.').replace('<', '&lt;').replace('>', '&gt;')
                meta_parts = [p for p in [date, source] if p]
                meta = ' &bull; '.join(meta_parts) if meta_parts else 'Date/source unknown'
                html += f"""      <div class="article">
        <p class="article-title"><a href="{url}">{title}</a></p>
        <p class="article-meta">{meta}</p>
        <p class="article-summary">{summary}</p>
      </div>
"""
        html += '    </div>\n'
    html += f"""  </div>
  <div class="footer">
    <p>Auto-generated on {date_str}. Summaries are AI-generated — verify before sharing.</p>
  </div>
</div>
</body>
</html>"""
    return html


def send_email(html_content: str, subject: str) -> None:
    from_email = os.environ["EMAIL_FROM"]
    to_emails = [e.strip() for e in os.environ["EMAIL_TO"].split(",") if e.strip()]
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ["SMTP_USER"]
    smtp_password = os.environ["SMTP_PASSWORD"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = ", ".join(to_emails)
    msg.attach(MIMEText(html_content, "html"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.sendmail(from_email, to_emails, msg.as_string())
    print(f"Email sent to: {', '.join(to_emails)}")


def main() -> None:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
    today = datetime.now()
    date_str = today.strftime("%B %d, %Y")
    date_slug = today.strftime("%Y%m%d")

    print(f"=== AI & Tech News Digest — {date_str} ===\n")

    all_articles: dict[str, list[dict]] = {}
    for topic_name, search_query in TOPICS.items():
        print(f"Fetching: {topic_name}...", end=" ", flush=True)
        articles = fetch_news_for_topic(client, topic_name, search_query)
        all_articles[topic_name] = articles
        print(f"({len(articles)} articles)")

    print("\nGenerating email...")
    html = generate_html_email(all_articles, date_str)

    output_file = f"news_digest_{date_slug}.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"HTML preview saved: {output_file}")

    required_env = ["EMAIL_FROM", "EMAIL_TO", "SMTP_USER", "SMTP_PASSWORD"]
    if all(os.environ.get(k) for k in required_env):
        send_email(html, f"AI & Tech News Digest — {date_str}")
    else:
        missing = [k for k in required_env if not os.environ.get(k)]
        print(f"\nNote: Email not sent. Missing env vars: {', '.join(missing)}")


if __name__ == "__main__":
    main()

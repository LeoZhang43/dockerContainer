#!/usr/bin/env python3

import os
import re
import json
import time
from datetime import datetime, timezone


def wait_for_fetch_complete(status_file):
    """Block until fetch_complete.json exists."""
    while not os.path.exists(status_file):
        time.sleep(1)


def strip_html(html_content):
    """Remove HTML tags and extract text, links, and images."""
    # Remove script and style
    html_content = re.sub(
        r"<script[^>]*>.*?</script>", "", html_content, flags=re.DOTALL | re.IGNORECASE
    )
    html_content = re.sub(
        r"<style[^>]*>.*?</style>", "", html_content, flags=re.DOTALL | re.IGNORECASE
    )

    # Extract links
    links = re.findall(
        r"href=[\'\"]?([^\'\" >]+)", html_content, flags=re.IGNORECASE
    )

    # Extract images
    images = re.findall(
        r"src=[\'\"]?([^\'\" >]+)", html_content, flags=re.IGNORECASE
    )

    # Remove all HTML tags
    text = re.sub(r"<[^>]+>", " ", html_content)

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text, links, images


def analyze_text(text):
    """Compute statistics for extracted text."""
    words = re.findall(r"\w+", text)
    sentences = re.split(r"[.!?]", text)
    sentences = [s.strip() for s in sentences if s.strip()]
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]

    word_count = len(words)
    sentence_count = len(sentences)
    paragraph_count = len(paragraphs)
    avg_word_length = sum(len(w) for w in words) / word_count if word_count else 0

    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "paragraph_count": paragraph_count,
        "avg_word_length": avg_word_length,
    }


def process_files(raw_dir, processed_dir):
    """Process all HTML files into structured JSON."""
    # os.makedirs(processed_dir, exist_ok=True)

    for fname in sorted(os.listdir(raw_dir)):
        if not fname.lower().endswith(".html"):
            continue

        source_path = os.path.join(raw_dir, fname)
        with open(source_path, "r", encoding="utf-8", errors="ignore") as f:
            html_content = f.read()

        text, links, images = strip_html(html_content)
        stats = analyze_text(text)

        processed_data = {
            "source_file": fname,
            "text": text,
            "statistics": stats,
            "links": links,
            "images": images,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

        out_name = os.path.splitext(fname)[0] + ".json"
        out_path = os.path.join(processed_dir, out_name)

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(processed_data, f, indent=2, ensure_ascii=False)


def main():
    status_dir = "/shared/status"
    raw_dir = "/shared/raw"
    processed_dir = "/shared/processed"

    fetch_status = os.path.join(status_dir, "fetch_complete.json")
    process_status = os.path.join(status_dir, "process_complete.json")

    # Wait until fetch stage is done
    wait_for_fetch_complete(fetch_status)

    # Process all raw HTML files
    process_files(raw_dir, processed_dir)

    # Write process_complete.json
    with open(process_status, "w", encoding="utf-8") as f:
        json.dump(
            {"status": "completed", "processed_at": datetime.now(timezone.utc).isoformat()},
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()

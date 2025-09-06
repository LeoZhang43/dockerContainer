#!/usr/bin/env python3
import sys
import os
import json
import time
import datetime
import urllib.request
import urllib.error
import re
from collections import defaultdict
import shutil

TIMEOUT = 10

def iso_utc_now():
    """Return current UTC time in ISO-8601 format with Z suffix."""
    return datetime.datetime.utcnow().isoformat() + "Z"

def fetch_url(url):
    """Fetch a URL and collect statistics."""
    start_time = time.time()
    result = {
        "url": url,
        "status_code": None,
        "response_time_ms": None,
        "content_length": None,
        "word_count": None,
        "timestamp": iso_utc_now(),
        "error": None
    }
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            elapsed = (time.time() - start_time) * 1000
            result["response_time_ms"] = round(elapsed, 3)
            result["status_code"] = response.getcode()

            body = response.read()
            result["content_length"] = len(body)

            content_type = response.headers.get("Content-Type", "")
            if "text" in content_type.lower():
                text = body.decode(response.headers.get_content_charset() or "utf-8", errors="ignore")
                words = re.findall(r"\w+", text)
                result["word_count"] = len(words)
            else:
                result["word_count"] = None

    except urllib.error.HTTPError as e:
        elapsed = (time.time() - start_time) * 1000
        result["response_time_ms"] = round(elapsed, 3)
        result["status_code"] = e.code
        result["error"] = f"HTTP Error {e.code}: {e.reason}"

    except urllib.error.URLError as e:
        elapsed = (time.time() - start_time) * 1000
        result["response_time_ms"] = round(elapsed, 3)
        result["status_code"] = "URL Error"
        result["error"] = f"URL Error: {e.reason}"

    except Exception as e:
        elapsed = (time.time() - start_time) * 1000
        result["response_time_ms"] = round(elapsed, 3)
        result["status_code"] = None
        result["error"] = str(e)

    return result

def empty_dir(folder):
    """Delete all contents of a folder without deleting the folder itself."""
    for filename in os.listdir(folder):
        file_path = os.path.join(folder, filename)
        try:
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.unlink(file_path)
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
        except Exception as e:
            print(f"Failed to delete {file_path}: {e}")

def main():
    if len(sys.argv) != 3:
        print("Usage: fetch_and_process.py <input_file> <output_dir>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_dir = sys.argv[2]

    if not os.path.exists(input_file):
        print(f"Input file not found: {input_file}")
        sys.exit(1)

    # Clear output folder contents if it exists, otherwise create it
    # if os.path.exists(output_dir):
    #     empty_dir(output_dir)
    # else:
    #     os.makedirs(output_dir, exist_ok=True)

    processing_start = iso_utc_now()
    responses = []
    errors = []

    with open(input_file, "r") as f:
        urls = [line.strip() for line in f if line.strip()]

    for url in urls:
        result = fetch_url(url)
        responses.append(result)
        if result["error"]:
            errors.append(f"{result['timestamp']} {url}: {result['error']}")

    processing_end = iso_utc_now()

    # Write responses.json
    with open(os.path.join(output_dir, "responses.json"), "w", encoding="utf-8") as f:
        json.dump(responses, f, indent=2, ensure_ascii=False)

    # Compute summary
    total_urls = len(responses)
    successful_requests = sum(1 for r in responses if r["error"] is None)
    failed_requests = total_urls - successful_requests
    avg_response_time = (
        sum(r["response_time_ms"] for r in responses if r["response_time_ms"] is not None) / total_urls
        if total_urls > 0 else 0
    )
    total_bytes = sum(r["content_length"] or 0 for r in responses)
    status_code_distribution = defaultdict(int)
    for r in responses:
        if r["status_code"] is not None:
            status_code_distribution[str(r["status_code"])] += 1

    summary = {
        "total_urls": total_urls,
        "successful_requests": successful_requests,
        "failed_requests": failed_requests,
        "average_response_time_ms": round(avg_response_time, 3),
        "total_bytes_downloaded": total_bytes,
        "status_code_distribution": dict(status_code_distribution),
        "processing_start": processing_start,
        "processing_end": processing_end
    }

    with open(os.path.join(output_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Write errors.log if there are errors
    if errors:
        with open(os.path.join(output_dir, "errors.log"), "w", encoding="utf-8") as f:
            for line in errors:
                f.write(line + "\n")

if __name__ == "__main__":
    main()

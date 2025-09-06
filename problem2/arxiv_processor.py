#!/usr/bin/env python3

import sys
import os
import json
import re
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone

STOPWORDS = {
    'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
    'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might',
    'can', 'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it',
    'we', 'they', 'what', 'which', 'who', 'when', 'where', 'why', 'how',
    'all', 'each', 'every', 'both', 'few', 'more', 'most', 'other', 'some',
    'such', 'as', 'also', 'very', 'too', 'only', 'so', 'than', 'not'
}


def log_event(logfile, message):
    timestamp = datetime.now(timezone.utc).isoformat()
    with open(logfile, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")


def fetch_arxiv_data(search_query, max_results, logfile):
    """Fetch ArXiv XML with retry on 429."""
    url = f"http://export.arxiv.org/api/query?search_query={search_query}&start=0&max_results={max_results}"
    attempts = 0
    while attempts < 3:
        try:
            with urllib.request.urlopen(url) as resp:
                if resp.status == 200:
                    return resp.read().decode("utf-8")
                elif resp.status == 429:
                    attempts += 1
                    log_event(logfile, "Rate limited (429). Retrying in 3s...")
                    time.sleep(3)
                else:
                    log_event(logfile, f"HTTP error {resp.status}")
                    sys.exit(1)
        except urllib.error.URLError as e:
            log_event(logfile, f"Network error: {e}")
            sys.exit(1)
    log_event(logfile, "Exceeded maximum retries due to 429 errors.")
    sys.exit(1)


def parse_arxiv_xml(xml_data, logfile):
    """Parse XML safely, skipping malformed or incomplete entries."""
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as e:
        log_event(logfile, f"Invalid XML: {e}")
        return []

    papers = []
    for entry in root.findall("atom:entry", ns):
        try:
            pid = entry.find("atom:id", ns).text
            if pid is None:
                raise ValueError("Missing ID")
            paper_id = pid.split("/")[-1]

            title_elem = entry.find("atom:title", ns)
            summary_elem = entry.find("atom:summary", ns)
            pub_elem = entry.find("atom:published", ns)
            upd_elem = entry.find("atom:updated", ns)

            if None in (title_elem, summary_elem, pub_elem, upd_elem):
                raise ValueError("Missing required field(s)")

            title = title_elem.text.strip()
            summary = summary_elem.text.strip()
            published = pub_elem.text
            updated = upd_elem.text

            authors = [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns) if a.find("atom:name", ns) is not None]
            categories = [c.attrib.get("term", "") for c in entry.findall("atom:category", ns)]

            papers.append({
                "arxiv_id": paper_id,
                "title": title,
                "authors": authors,
                "abstract": summary,
                "categories": categories,
                "published": published,
                "updated": updated
            })
        except Exception as e:
            log_event(logfile, f"Skipping paper due to error: {e}")
            continue
    return papers


def analyze_abstract(abstract):
    """Compute per-abstract stats (case-insensitive counting)."""
    words = re.findall(r"\w+", abstract, flags=re.UNICODE)
    words_lower = [w.lower() for w in words]

    filtered_words = [w for w in words_lower if w not in STOPWORDS]
    word_counter = Counter(filtered_words)

    total_words = len(words)
    unique_words = len(set(words_lower))
    avg_word_length = sum(len(w) for w in words) / total_words if total_words else 0

    sentences = re.split(r"[.!?]", abstract)
    sentences = [s.strip() for s in sentences if s.strip()]
    sentence_word_counts = [len(re.findall(r"\w+", s)) for s in sentences]

    total_sentences = len(sentences)
    avg_words_per_sentence = (
        sum(sentence_word_counts) / total_sentences if total_sentences else 0
    )

    return {
        "total_words": total_words,
        "unique_words": unique_words,
        "total_sentences": total_sentences,
        "avg_words_per_sentence": avg_words_per_sentence,
        "avg_word_length": avg_word_length,
    }, word_counter, words


def corpus_analysis(search_query, papers, all_word_counters, all_words):
    total_abstracts = len(papers)
    total_words = sum(len(re.findall(r"\w+", p["abstract"])) for p in papers)
    avg_abstract_length = total_words / total_abstracts if total_abstracts else 0
    abstract_lengths = [len(re.findall(r"\w+", p["abstract"])) for p in papers]

    longest = max(abstract_lengths) if abstract_lengths else 0
    shortest = min(abstract_lengths) if abstract_lengths else 0

    global_counter = Counter()
    doc_freq = Counter()
    for counter in all_word_counters:
        global_counter.update(counter)
        for w in counter.keys():
            doc_freq[w] += 1

    top_50_words = [
        {"word": w, "frequency": global_counter[w], "documents": doc_freq[w]}
        for w, _ in global_counter.most_common(50)
    ]

    uppercase_terms, numeric_terms, hyphenated_terms = [], [], []
    for p in papers:
        abs_text = p["abstract"]
        words = re.findall(r"\w+", abs_text)
        uppercase_terms.extend([w for w in words if any(c.isupper() for c in w)])
        numeric_terms.extend([w for w in words if any(c.isdigit() for c in w)])
        hyphenated_terms.extend(re.findall(r"\b\w+(?:-\w+)+\b", abs_text))

    category_distribution = defaultdict(int)
    for p in papers:
        for c in p["categories"]:
            category_distribution[c] += 1

    return {
        "query": search_query,
        "papers_processed": total_abstracts,
        "processing_timestamp": datetime.now(timezone.utc).isoformat(),
        "corpus_stats": {
            "total_abstracts": total_abstracts,
            "total_words": total_words,
            "unique_words_global": len(set(all_words)),
            "avg_abstract_length": avg_abstract_length,
            "longest_abstract_words": longest,
            "shortest_abstract_words": shortest
        },
        "top_50_words": top_50_words,
        "technical_terms": {
            "uppercase_terms": list(set(uppercase_terms)),
            "numeric_terms": list(set(numeric_terms)),
            "hyphenated_terms": list(set(hyphenated_terms))
        },
        "category_distribution": dict(category_distribution)
    }


def save_outputs(papers, corpus_data, output_dir):
    with open(os.path.join(output_dir, "papers.json"), "w", encoding="utf-8") as f:
        json.dump(papers, f, indent=2, ensure_ascii=False)

    with open(os.path.join(output_dir, "corpus_analysis.json"), "w", encoding="utf-8") as f:
        json.dump(corpus_data, f, indent=2, ensure_ascii=False)


def main():
    if len(sys.argv) != 4:
        print("Usage: python arxiv_processor.py <search_query> <max_results> <output_dir>")
        sys.exit(1)

    search_query = sys.argv[1]
    try:
        max_results = int(sys.argv[2])
        if not (1 <= max_results <= 100):
            raise ValueError
    except ValueError:
        print("Error: max_results must be an integer between 1 and 100.")
        sys.exit(1)

    output_dir = sys.argv[3]
    # os.makedirs(output_dir, exist_ok=True)
    logfile = os.path.join(output_dir, "processing.log")

    start_time = time.time()
    log_event(logfile, f"Starting ArXiv query: {search_query}")

    xml_data = fetch_arxiv_data(search_query, max_results, logfile)
    log_event(logfile, f"Fetched {max_results} results from ArXiv API")

    papers = parse_arxiv_xml(xml_data, logfile)

    all_word_counters, all_words = [], []
    for p in papers:
        log_event(logfile, f"Processing paper: {p['arxiv_id']}")
        stats, counter, words = analyze_abstract(p["abstract"])
        p["abstract_stats"] = stats
        all_word_counters.append(counter)
        all_words.extend(words)

    corpus_data = corpus_analysis(search_query, papers, all_word_counters, all_words)
    save_outputs(papers, corpus_data, output_dir)

    elapsed = time.time() - start_time
    log_event(logfile, f"Completed processing: {len(papers)} papers in {elapsed:.2f} seconds")


if __name__ == "__main__":
    main()

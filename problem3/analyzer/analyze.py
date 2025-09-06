#!/usr/bin/env python3

import os
import re
import json
import time
from collections import Counter
from itertools import islice
from datetime import datetime, timezone


def wait_for_process_complete(status_file):
    """Block until process_complete.json exists."""
    while not os.path.exists(status_file):
        time.sleep(1)


def tokenize(text):
    """Split text into lowercase words (alphanumeric only)."""
    return re.findall(r"\w+", text.lower())


def jaccard_similarity(doc1_words, doc2_words):
    """Calculate Jaccard similarity between two documents."""
    set1 = set(doc1_words)
    set2 = set(doc2_words)
    intersection = set1.intersection(set2)
    union = set1.union(set2)
    return len(intersection) / len(union) if union else 0.0


def ngrams(words, n):
    """Generate n-grams from a list of words."""
    return zip(*(islice(words, i, None) for i in range(n)))


def analyze_corpus(processed_dir):
    """Perform corpus-wide analysis across all processed documents."""
    documents = []
    all_words = []
    sentence_lengths = []
    word_lengths = []

    # Read all processed documents
    for fname in sorted(os.listdir(processed_dir)):
        if not fname.endswith(".json"):
            continue

        path = os.path.join(processed_dir, fname)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        text = data.get("text", "")
        words = tokenize(text)
        sentences = re.split(r"[.!?]", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        documents.append({"name": fname, "words": words})
        all_words.extend(words)
        sentence_lengths.extend(len(tokenize(s)) for s in sentences)
        word_lengths.extend(len(w) for w in words)

    total_words = len(all_words)
    unique_words = len(set(all_words))

    # Word frequencies
    word_counts = Counter(all_words)
    top_100_words = [
        {"word": w, "count": c, "frequency": c / total_words}
        for w, c in word_counts.most_common(100)
    ]

    # Document similarity
    similarities = []
    for i in range(len(documents)):
        for j in range(i + 1, len(documents)):
            sim = jaccard_similarity(documents[i]["words"], documents[j]["words"])
            similarities.append(
                {
                    "doc1": documents[i]["name"],
                    "doc2": documents[j]["name"],
                    "similarity": sim,
                }
            )

    # N-grams
    bigram_counts = Counter()
    trigram_counts = Counter()
    for doc in documents:
        bigram_counts.update([" ".join(bg) for bg in ngrams(doc["words"], 2)])
        trigram_counts.update([" ".join(tg) for tg in ngrams(doc["words"], 3)])

    top_bigrams = [{"bigram": bg, "count": c} for bg, c in bigram_counts.most_common(20)]
    top_trigrams = [
        {"trigram": tg, "count": c} for tg, c in trigram_counts.most_common(20)
    ]

    # Readability
    avg_sentence_length = (
        sum(sentence_lengths) / len(sentence_lengths) if sentence_lengths else 0
    )
    avg_word_length = sum(word_lengths) / len(word_lengths) if word_lengths else 0
    complexity_score = avg_sentence_length * avg_word_length

    return {
        "processing_timestamp": datetime.now(timezone.utc).isoformat(),
        "documents_processed": len(documents),
        "total_words": total_words,
        "unique_words": unique_words,
        "top_100_words": top_100_words,
        "document_similarity": similarities,
        "top_bigrams": top_bigrams,
        "top_trigrams": top_trigrams,
        "readability": {
            "avg_sentence_length": avg_sentence_length,
            "avg_word_length": avg_word_length,
            "complexity_score": complexity_score,
        },
    }


def main():
    status_dir = "/shared/status"
    processed_dir = "/shared/processed"
    analysis_dir = "/shared/analysis"

    process_status = os.path.join(status_dir, "process_complete.json")
    final_report = os.path.join(analysis_dir, "final_report.json")

    # Wait until processing stage is done
    wait_for_process_complete(process_status)

    # Perform analysis
    report = analyze_corpus(processed_dir)

    # Save final report
    # os.makedirs(analysis_dir, exist_ok=True)
    with open(final_report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()

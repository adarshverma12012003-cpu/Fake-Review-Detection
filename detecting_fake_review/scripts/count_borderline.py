import csv
from collections import Counter

counts = Counter()
with open('scripts/backfill_review_matches.csv', newline='', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        try:
            score = float(row['best_score'])
        except Exception:
            continue
        if 0.65 <= score <= 0.80:
            counts['borderline'] += 1
        elif score < 0.65:
            counts['below'] += 1
        elif score > 0.80:
            counts['above'] += 1
print(counts)

import csv

INPUT_CSV = 'scripts/backfill_review_matches.csv'
OUTPUT_CSV = 'scripts/backfill_review_matches_borderline.csv'
MIN_SCORE = 0.65
MAX_SCORE = 0.80

with open(INPUT_CSV, newline='', encoding='utf-8') as infile:
    reader = csv.DictReader(infile)
    rows = [row for row in reader if row.get('best_score')]

borderline = []
for row in rows:
    try:
        score = float(row['best_score'])
    except ValueError:
        continue
    if MIN_SCORE <= score <= MAX_SCORE:
        borderline.append(row)

with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as outfile:
    writer = csv.DictWriter(outfile, fieldnames=reader.fieldnames)
    writer.writeheader()
    writer.writerows(borderline)

print(f'Wrote {len(borderline)} borderline rows to {OUTPUT_CSV}')

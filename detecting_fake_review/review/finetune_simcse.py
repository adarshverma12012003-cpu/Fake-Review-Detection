"""Fine-tune a SentenceTransformer model with a SimCSE-style contrastive objective.

This script attempts to create positive pairs by calling a local paraphrase endpoint
(`python review/model_server.py` provides `/paraphrase`). If the paraphrase server is
unavailable, it falls back to unsupervised duplication (works as a dropout-based SimCSE).

Note: default `--epochs` is 3 for a better balance of speed and embedding quality.
Training benefits from a GPU; CPU-only runs will be slower.

Usage:
    python review/finetune_simcse.py --input review/merged_public.csv --out-dir review/simcse_model
"""
import os
import argparse
import logging
from typing import List

import pandas as pd
import requests

from sentence_transformers import SentenceTransformer, InputExample, losses
from torch.utils.data import DataLoader


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def try_paraphrase(text: str, server_url: str = 'http://127.0.0.1:9000/paraphrase') -> str:
    try:
        resp = requests.post(server_url, json={'text': text, 'max_length': 128})
        resp.raise_for_status()
        data = resp.json()
        # handle different return shapes
        if isinstance(data, list) and len(data) > 0:
            first = data[0]
            if isinstance(first, dict) and 'generated_text' in first:
                return first['generated_text']
            if isinstance(first, str):
                return first
        if isinstance(data, dict) and 'generated_text' in data:
            return data['generated_text']
    except Exception as e:
        logger.debug('Paraphrase server not available or failed: %s', e)
    return None


def build_examples(sentences: List[str], paraphrase_server: str = None, max_examples: int = 200000):
    examples = []
    count = 0
    for s in sentences:
        if not s or not isinstance(s, str):
            continue
        pos = None
        if paraphrase_server:
            pos = try_paraphrase(s, paraphrase_server)
        # fallback: duplicate sentence (unsupervised SimCSE style)
        if not pos:
            pos = s
        examples.append(InputExample(texts=[s, pos]))
        count += 1
        if count >= max_examples:
            break
    return examples


def fine_tune(
    input_csv: str,
    out_dir: str,
    model_name: str = 'sentence-transformers/all-MiniLM-L6-v2',
    epochs: int = 3,
    batch_size: int = 64,
    paraphrase_server: str = 'http://127.0.0.1:9000/paraphrase',
):
    df = pd.read_csv(input_csv)
    if 'review' not in df.columns:
        raise ValueError('input CSV must contain `review` column')

    sentences = df['review'].astype(str).tolist()

    # create training examples
    logger.info('Building training examples (paraphrase server: %s)', paraphrase_server)
    examples = build_examples(sentences, paraphrase_server=paraphrase_server)
    logger.info('Built %d training examples', len(examples))

    model = SentenceTransformer(model_name)

    train_dataloader = DataLoader(examples, shuffle=True, batch_size=batch_size)
    train_loss = losses.MultipleNegativesRankingLoss(model)

    os.makedirs(out_dir, exist_ok=True)
    logger.info('Starting training: model=%s epochs=%d batch_size=%d', model_name, epochs, batch_size)
    model.fit(
        train_objectives=[(train_dataloader, train_loss)],
        epochs=epochs,
        warmup_steps=max(100, len(train_dataloader) // 10),
        output_path=out_dir,
        show_progress_bar=True,
    )
    logger.info('Saved fine-tuned model to %s', out_dir)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default=os.path.join('review', 'merged_public.csv'))
    parser.add_argument('--out-dir', default=os.path.join('review', 'simcse_model'))
    parser.add_argument('--model', default='sentence-transformers/all-MiniLM-L6-v2')
    parser.add_argument('--epochs', type=int, default=3)
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--no-paraphrase', action='store_true', help='Disable paraphrase server use')
    args = parser.parse_args()

    paraphrase_server = None if args.no_paraphrase else 'http://127.0.0.1:9000/paraphrase'
    fine_tune(args.input, args.out_dir, model_name=args.model, epochs=args.epochs, batch_size=args.batch_size, paraphrase_server=paraphrase_server)


if __name__ == '__main__':
    main()

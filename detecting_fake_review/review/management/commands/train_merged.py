import os
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Train the fake review detection pipeline on merged_public.csv and save the model artifact.'

    def add_arguments(self, parser):
        parser.add_argument('--input', default=os.path.join('review', 'merged_public.csv'))
        parser.add_argument('--out-model', default=os.path.join('review', 'fake_review_model_merged.pkl'))
        parser.add_argument('--test-size', type=float, default=0.2)

    def handle(self, *args, **options):
        from review.train_model import train

        path = options['input']
        if not os.path.exists(path):
            self.stdout.write(self.style.WARNING(f'Input {path} not found. Falling back to review/train.csv'))
            path = os.path.join('review', 'train.csv')
            if not os.path.exists(path):
                self.stdout.write(self.style.ERROR('No training CSV found. Aborting.'))
                return

        out_model = options['out_model']
        test_size = float(options.get('test_size', 0.2))
        try:
            train(path=path, out_model=out_model, test_size=test_size)
            self.stdout.write(self.style.SUCCESS(f'Successfully trained and saved model to {out_model}'))
        except Exception as exc:
            self.stdout.write(self.style.ERROR(f'Training failed: {exc}'))

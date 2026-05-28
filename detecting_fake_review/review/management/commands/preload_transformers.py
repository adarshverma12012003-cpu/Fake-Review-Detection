from django.core.management.base import BaseCommand

from review.transformers_utils import preload_pipelines, get_cache_info


class Command(BaseCommand):
    help = 'Preload transformer pipelines into process cache'

    def handle(self, *args, **options):
        self.stdout.write('Preloading transformer pipelines...')
        preload_pipelines()
        keys = get_cache_info()
        self.stdout.write(self.style.SUCCESS(f'Preloaded pipelines: {keys}'))
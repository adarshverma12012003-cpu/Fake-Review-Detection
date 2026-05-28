from django.core.management.base import BaseCommand
import asyncio


class Command(BaseCommand):
    help = "Async test client for the AJAX health-check endpoint /transformer_status/check"

    def add_arguments(self, parser):
        parser.add_argument('--url', default='http://127.0.0.1:8000/transformer_status/check')

    def handle(self, *args, **options):
        url = options['url']
        try:
            asyncio.run(self._run(url))
        except KeyboardInterrupt:
            print('\nInterrupted')

    async def _run(self, url):
        try:
            import httpx
        except Exception:
            print('Please install httpx: pip install httpx')
            return

        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(url, timeout=10)
                print('Status:', resp.status_code)
                try:
                    print('JSON:', resp.json())
                except Exception:
                    print('Text:', resp.text)
            except Exception as e:
                print('Error calling endpoint:', e)

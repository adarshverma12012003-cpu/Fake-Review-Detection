from django.core.management.base import BaseCommand
import asyncio


class Command(BaseCommand):
    help = "Simple SSE client that connects to /transformer_status/stream and prints events. Useful to test ASGI SSE behavior."

    def add_arguments(self, parser):
        parser.add_argument('--url', default='http://127.0.0.1:8000/transformer_status/stream')
        parser.add_argument('--timeout', type=int, default=15, help='How many seconds to listen before exiting')

    def handle(self, *args, **options):
        url = options['url']
        timeout = options['timeout']
        try:
            asyncio.run(self._run(url, timeout))
        except KeyboardInterrupt:
            print('\nInterrupted')

    async def _run(self, url, timeout):
        try:
            import httpx
        except Exception:
            print('Please install httpx: pip install httpx')
            return

        print(f'Connecting to {url} (listening {timeout}s)...')
        async with httpx.AsyncClient(timeout=None) as client:
            try:
                async with client.stream('GET', url) as response:
                    if response.status_code != 200:
                        print('Bad response status:', response.status_code)
                        return
                    start = asyncio.get_event_loop().time()
                    async for line in response.aiter_lines():
                        if line:
                            print(line)
                        if asyncio.get_event_loop().time() - start > timeout:
                            print('Done listening')
                            break
            except Exception as e:
                print('Error while streaming:', e)

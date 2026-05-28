import re
import time
import asyncio
from django.conf import settings

_PIPELINE_CACHE = {}
_MODEL_SERVER_HEALTH = {}
_PRELOAD_PROGRESS = {}


def get_pipeline(task, model_name, tokenizer_name=None, **kwargs):
    key = f"{task}::{model_name}::{tokenizer_name}"
    if key in _PIPELINE_CACHE:
        return _PIPELINE_CACHE[key]
    try:
        from transformers import pipeline
        pipe = pipeline(task, model=model_name, tokenizer=(tokenizer_name or model_name), **kwargs)
        _PIPELINE_CACHE[key] = pipe
        return pipe
    except Exception:
        return None


def preload_pipelines(pipelines=None):
    """Preload a list of (task, model, tokenizer, kwargs) into the in-process cache.
    Respects the `USE_TRANSFORMERS` Django setting (defaults to True).
    """
    # Keep a synchronous wrapper for backward compatibility; delegate to async loader
    try:
        import asyncio
        asyncio.run(async_preload_pipelines(pipelines))
    except Exception:
        # best-effort fallback to synchronous preload
        if not getattr(settings, 'USE_TRANSFORMERS', True):
            return
        if pipelines is None:
            pipelines = [
                ('fill-mask', 'bert-base-uncased', None, {'top_k': 1}),
                ('text2text-generation', 't5-small', 't5-small', {}),
            ]
        for task, model, tok, kwargs in pipelines:
            try:
                get_pipeline(task, model, tokenizer_name=tok, **kwargs)
            except Exception:
                pass


async def async_preload_pipelines(pipelines=None):
    """Async preload function that loads pipelines using thread workers for blocking calls.

    This avoids blocking the event loop when running under ASGI. It uses `asyncio.to_thread`
    to call the blocking `get_pipeline` helper.
    """
    if not getattr(settings, 'USE_TRANSFORMERS', True):
        return
    if pipelines is None:
        pipelines = [
            ('fill-mask', 'bert-base-uncased', None, {'top_k': 1}),
            ('text2text-generation', 't5-small', 't5-small', {}),
        ]

    total = len(pipelines)
    # initialize progress
    key = 'default'
    _PRELOAD_PROGRESS[key] = {
        'status': 'running',
        'current': 0,
        'total': total,
        'current_model': None,
        'started_at': time.time(),
        'finished_at': None,
        'error': None,
    }

    # attempt to persist progress in DB
    try:
        from django.utils import timezone
        from review.models import PreloadProgress
        PreloadProgress.objects.update_or_create(
            key=key,
            defaults={
                'status': 'running',
                'current': 0,
                'total': total,
                'current_model': None,
                'started_at': timezone.now(),
                'finished_at': None,
                'error': None,
            }
        )
        db_available = True
    except Exception:
        db_available = False

    for i, (task, model, tok, kwargs) in enumerate(pipelines, start=1):
        try:
            _PRELOAD_PROGRESS[key]['current_model'] = f"{task}:{model}"
            if db_available:
                try:
                    PreloadProgress.objects.filter(key=key).update(current_model=f"{task}:{model}")
                except Exception:
                    pass
            await asyncio.to_thread(get_pipeline, task, model, tok, **kwargs)
            _PRELOAD_PROGRESS[key]['current'] = i
            if db_available:
                try:
                    PreloadProgress.objects.filter(key=key).update(current=i)
                except Exception:
                    pass
        except Exception as e:
            _PRELOAD_PROGRESS[key]['error'] = str(e)
            if db_available:
                try:
                    PreloadProgress.objects.filter(key=key).update(error=str(e), current=i)
                except Exception:
                    pass
            # continue loading remaining pipelines
            _PRELOAD_PROGRESS[key]['current'] = i
            continue

    _PRELOAD_PROGRESS[key]['status'] = 'done'
    _PRELOAD_PROGRESS[key]['finished_at'] = time.time()
    if db_available:
        try:
            PreloadProgress.objects.filter(key=key).update(status='done', finished_at=timezone.now(), current=total)
        except Exception:
            pass


def get_cache_info():
    """Return a summary of cached pipelines."""
    try:
        return list(_PIPELINE_CACHE.keys())
    except Exception:
        return []


def clear_cache():
    """Clear in-process pipeline cache."""
    _PIPELINE_CACHE.clear()


def is_model_server_healthy(url, timeout=0.5, ttl=30):
    """Check and cache the health of a model server URL.

    Returns True if server /health returns 200 within timeout. Caches result for `ttl` seconds.
    """
    if not url:
        return False
    key = url.rstrip('/')
    import time
    now = time.time()
    entry = _MODEL_SERVER_HEALTH.get(key)
    if entry:
        status, ts = entry
        if now - ts < ttl:
            return status
    # perform a real check
    try:
        import requests
        resp = requests.get(key.rstrip('/') + '/health', timeout=timeout)
        status = resp.status_code == 200
    except Exception:
        status = False
    _MODEL_SERVER_HEALTH[key] = (status, now)
    return status


def clear_health_cache():
    _MODEL_SERVER_HEALTH.clear()


def get_preload_progress():
    key = 'default'
    # prefer DB-backed progress if available
    try:
        from review.models import PreloadProgress
        obj = PreloadProgress.objects.filter(key=key).first()
        if obj:
            return obj.to_dict()
    except Exception:
        pass

    return _PRELOAD_PROGRESS.get(key, {'status': 'idle', 'current': 0, 'total': 0, 'current_model': None})


def start_preload_background(pipelines=None):
    """Start preload in background. Works both under ASGI (schedules task) or sync (threads).

    Returns True if the background task was successfully started.
    """
    try:
        loop = asyncio.get_running_loop()
        # schedule async task
        loop.create_task(async_preload_pipelines(pipelines))
        return True
    except RuntimeError:
        # no running loop -> start in a background thread
        import threading

        def _runner():
            try:
                asyncio.run(async_preload_pipelines(pipelines))
            except Exception:
                pass

        t = threading.Thread(target=_runner, daemon=True)
        t.start()
        return True
    except Exception:
        return False


def get_health_info(url, ttl_default=30):
    """Return health info for the given model server URL.

    Returns a dict: { 'url': url, 'status': bool, 'last_checked': timestamp or None, 'age_seconds': float or None, 'ttl': int }
    """
    key = (url or '').rstrip('/')
    if not key:
        return {'url': None, 'status': False, 'last_checked': None, 'age_seconds': None, 'ttl': ttl_default}
    entry = _MODEL_SERVER_HEALTH.get(key)
    if not entry:
        return {'url': key, 'status': False, 'last_checked': None, 'age_seconds': None, 'ttl': ttl_default}
    status, ts = entry
    import time
    age = time.time() - ts
    ttl = getattr(settings, 'MODEL_SERVER_HEALTH_TTL', ttl_default)
    return {'url': key, 'status': bool(status), 'last_checked': ts, 'age_seconds': age, 'ttl': ttl}


async def async_is_model_server_healthy(url, timeout=0.5, ttl=30):
    """Async version of health check. Uses httpx.AsyncClient when available,
    otherwise falls back to running a blocking request in a thread.
    Caches result in the same `_MODEL_SERVER_HEALTH` store (process-local).
    """
    if not url:
        return False
    key = url.rstrip('/')
    now = time.time()
    entry = _MODEL_SERVER_HEALTH.get(key)
    if entry:
        status, ts = entry
        if now - ts < ttl:
            return status

    # perform a real async check
    try:
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(key + '/health', timeout=timeout)
                status = resp.status_code == 200
        except Exception:
            # fallback to synchronous requests executed in a thread
            import requests

            def _blocking():
                try:
                    r = requests.get(key + '/health', timeout=timeout)
                    return r.status_code == 200
                except Exception:
                    return False

            status = await asyncio.to_thread(_blocking)
    except Exception:
        status = False

    _MODEL_SERVER_HEALTH[key] = (status, now)
    return status


async def async_clear_health_cache():
    _MODEL_SERVER_HEALTH.clear()


async def async_get_health_info(url, ttl_default=30):
    """Async wrapper to return the same structure as `get_health_info`.
    Note: relies on `_MODEL_SERVER_HEALTH` which may be updated by `async_is_model_server_healthy`.
    """
    key = (url or '').rstrip('/')
    if not key:
        return {'url': None, 'status': False, 'last_checked': None, 'age_seconds': None, 'ttl': ttl_default}
    entry = _MODEL_SERVER_HEALTH.get(key)
    if not entry:
        return {'url': key, 'status': False, 'last_checked': None, 'age_seconds': None, 'ttl': ttl_default}
    status, ts = entry
    age = time.time() - ts
    ttl = getattr(settings, 'MODEL_SERVER_HEALTH_TTL', ttl_default)
    return {'url': key, 'status': bool(status), 'last_checked': ts, 'age_seconds': age, 'ttl': ttl}


def highlight_text(text, top_words):
    if not text or not top_words:
        return text

    def _replacer(match):
        word = match.group(0)
        return f'<span class="hl">{word}</span>'

    pattern = r"\b(" + '|'.join(re.escape(w) for w in top_words) + r")\b"
    try:
        return re.sub(pattern, _replacer, text, flags=re.IGNORECASE)
    except Exception:
        return text

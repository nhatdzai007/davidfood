"""Gunicorn config for the VPS: gunicorn -c deploy/gunicorn.conf.py config.wsgi (Linux only).

gthread workers keep a slow AI chat turn (SSE stream, up to ~5 min) from blocking other visitors: each worker serves
`threads` requests at once. With more than one worker, REDIS_URL must be set so rate limits and chat locks are shared."""
import multiprocessing
import os

bind = os.getenv('GUNICORN_BIND', '127.0.0.1:8001')          # nginx proxies to this address only
worker_class = 'gthread'
workers = int(os.getenv('GUNICORN_WORKERS', '0')) or min(multiprocessing.cpu_count() * 2 + 1, 4)
threads = int(os.getenv('GUNICORN_THREADS', '8'))
timeout = int(os.getenv('GUNICORN_TIMEOUT', '330'))           # > 300 s LLM call, so streaming chat turns are not killed
graceful_timeout = int(os.getenv('GUNICORN_GRACEFUL_TIMEOUT', '60'))
keepalive = 5
max_requests = 1000                                            # recycle workers now and then (memory hygiene)
max_requests_jitter = 100
accesslog = '-'                                                # stdout -> journalctl -u davidfood
errorlog = '-'
loglevel = os.getenv('GUNICORN_LOG_LEVEL', 'info')
access_log_format = '%({x-forwarded-for}i)s %(m)s %(U)s %(s)s %(b)s %(M)sms "%(f)s" "%(a)s"'
forwarded_allow_ips = '127.0.0.1'                              # trust X-Forwarded-* only from local nginx
proc_name = 'davidfood'

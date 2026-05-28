# Gunicorn configuration file used by Render
import multiprocessing

bind = '0.0.0.0:8000'
workers = 3
worker_class = 'sync'
threads = 2
timeout = 120
loglevel = 'info'
accesslog = '-'
errorlog = '-'

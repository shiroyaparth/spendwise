import os

# Hosting platform PORT environment variable deta hai
bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"

# 1 worker + threads: Flask-Limiter ki in-memory counting per-process hoti hai,
# isliye single worker rakhne se rate limit exact rehta hai. Single-user app ke liye kaafi.
workers = 1
threads = 4

timeout = 30

# Logs stdout/stderr par, hosting platform unhe dikhata hai
accesslog = "-"
errorlog = "-"
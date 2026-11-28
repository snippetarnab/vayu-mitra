import os
import sys

# Ensure root directory is on the path so server.py can be imported
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from server import VayuMitraHandler

# Vercel Python runtime detects and calls a subclass of BaseHTTPRequestHandler named 'handler'
class handler(VayuMitraHandler):
    pass

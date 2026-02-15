import sys
import os

APP_DIR = "/home/ubuntu/flaskapp"
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from flaskapp import app as application


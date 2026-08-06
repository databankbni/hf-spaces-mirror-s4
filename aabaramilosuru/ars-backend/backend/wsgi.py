"""
Aaba Ramilo Suru - Cloud Deployment WSGI Entrypoint (Hugging Face Spaces)
Imports the merged backend application with cloud-appropriate defaults.

The main application (app.py) auto-detects whether to serve the admin panel
based on directory existence — on HF Spaces there's no admin/ dir, so it
returns JSON API info at the root.
"""

import os

# Skip env validation on HF Spaces (secrets managed via HF dashboard)
os.environ.setdefault("SKIP_ENV_VALIDATION", "1")

# Import the app from the merged backend
from app import app

# Expose for gunicorn
# (app is already the Flask instance)

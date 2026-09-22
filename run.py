"""
Entry point. Run with: python run.py
Port defaults to 5050; override with the EVAL_TOOL_PORT env var if that
collides with something else locally (e.g. macOS AirPlay Receiver).
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("EVAL_TOOL_PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=False)

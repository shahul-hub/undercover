"""Start the claims queue over: uv run -m backend.reset"""

from backend import db

if __name__ == "__main__":
    db.reset()
    print("The claims queue has been reset.")

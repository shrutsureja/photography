import os

# Set your photos folder ONCE here (use forward slashes, even on Windows).
# Example: PHOTOS_DIR = "/home/you/Pictures/event-photos"
# Example: PHOTOS_DIR = "D:/Photos/2026"
# You can also override it with the PHOTOS_DIR environment variable.
PHOTOS_DIR = os.getenv("PHOTOS_DIR", "/path/to/photos")

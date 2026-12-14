"""Saving and removing profile pictures."""

import os
import uuid

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
ALLOWED_PHOTOS = {".png", ".jpg", ".jpeg"}


def is_allowed(filename):
    return os.path.splitext(filename)[1].lower() in ALLOWED_PHOTOS


def save_photo(file):
    """Save the uploaded picture and return its new file name."""
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    filename = uuid.uuid4().hex + os.path.splitext(file.filename)[1].lower()
    file.save(os.path.join(UPLOAD_FOLDER, filename))
    return filename


def remove_photo(filename):
    if filename:
        path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(path):
            os.remove(path)

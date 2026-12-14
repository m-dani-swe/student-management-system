"""Picture CAPTCHA. Answers stay on the server, never in the browser cookie."""

import io
import secrets
import time

from PIL import Image, ImageDraw, ImageFont

LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alikes such as O/0 or I/1
LIFETIME = 300  # seconds
CHALLENGES = {}  # token -> (answer, expiry time)


def new_captcha():
    """Create a new challenge and return its token."""
    now = time.time()
    for token, (_, expiry) in list(CHALLENGES.items()):
        if expiry < now:
            CHALLENGES.pop(token, None)
    token = secrets.token_urlsafe(16)
    answer = "".join(secrets.choice(LETTERS) for _ in range(5))
    CHALLENGES[token] = (answer, now + LIFETIME)
    return token


def check_captcha(token, typed):
    """Each CAPTCHA can be tried only once."""
    answer, expiry = CHALLENGES.pop(token, (None, 0))
    return answer is not None and time.time() < expiry and typed.strip().upper() == answer


def draw_captcha(token):
    """Return the picture as PNG bytes, or None if the token is unknown."""
    if token not in CHALLENGES:
        return None
    rand = secrets.SystemRandom()
    image = Image.new("RGB", (220, 70), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)

    for position, letter in enumerate(CHALLENGES[token][0]):
        tile = Image.new("RGBA", (50, 60))
        ImageDraw.Draw(tile).text((10, 5), letter, font=font, fill=(11, 38, 128))
        tile = tile.rotate(rand.randint(-25, 25))
        image.paste(tile, (8 + position * 40, rand.randint(0, 10)), tile)

    for _ in range(6):  # lines and dots make it harder for bots
        draw.line([(rand.randint(0, 220), rand.randint(0, 70)) for _ in range(2)], fill=(120, 130, 160))
    for _ in range(250):
        draw.point((rand.randint(0, 219), rand.randint(0, 69)), fill=(80, 80, 80))

    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()

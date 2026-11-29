import os


# TODO: Move this to a database
def is_admin(user_id) -> bool:
    """ADMIN_USER_IDS: comma separated user ids."""
    return str(user_id) in [part.strip() for part in os.getenv("ADMIN_USER_IDS", "").split(",")]
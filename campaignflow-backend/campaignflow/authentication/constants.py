# Field limits

USER_EMAIL_MAX_LENGTH = 254
USER_NICKNAME_MAX_LENGTH = 50
USER_FIRST_NAME_MAX_LENGTH = 150
USER_LAST_NAME_MAX_LENGTH = 150
USER_PASSWORD_MAX_LENGTH = 1024


# Rate limiting

LOGIN_RATE_LIMIT = "5/m"
REGISTER_RATE_LIMIT = "5/m"

LOGIN_RATE_LIMIT_GROUP = "authentication_login"
REGISTER_RATE_LIMIT_GROUP = "authentication_register"


# Response messages

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."
LOGIN_RATE_LIMIT_MESSAGE = "Too many login attempts. Please try again later."
REGISTER_RATE_LIMIT_MESSAGE = "Too many registration attempts. Please try again later."


# Response headers

AUTH_CACHE_CONTROL = "no-store"

# Administration

USER_ADMIN_PAGE_SIZE = 50
USER_ADMIN_DEFAULT_ORDERING = ("email", "id")
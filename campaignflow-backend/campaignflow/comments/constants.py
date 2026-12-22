from campaignflow.comments.enums import CommentContentField


COMMENT_BODY_MAX_LENGTH = 10000
COMMENT_ANCHOR_QUOTE_MAX_LENGTH = 5000
COMMENT_ANCHOR_IDENTIFIER_MAX_LENGTH = 100
COMMENT_ANCHOR_SCHEMA_VERSION = 1
COMMENT_INITIAL_REVISION = 1

COMMENT_THREAD_PAGE_SIZE = 20
COMMENT_REPLY_PAGE_SIZE = 30
COMMENT_MAX_PAGE_SIZE = 100

COMMENT_THREAD_ORDERING = ("-created_at", "-id")
COMMENT_REPLY_ORDERING = ("created_at", "id")

# This allowlist is intentionally narrower than the submitted content snapshot.
# Client-visible anchors may be made only against the existing client projection.
# Never add internal_notes/creative_instructions or other non-public fields here.
# The permission/anchor service must verify the live projection too.
COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS = frozenset({
    CommentContentField.TITLE,
    CommentContentField.TOPIC,
    CommentContentField.COPY,
    CommentContentField.CTA,
    CommentContentField.DESTINATION_URL,
})
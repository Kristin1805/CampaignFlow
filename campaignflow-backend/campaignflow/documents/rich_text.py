import json
import re

from copy import deepcopy
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from campaignflow.documents.constants import (
    MAX_RICH_TEXT_BYTES, MAX_RICH_TEXT_NODES,
    MAX_RICH_TEXT_DEPTH, MAX_RICH_TEXT_LENGTH,
    RICH_TEXT_NODE_TYPES, RICH_TEXT_MARK_TYPES,
    RICH_TEXT_ALIGNMENTS, RICH_TEXT_URL_SCHEMES,
    RICH_TEXT_HEADING_LEVELS,
)


class RichTextValidator:

    COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")
    LANGUAGE_PATTERN = re.compile(r"[a-zA-Z0-9_+#.-]{1,50}")

    MAX_URL_LENGTH = 2048
    MAX_LIST_START = 100000

    BLOCK_NODES = frozenset({
        "paragraph", "heading", "bulletList", "orderedList",
        "blockquote", "codeBlock", "horizontalRule",
    })

    INLINE_NODES = frozenset({"text", "hardBreak"})

    LEAF_NODES = frozenset({"horizontalRule", "hardBreak"})

    REQUIRED_CONTENT_NODES = frozenset({
        "doc", "blockquote", "bulletList",
        "orderedList", "listItem",
    })

    LINK_TARGETS = frozenset({None, "_blank", "_self"})

    LINK_RELATIONSHIPS = frozenset({
        "noopener", "noreferrer", "nofollow",
    })

    CHILDREN = {
        "doc": BLOCK_NODES,
        "paragraph": INLINE_NODES,
        "heading": INLINE_NODES,
        "blockquote": BLOCK_NODES,
        "bulletList": frozenset({"listItem"}),
        "orderedList": frozenset({"listItem"}),
        "listItem": BLOCK_NODES,
        "codeBlock": frozenset({"text"}),
    }

    NODE_ATTRIBUTES = {
        "paragraph": frozenset({"textAlign"}),
        "heading": frozenset({"level", "textAlign"}),
        "orderedList": frozenset({"start"}),
        "codeBlock": frozenset({"language"}),
    }

    MARK_ATTRIBUTES = {
        "link": frozenset({"href", "target", "rel"}),
        "textStyle": frozenset({"color"}),
        "highlight": frozenset({"color"}),
    }

    def __init__(self):
        self.node_count = 0
        self.text_length = 0

    @staticmethod
    def fail(path, message):
        raise ValidationError(f"{path}: {message}")

    @classmethod
    def validate_keys(cls, value, allowed, path):
        if not isinstance(value, dict):
            cls.fail(path, "Expected an object.")

        if any(not isinstance(key, str) for key in value):
            cls.fail(path, "Object keys must be strings.")

        unknown = set(value) - allowed

        if unknown:
            cls.fail(
                path,
                f"Unsupported attributes: {sorted(unknown)}.",
            )

    @classmethod
    def validate_url(cls, value, path):
        if (
            not isinstance(value, str)
            or not value
            or len(value) > cls.MAX_URL_LENGTH
        ):
            cls.fail(path, "Invalid URL.")

        if value != value.strip():
            cls.fail(path, "Invalid URL whitespace.")

        if any(
            character.isspace()
            or ord(character) < 32
            or 127 <= ord(character) <= 159
            for character in value
        ):
            cls.fail(path, "Invalid URL characters.")

        if "\\" in value:
            cls.fail(path, "Backslashes are not allowed in URLs.")

        try:
            parsed = urlsplit(value)
            scheme = parsed.scheme.lower()

            if scheme not in RICH_TEXT_URL_SCHEMES:
                cls.fail(path, "Unsupported URL scheme.")

            if scheme in {"http", "https"}:
                if not parsed.hostname:
                    cls.fail(path, "URL hostname is required.")

                if (
                    parsed.username is not None
                    or parsed.password is not None
                ):
                    cls.fail(path, "URL credentials are not allowed.")

                parsed.port

            elif scheme == "mailto":
                if not parsed.path or parsed.netloc:
                    cls.fail(path, "Email address is required.")

                try:
                    validate_email(parsed.path)

                except ValidationError:
                    cls.fail(path, "Invalid email address.")

        except ValueError:
            cls.fail(path, "Invalid URL.")

    @classmethod
    def validate_color(cls, value, path):
        if (
            not isinstance(value, str)
            or not cls.COLOR_PATTERN.fullmatch(value)
        ):
            cls.fail(path, "Expected a hexadecimal color.")

    @classmethod
    def validate_link_attributes(cls, attrs, path):
        cls.validate_url(
            attrs.get("href"), f"{path}.href",
        )

        target = attrs.get("target")

        if target is not None and not isinstance(target, str):
            cls.fail(path, "Invalid link target.")

        if target not in cls.LINK_TARGETS:
            cls.fail(path, "Unsupported link target.")

        rel = attrs.get("rel")
        relationships = set()

        if rel is not None:
            if not isinstance(rel, str):
                cls.fail(path, "Invalid link relationship.")

            relationships = set(rel.split())

            if relationships - cls.LINK_RELATIONSHIPS:
                cls.fail(path, "Unsupported link relationship.")

        if target == "_blank" and "noopener" not in relationships:
            cls.fail(path, "External links require noopener.")

    @classmethod
    def validate_mark(cls, mark, path):
        cls.validate_keys(mark, {"type", "attrs"}, path)

        mark_type = mark.get("type")

        if (
            not isinstance(mark_type, str)
            or mark_type not in RICH_TEXT_MARK_TYPES
        ):
            cls.fail(path, "Unsupported formatting mark.")

        attrs = mark.get("attrs", {})

        cls.validate_keys(
            attrs,
            cls.MARK_ATTRIBUTES.get(mark_type, set()),
            f"{path}.attrs",
        )

        if mark_type == "link":
            cls.validate_link_attributes(
                attrs, f"{path}.attrs",
            )

        elif mark_type in {"textStyle", "highlight"}:
            color = attrs.get("color")

            if color is not None:
                cls.validate_color(
                    color, f"{path}.attrs.color",
                )

    @classmethod
    def validate_node_attributes(cls, node_type, attrs, path):
        cls.validate_keys(
            attrs, cls.NODE_ATTRIBUTES.get(node_type, set()), path,
        )

        if "textAlign" in attrs:
            alignment = attrs["textAlign"]

            if alignment is not None and (
                not isinstance(alignment, str)
                or alignment not in RICH_TEXT_ALIGNMENTS
            ):
                cls.fail(path, "Unsupported text alignment.")

        if node_type == "heading":
            level = attrs.get("level")

            if (
                type(level) is not int
                or level not in RICH_TEXT_HEADING_LEVELS
            ):
                cls.fail(path, "Invalid heading level.")

        elif node_type == "orderedList":
            start = attrs.get("start", 1)

            if (
                type(start) is not int
                or not 1 <= start <= cls.MAX_LIST_START
            ):
                cls.fail(path, "Invalid list starting number.")

        elif node_type == "codeBlock":
            language = attrs.get("language")

            if language is not None and (
                not isinstance(language, str)
                or not cls.LANGUAGE_PATTERN.fullmatch(language)
            ):
                cls.fail(path, "Invalid code language.")

    def validate_text_node(self, *, node, path, parent):
        text = node.get("text")

        if not isinstance(text, str) or not text:
            self.fail(path, "Text node requires non-empty text.")

        if "content" in node:
            self.fail(path, "Text nodes cannot contain child nodes.")

        self.text_length += len(text)

        if self.text_length > MAX_RICH_TEXT_LENGTH:
            self.fail(path, "Maximum text length exceeded.")

        marks = node.get("marks", [])

        if not isinstance(marks, list):
            self.fail(path, "Marks must be a list.")

        if len(marks) > len(RICH_TEXT_MARK_TYPES):
            self.fail(path, "Too many formatting marks.")

        if parent == "codeBlock" and marks:
            self.fail(
                path,
                "Code block text cannot contain formatting marks.",
            )

        mark_types = set()

        for index, mark in enumerate(marks):
            mark_path = f"{path}.marks[{index}]"

            self.validate_mark(mark, mark_path)

            mark_type = mark["type"]

            if mark_type in mark_types:
                self.fail(mark_path, "Duplicate formatting mark.")

            mark_types.add(mark_type)

        if "code" in mark_types and len(mark_types) > 1:
            self.fail(path, "Inline code cannot contain other marks.")

    def validate_node(self, node, path="doc", depth=0, parent=None):
        if depth > MAX_RICH_TEXT_DEPTH:
            self.fail(path, "Maximum nesting depth exceeded.")

        self.node_count += 1

        if self.node_count > MAX_RICH_TEXT_NODES:
            self.fail(path, "Maximum node count exceeded.")

        self.validate_keys(
            node, {"type", "attrs", "content", "text", "marks"}, path,
        )

        node_type = node.get("type")

        if (
            not isinstance(node_type, str)
            or node_type not in RICH_TEXT_NODE_TYPES
        ):
            self.fail(path, "Unsupported node type.")

        if parent is None and node_type != "doc":
            self.fail(path, "Root node must be a document.")

        if parent is not None:
            allowed_children = self.CHILDREN.get(parent, set())

            if node_type not in allowed_children:
                self.fail(
                    path,
                    f"Node {node_type} is not allowed inside {parent}.",
                )

        self.validate_node_attributes(
            node_type, node.get("attrs", {}), f"{path}.attrs",
        )

        if node_type == "text":
            self.validate_text_node(
                node=node, path=path, parent=parent,
            )
            return

        if "text" in node or "marks" in node:
            self.fail(path, "Only text nodes can contain text or marks.")

        if node_type in self.LEAF_NODES:
            if "content" in node:
                self.fail(path, "Leaf nodes cannot contain child nodes.")

            return

        children = node.get("content", [])

        if not isinstance(children, list):
            self.fail(path, "Node content must be a list.")

        if len(children) > MAX_RICH_TEXT_NODES - self.node_count:
            self.fail(path, "Maximum node count exceeded.")

        if node_type in self.REQUIRED_CONTENT_NODES and not children:
            self.fail(path, "Node requires child content.")

        if node_type == "listItem":
            first = children[0]

            if not isinstance(first, dict) or first.get("type") != "paragraph":
                self.fail(path, "List items must start with a paragraph.")

        for index, child in enumerate(children):
            self.validate_node(
                child, path=f"{path}.content[{index}]",
                depth=depth + 1, parent=node_type,
            )

    @classmethod
    def validate_size(cls, value):
        try:
            encoded = json.dumps(
                value, ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")

        except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
            raise ValidationError("Invalid rich text JSON.") from exc

        if len(encoded) > MAX_RICH_TEXT_BYTES:
            raise ValidationError(
                "Rich text content exceeds the maximum size.",
            )

    @classmethod
    def validate(cls, value):
        validator = cls()

        validator.validate_node(value)
        cls.validate_size(value)


class RichTextContent:

    TEXT_SEPARATOR_NODES = frozenset({
        "doc", "blockquote", "bulletList",
        "orderedList", "listItem",
    })

    @staticmethod
    def empty():
        return {
            "type": "doc",
            "content": [{"type": "paragraph"}],
        }

    @classmethod
    def from_plain_text(cls, value):
        if value is None:
            return cls.empty()

        if not isinstance(value, str):
            raise ValidationError("Expected plain text.")

        if not value:
            return cls.empty()

        if len(value) > MAX_RICH_TEXT_LENGTH:
            raise ValidationError("Maximum text length exceeded.")

        normalized = value.replace("\r\n", "\n").replace("\r", "\n")

        paragraph_count = normalized.count("\n") + 1

        if paragraph_count + 1 > MAX_RICH_TEXT_NODES:
            raise ValidationError("Maximum node count exceeded.")

        lines = normalized.split("\n")
        node_count = 1 + len(lines) + sum(bool(line) for line in lines)

        if node_count > MAX_RICH_TEXT_NODES:
            raise ValidationError("Maximum node count exceeded.")

        paragraphs = []

        for line in lines:
            paragraph = {"type": "paragraph"}

            if line:
                paragraph["content"] = [
                    {"type": "text", "text": line},
                ]

            paragraphs.append(paragraph)

        result = {
            "type": "doc",
            "content": paragraphs,
        }

        RichTextValidator.validate(result)

        return result

    @classmethod
    def normalize(cls, value):
        if value is None or isinstance(value, str):
            return cls.from_plain_text(value)

        RichTextValidator.validate(value)

        return deepcopy(value)

    @classmethod
    def extract_text(cls, node):
        node_type = node["type"]

        if node_type == "text":
            return node["text"]

        if node_type == "hardBreak":
            return "\n"

        separator = (
            "\n" if node_type in cls.TEXT_SEPARATOR_NODES else ""
        )

        return separator.join(
            cls.extract_text(child)
            for child in node.get("content", [])
        )

    @classmethod
    def to_plain_text(cls, value):
        RichTextValidator.validate(value)

        return cls.extract_text(value)

    @classmethod
    def is_empty(cls, value):
        if value is None:
            return True

        if isinstance(value, str):
            return not value.strip()

        return not cls.to_plain_text(value).strip()
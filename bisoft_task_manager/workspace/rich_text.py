from html import escape
from html.parser import HTMLParser

from django.utils.html import linebreaks
from django.utils.safestring import mark_safe


ALLOWED_TAGS = {"a", "b", "br", "div", "em", "i", "li", "ol", "p", "strong", "u", "ul"}
VOID_TAGS = {"br"}


class RichTextSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag not in ALLOWED_TAGS:
            return
        if tag == "a":
            href = next((value for name, value in attrs if name.lower() == "href"), "")
            href = href if href.startswith(("http://", "https://", "mailto:")) else ""
            self.parts.append(f'<a href="{escape(href, quote=True)}" target="_blank" rel="noopener">')
            return
        self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(escape(data))

    def get_html(self):
        return "".join(self.parts).strip()


def sanitize_rich_text(value):
    if not value:
        return ""
    parser = RichTextSanitizer()
    parser.feed(str(value))
    parser.close()
    return parser.get_html()


def render_rich_text(value):
    if not value:
        return ""
    text = str(value)
    if "<" not in text:
        return mark_safe(linebreaks(escape(text)))
    return mark_safe(sanitize_rich_text(text))

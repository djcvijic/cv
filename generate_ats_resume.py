#!/usr/bin/env python3
"""
Generates a plain, black-and-white, single-column, pictureless ATS resume
from index.html, so the ATS version never drifts out of sync with the main
CV. Usage:

    python3 generate_ats_resume.py [--input index.html] [--output resume-ats.html]

Re-run it any time index.html changes; it always regenerates the output
from scratch. The generated file has no contact-info hiding - the email is
written out in plain text, since it's not meant to be publicly deployed.
"""

import argparse
import re
from html.parser import HTMLParser

EMAIL = "djordje.cvijic.etf@gmail.com"


class Node:
    def __init__(self, tag=None, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.parent = parent
        self.children = []  # list of Node or str


class TreeBuilder(HTMLParser):
    VOID_TAGS = {"img", "br", "hr", "meta", "link", "input"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, parent=self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.stack[-1].tag not in ("script", "style"):
            self.stack[-1].children.append(data)


def find_all(node, tag=None, cls=None, id_=None, direct_children_only=False):
    results = []
    children = node.children if isinstance(node, Node) else []
    for child in children:
        if isinstance(child, Node):
            matches = (
                (tag is None or child.tag == tag)
                and (cls is None or cls in (child.attrs.get("class") or "").split())
                and (id_ is None or child.attrs.get("id") == id_)
            )
            if matches:
                results.append(child)
            if not direct_children_only:
                results.extend(find_all(child, tag, cls, id_))
    return results


def find_first(node, tag=None, cls=None, id_=None, direct_children_only=False):
    results = find_all(node, tag, cls, id_, direct_children_only)
    return results[0] if results else None


def text_of(node, email_placeholder=EMAIL):
    if node is None:
        return ""
    if node.attrs.get("id") == "email-address-text":
        return email_placeholder
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        else:
            parts.append(text_of(child, email_placeholder))
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def parse(html):
    builder = TreeBuilder()
    builder.feed(html)
    return builder.root


def extract(root):
    data = {}

    data["name"] = text_of(find_first(root, "h1", cls="header-name"))
    data["title"] = text_of(find_first(root, "div", cls="header-title"))

    contact_items = []
    contact_ul = find_first(root, "ul", id_="contact-info")
    for li in find_all(contact_ul, "li", direct_children_only=True):
        a = find_first(li, "a")
        contact_items.append(text_of(a))
    data["contact"] = contact_items

    about = find_first(root, "div", cls="section-about")
    data["about"] = [text_of(p) for p in find_all(about, "p")]

    experience = []
    exp_section = find_first(root, "div", cls="section-experience")
    exp_ul = find_first(exp_section, "ul", direct_children_only=True)
    for li in find_all(exp_ul, "li", direct_children_only=True):
        classes = (li.attrs.get("class") or "").split()
        if "info-hidden" in classes:
            continue  # hidden by default on the main CV; omit from the ATS version too
        title = text_of(find_first(li, "h3"))
        meta = text_of(find_first(li, "h4"))
        summary = text_of(find_first(li, "p", cls="info-short"))
        experience.append({"title": title, "meta": meta, "summary": summary})
    data["experience"] = experience

    education = []
    edu_section = find_first(root, "div", cls="section-education")
    edu_ul = find_first(edu_section, "ul", direct_children_only=True)
    for li in find_all(edu_ul, "li", direct_children_only=True):
        education.append(
            {
                "title": text_of(find_first(li, "h3")),
                "meta": text_of(find_first(li, "h4")),
            }
        )
    data["education"] = education

    skills = []
    skills_section = find_first(root, "div", cls="section-skills")
    for sub in find_all(skills_section, "div", cls="skill-subsection"):
        category = text_of(find_first(sub, "h3"))
        items = [text_of(li) for li in find_all(sub, "li")]
        skills.append({"category": category, "items": items})
    data["skills"] = skills

    return data


def escape(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def render(data):
    contact_line = " &nbsp;|&nbsp; ".join(escape(c) for c in data["contact"])
    about_html = "\n    ".join(f"<p>{escape(p)}</p>" for p in data["about"])

    experience_html = ""
    for entry in data["experience"]:
        experience_html += f"""
    <div class="entry">
        <h3>{escape(entry['title'])}</h3>
        <div class="entry-meta">{escape(entry['meta'])}</div>
        <p class="entry-summary">{escape(entry['summary'])}</p>
    </div>
"""

    education_html = ""
    for entry in data["education"]:
        education_html += f"""
    <div class="entry">
        <h3>{escape(entry['title'])}</h3>
        <div class="entry-meta">{escape(entry['meta'])}</div>
    </div>
"""

    skills_html = ""
    for block in data["skills"]:
        items = " &middot; ".join(escape(i) for i in block["items"])
        skills_html += f"""
    <div class="skills-block">
        <h3>{escape(block['category'])}</h3>
        <p class="skills-line">{items}</p>
    </div>
"""

    return f"""<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8" />
    <title>{escape(data['name'])} - Resume</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <style>
        @page {{
            size: letter;
            margin: 0.65in;
        }}

        * {{
            box-sizing: border-box;
        }}

        body {{
            font-family: Arial, Helvetica, sans-serif;
            color: #000;
            background: #fff;
            max-width: 8.5in;
            margin: 0 auto;
            padding: 0.5in 0.6in;
            line-height: 1.4;
            font-size: 11pt;
        }}

        a {{
            color: #000;
        }}

        h1 {{
            font-size: 22pt;
            font-weight: bold;
            margin: 0 0 2px 0;
        }}

        .title-line {{
            font-size: 12pt;
            font-weight: bold;
            margin: 0 0 8px 0;
        }}

        .contact-line {{
            font-size: 10pt;
            margin: 0 0 20px 0;
        }}

        h2 {{
            font-size: 13pt;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 1px;
            border-bottom: 1.5pt solid #000;
            margin: 16px 0 10px 0;
            padding-bottom: 2px;
            page-break-after: avoid;
            break-after: avoid;
        }}

        h3 {{
            font-size: 12pt;
            font-weight: bold;
            margin: 0;
        }}

        .entry {{
            margin: 0 0 12px 0;
            page-break-inside: avoid;
            break-inside: avoid;
        }}

        .entry-meta {{
            font-size: 10.5pt;
            font-style: italic;
            margin: 0 0 4px 0;
        }}

        .entry-summary {{
            margin: 0;
        }}

        .skills-line {{
            margin: 0;
            font-size: 10.5pt;
        }}

        .skills-block {{
            margin: 0 0 8px 0;
            page-break-inside: avoid;
            break-inside: avoid;
        }}

        .skills-block h3 {{
            font-size: 11pt;
            margin: 0 0 4px 0;
        }}

        p {{
            margin: 0 0 6px 0;
        }}
    </style>
</head>

<body>
    <h1>{escape(data['name'])}</h1>
    <div class="title-line">{escape(data['title'])}</div>
    <div class="contact-line">{contact_line}</div>

    <h2>Summary</h2>
    {about_html}

    <h2>Experience</h2>
    {experience_html}

    <h2>Education</h2>
    {education_html}

    <h2>Skills</h2>
    {skills_html}
</body>

</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="index.html")
    parser.add_argument("--output", default="resume-ats.html")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as f:
        html = f.read()

    root = parse(html)
    data = extract(root)
    output = render(data)

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(output)

    print(f"Wrote {args.output} from {args.input}")


if __name__ == "__main__":
    main()

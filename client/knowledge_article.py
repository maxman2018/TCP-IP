"""Restricted, text-only article presentation; never generates HTML."""
import re

_HEADING = re.compile(r"^【([^【】\n]{1,50})】(.*)$")
_FENCE = re.compile(r"^```(python|text)?$")


def article_sections(answer):
    """Interpret authored headings and closed code fences; preserve legacy text."""
    sections = []
    section = {"title": "概述", "blocks": []}
    prose = []

    def flush():
        if prose:
            value = "\n".join(prose).strip()
            if value:
                section["blocks"].append({"kind": "text", "value": value})
            prose.clear()

    def finish():
        flush()
        if section["blocks"]:
            sections.append(section)

    lines = answer.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = _HEADING.fullmatch(line)
        fence = _FENCE.fullmatch(line)
        if heading:
            finish()
            section = {"title": heading[1], "blocks": []}
            if heading[2].strip():
                prose.append(heading[2].strip())
        elif fence and "```" in lines[i + 1:]:
            flush()
            end = lines.index("```", i + 1)
            section["blocks"].append({"kind": "code", "value": "\n".join(lines[i + 1:end]),
                                      "language": fence[1] or "text"})
            i = end
        else:
            prose.append(line)
        i += 1
    finish()
    for n, item in enumerate(sections, 1):
        item["anchor"] = f"wiki-chapter-{n}"
    return sections

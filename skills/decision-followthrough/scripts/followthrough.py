#!/usr/bin/env python3
"""Check explicitly recorded action items in local Markdown notes."""

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


TASK = re.compile(r"^ {0,3}[-*+][ \t]+\[([ xX])\](?:[ \t]+(.*))?$")
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
FIELD_SEPARATOR = re.compile(r"(?:^|[ \t]+)\|(?:[ \t]+|$)")
PLACEHOLDERS = {"", "-", "?", "tba", "tbd", "unassigned", "unknown"}


@dataclass(frozen=True)
class Task:
    file: str
    line: int
    title: str
    done: bool
    owner: str | None
    due: str | None
    id: str | None


def iso_date(raw):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw, re.ASCII):
        raise ValueError("Use YYYY-MM-DD")
    return date.fromisoformat(raw)


def normalize_title(title):
    text = unicodedata.normalize("NFKC", title)
    return " ".join(text.split()).casefold()


def finding(code, task, **details):
    return {"code": code, "file": task.file, "line": task.line, "title": task.title, **details}


def extract_task(file, line_number, match):
    title, *tokens = FIELD_SEPARATOR.split((match[2] or "").strip())
    fields = {}
    invalid = []
    for token in tokens:
        name, separator, value = token.partition("=")
        name = name.strip()
        if not separator or name not in {"owner", "due", "id"}:
            invalid.append(token.strip())
        elif name in fields:
            invalid.append(f"duplicate field {name}")
        else:
            fields[name] = value.strip()
    fields = {name: value for name, value in fields.items() if value.casefold() not in PLACEHOLDERS}
    task = Task(str(file), line_number, title.strip(), match[1] != " ", fields.get("owner"),
                fields.get("due"), fields.get("id"))
    return task, invalid


def strip_html_comments(line, in_comment):
    visible = ""
    while line:
        if in_comment:
            _, end, line = line.partition("-->")
            if not end:
                return visible, True
            in_comment = False
        else:
            text, marker, line = line.partition("<!--")
            visible += text
            if not marker:
                break
            in_comment = True
    return visible, in_comment


def scan_file(path, as_of):
    tasks = []
    findings = []
    fence = None
    in_comment = False
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").split("\n"), 1):
        fence_match = FENCE.fullmatch(line)
        if fence is not None:
            if fence_match and fence_match[1][0] == fence[0] and len(fence_match[1]) >= len(fence):
                if not fence_match[2].strip():
                    fence = None
            continue
        if not in_comment and fence_match:
            marker, info = fence_match.groups()
            if marker[0] != "\x60" or "\x60" not in info:
                fence = marker
                continue
        line, in_comment = strip_html_comments(line, in_comment)
        match = TASK.fullmatch(line)
        if not match:
            continue
        task, invalid = extract_task(path, line_number, match)
        tasks.append(task)
        if not task.title:
            findings.append(finding("missing-title", task))
        for token in invalid:
            findings.append(finding("invalid-metadata", task, field=token))
        if task.due:
            try:
                due = iso_date(task.due)
            except ValueError:
                findings.append(finding("invalid-due", task, due=task.due))
            else:
                if not task.done and due < as_of:
                    findings.append(finding("overdue", task, due=task.due, days=(as_of - due).days))
        if not task.done:
            if not task.owner:
                findings.append(finding("missing-owner", task))
            if not task.due:
                findings.append(finding("missing-due", task))
    return tasks, findings


def duplicate_findings(tasks):
    groups = {}
    for task in tasks:
        if task.id:
            key = ("id", task.id.strip().casefold())
        elif task.title:
            key = ("title", normalize_title(task.title))
        else:
            continue
        groups.setdefault(key, []).append(task)
    for (kind, key), group in groups.items():
        if len(group) > 1 and any(not task.done for task in group):
            references = [{"file": task.file, "line": task.line, "done": task.done} for task in group]
            yield finding("duplicate-task", group[0], key=key, matched_by=kind, occurrences=references)


def audit(paths, as_of):
    tasks = []
    findings = []
    for path in paths:
        file_tasks, file_findings = scan_file(path, as_of)
        tasks.extend(file_tasks)
        findings.extend(file_findings)
    findings.extend(duplicate_findings(tasks))
    summary = {
        "files": len(paths),
        "tasks": len(tasks),
        "open": sum(not task.done for task in tasks),
        "closed": sum(task.done for task in tasks),
        "findings": len(findings),
    }
    return {"as_of": as_of.isoformat(), "summary": summary, "findings": findings,
            "tasks": [asdict(task) for task in tasks]}


def print_report(report):
    for item in report["findings"]:
        details = list()
        for key in ("due", "days", "field", "matched_by", "key"):
            if key in item:
                details.append(f"{key}={item[key]}")
        suffix = f" ({', '.join(details)})" if details else ""
        print(f"{item['file']}:{item['line']} [{item['code']}] {item['title']}{suffix}")
        for occurrence in item.get("occurrences", []):
            state = "closed" if occurrence["done"] else "open"
            print(f"  {occurrence['file']}:{occurrence['line']} ({state})")
    summary = report["summary"]
    print(
        f"As of {report['as_of']} | {summary['files']} files | "
        f"{summary['open']} open, {summary['closed']} closed | {summary['findings']} findings"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+", help="Markdown notes to check")
    parser.add_argument("--as-of", required=True, help="Review date in YYYY-MM-DD")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        as_of = iso_date(args.as_of)
        if len({path.resolve() for path in args.files}) != len(args.files):
            raise ValueError("Pass each input file once")
        report = audit(args.files, as_of)
        if report["summary"]["tasks"] == 0:
            raise ValueError("No supported action item lines found in input files")
    except (ValueError, OSError, RuntimeError) as error:
        print(f"followthrough: {error}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print_report(report)
    return int(bool(report["summary"]["findings"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    sys.exit(main())

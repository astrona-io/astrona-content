#!/usr/bin/env python3
"""Check every content file before it is merged.

Program pages: schema, file-name slugs, and child keys the sync matches on.
Knowledge hub: the folder layout, front matter, unique slugs, section codes
and colours, entry order and certifications, and related groups that only name
articles which exist. Exams: the layout, unique domains,
weights adding up to 100, the `certification` block (unique version codes,
`code` among its versions, `renewed_by` and `successor` naming exam files,
`retires_on` on a deprecated exam, `successor` only on a retired one) and the shape of a `lab_exam` block. Courses: the
track pointer, partner material, locks, and the catalog placement (group,
badge, prerequisites that name course files, sort_order).

    python3 scripts/validate.py          # needs PyYAML and jsonschema
"""

import datetime
import json
import pathlib
import sys

import jsonschema
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
schema = json.loads((ROOT / "schema/program-page.schema.json").read_text())
validator = jsonschema.Draft202012Validator(schema)

errors = []
files = sorted((ROOT / "program-pages").glob("*.y*ml"))
for path in files:
    slug = path.stem
    try:
        page = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        errors.append(f"{path.name}: not valid YAML: {exc}")
        continue
    for err in validator.iter_errors(page or {}):
        where = "/".join(str(p) for p in err.absolute_path) or "(top)"
        errors.append(f"{path.name}: {where}: {err.message}")
    if not isinstance(page, dict):
        continue
    if page.get("slug") not in (None, slug):
        errors.append(f"{path.name}: slug {page['slug']!r} does not match the file name")
    if not jsonschema.Draft202012Validator({"pattern": schema["properties"]["slug"]["pattern"]}).is_valid(slug):
        errors.append(f"{path.name}: file name must be a slug (lowercase letters, digits, dashes)")
    keys = [(e.get("key") or e.get("short_name") or e.get("name", "")).strip().lower() for e in page.get("entries", [])]
    titles = [h.get("title", "").strip().lower() for h in page.get("highlights", [])]
    for label, values in (("entry key", keys), ("highlight title", titles)):
        for dupe in sorted({v for v in values if values.count(v) > 1}):
            errors.append(f"{path.name}: duplicate {label} {dupe!r} — the sync matches on it, so it must be unique")

# ------------------------------------------------------------ knowledge hub --
import re  # noqa: E402

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KH = ROOT / "knowledge-hub"
kh_files = sorted(p for p in KH.rglob("*") if p.is_file()) if KH.is_dir() else []
seen: dict[str, dict[str, str]] = {"section": {}, "topic": {}, "article": {}}
# Section slugs that would collide with the hub's own pages (/knowledge-hub/glossary, …).
RESERVED_SECTIONS = {"glossary", "exam", "search"}
SECTION_CODE = re.compile(r"^[A-Z]{3}$")
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
section_codes: dict[str, str] = {}
# (file, exam slugs) per article; checked once the exams are read below.
article_certifications: list[tuple[str, object]] = []


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def note(kind, slug, rel):
    if not SLUG.match(slug):
        errors.append(f"{rel}: {slug!r} must be a slug (lowercase letters, digits, dashes)")
    if slug in seen[kind]:
        errors.append(f"{rel}: {kind} slug {slug!r} is also used by {seen[kind][slug]}")
    seen[kind][slug] = rel


def mapping(path, rel):
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as exc:
        errors.append(f"{rel}: not valid YAML: {exc}")
        return {}
    if not isinstance(data, dict) or not data.get("title"):
        errors.append(f"{rel}: must be a mapping with a title")
        return {}
    return data


groups = []
for path in kh_files:
    rel = path.relative_to(ROOT).as_posix()
    parts = path.relative_to(KH).parts
    if parts == ("related-groups.yaml",):
        groups = yaml.safe_load(path.read_text()) or []
    elif len(parts) == 2 and parts[1] == "_section.yaml":
        section = mapping(path, rel)
        note("section", parts[0], rel)
        if parts[0] in RESERVED_SECTIONS:
            errors.append(f"{rel}: {parts[0]!r} is reserved for a hub page; pick another section slug")
        code = section.get("code")
        if code is not None:
            if not isinstance(code, str) or not SECTION_CODE.match(code):
                errors.append(f"{rel}: code must be exactly 3 uppercase letters (A-Z), like OBS")
            elif code in section_codes:
                errors.append(f"{rel}: code {code!r} is also used by {section_codes[code]}")
            else:
                section_codes[code] = rel
        color = section.get("color")
        if color is not None and (not isinstance(color, str) or not COLOR.match(color)):
            errors.append(f"{rel}: color must be a hex colour like '#ff7a18' (quote it in YAML)")
    elif len(parts) == 3 and parts[2] == "_topic.yaml":
        mapping(path, rel)
        note("topic", parts[1], rel)
        if not (KH / parts[0] / "_section.yaml").exists():
            errors.append(f"{rel}: its section folder has no _section.yaml")
    elif len(parts) == 3 and path.suffix == ".md":
        note("article", path.stem, rel)
        if not (KH / parts[0] / parts[1] / "_topic.yaml").exists():
            errors.append(f"{rel}: its topic folder has no _topic.yaml")
        match = FRONT.match(path.read_text().replace("\r\n", "\n"))
        meta = yaml.safe_load(match.group(1)) if match else None
        if not isinstance(meta, dict) or not meta.get("title"):
            errors.append(f"{rel}: must start with front matter (--- … ---) that has a title")
            continue
        if "sort_order" in meta and not is_int(meta["sort_order"]):
            errors.append(f"{rel}: sort_order must be a whole number")
        if meta.get("featured") is not None and not (is_int(meta["featured"]) and meta["featured"] >= 1):
            errors.append(f"{rel}: featured must be a whole number from 1 (its place in \"Start here\")")
        if "certifications" in meta:
            article_certifications.append((rel, meta["certifications"]))
    else:
        errors.append(f"{rel}: not part of the knowledge-hub layout (see README)")
for group in groups:
    for slug in [*group.get("articles", []), *group.get("shown_on", [])]:
        if slug not in seen["article"]:
            errors.append(f"knowledge-hub/related-groups.yaml: {group.get('title')!r} names unknown article {slug!r}")

# -------------------------------------------------------------------- exams --
lab_exam_schema = jsonschema.Draft202012Validator(json.loads((ROOT / "schema" / "lab-exam.schema.json").read_text()))
certification_schema = jsonschema.Draft202012Validator(
    json.loads((ROOT / "schema" / "exam-certification.schema.json").read_text())
)
EXAM_STATUSES = {"draft", "in_test", "published", "archived", "deprecated", "unpublished"}
EXAMS = ROOT / "exams"
exam_files = sorted(p for p in EXAMS.rglob("*") if p.is_file()) if EXAMS.is_dir() else []
exam_names: dict[str, str] = {}
# (file, exam slug, renewed_by) per exam; checked once every exam is read.
renewals: list[tuple[str, str, list]] = []
# (file, exam slug, successor) per exam; checked once every exam is read.
successors: list[tuple[str, str, str]] = []


def iso_dates(value):
    """YAML reads 2026-12-31 as a date; the schema checks the ISO text."""
    if isinstance(value, dict):
        return {k: iso_dates(v) for k, v in value.items()}
    if isinstance(value, list):
        return [iso_dates(v) for v in value]
    if isinstance(value, datetime.date):
        return value.isoformat()
    return value

for path in exam_files:
    rel = path.relative_to(ROOT).as_posix()
    parts = path.relative_to(EXAMS).parts
    if len(parts) != 2 or path.suffix not in (".yaml", ".yml"):
        errors.append(f"{rel}: not part of the exams layout (exams/<group>/<exam>.yaml)")
        continue
    if not SLUG.match(parts[0]):
        errors.append(f"{rel}: group folder {parts[0]!r} must be a slug")
    if parts[1] == "_group.yaml":
        yaml.safe_load(path.read_text())
        continue
    name = path.stem
    if not SLUG.match(name):
        errors.append(f"{rel}: {name!r} must be a slug — it is the exam's public URL")
    if name in exam_names:
        errors.append(f"{rel}: exam {name!r} is also defined in {exam_names[name]}")
    exam_names[name] = rel
    if not (EXAMS / parts[0] / "_group.yaml").exists():
        errors.append(f"{rel}: its group folder has no _group.yaml")
    exam = yaml.safe_load(path.read_text()) or {}
    if exam.get("status", "draft") not in EXAM_STATUSES:
        errors.append(f"{rel}: status must be one of {sorted(EXAM_STATUSES)}")
    domains = exam.get("domains") or []
    names = [str(d.get("name", "")).strip().lower() for d in domains]
    for dupe in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"{rel}: duplicate domain {dupe!r}")
    if domains and sum(int(d.get("weight", 0)) for d in domains) != 100:
        errors.append(f"{rel}: domain weights add up to {sum(int(d.get('weight', 0)) for d in domains)}, not 100")
    # certification: the real certification's facts (schema/exam-certification.schema.json).
    if "certification" in exam:
        certification = iso_dates(exam["certification"])
        for err in certification_schema.iter_errors(certification):
            where = "/".join(str(p) for p in err.absolute_path)
            errors.append(f"{rel}: certification{'/' + where if where else ''}: {err.message}")
        if isinstance(certification, dict) and isinstance(certification.get("questions_max"), int):
            if not isinstance(certification.get("questions"), int):
                errors.append(f"{rel}: certification: questions_max needs questions (the low end)")
            elif certification["questions_max"] <= certification["questions"]:
                errors.append(f"{rel}: certification: questions_max must be above questions")
        if isinstance(certification, dict):
            versions = [v.get("code") for v in certification.get("versions") or [] if isinstance(v, dict)]
            for dupe in sorted({c for c in versions if c and versions.count(c) > 1}):
                errors.append(f"{rel}: certification: version {dupe!r} is listed twice")
            if versions and certification.get("code") and certification["code"] not in versions:
                errors.append(f"{rel}: certification: code {certification['code']!r} is not one of its versions")
            if isinstance(certification.get("renewed_by"), list):
                renewals.append((rel, name, certification["renewed_by"]))
            if isinstance(certification.get("successor"), str):
                successors.append((rel, name, certification["successor"]))
                if exam.get("status") not in ("archived", "deprecated"):
                    errors.append(f"{rel}: certification: successor is only for an archived or deprecated exam")
    retires_on = (exam.get("certification") or {}).get("retires_on") if isinstance(exam.get("certification"), dict) else None
    if exam.get("status") == "deprecated" and not retires_on:
        errors.append(f"{rel}: a deprecated exam needs certification.retires_on (its last exam day)")
    # lab_exam: the exam offers a hands-on exam (schema/lab-exam.schema.json).
    if "lab_exam" in exam:
        lab_exam = exam["lab_exam"]
        for err in lab_exam_schema.iter_errors(lab_exam):
            where = "/".join(str(p) for p in err.absolute_path)
            errors.append(f"{rel}: lab_exam{'/' + where if where else ''}: {err.message}")
        tasks = (lab_exam or {}).get("tasks") if isinstance(lab_exam, dict) else None
        if isinstance(tasks, dict) and isinstance(tasks.get("min"), int) and isinstance(tasks.get("max"), int):
            if tasks["min"] > tasks["max"]:
                errors.append(f"{rel}: lab_exam: tasks.min is above tasks.max")
        if not domains:
            errors.append(f"{rel}: lab_exam needs the exam's domains to draw labs by weight")

# renewed_by names other exam files (exams/<group>/<slug>.yaml) by slug.
for rel, slug, renewed_by in renewals:
    for other in renewed_by:
        if other == slug:
            errors.append(f"{rel}: certification: renewed_by names the exam itself")
        elif other not in exam_names:
            errors.append(f"{rel}: certification: renewed_by {other!r} is not an exam file under exams/")

# successor names another exam file by slug.
for rel, slug, successor in successors:
    if successor == slug:
        errors.append(f"{rel}: certification: successor names the exam itself")
    elif successor not in exam_names:
        errors.append(f"{rel}: certification: successor {successor!r} is not an exam file under exams/")

# An article's certifications name exam files (exams/<group>/<slug>.yaml) by slug.
for rel, certifications in article_certifications:
    if not isinstance(certifications, list) or not all(isinstance(c, str) for c in certifications):
        errors.append(f"{rel}: certifications must be a list of exam slugs, like [pca, kcna]")
        continue
    for slug in sorted({c for c in certifications if certifications.count(c) > 1}):
        errors.append(f"{rel}: certification {slug!r} is listed twice")
    for slug in certifications:
        if slug not in exam_names:
            errors.append(f"{rel}: certification {slug!r} is not an exam file under exams/")

# ----------------------------------------------------------------- partners --
# partners/<slug>.yaml: whose material a course track includes (partner_content).
PARTNERS = ROOT / "partners"
partner_schema = jsonschema.Draft202012Validator(json.loads((ROOT / "schema" / "partner.schema.json").read_text()))
partner_files = sorted(p for p in PARTNERS.glob("*.y*ml")) if PARTNERS.is_dir() else []
for path in partner_files:
    rel = path.relative_to(ROOT).as_posix()
    if not SLUG.match(path.stem):
        errors.append(f"{rel}: file name must be a slug")
        continue
    try:
        partner = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        errors.append(f"{rel}: not valid YAML: {exc}")
        continue
    for err in partner_schema.iter_errors(partner or {}):
        where = "/".join(str(p) for p in err.absolute_path) or "(top)"
        errors.append(f"{rel}: {where}: {err.message}")
partner_slugs = {p.stem for p in partner_files}
REQUIREMENTS = ("account", "subscription")
locks_schema = jsonschema.Draft202012Validator(json.loads((ROOT / "schema" / "course-locks.schema.json").read_text()))


def github_repo(url):
    """"owner/name" (lower case) of a GitHub repository URL, or None."""
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/\s]+/[^/\s]+?)(?:\.git)?/?",
        str(url or "").strip(),
    )
    return match.group(1).lower() if match else None

# ------------------------------------------------------------------ courses --
COURSES = ROOT / "courses"
course_files = sorted(p for p in COURSES.rglob("*") if p.is_file()) if COURSES.is_dir() else []
for path in course_files:
    rel = path.relative_to(ROOT).as_posix()
    if path.name in (".gitkeep", "README.md"):
        continue
    if path.parent != COURSES or path.suffix not in (".yaml", ".yml") or not SLUG.match(path.stem):
        errors.append(f"{rel}: courses are courses/<slug>.yaml")
        continue
    course = yaml.safe_load(path.read_text()) or {}
    track = course.get("track")
    if track is not None:
        # A pointer to a track repository: the course is built from it.
        repo = str((track or {}).get("repository", "")) if isinstance(track, dict) else ""
        if not re.fullmatch(r"(https://github\.com/|git@github\.com:)[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}?(\.git)?/?", repo):
            errors.append(f"{rel}: track.repository must be a GitHub repository URL")
        if course.get("status", "draft") not in ("draft", "published", "archived"):
            errors.append(f"{rel}: status must be draft, published or archived")
        # Placement in the catalog: a group, a badge, the courses to take first, the order.
        for name, limit in (("group", 80), ("badge", 40)):
            if name in course and not (isinstance(course[name], str) and 0 < len(course[name].strip()) <= limit):
                errors.append(f"{rel}: {name} is text of 1 to {limit} characters")
        if "sort_order" in course and not (is_int(course["sort_order"]) and course["sort_order"] >= 0):
            errors.append(f"{rel}: sort_order is a whole number, 0 or more")
        if "prerequisites" in course:
            prerequisites = course["prerequisites"]
            if not isinstance(prerequisites, list) or not all(isinstance(p, str) for p in prerequisites):
                errors.append(f"{rel}: prerequisites is a list of course slugs (file names under courses/)")
            else:
                course_slugs = {p.stem for p in course_files if p.parent == COURSES and p.suffix in (".yaml", ".yml")}
                for slug in prerequisites:
                    if slug == path.stem:
                        errors.append(f"{rel}: a course cannot be its own prerequisite")
                    elif slug not in course_slugs:
                        errors.append(f"{rel}: prerequisite {slug!r} is not a file under courses/")
                for dupe in sorted({p for p in prerequisites if prerequisites.count(p) > 1}):
                    errors.append(f"{rel}: prerequisite {dupe!r} is listed twice")
        for number, entry in enumerate(course.get("partner_content") or [], 1):
            where = f"{rel}: partner_content {number}"
            if not isinstance(entry, dict):
                errors.append(f"{where}: must be a mapping")
                continue
            if set(entry) - {"repository", "partner", "requires", "note"}:
                errors.append(f"{where}: unknown field(s) {sorted(set(entry) - {'repository', 'partner', 'requires', 'note'})}")
            if not str(entry.get("repository", "")).startswith(("https://github.com/", "git@github.com:")):
                errors.append(f"{where}: repository must be a GitHub repository URL (a stage repository)")
            if entry.get("partner") not in partner_slugs:
                errors.append(f"{where}: partner {entry.get('partner')!r} is not a file in partners/")
            requires = entry.get("requires") or []
            if not isinstance(requires, list) or any(r not in REQUIREMENTS for r in requires):
                errors.append(f"{where}: requires lists {', '.join(REQUIREMENTS)}")
            if len(str(entry.get("note") or "")) > 300:
                errors.append(f"{where}: note is at most 300 characters")
        # locks: repositories read from a released OCI artifact, pinned by digest.
        if "locks" in course:
            locks = course["locks"]
            for err in locks_schema.iter_errors(locks):
                where = "/".join(str(p) for p in err.absolute_path)
                errors.append(f"{rel}: locks{'/' + where if where else ''}: {err.message}")
            locked = [github_repo(e.get("repository")) for e in locks if isinstance(e, dict)] if isinstance(locks, list) else []
            for dupe in sorted({r for r in locked if r and locked.count(r) > 1}):
                errors.append(f"{rel}: locks: github.com/{dupe} is locked twice")
        continue
    if course.get("locks"):
        errors.append(f"{rel}: locks are for track courses (the repositories they read)")
    if course.get("partner_content"):
        errors.append(f"{rel}: partner_content is for track courses (it names stage repositories)")
    if not course.get("title"):
        errors.append(f"{rel}: needs a title")
    if any(s.get("exam_domain") for s in course.get("sections") or []) and not course.get("exam_key"):
        errors.append(f"{rel}: a section names an exam_domain but the course has no exam_key")
    for section in course.get("sections") or []:
        titles = [str(l.get("title", "")).strip().lower() for l in section.get("lessons") or []]
        for dupe in sorted({t for t in titles if titles.count(t) > 1}):
            errors.append(f"{rel}: section {section.get('title')!r} has two lessons titled {dupe!r}")

# Achievements (mission patches): one per file, achievements/<slug>.yaml.
ACHIEVEMENTS = ROOT / "achievements"
achievement_schema = jsonschema.Draft202012Validator(
    json.loads((ROOT / "schema" / "achievement.schema.json").read_text())
)
achievement_files = sorted(ACHIEVEMENTS.glob("*.y*ml")) if ACHIEVEMENTS.is_dir() else []
codes: dict[str, str] = {}
for path in achievement_files:
    rel = path.relative_to(ROOT).as_posix()
    if not SLUG.match(path.stem):
        errors.append(f"{rel}: file name must be a slug")
        continue
    try:
        item = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        errors.append(f"{rel}: not valid YAML: {exc}")
        continue
    for err in achievement_schema.iter_errors(item or {}):
        where = "/".join(str(p) for p in err.absolute_path) or "(top)"
        errors.append(f"{rel}: {where}: {err.message}")
    if isinstance(item, dict) and item.get("slug") not in (None, path.stem):
        errors.append(f"{rel}: slug does not match the file name")
    code = ((item or {}).get("ticket") or {}).get("code") if isinstance(item, dict) else None
    if code and code in codes:
        errors.append(f"{rel}: ticket code {code!r} is also used by {codes[code]}")
    elif code:
        codes[code] = rel
    exam = ((item or {}).get("rule") or {}).get("exam") if isinstance(item, dict) else None
    if exam and exam not in {f.stem for f in exam_files}:
        errors.append(f"{rel}: rule.exam {exam!r} is not a file under exams/")

total = len(files) + len(kh_files) + len(exam_files) + len(course_files) + len(achievement_files) + len(partner_files)
if errors:
    print("\n".join(errors))
    print(f"\n{len(errors)} problem(s) in {total} file(s)")
    sys.exit(1)
print(
    f"{len(files)} program page(s), {len(seen['article'])} knowledge hub article(s), "
    f"{len(exam_names)} exam(s), {len(achievement_files)} achievement(s) and {len(partner_files)} partner(s) valid"
)

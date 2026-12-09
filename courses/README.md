# Courses

A course is either written out here, or — for a **course track** — points at
a track repository that holds it:

```yaml
# courses/istio-certified-associate-ica.yaml
track:
  repository: https://github.com/astrona-io/ATP002   # any GitHub repository with a path.yaml
  ref: main
status: published          # default draft
exam_key: ica              # optional; default from the track's examPreparation.examId
logo_url: https://…        # optional; see below
```

`logo_url` is the course's logo on its card and course page: an `http(s)` URL
to an image (SVG or PNG, square). Set it for a course with no certification
badge, such as Harbor or Tekton. Without it the site shows the certification's
badge, else the course's code.

### Group, badge, prerequisites and order

A track course may say where it sits in the catalog:

```yaml
group: Core Concepts               # a catalog group label, kept in details (up to 80 characters)
badge: Community essential         # a short tag on its card and course page (up to 40 characters)
prerequisites:                     # courses to take first: other files under courses/
  - linux-fundamentals
sort_order: 20                     # order in its group; groups follow their lowest sort_order
```

All four are optional and go to the course's details. The site no longer lists
courses by group: the start-here path for beginners is the Community Essentials
program page (`program-pages/community-essentials.yaml`), whose entries link the
courses under their group headings. The site shows the badge as a tag, and
lists the prerequisites on the course page ("Start after"). The badge says what
kind of project it is: `CNCF Graduated`, `CNCF Incubating`, `CNCF Sandbox`, or
`Community essential` (a widely used basic every beginner needs).

A track's `path.yaml` (`kind: TrainingPath`) lists stages; each stage is one
exam domain and points at a repository with an `astrona.yaml` (an Astrona
training series, `ATSxxx`, or a third-party one). The content sync turns each
stage into a section and its readings, playgrounds and labs into lessons.
Pointing at a repository here is the review step that decides it may be shown
on astrona.io.

### Maturity: draft, alpha, beta

Learners may start on content that is still being written — as long as they
can always see it. `maturity:` says how finished something is:

| Value | On astrona.io |
| --- | --- |
| `draft` | Reachable by its link, but left out of the course list, search and the sitemap (`noindex`). A loud *Draft* banner. |
| `alpha` | Listed, with an *Alpha* badge and a banner: early, gaps, may change a lot. |
| `beta` | Listed, with a *Beta* badge and a banner: complete, still being polished. |
| `published` | The default. No badge. |

Set it where it applies; the site shows the least finished level along the way
and says whether the course, the section, the module or the page is the one in
progress. A whole course gets a banner on every one of its pages.

| Where | Field |
| --- | --- |
| The course | `maturity:` in this file (or `metadata.maturity` in the track's `path.yaml`) |
| A section (track stage) | `maturity:` on the stage in `path.yaml` |
| A whole training repository | `training.maturity` in its `astrona.yaml` |
| A module or section of a training | `maturity:` on that entry in `astrona.yaml` |
| A page | `maturity:` in the page's front matter |

`maturity: draft` is not the same as a page's `draft: true` (or `status: draft`
on a course): those keep it off the site altogether.

### Partner material

A stage may point at a partner's repository. Learning from it is free; running
it may not be. Say so in the course file, so the site can tell astronauts before
they start:

```yaml
track:
  repository: https://github.com/astrona-io/ATP002
partner_content:
  - repository: https://github.com/example-org/example-training   # a stage repository of this track
    partner: example-labs                # partners/example-labs.yaml
    requires: [subscription]             # account | subscription
    note: The free tier covers the first three labs.   # optional, up to 300 characters
```

Every lesson from that repository then names the partner; its labs and
playgrounds also carry `requires`. There are two kinds: `account` (a free
account with the partner) and `subscription` (a paid one). They exist for labs
that have to run on the partner's platform — for example where the partner tests
them — instead of with the Astrona CLI. The course card ("Partner · needs an
account" / "Partner · needs a subscription"), the course page, the lesson and
`/partners` show it. A page can add its own need in its front matter
(`requires: [account]`).

### Locked versions

Alpha and beta content follows the git branch: a push to a stage repository
changes the course. A released version is locked instead: the course reads an
immutable OCI artifact the repository's release workflow published, pinned by
digest.

```yaml
track:
  repository: https://github.com/astrona-io/ATP007
locks:
  - repository: https://github.com/astrona-io/ATS031   # a repository this course reads
    oci: ghcr.io/astrona-io/courses/ats031:0.1.0@sha256:fe999fea48357b5648fca831aec46ea402e00fdd1bdae4564df759c24199a6d6
```

- `oci` is `ghcr.io/<name>:<version>@sha256:<64 hex>`. The **digest is
  required** and is what is pulled; the version must match the artifact's own.
  Only public ghcr.io packages.
- A lock may name a stage repository or the track repository; repositories
  without one follow their branch. A lock for a repository the course does not
  read fails the course. Only track courses take `locks`.
- The pin is the gate: what is pinned here is what the site shows. To release,
  publish a GitHub release `vX.Y.Z` in the training repository (its release
  workflow pushes the artifact and prints the reference with its digest), make
  the package public, then open a PR here that sets or bumps the entry. To roll
  back, pin the earlier digest; to follow git again, remove the entry.
- If the artifact cannot be pulled or does not match (digest, artifact type,
  source repository), the course keeps its previous content and the sync reports
  the error. It never falls back to the branch.

`schema/course-locks.schema.json` is the shape; the content sync's
`docs/oci-locked-versions.md` has the checks and the history it records.

## Courses written out here

One file per course: `courses/<slug>.yaml`; the file name is its URL slug
(`/courses/<slug>`). Sections and lessons are listed in order; they are matched
by title, so renaming one replaces it.

```yaml
title: CKA in practice
status: published            # draft | published | archived
exam_key: cka                # the exam it prepares for (exams/<group>/cka.yaml)
thumbnail_url: https://…
description: >-
  What the course covers.
sections:
  - title: Cluster setup
    exam_domain: Cluster Architecture, Installation and Configuration   # a domain name from the exam's file
    lessons:
      - title: kubeadm from scratch
        lesson_type: video   # video | article
        status: published    # draft | published | deactivated | coming
        video_details:
          url: https://www.youtube.com/watch?v=…
      - title: What kubeadm does
        lesson_type: article
        body_content: |
          Markdown…
```

No course has moved here yet: the first one is written here, not in the admin.

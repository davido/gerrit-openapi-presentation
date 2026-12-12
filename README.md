# gerrit-openapi-presentation

A slide deck about the Gerrit **build-time OpenAPI pipeline** and the
multi-repository process behind it — built the same way the pipeline it
describes is built: one reviewable source, one generated artifact, nothing
hand-edited in the output.

- `presentation.md` — the source of truth (reviewable Markdown).
- `build.py` — the converter: Markdown + an embedded template → a self-contained HTML deck.
- `assets/` — images, inlined as base64 at build time (the deck has no external dependencies).
- `presentation.html` — the generated deck (a build output, git-ignored).

## Build

    python3 build.py presentation.md presentation.html

No dependencies beyond Python 3. Open `presentation.html` in any browser;
navigate with the arrow keys or space. Use the browser's print-to-PDF for a
static copy.

## Slide syntax

Slides are separated by a line containing only `---`. Within a slide:

| Marker              | Renders as |
|---------------------|------------|
| `> text`            | eyebrow (mono label above the title) |
| `>> text`           | act eyebrow (amber, for the "Act III" slides) |
| `# text`            | title (h1, title slide) |
| `## text`           | title (h2) |
| `- text`            | bullet |
| `~ text`            | lede paragraph (muted) |
| `!img path \| alt`  | image, base64-inlined at build time |
| ```` ```html … ``` ```` | raw HTML passthrough (diagrams, cards, code blocks) |
| `@ label`           | footer label (else derived from the eyebrow) |

Inline: `**bold**`, `==teal kicker==`, `` `code` ``, `*italic*`.

## Why a pipeline

Markdown is the diffable source a reviewer reads; HTML is a build artifact.
That mirrors the project this deck presents: the contract lives in one place,
generated output fans out downstream, and the result is never hand-edited.

The pipeline diagram (`assets/gerrit-openapi-pipeline.png`) is the published
asset from the `gerrit_rules_openapi` repository, inlined here at build time
rather than copied into the source.

## Presentation structure

Slides 1-25 contain the maintainer presentation; slides 26-29 form the appendix.
Labels distinguish generated artifacts, authored behavior, live-exercised paths,
mock-tested implementations and proposals.

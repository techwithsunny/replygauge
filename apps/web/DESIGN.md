---
name: ResolveLab Web
description: An evidence-led, document-like interface for evaluating support automation.
colors:
  ink: "#17211d"
  muted-ink: "#506159"
  paper: "#f3f3ed"
  panel: "#fcfcf8"
  hairline: "#c9cec7"
  hairline-strong: "#8e9992"
  progress-track: "#dfe3de"
  audit-green: "#0c6347"
  audit-green-strong: "#084b37"
  audit-green-soft: "#dcebe3"
  review-amber: "#855314"
  review-amber-soft: "#f4e6cf"
  focus-amber: "#b95f00"
  white: "#ffffff"
typography:
  display:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(3rem, 6.4vw, 5.35rem)"
    fontWeight: 400
    lineHeight: 0.97
    letterSpacing: "-0.045em"
  headline:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(2rem, 4vw, 3.65rem)"
    fontWeight: 400
    lineHeight: 1.02
    letterSpacing: "-0.045em"
  page-display:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(3rem, 6vw, 5.2rem)"
    fontWeight: 400
    lineHeight: 0.97
    letterSpacing: "-0.045em"
  display-compact:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(2.75rem, 13.5vw, 4.2rem)"
    fontWeight: 400
    lineHeight: 0.97
    letterSpacing: "-0.045em"
  lede:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.05rem, 1.8vw, 1.26rem)"
    fontWeight: 400
    lineHeight: 1.65
    letterSpacing: "normal"
  brand:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.08rem"
    fontWeight: 760
    lineHeight: 1.2
    letterSpacing: "-0.03em"
  disclosure-title:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.35rem"
    fontWeight: 760
    lineHeight: 1.3
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.14rem"
    fontWeight: 760
    lineHeight: 1.3
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.65
    letterSpacing: "normal"
  action:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.94rem"
    fontWeight: 760
    lineHeight: 1.2
    letterSpacing: "normal"
  navigation:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9rem"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "normal"
  principle:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.88rem"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "normal"
  supporting:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.82rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "normal"
  outcome:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "normal"
  step:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.78rem"
    fontWeight: 780
    lineHeight: 1.2
    letterSpacing: "0.08em"
  metadata:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.76rem"
    fontWeight: 400
    lineHeight: 1.45
    letterSpacing: "normal"
  marker:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 780
    lineHeight: 1.2
    letterSpacing: "normal"
  label:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.68rem"
    fontWeight: 780
    lineHeight: 1.2
    letterSpacing: "0.06em"
rounded:
  square: "0px"
spacing:
  micro: "5px"
  xs: "8px"
  sm: "12px"
  md: "18px"
  lg: "24px"
  xl: "48px"
  section: "72px"
components:
  button-primary:
    backgroundColor: "{colors.audit-green}"
    textColor: "{colors.white}"
    typography: "{typography.action}"
    rounded: "{rounded.square}"
    padding: "12px 18px"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.audit-green-strong}"
    textColor: "{colors.white}"
    rounded: "{rounded.square}"
  button-inverse:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.action}"
    rounded: "{rounded.square}"
    padding: "12px 18px"
    height: "48px"
  button-inverse-hover:
    backgroundColor: "transparent"
    textColor: "{colors.white}"
    rounded: "{rounded.square}"
  nav-action:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.square}"
    padding: "10px 14px"
  nav-action-hover:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.white}"
    rounded: "{rounded.square}"
  tag-candidate:
    backgroundColor: "{colors.audit-green-soft}"
    textColor: "{colors.audit-green}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "5px 8px"
  tag-review:
    backgroundColor: "{colors.review-amber-soft}"
    textColor: "{colors.review-amber}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "5px 8px"
  evidence-ledger:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.square}"
    padding: "24px"
---

# Design System: ResolveLab Web

## Overview

**Creative North Star: "The Evidence Ledger"**

ResolveLab should feel like a carefully prepared evaluation record: calm, candid, and precise enough that a reader can distinguish action, evidence, and mandatory review at a glance. Warm paper, dark green ink, and measured serif hierarchy make the product feel considered without turning it into a promotional AI spectacle.

The operational layer stays compact and explicit. Square controls, hairline separators, label-plus-color states, and generous whitespace make the interface read as an instrument for scrutiny rather than a stack of floating software cards.

**Key Characteristics:**

- Warm neutral canvases with dark green ink.
- Serif hierarchy over a compact sans-serif operational layer.
- Square, hairline-bounded surfaces with no ambient elevation.
- Sparse semantic green and amber states.
- Visible focus and motion that yields to reduced-motion preferences.

## Colors

The palette is a restrained warm-neutral field with dark green text, one audit-green action family, and one review-amber caution family.

### Primary

- **Audit Green** (token: audit-green): Primary actions, candidate states, progress, and selected evidence.
- **Deep Audit Green** (token: audit-green-strong): Hover states and large inverse fields that need stronger contrast.
- **Washed Audit Green** (token: audit-green-soft): Quiet fills behind positive or active status labels.

### Secondary

- **Review Amber** (token: review-amber): Mandatory-review and caution text.
- **Review Wash** (token: review-amber-soft): Background fill for review-state tags.

### Neutral

- **Ledger Ink** (token: ink): Primary text, strong rules, and dark inverse fields.
- **Muted Ledger Ink** (token: muted-ink): Supporting copy, metadata, and secondary navigation.
- **Warm Paper** (token: paper): Default page canvas.
- **Clean Panel** (token: panel): Bounded evidence surfaces and the footer.
- **Hairline** and **Strong Hairline** (tokens: hairline, hairline-strong): Ordinary divisions and stronger outer boundaries.
- **Progress Track** (token: progress-track): Quiet structure behind a bounded progress fill.
- **White** (token: white): Primary text on audit green and the inverse action surface.
- **Focus Amber** (token: focus-amber): Keyboard focus only; it stays distinct from action and review colors.

### Named Rules

**The Bounded Accent Rule.** Audit green indicates action or a positive evaluation state; review amber marks required human attention; neither decorates large neutral fields.

**The Explicit Status Rule.** Color reinforces a written state label; it never carries candidate, review, active, complete, or pending meaning by itself.

## Typography

**Display Font:** Georgia (with Times New Roman and serif fallback)
**Body Font:** Inter (with the system sans-serif stack)
**Label Font:** Inter (with the system sans-serif stack)

**Character:** Low-contrast serif headlines bring editorial authority, while dense sans-serif labels and body copy keep evidence and controls operational. The pairing is restrained rather than ornamental.

### Hierarchy

- **Display** (serif display role): Reserved for the primary proposition or page-level statement.
- **Headline** (serif headline role): Introduces major sections and explanatory chapters.
- **Title** (compact sans-serif title role): Heads ledgers, status panels, and disclosures.
- **Body** (sans-serif body role): Carries explanations and evidence; keep long passages narrow enough to scan comfortably.
- **Action** (semibold sans-serif action role): Labels buttons and high-priority text links.
- **Label** (uppercase sans-serif label role): Identifies data provenance, decisions, and run states.
- **Supporting Scale** (navigation, principle, supporting, outcome, step, metadata, and marker roles): Keeps navigation, annotations, row details, and status markers compact without collapsing them into one generic small-text size.

### Named Rules

**The Two-Layer Type Rule.** Serif type carries proposition and section hierarchy; sans-serif type carries navigation, evidence, controls, and operational detail.

**The No Faux Emphasis Rule.** Use weight, hierarchy, and spacing for emphasis; do not add decorative italics, all-caps paragraphs, or extra display faces.

## Layout

The primary shell is centered at a maximum width of 1180px. Desktop gutters are 24px per side; below 700px they tighten to 14px per side. Major surfaces use asymmetric two-column grids when comparison or explanation benefits from a clear lead and supporting region, then collapse to one column below 900px.

Spacing is generous at the section level and compact inside evidence structures. Use the documented spacing steps to preserve the contrast between broad reading pauses and dense ledger rows. Multi-column status and evidence groups become vertical lists below 700px, and primary buttons expand to the available width.

## Elevation & Depth

The system is flat. Resting surfaces use no drop shadow, blur, gradient, or simulated lift. Depth comes from the contrast between Warm Paper and Clean Panel, one-pixel hairlines, dark inverse fields, and the occasional inset audit-green state rail.

### Named Rules

**The Hairline Material Rule.** Establish hierarchy with contrast, one-pixel rules, and inset state markers; do not lift resting surfaces with shadows.

## Shapes

The form language is deliberately square. Buttons, tags, evidence panels, progress markers, navigation actions, and the bar-chart brand mark use zero corner radius. Borders are one-pixel strokes; icons use square line caps and miter joins to match the geometry.

### Named Rules

**The Square Evidence Rule.** Controls, tags, panels, markers, and brand geometry remain unrounded so the interface reads as an evaluation instrument.

## Components

### Buttons

- **Shape:** Square with a one-pixel boundary and a minimum 48px target height.
- **Primary:** Audit Green with white text, compact horizontal padding, and an optional 16px directional arrow.
- **Inverse:** White on a Deep Audit Green field; its hover state becomes transparent with a white boundary.
- **Hover / Focus:** Color changes over 160ms with standard easing; directional arrows move by 3px. Keyboard focus is a three-pixel Focus Amber outline offset by four pixels.
- **Responsive:** Primary actions may fill the available width below 700px.

### Tags

- **Style:** Square, uppercase labels with a one-pixel current-color border and compact padding.
- **Candidate / Active:** Audit Green on Washed Audit Green.
- **Review:** Review Amber on Review Wash.
- **State:** Always include explicit status text; tags are not decorative chips.

### Cards / Containers

- **Corner Style:** Square.
- **Background:** Clean Panel on Warm Paper, or Ledger Ink / Deep Audit Green for inverse evidence bands.
- **Shadow Strategy:** None; use the Hairline Material Rule.
- **Border:** One-pixel Hairline for internal divisions and Strong Hairline for outer frames or major boundaries.
- **Internal Padding:** The panel spacing step is the common inset; dense rows reduce vertical space without removing separators.

### Navigation

Navigation uses compact semibold sans-serif links in Muted Ledger Ink. Hover moves ordinary links to Audit Green. The primary navigation action stays square with a one-pixel Ledger Ink border and inverts to Ledger Ink with white text on hover. At small widths the navigation wraps beneath the brand and gains a hairline top boundary rather than collapsing into an unimplemented menu pattern.

### Evidence Ledger

The evidence ledger is the signature container: a square Clean Panel with a Strong Hairline outer border, compact sans-serif heading, provenance tag, separated evidence rows, and an optional dark summary band. Candidate and mandatory-review treatments use their semantic tag families, and every state remains written in full.

### Focus and Motion

All links and buttons use the same visible Focus Amber outline. Transitions are limited to brief color changes and small directional-arrow shifts. Under reduced-motion preference, smooth scrolling is disabled and animation and transition durations collapse to 0.01ms.

## Do's and Don'ts

### Do:

- **Do** use warm paper as the default canvas and off-white panels for bounded evidence.
- **Do** separate content with one-pixel hairlines and generous spacing before adding another container.
- **Do** reserve audit green for actions, candidate states, and measured progress; use review amber for mandatory-review states.
- **Do** preserve visible three-pixel focus outlines and reduced-motion behavior in every interactive addition.
- **Do** stack multi-column structures and expand primary buttons to full width on small screens.

### Don't:

- **Don't** round buttons, tags, panels, markers, or brand geometry.
- **Don't** use drop shadows, gradients, glass blur, or floating cards to create hierarchy.
- **Don't** use color alone to communicate status; pair it with explicit text and structure.
- **Don't** turn a page-specific hero, sample message, or roadmap state into a global component rule.
- **Don't** animate layout or content for spectacle; keep motion to brief state feedback and disable it when reduced motion is requested.

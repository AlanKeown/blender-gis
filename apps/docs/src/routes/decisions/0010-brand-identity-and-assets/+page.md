---
title: '0010. Brand identity: logo C3 (horizontal), assets in packages/brand'
---

- **Status:** Accepted
- **Date:** 2026-11-18
- **Topic:** 8. Web development stack (shared assets)

## Context

Both sites, the README and other outputs need a consistent logo, app icon and favicon. The
identity should use the project's design system (0008) and must not use or imitate the
Blender logo, which is a trademark of the Blender Foundation.

## Options considered

- **Logo direction:** contour rings, extruded pin, faceted terrain, prism tile; then,
  for faceted terrain, three variants (original, snow facet, broad massif).
- **Primary lockup:** horizontal or stacked.
- **Asset location:** a `brand/` folder at the repo root, or a `packages/brand` workspace
  package.

## Decision

- **Logo:** direction C, variant **C3 "broad massif"**. A low-poly mountain of five
  triangular facets above a dashed waterline.
  - Small sizes (32 px and 16 px) use a simplified two-facet cut with a solid, heavier
    waterline.
  - The wordmark is "Blender **GIS**" in Inter: SemiBold "Blender", ExtraBold "GIS".
  - Colours come from `cii-design-system`: navy `#122B4D`, violet `#A88BFF`, teal
    `#007F86`, and their dark-theme counterparts. "GIS" is teal rather than violet so the
    text stays legible on white.
- **Primary lockup:** **horizontal** (symbol beside wordmark). Stacked, symbol-only and
  single-colour (navy, white) versions are for special cases.
- **Assets** live in a **`packages/brand`** workspace package, which both sites import.
  - The package holds SVG logos (wordmark converted to outlines), symbol SVGs,
    `icon.svg`, `favicon.svg`, the app icon PNGs (512, 192, 180 px), the favicon PNGs
    and `favicon.ico`.
- **Design source:** the Claude Design canvas "Blender GIS: logo and app icon
  directions", which holds the explored directions and the final artboard.

## Rationale

- C3's faceted terrain suggests both a GIS terrain model (TIN or heightfield) and a 3D
  mesh, which is the project in one image. Its broad form reads as landscape.
- A workspace package gives both sites one source of truth, imported through Vite, and
  matches how shared front-end code and the design system are already organised (0005,
  0008).

## Consequences

- Each site still serves `/favicon.ico` from its own root (its `static/` folder, or via a
  `<link rel="icon">` to the imported asset).
- The SVGs don't depend on fonts, because the wordmark is converted to outlines. Edits to
  the wordmark mean regenerating the SVGs.
- Changes to the logo are made on the design canvas first, then exported to
  `packages/brand`.
- **Revisit if** the design-system palette changes, or the project is renamed.

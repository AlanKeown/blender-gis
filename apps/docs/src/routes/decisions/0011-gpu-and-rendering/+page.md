---
title: '0011. GPU and rendering: EEVEE and Cycles on OptiX, a VRAM budget, colour by purpose'
---

- **Status:** Accepted
- **Date:** 2026-11-18
- **Topic:** 2. GPU and rendering

## Context

The reference workstation (0001) has an NVIDIA GeForce RTX 5060 with 8 GB of VRAM. With a
normal desktop session open, roughly 5–5.5 GB is free for Blender. Projects range from
quick drafts and long fly-through animations to print-quality relief stills, and include
VRAM-heavy content: large terrains, dense point clouds and photoreal 3D Tiles. Many renders
show data, where colours must match a legend and the design-system palette exactly.

## Options considered

- **Render engine:** EEVEE and Cycles by purpose; Cycles only; EEVEE only.
- **Device:** OptiX, CUDA or CPU.
- **VRAM:** a per-scene budget, or handle out-of-memory failures as they come.
- **Colour management:** Standard and AgX by purpose; AgX everywhere.
- **Where local renders run:** the Windows Blender install, or a WSL Blender binary for
  headless jobs.

## Decision

- **Engine by purpose:**
  - **EEVEE** for drafts, previews and most animation.
  - **Cycles** for final stills and anything that depends on physically accurate light
    and shadow, such as relief maps and sun and shadow studies.
- **Device:** **OptiX** for Cycles on the RTX GPU. CPU is the fallback for scenes that
  don't fit in VRAM.
- **VRAM budget:** about **5 GB per scene**, met by:
  - decimating meshes;
  - adaptive subdivision at render time;
  - capping texture sizes;
  - thinning point clouds with PDAL before import.

  Scenes that genuinely need more render on CPU, or on the optional services in 0003
  (Kaggle's 16 GB GPUs for scripted jobs, SheepIt for distributed animation frames).

- **Colour management:**
  - The **Standard** view transform for thematic and data-driven renders, so colour
    ramps match their legends and the design-system palette.
  - **AgX** for photoreal scenes.
- **Local rendering** uses the **Windows Blender install**, headless (`blender.exe -b`)
  or GUI.

## Rationale

- EEVEE keeps iteration and animation practical on one mid-range GPU. Cycles is reserved
  for the outputs where its lighting matters.
- OptiX is the fastest Cycles back end on RTX hardware, and adds fast viewport
  denoising.
- An explicit budget turns VRAM limits into a design constraint recorded per project,
  rather than a late render failure.
- AgX shifts hue and saturation, which would misrepresent data colours. Standard
  reproduces them as specified.
- A single Windows install avoids a second Blender installation and WSL graphics
  caveats.

## Consequences

- Each project page records its engine, view transform, estimated VRAM use and any
  reduction steps taken.
- Close GPU-heavy desktop applications before large renders.
- Renders that exceed the budget, or go to an external service, must use openly
  licensed data if sent to SheepIt (0003).
- A WSL headless Blender is not part of the local setup. It may be revisited under topic
  14 if batch pipelines need Linux parity.
- **Revisit if** the workstation GPU changes, Blender changes its default view
  transforms, or scenes routinely exceed the budget.

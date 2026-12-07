---
title: '0012. Blender installation and versioning: 5.2 LTS reference, pinned per project'
---

- **Status:** Accepted
- **Date:** 2026-11-18
- **Topic:** 3. Blender installation and versioning

## Context

Blender ships a Long-Term Support (LTS) release each year and regular releases in
between. 5.2 LTS has a stable Python API with support until July 2028. 5.3, released on
10 November 2026, is a regular release supported only until 5.4 (expected March 2027).
It adds native Gaussian splat import, an optional project system and Vulkan by default.
Its DLSS denoiser needs NVIDIA driver 620 or later.

Add-ons such as BlenderGIS often break across Blender releases. A documentation project
also needs results that readers can reproduce from the version stated on each page.

## Options considered

- **Reference version:** 5.2 LTS with 5.3 per project; 5.3 throughout; always the latest.
- **Installation:** the official installer, the portable zip, winget, Steam or the
  Microsoft Store.
- **Scripted runtime:** the Blender binary only, or also the `bpy` Python module.
- **Version pinning:** each project records its exact version, or no pinning.

## Decision

- **Reference version:** **Blender 5.2 LTS.** A project may use **5.3** (or a later
  regular release) where it needs features 5.2 lacks, such as Gaussian splats.
- **Installation on Windows:**
  - the **official installer** for 5.2 LTS;
  - the **portable zip** for any second version, kept side by side with its own settings.
  - Not winget (it installs the latest release, not the LTS), Steam or the Microsoft
    Store (both auto-update).
- **Scripted runtime:** the **Blender binary only**, run headless as
  `blender.exe -b -P script.py`. The `bpy` module is not used.
- **Version pinning:** each project's configuration records the **exact Blender version**
  (for example `5.2.3`), its page states it, and its scripts **warn** when run under a
  different version.

## Rationale

- An LTS reference keeps add-ons, scripts and tutorials working for longer, which suits
  documentation that readers follow months later.
- Allowing a regular release per project keeps new capabilities available without moving
  the whole catalogue.
- Side-by-side installs avoid one version's update or settings affecting another.
- One runtime (the binary) matches 0011's single Windows install. Each `bpy` release
  supports exactly one Python version, so it would add a second runtime to maintain.
- Recorded versions make every result reproducible and make mismatches visible rather
  than silent.

## Consequences

- The setup guide documents installing 5.2 LTS and, where needed, a portable 5.3.
- Project pages and configs carry a Blender version field. Scripts include a version
  check.
- Projects using 5.3 must be reviewed when 5.4 ships, since 5.3 support then ends.
- Using 5.3's DLSS denoiser requires updating the NVIDIA driver to 620 or later.
- `bpy` as a module may be revisited under topic 6 (Python environments) if testing needs
  it.
- **Revisit if** a new LTS is released (expected mid-2027), or most projects come to
  depend on features outside the LTS.

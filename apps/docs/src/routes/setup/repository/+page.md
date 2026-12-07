---
title: Repository
---

## Repository layout

The accepted layout in [decision 0005](/decisions/0005-repository-layout/) keeps the
sites and pipeline in one repository. The tree below shows where pipeline files belong
as the example projects are implemented; not all directories exist yet.

```text
blender-gis/
├── README.md
├── research.txt                  # original research notes (kept for provenance)
├── .gitattributes  .gitignore
├── bgis.yml                      # WSL conda-forge environment (see WSL setup)
├── config/
│   └── local.toml                # git-ignored: data root, executables (one per machine)
├── apps/
│   ├── docs/                    # SveltePress documentation site
│   └── demo/                    # SvelteKit demo site (planned)
├── packages/                    # shared site components, added as needed
├── pipeline/
│   ├── src/bgis/                # standard-library-only helpers, usable inside Blender
│   ├── scripts/
│   │   ├── processing/          # WSL geo stack (GDAL, Rasterio, PDAL)
│   │   ├── qgis/                # PyQGIS / qgis_process
│   │   ├── arcpy/               # Windows + ArcGIS Pro only
│   │   └── blender/             # runs inside Blender (bpy); no third-party imports
│   ├── projects/
│   │   └── NN-slug/             # one folder per project: config.toml + scripts
│   └── tests/
└── vendor/
    └── cii-design-system/       # Git submodule used by the sites
```

Two rules keep the cross-platform split sane:

1. Scripts for ArcPy, PyQGIS and Blender **never import each other**. Put shared logic
   (config loading, origin maths, naming) in a standard-library-only module.
2. **No absolute paths in code.** Read paths from a machine-specific, git-ignored config
   and from portable per-project `config.toml` files.

## Data and demonstration working directories

The shared data root is `C:\Projects\GISData\blender-gis` on Windows, accessible
as `/mnt/c/Projects/GISData/blender-gis` from WSL. It is separate from both Git clones.
The shaded-relief working directories are already set up:

```text
C:\Projects\GISData\blender-gis\
└── 01-shaded-relief\
    ├── 01.1-batlow\
    ├── 01.2-lobs-hole\
    └── 01.3-blowering-reservoir\
```

Keep data, working GIS/Blender files and full-resolution renders in the corresponding
demonstration directory. Commit portable scripts and per-demonstration configs under
`pipeline/projects/01-shaded-relief/`; record machine-specific paths in each clone's
`config/local.toml`. Batlow has two model configs: `config.toml` for 10 km / 2 m and
`config-1m.toml` for 5 km / 1 m. Lobs Hole and Blowering each have their own `config.toml`.
See the [shaded-relief project](/projects/01-shaded-relief/) for
the demonstration list and results. Each of these working directories contains a
same-named `.qgz` project set to **GDA2020 / MGA zone 55 (EPSG:7855)**, plus `raw/`,
`derived/` and `results/` subdirectories. The QGIS projects use relative data paths;
keep their data within the corresponding demonstration directory when possible.

Reprojected DEMs, AOIs and export audits live under each demonstration's `derived/`
directory. Study renders, comparison PDFs, working Blender scenes, layout templates,
config snapshots and validation records live in its `results/*-style-study/` directory.
The combined four-model review is Batlow's `results/shaded-relief-style-studies.pdf`.
Full-map cartographic editions live in separate `results/cartographic-*-v1/` directories,
with their own `map.qgz`, `cartographic.blend`, colour masters and `map.pdf`. Their
combined PDF is Batlow's `results/cartographic-full-maps.pdf` and preserves each map's
A2 or A1 page size. Model configs record full-map parameters in `[cartographic]`.
Optimised WebP previews are kept in `apps/docs/static/images/projects/01-shaded-relief/`
for the documentation; full-resolution outputs remain outside Git.

## Two clones, one remote

```text
Windows:  C:\Projects\AlanKeown_git\blender-gis     (Blender, QGIS GUI, ArcPy)
WSL:      ~/projects/javascript/alankeown_git/blender-gis   (geo pipeline, tests, Node.js sites)
Remote:   GitHub (origin)
```

Each toolchain gets a native filesystem: Windows tools on NTFS, Linux tools on ext4. That
avoids slow `/mnt/c` Git operations from WSL and flaky `\\wsl.localhost` paths in Windows
applications. Sync through the remote: **commit and push before switching windows, pull
when you arrive.**

> **Alternative: one checkout**
>
> For a quick experiment, a single Windows checkout opened from WSL via
> `/mnt/c/Projects/...` works. Code edits are fine; heavy I/O and file watching are slow.
> The research notes recommended both approaches at different points. Two clones is the
> recommendation here because the repo runs Linux tooling (Node.js builds, tests, PDAL)
> routinely.

### First-time setup

```powershell
# Windows: turn the existing folder into the repo and publish it
cd C:\Projects\AlanKeown_git\blender-gis
git init
git add .
git commit -m "Initial commit"
gh repo create blender-gis --public --source . --remote origin --push   # or add a remote manually
```

```bash
# WSL: second working copy, including the design-system submodule
cd ~/projects/javascript/alankeown_git
gh repo clone AlanKeown/blender-gis -- --recurse-submodules
cd blender-gis   # then create config/local.toml with this machine's paths
```

Create a separate `config/local.toml` on Windows, with Windows paths.

### The design-system submodule

The sites use the author's design system,
[`cii-design-system`](https://github.com/AlanKeown/cii-design-system), as a Git submodule
at `vendor/cii-design-system` (see
[decision 0008](/decisions/0008-design-system-consumption/)). Cloning with
`--recurse-submodules`, as above, fetches it. In a clone made without that flag, run:

```bash
git submodule update --init
```

The submodule is pinned to a specific commit. When a pull moves that pin, update the
submodule too; `git pull --recurse-submodules` does both in one step. The Windows clone
only needs the submodule if you build the sites there.

### Running the docs site

In the WSL clone, after setting up Node.js and pnpm (see
[WSL step 5](/setup/wsl/)):

```bash
pnpm install
pnpm dev:docs     # development server
pnpm build:docs   # static build in apps/docs/build/
```

Before committing, `pnpm format:check`, `pnpm lint` and `pnpm check` run the same checks
as CI.

## Line endings

A suggested `.gitattributes` normalises everything to LF except Windows scripts:

```text
* text=auto eol=lf
*.ps1 text eol=crlf
*.bat text eol=crlf
*.cmd text eol=crlf
*.blend binary
*.tif binary
*.laz binary
```

Set `git config --global core.autocrlf false` on both sides so Git doesn't fight the
attributes file.

## What goes in Git, and what doesn't

| Commit                                                                         | Ignore                                                                            |
| ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------- |
| Code, configs, environment files, docs                                         | Downloaded data: DEMs, imagery, LiDAR, OSM extracts                               |
| Small sample data (< 5 MB) for tests                                           | Derived rasters, meshes, caches                                                   |
| Result images for the docs and demo sites (optimised JPEG/WebP, ≲ 500 KB each) | Full-resolution renders, frame sequences, EXR                                     |
| Project `.blend` _templates_ only if small                                     | Working `.blend` files, `.blend1` backups                                         |
|                                                                                | `config/local.toml`, API keys, `.env`                                             |
|                                                                                | QGIS `.qgz~` locks, ArcGIS `.aprx` backups, site build output and `node_modules/` |

`.qgz`, `.aprx` and `.blend` files are binary and cannot be merged. Prefer **regenerating
scenes from scripts** over committing them. If you must version them, use Git LFS and
never edit the same file in two clones concurrently. If a CI workflow builds a site from
LFS-tracked images, it must check out with LFS enabled (e.g. `lfs: true` in
`actions/checkout`).

## Videos

Host long animations externally (YouTube, Vimeo, or a release asset) and embed them, or
keep short MP4/WebM loops under ~10 MB in the demo site's static assets.

## Branching

Keep `main` deployable. Use short-lived branches per project (`project/05-osm-city`) and
merge when the project page's _Results_ section is complete.

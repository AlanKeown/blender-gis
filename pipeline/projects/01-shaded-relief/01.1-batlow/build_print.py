"""blender --background --factory-startup --python build_print.py -- WORKDIR

Keep build_preview.py beside this script. Run prepare_print_assets.py in QGIS first.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_preview import build_preview

if __name__ == "__main__":
    build_preview(sys.argv[sys.argv.index("--") + 1], print_mode=True)

# domains/tailoring/subpixel_a4_detector.py
# Thin delegator to single source of truth in services/measurement-studio/subpixel_a4_detector.py
# Architectural Standards: Strictly <= 220 lines per file

import importlib.util
from pathlib import Path

_IMPL_PATH = Path(__file__).resolve().parents[2] / "services" / "measurement-studio" / "subpixel_a4_detector.py"
_SPEC = importlib.util.spec_from_file_location("_lp_shared_subpixel_a4_detector", str(_IMPL_PATH))
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

_refine_corner_subpixel = _MOD._refine_corner_subpixel
_check_quad_angles = _MOD._check_quad_angles
detect_a4_corners_subpixel = _MOD.detect_a4_corners_subpixel

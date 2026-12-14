"""Compatibility entry point for the original ROS 2 relay demos."""
from pathlib import Path
import sys

WORKSPACE_SOURCE = Path(__file__).resolve().parents[2] / "ros2_ws" / "src" / "mlop_brazo"
sys.path.insert(0, str(WORKSPACE_SOURCE))
from mlop_brazo.relevo_core import *  # Re-export the shared protocol for existing demos.

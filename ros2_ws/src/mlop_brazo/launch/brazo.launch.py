from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    urdf = Path(get_package_share_directory("mlop_brazo")) / "urdf" / "brazo.urdf"
    args = [DeclareLaunchArgument(k, default_value=v) for k,v in
            (("mision", "abcd1234"), ("escenario", "fallo"), ("resumen", ""))]
    return LaunchDescription(args+[
        Node(package="robot_state_publisher", executable="robot_state_publisher",
             parameters=[{"robot_description": urdf.read_text(encoding="utf-8")}]),
        Node(package="mlop_brazo", executable="brazo_simulado", output="screen",
             parameters=[{k:ParameterValue(LaunchConfiguration(k), value_type=str)
                          for k in ("mision","escenario","resumen")}]),
    ])

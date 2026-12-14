from glob import glob
from setuptools import setup

setup(
    name="mlop_brazo",
    version="0.1.0",
    packages=["mlop_brazo"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/mlop_brazo"]),
        ("share/mlop_brazo", ["package.xml"]),
        ("share/mlop_brazo/cad", glob("cad/*.scad")),
        ("share/mlop_brazo/launch", glob("launch/*.launch.py")),
        ("share/mlop_brazo/urdf", glob("urdf/*.urdf")),
        ("share/mlop_brazo/meshes", glob("meshes/*.stl")),
    ],
    install_requires=["setuptools"],
    zip_safe=False,
    license="MIT",
    entry_points={"console_scripts": ["brazo_simulado = mlop_brazo.nodo:main"]},
)

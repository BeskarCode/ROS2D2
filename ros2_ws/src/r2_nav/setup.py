# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from glob import glob

from setuptools import find_packages, setup

package_name = "r2_nav"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
        (f"share/{package_name}/config", glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="NandoMadrid",
    maintainer_email="BeskarCode@users.noreply.github.com",
    description="ROS2D2 navigator: goal, safety circle, blocked behaviours, give-up, event sounds",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "navigator = r2_nav.navigator_node:main",
            "run_recorder = r2_nav.run_recorder_node:main",
            "follow = r2_nav.follow_node:main",
            "wander = r2_nav.wander_node:main",
            "dead_reckoning = r2_nav.dead_reckoning_node:main",
            "nav = r2_nav.nav_node:main",
            "map_nav = r2_nav.map_nav_node:main",
            "explore = r2_nav.explore_node:main",
            "locate = r2_nav.locate_node:main",
        ],
    },
)

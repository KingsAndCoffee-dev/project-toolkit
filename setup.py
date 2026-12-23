from pathlib import Path

from setuptools import setup

version = (Path(__file__).parent / "VERSION").read_text(encoding="utf-8").strip()

setup(
    name="project-toolkit",
    version=version,
    description="Zero-dependency quality gates, local web UI, and AI agent tools for any project.",
    packages=["tools"],
    include_package_data=True,
    package_data={"tools": ["*.html", "*.json", "*.cjs", "*.mjs"]},
    entry_points={
        "console_scripts": [
            "project-toolkit=tools.toolkit:main",
            "project-toolkit-ui=tools.toolkit_ui:main",
            "project-toolkit-gate=tools.gate:main",
            "project-toolkit-mcp=tools.mcp_server:main",
            "project-toolkit-settings=tools.settings:main",
        ]
    },
    python_requires=">=3.9",
)

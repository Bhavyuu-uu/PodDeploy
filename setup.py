"""Setup configuration for PodDeploy."""
from setuptools import setup, find_packages

# All metadata is now in pyproject.toml
# This file only contains package discovery configuration
setup(
    packages=find_packages(where="src"),
    package_dir={"": "src"},
)

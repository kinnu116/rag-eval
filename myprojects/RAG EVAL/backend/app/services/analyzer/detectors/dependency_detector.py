import re
import json
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

DEP_FILES = [
    "requirements.txt",
    "requirements-dev.txt",
    "Pipfile",
    "pyproject.toml",
    "setup.py",
    "package.json"
]

def parse_requirements_txt(content: str) -> List[str]:
    packages = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-r") or line.startswith("--"):
            continue
        # Extract package name before ==, >=, <=, ~=, !=, @, <, >
        match = re.match(r"^([a-zA-Z0-9_\-\.]+)", line)
        if match:
            packages.append(match.group(1).lower())
    return packages

def parse_package_json(content: str) -> List[str]:
    packages = []
    try:
        data = json.loads(content)
        deps = data.get("dependencies", {})
        dev_deps = data.get("devDependencies", {})
        packages.extend(list(deps.keys()))
        packages.extend(list(dev_deps.keys()))
    except Exception:
        pass
    return packages

def detect_dependencies(ctx: ProjectScanContext) -> Dict[str, Any]:
    """
    Detect dependency definition files and all listed library packages.
    """
    found_files = []
    all_packages: Set[str] = set()

    for rel_path in ctx.relative_files:
        base_name = rel_path.split("/")[-1].lower()
        if base_name in [f.lower() for f in DEP_FILES]:
            found_files.append(rel_path)
            content = ctx.get_file_content(rel_path)
            if "requirements" in base_name or base_name == "setup.py":
                for pkg in parse_requirements_txt(content):
                    all_packages.add(pkg)
            elif base_name == "package.json":
                for pkg in parse_package_json(content):
                    all_packages.add(pkg.lower())
            elif base_name == "pyproject.toml" or base_name == "pipfile":
                # General regex extraction for toml/pipfile dependencies
                for match in re.findall(r'["\']([a-zA-Z0-9_\-\.]+)["\']', content):
                    all_packages.add(match.lower())

    confidence = 1.0 if found_files else 0.0

    return {
        "dependency_files": found_files,
        "packages": sorted(list(all_packages)),
        "confidence": confidence,
        "evidence": found_files
    }

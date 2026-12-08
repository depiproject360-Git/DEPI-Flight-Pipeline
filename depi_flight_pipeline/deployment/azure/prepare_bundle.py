"""Build a bounded source + Talend bundle; never copy saved local databases/secrets."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

COMPONENT = Path(__file__).resolve().parents[2]
REPOSITORY = COMPONENT.parent
SOURCE_DIRS = ("airflow", "booking_portal", "config", "data", "producers", "scripts", "spark_apps", "streaming")
SOURCE_SUFFIXES = {".py", ".sh", ".ps1", ".csv", ".json", ".xml", ".yml", ".yaml", ".txt", ".html", ".js", ".css"}
DEPLOY_FILES = ("compose.azure.yml", "compose_demo.sh", "Caddyfile", "configure_demo.py", "start_demo.sh", "refresh_analytics.sh", "bootstrap_vm.sh", "stop_guard.py", "control_demo.py", "control_demo.ps1", "validate_demo.py", "prepare_powerbi_cloud.py", "stage_powerbi_exports.py", "README.md", "main.bicep")


def source_paths(component=COMPONENT, repository=REPOSITORY):
    relative_root = component.relative_to(repository).as_posix()
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--", *[f"{relative_root}/{name}" for name in SOURCE_DIRS]],
        cwd=repository,
    )
    selected = []
    for name in raw.decode("utf-8").split("\0"):
        if not name:
            continue
        path = repository / name
        relative = path.relative_to(component)
        if path.name == "Dockerfile" or path.suffix in SOURCE_SUFFIXES:
            if any(part.startswith(".") or part in ("logs", "__pycache__", "plugins") for part in relative.parts):
                continue
            if path.exists():
                selected.append(path)
    selected.extend(component / "deployment/azure" / name for name in DEPLOY_FILES)
    build = component / "outputs/talend_build"
    selected.append(build / "flight_reference_etl/flight_reference_etl_0_1.jar")
    selected.extend(sorted((build / "lib").glob("*.jar")))
    if not (build / "lib/routines.jar").is_file():
        raise FileNotFoundError("Export the actual Talend Studio standalone job first")
    for path in selected:
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(component.resolve()):
            raise ValueError(f"Missing/unsafe deployment input: {path}")
    return sorted(set(selected))


def build_bundle(output):
    paths = source_paths()
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = []
    # Refuse overwrites of previous reviewed artifacts.
    with output.open("xb") as target, tarfile.open(fileobj=target, mode="w:gz") as archive:
        for path in paths:
            data = path.read_bytes()
            if path.suffix in SOURCE_SUFFIXES or path.name in ("Dockerfile", "Caddyfile"):
                data = data.replace(b"\r\n", b"\n")
            name = path.relative_to(COMPONENT).as_posix()
            item = tarfile.TarInfo(name)
            item.size = len(data)
            item.mode = 0o644
            archive.addfile(item, io.BytesIO(data))
            manifest.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        data = json.dumps(manifest, indent=2).encode()
        item = tarfile.TarInfo("deployment_manifest.json")
        item.size = len(data)
        archive.addfile(item, io.BytesIO(data))
    print(json.dumps({"bundle": str(output), "files": len(manifest), "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build_bundle(parser.parse_args().output.resolve())

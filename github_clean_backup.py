import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from tqdm import tqdm


SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".tox",
    ".nox",
    ".pytest_cache",
    ".mypy_cache",
}

ACRONYMS = {
    "db", "ui", "ux", "id", "io", "ip", "os", "ai", "ml",
    "api", "cli", "gui", "sql", "xml", "json", "html", "css",
    "pdf", "csv", "url", "uri", "http", "https", "ftp", "ssh",
    "vpn", "cpu", "gpu", "ocr", "llm", "sdk", "mcp",
}


def has_git_repos(directory: Path) -> bool:
    try:
        return any(item.is_dir() and (item / ".git").exists() for item in directory.iterdir())
    except OSError:
        return False


def prompt_for_directory(prompt_text: str) -> Path | None:
    while True:
        user_input = input(prompt_text).strip()
        if not user_input or user_input.lower() == "q":
            return None
        cleaned = user_input.strip('"').strip("'")
        custom_path = Path(cleaned).expanduser()
        if custom_path.is_dir():
            return custom_path.resolve()
        print(f"Directory not found: {custom_path}")


def resolve_source_dir(mode: str, manual_path: str | None) -> Path | None:
    if manual_path:
        target = Path(manual_path).expanduser()
        if target.is_dir():
            return target.resolve()
        print(f"Error: Specified source directory not found: {target}")
        return None

    if mode == "manual":
        return prompt_for_directory("Enter path to Git repositories directory (or 'q' to quit): ")

    home_dir = Path.home()
    candidates = [
        home_dir / "GitHub",
        home_dir / "github",
        home_dir / "Documents" / "GitHub",
        home_dir / "Documents" / "github",
    ]

    for env_var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        onedrive_dir = os.environ.get(env_var)
        if onedrive_dir:
            candidates.append(Path(onedrive_dir) / "Documents" / "GitHub")
            candidates.append(Path(onedrive_dir) / "GitHub")

    candidates.extend([
        home_dir / "Developer" / "GitHub",
        home_dir / "Projects" / "GitHub",
        home_dir / "projects" / "GitHub",
        home_dir / "Dev" / "GitHub",
        home_dir / "dev" / "GitHub",
        home_dir / "Code" / "GitHub",
        home_dir / "code" / "GitHub",
        home_dir / "source" / "repos",
        home_dir / "Projects",
        home_dir / "projects",
        home_dir / "Dev",
        home_dir / "dev",
        home_dir / "Code",
        home_dir / "code",
        home_dir / "Repos",
        home_dir / "repos",
        home_dir / "Workspace",
        home_dir / "workspace",
    ])

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.is_dir() and has_git_repos(resolved):
            return resolved

    return prompt_for_directory("GitHub directory not found automatically. Enter path (or 'q' to quit): ")


def get_git_files(repo_dir: Path) -> list[str]:
    cmd = ["git", "-C", str(repo_dir), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        return []
    return [rel_path for rel_path in result.stdout.split("\0") if rel_path]


def to_pascal_case(name: str) -> str:
    parts = [part for part in re.split(r"[^a-zA-Z0-9а-яА-ЯёЁ]+", name) if part]
    formatted = []
    for part in parts:
        if part.lower() in ACRONYMS:
            formatted.append(part.upper())
        elif part.islower() or part.isupper():
            formatted.append(part.capitalize())
        else:
            formatted.append(part[0].upper() + part[1:])
    return "".join(formatted) or name


def find_dist_dirs(repo_dir: Path) -> list[Path]:
    dist_dirs = []
    for root, dirs, _ in os.walk(repo_dir):
        next_dirs = []
        for dir_name in dirs:
            dir_lower = dir_name.lower()
            if dir_lower in SKIP_DIRS:
                continue
            if dir_lower == "dist":
                dist_dirs.append(Path(root) / dir_name)
                continue
            next_dirs.append(dir_name)
        dirs[:] = next_dirs
    return dist_dirs


def get_unique_zip_path(output_dir: Path, base_name: str, repo_name: str) -> Path:
    candidate = output_dir / f"{base_name}.zip"
    if not candidate.exists():
        return candidate

    repo_prefix = to_pascal_case(repo_name)
    if repo_prefix != base_name:
        candidate = output_dir / f"{repo_prefix}_{base_name}.zip"
        if not candidate.exists():
            return candidate

    counter = 2
    while True:
        candidate = output_dir / f"{base_name}_{counter}.zip"
        if not candidate.exists():
            return candidate
        counter += 1


def archive_repositories(repo_dirs: list[Path], backup_dir: Path) -> None:
    backup_dir.mkdir(parents=True, exist_ok=True)
    print(f"Repositories found: {len(repo_dirs)}")
    print(f"Backup destination: {backup_dir}\n")

    for repo_dir in tqdm(repo_dirs, desc="Backing up repos", unit="repo"):
        rel_files = get_git_files(repo_dir)
        if not rel_files:
            continue

        archive_path = backup_dir / f"{repo_dir.name}.zip"
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for rel_file in rel_files:
                abs_file = repo_dir / Path(rel_file)
                if abs_file.exists() and abs_file.is_file():
                    zip_file.write(abs_file, arcname=Path(rel_file).as_posix())

    print(f"\nBackup completed successfully. Archives saved to: {backup_dir}")


def archive_dist_tools(repo_dirs: list[Path], tools_dir: Path) -> None:
    dist_targets: list[tuple[Path, Path, list[Path]]] = []
    for repo_dir in repo_dirs:
        for dist_dir in find_dist_dirs(repo_dir):
            files = [item for item in dist_dir.rglob("*") if item.is_file()]
            if files:
                dist_targets.append((repo_dir, dist_dir, files))

    if not dist_targets:
        print("\nNo non-empty dist folders found.")
        return

    tools_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nDist folders found: {len(dist_targets)}")
    print(f"Tools destination: {tools_dir}\n")

    for repo_dir, dist_dir, files in tqdm(dist_targets, desc="Archiving dist", unit="dist"):
        archive_base = to_pascal_case(dist_dir.parent.name)
        archive_path = get_unique_zip_path(tools_dir, archive_base, repo_dir.name)
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for file_path in files:
                zip_file.write(file_path, arcname=file_path.relative_to(dist_dir).as_posix())

    print(f"\nTools archive completed. Archives saved to: {tools_dir}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="github_clean_backup",
        description="Create clean archives of your GitHub source code and dist binaries.",
    )
    parser.add_argument(
        "-m", "--mode",
        choices=("auto", "manual"),
        default="auto",
        help="Source directory discovery mode: 'auto' (default) or 'manual'.",
    )
    parser.add_argument(
        "-s", "--source",
        metavar="PATH",
        help="Explicit path to the directory containing Git repositories (implies manual mode).",
    )
    parser.add_argument(
        "-o", "--output",
        metavar="PATH",
        default=str(Path.home()),
        help="Base directory where backup folders will be created (default: user home directory).",
    )
    parser.add_argument(
        "--tools",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Archive non-empty dist folders into GitHub_Tools_<timestamp> (default: enabled).",
    )
    parser.add_argument(
        "--timestamp",
        metavar="STR",
        help="Custom timestamp suffix for output folder names (default: YYMMDD_HHMMSS).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if shutil.which("git") is None:
        print("Error: 'git' is not installed or not found in PATH.")
        return 1

    mode = "manual" if args.source else args.mode
    source_dir = resolve_source_dir(mode, args.source)
    if source_dir is None:
        return 0

    output_base = Path(args.output).expanduser()
    if not output_base.exists():
        try:
            output_base.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"Error: Cannot create output directory '{output_base}': {exc}")
            return 1
    elif not output_base.is_dir():
        print(f"Error: Output path is not a directory: {output_base}")
        return 1

    repo_dirs = sorted(
        [item for item in source_dir.iterdir() if item.is_dir() and (item / ".git").exists()],
        key=lambda item: item.name.lower(),
    )

    if not repo_dirs:
        print(f"No Git repositories found in: {source_dir}")
        return 0

    timestamp = args.timestamp or datetime.now().strftime("%y%m%d_%H%M%S")
    backup_dir = output_base / f"GitHub_Backup_{timestamp}"
    tools_dir = output_base / f"GitHub_Tools_{timestamp}"

    print(f"Mode: {mode.upper()}")
    print(f"Source directory: {source_dir}")

    archive_repositories(repo_dirs, backup_dir)

    if args.tools:
        archive_dist_tools(repo_dirs, tools_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())

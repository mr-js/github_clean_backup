# github_clean_backup
Create clean archives of your GitHub source code and binaries in one click!

![github_clean_backup](/images/github_clean_backup.png)

A cross-platform Python utility that scans your local Git repositories, creates clean, timestamped ZIP backups of your source code (strictly respecting `.gitignore`), and optionally packages compiled `dist` build artifacts into a separate tools directory.

## How It Works

### Output Structure

All archives are saved to your target output directory (defaults to your user home directory `~`) with a shared timestamp (`YYMMDD_HHMMSS`):

```text
~/
├── GitHub_Backup_261228_175000/
│   ├── db_parser.zip
│   └── another_project.zip
└── GitHub_Tools_261228_175000/
    └── DBParser.zip
```

> `GitHub_Tools_<timestamp>` is only created when the `--tools` option is enabled (default) and at least one non-empty `dist` folder is found.

### 1. Source Directory Resolution (`AUTO` & `MANUAL` Modes)
- **`AUTO` mode (default):** Automatically searches for your GitHub folder in standard locations across Windows, macOS, and Linux:
  1. **User Home / Profile:** `~/GitHub`, `~/github`
  2. **User Documents:** `~/Documents/GitHub`, `~/Documents/github` (including `OneDrive`, `OneDriveConsumer`, and `OneDriveCommercial` on Windows)
  3. **Common Developer Directories:** `~/Developer/GitHub`, `~/Projects/GitHub`, `~/Dev/GitHub`, `~/Code/GitHub`, `~/source/repos`, `~/Projects`, `~/Dev`, `~/Code`, `~/Repos`, `~/Workspace`
  4. **Interactive Fallback:** If no valid repository directory is found, the script prompts you to enter the path manually.
- **`MANUAL` mode:** Activated with `--mode manual` or automatically when `--source <PATH>` is provided. Uses the specified directory or prompts for it interactively.

### 2. Pass 1 — Clean Source Code Backup
For every subdirectory containing a `.git` folder, the script runs:
```bash
git -C <repo> ls-files -z --cached --others --exclude-standard
```
- Includes all **tracked** and **untracked** files that are **not** ignored by `.gitignore`.
- Automatically excludes `.git` metadata, virtual environments, `node_modules`, caches, and temporary files.
- Uses null-byte separation (`-z`) to safely handle non-ASCII/Unicode filenames without octal escaping.
- Saves each repository as `<repo_name>.zip` inside `GitHub_Backup_<timestamp>/`.

### 3. Pass 2 — Build Artifact (`dist`) Packaging (Optional, Enabled by Default)
When `--tools` is enabled, the script recursively scans each repository for `dist` folders (both at the root and in nested subdirectories):
- Skips service/dependency directories (`SKIP_DIRS`, such as `.venv`, `node_modules`, `__pycache__`) and does not descend inside a `dist` folder itself.
- Archives the **entire contents** of each non-empty `dist` folder (even if ignored by `.gitignore`) into `GitHub_Tools_<timestamp>/`.
- Uses **PascalCase naming** based on the parent folder of `dist`, while preserving uppercase for common technical acronyms (e.g., `db_parser/dist` → `DBParser.zip`).
- Automatically resolves naming collisions by prefixing the repository name or appending a numeric suffix.

## Requirements

- **Python** 3.11
- **Git** installed and available in your system `PATH`
- **tqdm** (listed in `requirements.txt`)

## Installation

1. Clone the repository or download the files:
   ```bash
   git clone https://github.com/<your-username>/github_clean_backup.git
   cd github_clean_backup
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage & CLI Options

```bash
python github_clean_backup.py [OPTIONS]
```

| Option | Description | Default |
| :--- | :--- | :--- |
| `-m`, `--mode {auto,manual}` | Source directory discovery mode (`auto` or `manual`). | `auto` |
| `-s`, `--source PATH` | Explicit path to the directory containing Git repositories (implies `manual` mode). | None |
| `-o`, `--output PATH` | Base directory where backup folders will be created. | User home directory (`~`) |
| `--tools` / `--no-tools` | Enable or disable archiving non-empty `dist` folders into `GitHub_Tools_<timestamp>`. | `--tools` (enabled) |
| `--timestamp STR` | Custom timestamp suffix for output folder names. | `YYMMDD_HHMMSS` |
| `-h`, `--help` | Show CLI help message and exit. | — |

### Examples

```bash
# Default run (AUTO mode + source backup + dist tools archiving)
python github_clean_backup.py

# AUTO mode without dist archiving
python github_clean_backup.py --no-tools

# Interactive manual mode (prompts for source path)
python github_clean_backup.py --mode manual

# Explicit source and output directories with a custom timestamp
python github_clean_backup.py --source "D:\Projects\GitHub" --output "E:\Backups" --timestamp 261228_release
```

## Building a Standalone Executable

To build a single-file executable using PyInstaller and the included spec file:

```bash
pip install pyinstaller
pyinstaller github_clean_backup.spec
```

The resulting binary will be placed in the `dist/` directory.

## Customization

You can customize behavior by editing two sets at the top of `github_clean_backup.py`:

- **`SKIP_DIRS`** — directory names ignored when searching for `dist` folders:
  ```python
  SKIP_DIRS = {
      ".git", ".venv", "venv", "env", "node_modules",
      "__pycache__", ".tox", ".nox", ".pytest_cache", ".mypy_cache",
  }
  ```
- **`ACRONYMS`** — words kept in uppercase when generating PascalCase archive names for `dist` builds:
  ```python
  ACRONYMS = {
      "db", "ui", "ux", "id", "io", "ip", "os", "ai", "ml",
      "api", "cli", "gui", "sql", "xml", "json", "html", "css",
      ...
  }
  ```

## Notes

- All archive entry paths are normalized to POSIX format (`/`) for cross-platform compatibility when extracting archives.
- Empty repositories or empty `dist` folders are safely skipped.
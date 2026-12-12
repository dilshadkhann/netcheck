# Development and Android Build Guide

## Environment

The project is developed for Android using Python, Kivy, and Buildozer.

Recommended environment:
- Ubuntu Linux or WSL2 Ubuntu
- Python 3
- Java JDK 17
- Buildozer
- Android SDK and NDK

## Clone

```bash
git clone https://github.com/dilshadkhann/netcheck.git
cd netcheck
```

## Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install buildozer cython
```

The Android build process may require additional Linux system dependencies and Android SDK/NDK downloads.

## Build

```bash
buildozer android debug
```

Generated APK files are placed in `bin/`.

## Build configuration

Review `buildozer.spec` before building. It defines:
- Application title and package identity.
- Application version.
- Python requirements.
- Android permissions.
- Minimum and target Android API.
- Android architecture.

## Versioning

Keep the application version in `main.py` and `buildozer.spec` synchronized.

Use version tags such as `v2.2.1` for published releases.

## Important

Do not commit:
- `.venv/`
- `.buildozer/`
- `bin/`
- Local SQLite databases
- Private credentials or signing keys
- Local environment files

# NetCheck

## 📥 Download NetCheck

<p align="center">
  <a href="https://github.com/dilshadkhann/netcheck/releases/latest/download/NetCheck-2.2.1.apk">
    <img src="https://img.shields.io/badge/Download-Android%20APK-2EA44F?style=for-the-badge&logo=android&logoColor=white" alt="Download NetCheck APK">
  </a>
  <a href="https://github.com/dilshadkhann/netcheck/releases/tag/v2.2.1">
    <img src="https://img.shields.io/badge/Release-v2.2.1-blue?style=for-the-badge" alt="Release v2.2.1">
  </a>
</p>

Download the latest Android APK directly from GitHub Releases. No separate account or subscription is required to download this public release.

---


**Your Internet Connection's Black Box.**

NetCheck is an Android network diagnostics and monitoring application built with Python and Kivy. It brings essential internet connection testing, network diagnostics, usage history, and connectivity insights into one mobile application.

<p align="center">
  <a href="https://github.com/dilshadkhann/netcheck/releases/latest">
    <img src="https://img.shields.io/github/v/release/dilshadkhann/netcheck?display_name=tag&color=blue" alt="Latest Release">
  </a>
  <a href="https://github.com/dilshadkhann/netcheck/blob/main/LICENSE">
    <img src="https://img.shields.io/github/license/dilshadkhann/netcheck" alt="License">
  </a>
  <img src="https://img.shields.io/badge/Platform-Android-green" alt="Android">
  <img src="https://img.shields.io/badge/Version-2.2.1-orange" alt="Version">
</p>

## Download

**Latest APK:** [Download NetCheck from GitHub Releases](https://github.com/dilshadkhann/netcheck/releases/latest)

To install:
1. Download the APK from the Releases page.
2. Open the downloaded APK on your Android device.
3. Allow installation from your browser or file manager if Android requests permission.
4. Complete installation and open NetCheck.

Only download APK files published through this repository's official Releases page.

## Features

### Speed Testing
- Run an internet speed test.
- Measure download and upload performance.
- View test results in the application.

### Network Diagnostics
- Connectivity checks using HTTP probes.
- Latency measurement.
- Jitter measurement.
- HTTP probe loss reporting.
- DNS resolution testing.

### Usage and History
- Review previously recorded test results.
- View usage and performance summaries.
- Explore historical results across available time periods.

### Settings and Automation
- Light and dark appearance modes.
- Automatic connectivity checks.
- Configurable automatic-check intervals.
- Local history management.

## Screenshots

Application screenshots will be added here as the project documentation develops.

## Technology Stack

| Component | Technology |
|---|---|
| Application language | Python |
| Mobile UI | Kivy |
| Android packaging | Buildozer |
| Database | SQLite |
| Networking | Python networking libraries |
| Android platform | Android API 35 target |
| Minimum Android API | 24 |
| Supported architecture | ARM64-v8a |

## Project Structure

```text
NetProof/
├── app/
│   ├── services/
│   │   ├── diagnostics.py
│   │   └── insights.py
│   ├── ui/
│   │   ├── charts.py
│   │   ├── screens.py
│   │   └── widgets.py
│   ├── database.py
│   └── themes.py
├── docs/
│   ├── architecture/
│   ├── development/
│   └── product/
├── releases/
│   └── v2.2.1/
│       └── NetCheck-v2.2.1.apk
├── main.py
├── buildozer.spec
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE
```

The APK is distributed through GitHub Releases and is not committed into the source repository.

## Build from Source

### Requirements

- Linux environment (Ubuntu recommended)
- Python 3
- Java JDK 17
- Buildozer
- Android SDK and NDK configured for Buildozer

### Clone the repository

```bash
git clone https://github.com/dilshadkhann/netcheck.git
cd netcheck
```

### Create a Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install buildozer cython
```

### Build the Android APK

```bash
buildozer android debug
```

The generated APK will be available in:

```text
bin/
```

See [Development Guide](docs/development/BUILD.md) for additional details.

## Architecture

NetCheck separates its application entry point, user interface, diagnostic services, insights, and local persistence.

Read the [Architecture Overview](docs/architecture/OVERVIEW.md).

## Version

Current documented source version: **2.2.1**

See [CHANGELOG.md](CHANGELOG.md) for release history.

## Contributing

Contributions, bug reports, and improvement suggestions are welcome.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

## Security

Please do not publish credentials, personal information, private databases, or signing keys in issues or pull requests.

See [SECURITY.md](SECURITY.md) for reporting security concerns.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

---

**NetCheck**
Built by [Dilshad Naushad Khan](https://github.com/dilshadkhann).

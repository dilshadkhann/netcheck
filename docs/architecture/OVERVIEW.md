# NetCheck Architecture

## Overview

NetCheck is a Python and Kivy Android application organized into separate application, interface, service, and persistence modules.

## Application entry point

`main.py`

Responsible for application initialization, screen navigation, coordinating diagnostics, managing settings, and handling application lifecycle events.

## User interface

`app/ui/`

- `screens.py` — Speed, Usage, and Settings screens.
- `widgets.py` — Reusable UI components and controls.
- `charts.py` — Chart-related UI components.

## Services

`app/services/`

- `diagnostics.py` — Connectivity, HTTP probe, DNS, download, and upload diagnostic operations.
- `insights.py` — Historical result parsing, time-period filtering, summaries, series, and performance verdicts.

## Persistence

`app/database.py`

Uses SQLite to store diagnostic results, retrieve history, manage application settings, and clear history.

## Theme configuration

`app/themes.py`

Contains application appearance and color palette configuration.

## Android packaging

`buildozer.spec`

Defines the application identity, Python requirements, Android permissions, API levels, orientation, and supported architecture.

## Data flow

1. The user initiates an operation through the UI.
2. The application coordinates the requested diagnostic operation.
3. The diagnostic service performs the operation.
4. Results are returned to the application.
5. Results are stored locally where applicable.
6. The UI refreshes to display the updated information.

## Local storage

Application settings and diagnostic history are stored locally using SQLite. The database is generated at runtime and should not be committed to the public repository.

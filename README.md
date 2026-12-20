# SGEI - Equipment Management

Web application for managing contacts, network equipment, maintenance records and reports. The frontend uses React and Vite; the backend uses Flask and SQLite.

## Requirements

- Python 3, `pip` and the `venv` module
- Node.js and npm
- Bash

Install these tools before running the setup script. On Debian or WSL, Python tools can be installed with:

    sudo apt install python3 python3-venv python3-pip

Install Node.js and npm using your preferred method.

## Setup

From the project root, run:

    ./setup.sh

The script creates the Python virtual environment, installs backend and frontend dependencies, initializes the SQLite database and creates the initial administrator account. It prints the account details when setup finishes.

## Run the application

Start the backend in one terminal:

    cd backend
    ../backend-venv/bin/python main.py

Start the frontend in a second terminal:

    cd frontend
    npm run dev

Open the frontend at `http://localhost:5173`. The frontend sends API requests to the Flask backend at `http://127.0.0.1:5000`.

## Run the tests

From the project root, run:

    backend-venv/bin/python backend/tests/test_sgei_all_ucs.py

Use the menu to run all tests, the UC1 authentication tests, the UC5 equipment management tests, or one individual test. The tests use Flask's `app.test_client()` and a temporary SQLite database in memory; they do not change the application's database.

## Database

The application database is `backend/instance/mydatabase.db`. It stores contacts and permissions, equipment and its location/network details, equipment change history, and maintenance records.

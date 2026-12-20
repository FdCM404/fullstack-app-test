# Run the script "setup.sh" to run the app. What does it do?

#### Installs python

    - `sudo apt install python3`

#### Installs nvm and nodejs

    - `curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.1/install.sh | bash`
    - `nvm --version`
    - `nvm install node`
    - `node --version`

#### Creates react app

    - `npm create vite@latest frontend -- --template react`

#### Creates Virtual Environment for backend

    - `python3 -m venv backend-venv`
    - `source backend-venv/bin/activate`

#### Installs Flask, FlaskORM (Object Relational Mapping) and other frontend needs

    - `pip3 install Flask`
    - `pip3 install Flask-SQLAlchemy` # (map the entries in SQL into a Python Object so we can operate on them)
    - `pip3 install flask-cors` # (cross origin requests)
    - `npm install react-router-dom`

#### Runs Backend + FrontEnd

    - `backend-venv/bin/python backend/main.py`

    ...and on another terminal:

    - `cd frontend && npm run dev`

#### Runs the automated tests

The tests for UC1 and UC5 use `app.test_client()` and an isolated SQLite database with `sqlite:///:memory:`. The test data is removed after each test and does not affect the application's real database.

    - `backend-venv/bin/python backend/tests/test_sgei_uc1_uc5.py`

The test menu allows you to choose:

    - All tests
    - All UC1 authentication tests
    - All UC5 equipment management tests
    - One individual test

#### Database

The application uses SQLite with Flask-SQLAlchemy. The database file is stored at `backend/instance/mydatabase.db`.

The main tables are:

    - `contact`
    - `contact_access`
    - `equipment`
    - `equipment_location`
    - `equipment_network`
    - `equipment_change_history`
    - `maintenance`

If no default user was created, to initialise the database and create the default administrator, run:

    - `backend-venv/bin/python adminCreate.py`

To run the tests you need to run the command:

    - `backend-venv/bin/python backend/tests/test_sgei_uc1_uc5.py`

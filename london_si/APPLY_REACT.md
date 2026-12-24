# Adding the React frontend (Windows PowerShell)

Run everything from the folder that contains `manage.py`, with your venv activated.

## 1. New branch
    git status -sb              # commit anything left over first
    git switch -c react-frontend

## 2. Copy the files in
    Expand-Archive "$HOME\Downloads\london_react.zip" -DestinationPath . -Force
    git status -sb

## 3. Database, demo data, photos
    python manage.py makemigrations residences students
    python manage.py migrate
    python manage.py seed_showcase
    python scripts/fetch_images.py
    python manage.py test
    python manage.py runserver

Open **http://127.0.0.1:8000/app/** (the old pages are still at http://127.0.0.1:8000/).
If a command fails, stop and send the full output.

## 4. Try it
1. Home -> Find a home: filters, map pins, favourites.
2. Open a home -> Book a viewing -> create an account -> send the request.
3. Confirm it as admin@lsl.test / Demo1234! in /admin/ -> Viewing requests.
4. Open "My account" as the student: the status has changed.
Staff add new viewing times in /admin/ -> Viewing slots.

## 5. Commit
    git add -A
    git status                  # no node_modules, venv, db.sqlite3 or media
    git commit -m "Add React frontend and JSON API"
    git push -u origin react-frontend

## Photos
The script downloads freely licensed pictures from Wikimedia Commons and writes the
credits page. Look at them. To replace a bad one:

    python scripts/fetch_images.py type-studio --pick 1

You can also drop your own JPG with the same name into `static/app/photos/`.
Photos uploaded to a room or residence in the admin take priority.

## Changing the React code (optional, needs Node.js)
The zip already holds the built files, so Node is not needed to run the site.

    cd frontend
    npm install
    npm run build               # or: npm run watch

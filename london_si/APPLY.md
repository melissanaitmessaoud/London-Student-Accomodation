# How to add this update (Windows PowerShell)

Run every command from the folder of your project that contains `manage.py`.

## 1. Save your current work on a new branch
    git status -sb
    git add -A
    git commit -m "Work before adding the remaining features"   # skip if nothing to commit
    git switch -c complete-features

## 2. Copy the new files in
    Test-Path .\manage.py        # must print True
    Expand-Archive "$HOME\Downloads\london_update.zip" -DestinationPath . -Force
    git status -sb
    git diff --stat

Some existing files are replaced. If you changed any of them after making the zip you sent,
look at `git diff` before committing so you do not lose that change.

## 3. Database and tests
    python -m venv venv                     # only if you have no venv yet
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python manage.py makemigrations accounts residences finance
    python manage.py migrate
    python manage.py seed_demo
    python manage.py test
    python manage.py runserver

If PowerShell refuses to activate the venv:
`Set-ExecutionPolicy -Scope Process RemoteSigned`

**If a test fails or a command shows an error, stop and send me the full output.**

## 4. Try the demo scenario (admin@lsl.test / Demo1234!)
1. Applications: open Amara's, Accept, Propose a room, then accept the proposal.
2. Reservation: Confirm, then "Generate agreement".
3. Agreement: Send, Accept. The invoices appear.
4. Open an invoice and record a partial payment.
5. Agreement: Right to Rent check; open the deposit and mark it received; Check-in.
6. Maintenance: create a request for that room and handle it.
7. Check-out, settle the deposit, pay the balance, Close file, Room is ready.
8. Open Dashboard and Reports.

## 5. Commit and push
    git add -A
    git status            # check: no venv, db.sqlite3 or media in the list
    git commit -m "Add agreements, finance, maintenance, student portal and reports"
    git push -u origin complete-features

Then open a pull request on GitHub, or merge locally:

    git switch main
    git merge complete-features
    git push

Note: `config/settings.py` holds a development SECRET_KEY with DEBUG=True. That is fine for a
local demo, not for a public server.

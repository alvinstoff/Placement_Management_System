# Put the website online with GitHub

GitHub stores the code. It cannot run this website by itself: **GitHub Pages only serves plain files, and Django needs a server running Python.** So there are two parts:

1. Push the code to **GitHub**.
2. Let **PythonAnywhere** copy it from GitHub and run it at a public address. The free account is enough, and it keeps the SQLite database and uploaded files. Many other free hosts erase both when they restart.

The address will be `https://yourusername.pythonanywhere.com`. Visitors do not need an account with the host.

## Part 1: push to GitHub from VS Code

1. Install [Git](https://git-scm.com/downloads) and make a [GitHub](https://github.com) account. Restart VS Code.
2. The first time only, tell Git who you are. In the VS Code terminal:

   ```
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```
3. Open the **Source Control** panel (Ctrl+Shift+G) and choose **Initialize Repository**.
4. **Check the list of files before going on.** These must not be in it: `.env`, `.secret_key`, `DEMO_CREDENTIALS.txt`, `db.sqlite3`, `uploads`. The `.gitignore` file keeps them out.
5. Type a message such as `Placement Management System`, choose **Commit**, and accept the offer to stage all changes.
6. Choose **Publish Branch**, sign in to GitHub in the browser, and pick **Publish to GitHub public repository**.

> Do not drag the folder onto the GitHub website instead. That way skips `.gitignore` and would publish the passwords and database.

Your code is now at `https://github.com/YOURNAME/Placement_Management_System`. Use your own names in the commands below.

## Part 2: run it on PythonAnywhere

1. Make a free **Beginner** account at [pythonanywhere.com](https://www.pythonanywhere.com). Your username becomes the website address.
2. Open the **Consoles** tab and start a **Bash** console. Run these lines one at a time:

   ```bash
   git clone https://github.com/YOURNAME/Placement_Management_System.git
   cd Placement_Management_System
   mkvirtualenv --python=/usr/bin/python3.10 placement
   pip install -r requirements.txt
   ```

   If that Python version is not found, run `ls /usr/bin/python3*` and use one of those, 3.10 or newer. Remember which one you used.

3. Create the private settings. Replace `yourusername` first:

   ```bash
   printf 'DEBUG=False\nALLOWED_HOSTS=yourusername.pythonanywhere.com\n' > .env
   ```
4. Prepare the database, sample data and styles:

   ```bash
   python manage.py migrate
   python manage.py seed_demo
   python manage.py collectstatic --noinput
   cat DEMO_CREDENTIALS.txt
   ```

   The last line shows the sign-in details for the **public** website. They are different from the ones on your own computer.

5. Open the **Web** tab and choose **Add a new web app > Next > Manual configuration**, then the **same Python version** as in step 2. Do not choose "Django", which is for empty projects.
6. On the Web tab, set these:

   | Setting | Value |
   |---|---|
   | Source code | `/home/yourusername/Placement_Management_System` |
   | Working directory | `/home/yourusername/Placement_Management_System` |
   | Virtualenv | `placement` |
   | Force HTTPS | Enabled (sign-in needs it) |

7. Still on the Web tab, open the **WSGI configuration file**. Delete everything in it, paste this, change `yourusername`, and save:

   ```python
   import os
   import sys

   path = "/home/yourusername/Placement_Management_System"
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```
8. Press the green **Reload** button and open `https://yourusername.pythonanywhere.com`.

## Check it as the examiner will

- Open the address in a private window, and on a phone using mobile data.
- Sign in as faculty and as a student. Upload a document and a photo.
- Type `/accounts/students/` while signed in as a student. You should see the access-denied page.
- Add the public address to `README.md` and to the **About** box of the GitHub repository.
- Give the examiner the sign-in details **separately**, not in the repository.

**Before the exam, sign in to PythonAnywhere and extend the website.** A free web app stops after one month unless you press the button on the Web tab that keeps it running.

## Send a later change online

1. In VS Code: Source Control, type a message, **Commit**, then **Sync Changes**.
2. In the PythonAnywhere Bash console:

   ```bash
   cd ~/Placement_Management_System && workon placement
   git pull
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py collectstatic --noinput
   ```
3. Press **Reload** on the Web tab. Records and uploads stay as they are.

If the sample dates have passed by then, `python manage.py seed_demo --reset` brings fresh ones. It deletes every record first and makes new passwords.

## If it does not open

| What you see | Cause and fix |
|---|---|
| "Something went wrong" | Open the **Error log** on the Web tab and read the last lines |
| `ModuleNotFoundError: config` | The path in the WSGI file is wrong. It must be the folder that contains `manage.py` |
| `ModuleNotFoundError: django` | The virtualenv is not set, or its Python version differs from the web app's |
| Bad Request (400) | `ALLOWED_HOSTS` in `.env` does not match the address. Fix it and press Reload |
| No colours or styles | Run `collectstatic` again and press Reload |
| Sign-in returns to the login page | Open the address with `https://` and turn on Force HTTPS |

If the host has a problem on the day, keep the GitHub link, a screenshot of the Web tab and the error log. The rubric allows partial marks for a real attempt with evidence.

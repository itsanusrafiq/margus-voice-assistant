# Building websites and software (professional standard)

## Websites
- **Stack:** plain HTML/CSS/JS for landing pages. A framework only if the job needs app logic, and then say why in `PLAN.md`.
- **Must have:**
  - responsive (360 px phone to 1440 px desktop);
  - semantic HTML;
  - alt text;
  - visible keyboard focus;
  - contrast AA;
  - meta title and description;
  - favicon;
  - Open Graph tags;
  - no console errors;
  - images optimized (WebP or compressed JPG).
- **Copy:** real and specific to the business. No lorem ipsum. Roman Urdu, Urdu or English as the job says.
  Contact details only if User provided them (ask once).
- **Verify:**
  1. Run `py -3.13 -m http.server 8800` with Start-Process.
  2. In `browser`, `open http://127.0.0.1:8800`, take a `screenshot`, and look at it.
  3. Check every section and link with `snapshot -i`.
  4. Check the mobile view by resizing, or with a CSS media check.
  5. Stop the server.
- **Deliver:** the folder, plus `README.md` with how to open it and how to put it online.
  Hosting options: GitHub Pages, Netlify drop, cPanel. Never deploy or buy a domain without User's yes.

## Python apps, scripts and automations
- **Structure:** `main.py` (or a package), `requirements.txt`, `README.md`, and `tests/` for logic that matters.
- **Code:**
  - type hints where they help;
  - clear errors in plain words;
  - config in a JSON or .env file (never hard-code keys; never print keys).
- **Run it for real** with sample input, and run the tests: `py -3.13 -m pytest -q` (install pytest into the job venv if it is missing).
- **Environments:** if a dependency is needed, use a venv in the job folder: `py -3.13 -m venv .venv`, then `.venv\Scripts\pip install ...`.
  Downloads of well-known packages from PyPI/npm for the job are fine. Note them in the README.
- **Windows exe** if asked: PyInstaller, onedir. Test that the built exe starts.

## Desktop automation for User
- Prefer the `laptop` tool and real APIs over clicking pixels.
- Write scripts so they can run again, with a dry-run mode for anything that moves or deletes files.

## Done means
It runs, it was tested, the README explains it in simple words, and the final summary says exactly what to open or run.

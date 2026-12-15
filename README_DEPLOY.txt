BRIDGECARE - UPDATED PROJECT
============================

WHAT IS INCLUDED
- Responsive dashboard for phones, tablets and computers.
- Add, view, search, filter, edit and delete inspection records.
- Dashboard counts and status summary.
- Local SQLite support for running on your computer.
- PostgreSQL support for one shared online database when deployed.
- migrate_data.py to import the existing sample records into hosted PostgreSQL.
- Existing bridgecare.db records are preserved for local use.

RUN LOCALLY (WINDOWS)
1. Install Python 3.10 or newer.
2. Extract the ZIP into a folder.
3. Open Command Prompt in that folder.
4. Run:
       py -m venv .venv
       .venv\Scripts\activate
       pip install -r requirements.txt
       python app.py
5. Open http://127.0.0.1:5000 in your browser.

MAKE IT AVAILABLE ON EVERYONE'S PHONE (ONLINE DEPLOYMENT)
You need to deploy the Flask app and connect it to a hosted PostgreSQL database.
The included render.yaml is prepared for a Render web service. Create a PostgreSQL
instance with a provider such as Neon, copy its pooled or direct connection string,
and set it as the DATABASE_URL environment variable in the Render service.
Use the PostgreSQL URL beginning with postgresql:// or postgres://. The app
normalizes these URL forms automatically.

Deployment outline:
1. Create a private GitHub repository and upload the project files.
2. Create a PostgreSQL database with Neon (or another PostgreSQL host).
3. In Render, create a new Web Service connected to that GitHub repository.
4. Set Build Command: pip install -r requirements.txt
5. Set Start Command: gunicorn app:app
6. Add environment variable DATABASE_URL with your PostgreSQL connection string.
7. Deploy. Render will provide a public HTTPS URL such as your-app.onrender.com.
8. To copy your five existing sample records online, set DATABASE_URL in your
   computer terminal to the same PostgreSQL connection string and run:
       python migrate_data.py
   Run this once only. It skips records that are already present.
9. Share the public URL. Anyone can open it from a phone browser; all visitors
   use the same online database.

IMPORTANT ACCESS / SECURITY NOTE
This version has no user accounts or sign-in. Anyone who has the public website
URL can view, add, edit and delete records. Use fictional/demo information only
until authentication and role permissions are added. Do not enter private,
personal, or confidential information. This is a student record-management
prototype, not a structural safety assessment tool.

DATABASE NOTE
The original SQLite database is included for local testing and its existing
records are retained. A newly created hosted PostgreSQL database starts empty;
if you want those five sample records online, add them through the website after
deployment or import them into the hosted database separately.

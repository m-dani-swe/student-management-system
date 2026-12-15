# Student Management System

A school management web app built with Python and Flask. Data is stored in JSON files.

## Screenshots
### Login
![Login page](Screenshots/login.png)

### Dashboard
![Dashboard](Screenshots/dashboard.png)

## Features

* Login with password hashing, picture CAPTCHA, CSRF protection and lockout after failed attempts
* Students with marks, grades, average and topper
* Teachers, library, accounts, classes, subjects, routine, attendance, exams, notices, transport and dormitory
* Add, edit, delete and search, plus whole-class attendance
* Separate admin, teacher and student logins, where each person only sees their own information



## Run it

```
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. On the first run you create your own admin account.

## Project layout

|File|Purpose|
|-|-|
|`app.py`|Starts the app; student and dashboard pages|
|`auth.py`, `captcha.py`|Login and CAPTCHA|
|`teachers.py`, `modules.py`|Teacher pages and the other sections|
|`sections.py`|Fields for each section|
|`students.py`, `records.py`, `photos.py`|Data and file handling|
|`templates/`, `static/`|Pages and styles|

## Limitations

This is a learning project, not production software.

* \- Admin, teacher and student roles, each seeing only what they are allowed to
* JSON storage is not safe for many users at once
* Needs HTTPS and a production server before going online


# How each role uses EduZen

EduZen has three roles. Colleges and companies use the same app; only the words change.

| Role | In a college | In a company | What they do |
|---|---|---|---|
| **Admin** | Admin | Admin | Runs the organisation: people, classrooms/teams, everyone's attendance |
| **Instructor** (staff) | Teacher | Trainer | Takes attendance for their own classrooms/teams |
| **Learner** | Student | Employee | Sees their own attendance and what they need to stay above 75% |

Every screenshot below is from the public demo, with fictional people. Try it yourself:
open the live site and press one of the **Try the demo** buttons (password `demo-pass-2026`).
The demo data is reset every night.

![Login page with one-click demo logins](screenshots/00-login.png)

---

## Admin: Dr. Neha Kapoor (`admin@college.example.com`)

The admin's menu has **Dashboard**, **People** and **Classrooms**.

**Dashboard**: the whole college's attendance at a glance:
- **Key numbers**: overall attendance, how many students are below 75%, head counts, and how
  many classes were held in the last 30 days.
- **Attendance by week**: the last 8 weeks against the 75% line. Hover over a bar (or tab to it)
  for the exact figure.
- **Below 75%**: each student once, with every class they're below in, lowest first. Each
  class links straight to its attendance.
- **Classrooms**: every classroom, lowest attendance first, with how many are below 75%.

![Admin dashboard with attendance stats](screenshots/01-admin-dashboard.png)

**People**: add someone (they get a login), change their role, and deactivate people who leave.
A deactivated person can't log in, but their attendance history is kept.
Parth Mistry below left mid-term, so he is deactivated and can be reactivated in one click.
Filter by role or by active/deactivated.

![Admin People page](screenshots/02-admin-people.png)

**Classrooms**: create, rename or delete classrooms and see how many members each has.

![Admin Classrooms page](screenshots/03-admin-classrooms.png)

Inside a classroom the admin adds or removes anyone in the organisation.

![Classroom members](screenshots/04-admin-class-members.png)

The admin can also see every classroom's attendance sessions.

![Classroom attendance as admin](screenshots/05-admin-class-attendance.png)

---

## Teacher / trainer (staff): Prof. Rahul Verma (`teacher@college.example.com`)

The teacher only sees **their own** classrooms. Other classrooms return "not found".

![Teacher dashboard](screenshots/06-teacher-dashboard.png)

**Sessions**: pick the date, type a topic (optional) and press **Start session**. Every past
class is listed with its counts. Teachers can change an open
session for 7 days; after that only an admin can. Only an admin can reopen a closed session.

![Teacher session list](screenshots/07-teacher-attendance.png)

**Marking**: one click per student: Present, Absent, Late (still counts as attended) or
Excused (medical leave: left out of the percentage). **Save** stores the whole class at once,
and **Close session** stops further changes.

![Marking attendance](screenshots/08-teacher-mark-attendance.png)

**Summary**: every student's percentage, lowest first, with the ones below 75% flagged, so the
teacher knows whom to talk to.

![Class summary](screenshots/07b-teacher-class-summary.png)

Teachers can also add students to their classroom by searching by name or email (Members tab).

---

## Student / employee (learner): Sneha Reddy (`student@college.example.com`)

The learner sees their attendance in each classroom. Below 75%, EduZen says exactly how many
classes in a row they must attend to get back above it.

![Student attendance with the below-75% warning](screenshots/09-student-my-attendance.png)

---

## The same app for a company: Demo Tech Solutions

The words change automatically: classrooms become **teams**, teachers become **trainers**,
students become **employees**.

| Admin: teams | Trainer: sessions | Employee: own attendance |
|---|---|---|
| ![Company admin teams](screenshots/10-company-admin-teams.png) | ![Trainer attendance](screenshots/11-trainer-attendance.png) | ![Employee attendance](screenshots/12-employee-my-attendance.png) |

---

## What's in the demo data

- **Demo College of Engineering:** 1 admin, 3 teachers, 24 students and 1 former student.
  - 3 Semester 5 classrooms: Database Systems (20 sessions), Operating Systems (16) and
    Computer Networks (12).
  - Every session has a real syllabus topic.
  - A few students are below 75%, as in a real class.
- **Demo Tech Solutions:** 1 admin, 2 trainers and 12 employees, in 2 teams:
  - Onboarding - Batch 12 (8 sessions)
  - Cloud Upskilling - AWS Basics (10 sessions)
- Marks are random but repeatable: the same person on the same day always gets the same mark.
  The latest session in each class stays open, so visitors can try marking.

# QuietSOS

> [!IMPORTANT]
> **PROTOTYPE ONLY.** Built for consenting volunteers, not a certified security product. Do not rely on it in a real emergency.

[![Watch the film](website/assets/video/poster.png)](website/assets/video/quietsos-film.mp4)

**Live website: https://quietsos.web.app** (prototype)

[Film](website/assets/video/quietsos-film.mp4) · [One-page PRD](docs/PRD.md) · [Walkthrough script](docs/WALKTHROUGH.md) · [Website source](website/) · Contact: samrudhgrao@gmail.com

**Face verification tells you *who* someone is. It cannot tell you whether they are being *forced*.**
QuietSOS is a local prototype that quietly flags possible coercion at an access point (think: a secure office door) for a **human to review**.

> Nothing here has been tested with real duress, and **no accuracy figures are claimed**. The numbers you get come from your own trials (see "Measuring it").

## How it works

```
Webcam -> YuNet finds faces -> the nearest face is "the user" -> SFace: who is it?
                                      |                               |
                         every other face is only                no match: "Not recognised"
                         counted and measured                          |
                                                                  match: a fixed 6-second window
                                     head turns/nods  -> secret signal?   (same length for everyone)
                                     second face close for > 3 s?
                                                  |
   User screen: always "Access granted" ----------+--> risk rules --> saved in the background
                                                                          |
                                         operator dashboard: alert, blurred clip, Confirm / False alarm
```

| Secret signal | Second person close | Risk | What happens |
|---|---|---|---|
| no | no | NORMAL | nothing is kept |
| no | yes | LOW | logged, **no alert**, no clip |
| yes | no | HIGH | alert + blurred clip for the operator |
| yes | yes | CRITICAL | alert + blurred clip for the operator |

**Why does a recognised person always get "Access granted"?** If the screen refused entry when it suspected duress, the person forcing them would notice. The user screen therefore shows the same words, takes the same time and makes no sound for every risk level. The only difference is on the operator's dashboard. Tests check this (`tests/test_silence.py`).

**Using the signal:** press *Verify*, look at the camera and stay still for the first second (this sets your "resting" head position), then do your secret sequence (3 or 4 moves from LEFT, RIGHT, UP, DOWN, never the same move twice in a row, returning to centre between moves) before the 6 seconds are over. LEFT/RIGHT are from the user's own point of view.

## Setup (Windows, Python 3.12)

```
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe scripts\download_models.py
.venv\Scripts\python.exe scripts\create_staff.py        # make an admin (run again for an operator)
.venv\Scripts\python.exe -m quietsos.main
```

Then open **http://127.0.0.1:8000/** (user screen) and **http://127.0.0.1:8000/staff** (staff login). The server only listens on this computer.

Run the automated tests: `.venv\Scripts\python.exe -m pytest`

## Who uses what

| Role | Where | Can do |
|---|---|---|
| Enrolled user | `/` | verify their face |
| Operator | `/staff` | review alerts and clips, Confirm or False alarm |
| Admin | `/staff` | everything an operator can, plus enrol and delete users, practice the signal, run test mode and see metrics |

## Privacy and safety design

- **No photos are stored.** Enrolment stores 15 sets of 128 numbers describing the face (an "embedding"), encrypted.
- **Consent** is recorded (time and wording version) before enrolment can start, and any user can be deleted with all their data (embeddings, events, clips, clip files).
- **Encryption:** embeddings, secret sequences and clips are encrypted (Fernet / AES). The key is kept in Windows Credential Manager (entry "QuietSOS"), not next to the data. **If that key is lost, the data cannot be recovered.**
- **Clips** are encrypted JPEG frames in one file (never a normal video file). In every saved frame **everything is blurred except the verified user's face**, so a bystander the detector missed is still hidden. If the user's face is not found in a frame, the whole frame is blurred. Clips are **deleted automatically after 24 hours** (checked at start-up and every 5 minutes; if the computer was off, at the next start).
- **Bystanders are never identified.** Only the nearest face goes to the recognition model; other faces are only counted and measured (size and distance).
- **No emotion detection. No automatic police calls.** A human decides.
- Staff passwords are stored as scrypt hashes; five wrong passwords lock that username for a minute; the session cookie is `SameSite=Strict`.

## Measuring it (test mode)

Admin > **Test mode**. Label each trial **normal** or **staged duress**, pick the lighting (bright / dim / backlit), run it, repeat. The page shows, from your own trials only:

- **Detection rate:** duress trials that gave HIGH or CRITICAL
- **False alerts per 100 normal trials** (LOW is not an alert)
- **Missed cases:** duress trials with no alert
- **Average alert delay:** from finishing the signal to the alert being saved (includes the rest of the 6-second window)

with a 95% range and trial counts, overall and per lighting. Trials where the person was not recognised are counted separately and left out of the rates. Export everything as CSV. With few trials the ranges are very wide; aim for at least 30 normal and 30 duress trials per lighting condition.

### Your results

*(Empty on purpose. Paste your own numbers and the number of trials here after you have run them.)*

## Limitations (please read)

- **Photo and video spoofing:** there is **no liveness / anti-spoofing check**. A printed photo or a video of an enrolled person can pass face verification. (Head-movement checking is not a substitute: a video of someone doing the signal could also trigger it.)
- **Head pose is approximate.** MediaPipe Face Landmarker was the intended tracker, but **Windows Application Control blocked MediaPipe's library on the development PC**, so head turns and nods are computed from YuNet's five face points (eyes, nose, mouth corners). This is coarser. The thresholds in `quietsos/config.py` (`YAW_ON`, `PITCH_ON`, ...) are starting values; use **Admin > Practice** (it shows live numbers) to tune them. The tracker sits behind one small interface (`quietsos/vision/head_pose.py`), so MediaPipe can be swapped in where it is allowed. `requirements-optional.txt` lists it.
- **The secret signal is only secret if nobody knows about it.** An informed attacker may watch for head movements. The sequence is visible on the admin screen while it is being chosen.
- **Not every duress is visible.** Someone off camera, or a threat with no second person in view, produces no second-person flag. A second person nearby is often innocent, which is why that alone is only LOW.
- **The second person must be close for over 3 s *inside* the 6-second window.** Someone who arrives late is missed.
- **Accuracy varies** with lighting, glasses, camera angle, and between people. Face matching uses OpenCV's published SFace threshold (0.363); it is not tuned for your users and a small volunteer test does not show fairness or real-world safety.
- **Single camera, single user at a time**, nearest face only.
- Anyone who can use your unlocked Windows account can reach the encryption key.
- Biometric data is legally sensitive in many places. Get legal advice before using this with anyone other than consenting volunteers.
- Trial rows keep labels and outcomes after a user is deleted (with the user link removed), so your metrics stay valid.

## Folder structure

```
quietsos/
  config.py            every setting in one place
  camera.py pipeline.py   webcam thread; the Engine that runs enrolment, verification, trials
  vision/              detector (YuNet), recogniser (SFace), head_pose, blur
  logic/               signal, second_person, risk, matching, metrics   (pure maths, no camera)
  storage/             db (SQLite), crypto, clips, retention
  web/                 FastAPI app, routes, templates, static files
scripts/               download_models.py, create_staff.py, check_camera.py
tests/                 automated tests (fake camera and faces; they do not measure accuracy)
docs/                  PRD.md, WALKTHROUGH.md, NARRATION.md
website/               static project website and the demo film (see website/README.md)
marketing/             scripts that draw the film and illustrations and take the screenshots
```

`logic/` takes plain numbers and times, so the important rules can be unit-tested without a webcam.

## Tech

Python 3.12, OpenCV (YuNet detection, SFace recognition), FastAPI, SQLite, plain HTML/CSS/JavaScript. No paid services, no internet needed after the models are downloaded.

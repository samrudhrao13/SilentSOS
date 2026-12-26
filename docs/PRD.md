# SilentSOS: Product Requirements (one page)

**Status:** prototype for consenting volunteers. **Setting:** a secure office door with a webcam and a security desk.

## Problem
Face verification proves *who* is at the door, not whether they are there *freely*. A person forced to open a door by someone standing next to them passes verification like anyone else, and security staff never find out.

## Users
| User | Need |
|---|---|
| Enrolled employee | Get through the door normally, and be able to call for help without anyone noticing |
| Security operator | See a small number of meaningful alerts, review a clip, decide quickly |
| Admin | Enrol and delete people with consent; check how well the system works |

## Idea
The employee chooses a secret head-movement sequence at enrolment. If they are being forced, they perform it while verifying. The door still opens, so the person forcing them notices nothing, but the operator gets a flagged, privacy-protected clip. A second person standing close for more than 3 seconds adds weight.

## Goals
1. Verify the person nearest the camera against enrolled users.
2. Detect the secret sequence in a 6-second window; detect a second person close for over 3 seconds.
3. Rate risk with four fixed rules (NORMAL / LOW / HIGH / CRITICAL) and alert a human only for HIGH and CRITICAL.
4. Look and sound identical to the user at every risk level.
5. Let an operator review alerts (time, user, risk, reasons, short clip) and mark Confirm or False alarm.
6. Let an admin measure detection rate, false alerts per 100 normal trials, missed cases and alert delay, per lighting condition.

## Non-goals
Calling police automatically. Emotion or intent detection. Identifying bystanders. Liveness/anti-spoofing (known gap). Multi-camera or multi-door. Any claim of certification.

## Requirements
| Area | Requirement |
|---|---|
| Consent | Consent recorded (time, wording version) before enrolment; user and all their data deletable on request |
| Privacy | No photos stored; embeddings, sequences and clips encrypted; all faces except the verified user blurred in clips; clips auto-deleted after 24 h; bystanders never identified |
| Silence | Same screen text, timing and (no) sound for every risk level; saving never delays the answer; errors never grant or reveal anything different |
| Safety | A recognised user is never locked out because of a suspected duress; a human makes every decision |
| Access control | Dashboard behind a password; operators cannot enrol or delete; failed logins are rate-limited |
| Local | Runs on a laptop with a webcam, no paid services, listens on the local machine only |

## Success measures
Measured by the admin test mode on volunteer trials (**no results exist yet; targets below are proposals to be agreed, not achievements**):
- Detection rate on staged duress trials, per lighting condition
- False alerts per 100 normal trials (an alert fatigues operators; this needs to be low)
- Missed cases and average alert delay
- Report every figure with trial counts and a 95% range; at least 30 normal and 30 duress trials per condition before drawing conclusions

## Risks and open questions
- **Spoofing:** a photo or video can pass verification. Needs liveness checking before any real use.
- **Coercer awareness:** if the signal becomes known, it stops being secret. Plan for changing sequences.
- **False alerts:** ordinary head movement may resemble a sequence; tune on real data.
- **Fairness:** recognition accuracy differs between people and conditions; test on a diverse group.
- **Legal:** biometric processing rules vary by country; review before any pilot beyond volunteers.
- **Pilot path:** consenting volunteers, then a supervised trial with a security team, then a review of liveness, fairness and legal findings.

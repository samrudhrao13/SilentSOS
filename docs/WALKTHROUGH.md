# QuietSOS: 3-minute walkthrough script

Use two people: a **volunteer** (who has consented) and a **helper**. Two browser windows: user screen (`/`) and staff (`/staff`). Do a dry run first.

## Before
Start the app, log in as admin, enrol the volunteer (consent box, secret sequence of 3 moves, 15 samples). Use **Practice** once so they know the movement.

## The story (about 3 minutes)
1. **The problem (20 s).** "Face ID proves who you are, not that you are free to say no. If someone stands behind me and forces me to open the door, normal verification can't tell."
2. **Normal entry (30 s).** Volunteer presses Verify and just looks at the camera. After ~6 s: "Access granted". Dashboard: nothing. Say what happened: *NORMAL, nothing kept*.
3. **Duress entry (60 s).** Helper stands close behind. Volunteer presses Verify, holds still for a second, then does the secret moves. Screen: the **same** "Access granted". Switch to the operator dashboard: a CRITICAL alert, reasons listed, a clip where everyone but the user's face is blurred. Click **Confirm**.
4. **Privacy (30 s).** Show the blurred clip. Say: no photos stored, clips encrypted and deleted after 24 h, bystanders never identified, no emotion detection, no automatic police calls, the human decides. Delete the volunteer in **Users** to show data deletion.
5. **Measuring (30 s).** Open **Test mode**. Show labelled trials, the metrics page, and say only numbers from real trials are ever shown (empty page says "No data yet").
6. **Honest limits (20 s).** A photo or video can fool face matching (no liveness check yet). Head pose is approximate. Needs real trials, fairness testing and legal review.

## Questions you should be ready for
- **Why grant access when you suspect duress?** Refusing would warn the attacker. The product's value is *silent* escalation to a human.
- **What stops a photo of me opening the door?** Nothing yet. It is the biggest known gap; liveness detection is the next step.
- **How do you know it works?** I don't claim it does until I have run labelled trials. Here is how the test mode measures detection rate, false alerts per 100, missed cases and delay, with 95% ranges.
- **Why blur everything except the user, not just other faces?** A face the detector misses would otherwise stay visible; this design fails safe.
- **Why not MediaPipe?** It was the plan, but Windows Application Control blocked its library on my PC, so I measure head turns from YuNet's five landmarks behind a small interface that MediaPipe could replace.
- **What would you do next?** Liveness checking, a diverse volunteer study, per-user sequence changes, a proper alert queue, legal review.

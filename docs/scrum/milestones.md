# Milestones

The project has three milestones. Every issue belongs to one, except the three descoped ones.

| Milestone | Goal | Status |
|---|---|---|
| [Foundation](https://github.com/wekalop/Nu-UniMind/milestone/1?closed=1) | Everyone can build on the same base | Done |
| [Core flow](https://github.com/wekalop/Nu-UniMind/milestone/2?closed=1) | A student can go from registering to a sourced answer | Done |
| [Polish and release](https://github.com/wekalop/Nu-UniMind/milestone/3) | The full product is tested, documented and live | In progress |

The team tracked its work in Jira first. The issues were copied to GitHub and sorted into
milestones on 22 and 23 December 2026, so their GitHub dates are not the dates the work was done.
The commits and pull requests show those.

## 1. Foundation

- Project setup, Docker Compose, CI and the API contract
- Login, tokens and the own-record rule
- Database schema, migrations and seed data
- Registration API, email sender and verification codes
- Bylaws and procedure guides collected, tagged and loaded into the Vector DB

## 2. Core flow

- Registration and onboarding screens, catalog and record endpoints
- Academic and Docs modes, using the student's own record
- Streaming answers with source cards
- Conversations saved, listed and reopened

## 3. Polish and release

Done:

- Home dashboard, My Academics, University Procedures, transcript upload and password reset
- Graduation audit, structured answers and suggested follow-ups
- Requirements, diagrams and deployment guide
- Live deployment with HTTPS and automatic updates from `main`

Still open: see the
[open issues](https://github.com/wekalop/Nu-UniMind/issues?q=is%3Aissue+is%3Aopen+milestone%3A%22Polish+and+release%22).

## Descoped

| Issue | What | Why it matters |
|---|---|---|
| [133](https://github.com/wekalop/Nu-UniMind/issues/133) (KAN-22) | Hardening, including general rate limiting | Admin sign-in attempts are not limited, so the password must be long |
| [162](https://github.com/wekalop/Nu-UniMind/issues/162) (KAN-55) | Editing the record after onboarding | There is no page for changing courses later |
| [167](https://github.com/wekalop/Nu-UniMind/issues/167) (KAN-61) | Automatic mode | Students choose the assistant themselves |

Answer feedback (KAN-60) was also descoped. It has no GitHub issue.

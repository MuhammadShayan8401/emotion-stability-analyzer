# Selling Poise as a SaaS

Niche: **interview and public-speaking practice** (individuals first, coaches and career centres second).
Everything below is a plan to test, not a guarantee. Prices are placeholders.

## 1. Who pays, and why
| Segment | Pain | Willingness to pay | Sales motion |
|---|---|---|---|
| Job seekers (students, career changers) | Nobody to rehearse with; fear of the interview | Low but urgent: pay for 1-3 months, then leave | Self-serve, SEO, social |
| Coaches and trainers | Hard to show clients objective feedback | Medium, recurring | Direct outreach, demos |
| Bootcamps, universities, career centres | Many learners, few advisors | Highest, annual contracts | Pilot, then per-seat invoice |

Start with job seekers for fast feedback, then use their reviews to sell to coaches and schools.
Do NOT sell to employers for screening candidates: it is prohibited in your Terms, is risky legally (EU AI Act restricts emotion recognition in workplaces and education) and would destroy trust.

## 2. Pricing (to test)
- Free: 15 camera min/day, reports. This is your acquisition engine.
- Pro $9/mo (or ~$69/yr): long sessions, trends, custom prompts, PDF export.
- Coach $29/mo: up to 10 learners, shared prompt sets, learner-controlled sharing.
- Schools: per-seat annual (e.g. $3-6/learner/yr), after a free pilot.
Interview-prep is seasonal and short-lived, so offer a 30-day pass ($12) next to the monthly plan.

## 3. Launch checklist (in order)
1. Validate: show the landing page + waitlist to 30 people (r/jobs, LinkedIn, university groups). Goal: 100 waitlist emails.
2. Fix the basics not yet built: password reset, email verification, billing (Stripe or Lemon Squeezy / Paddle as merchant of record, which handles tax), error monitoring.
3. Legal: lawyer-reviewed Terms and Privacy, company registration, business address, data-processing terms for schools.
4. Accuracy: follow the release checklist in the README (`scripts/evaluate_models.py`, `scripts/fit_calibration.py`) on your own data. Replace the RAF-DB-trained expression weights (non-commercial risk) with a model you can legally use commercially, or train one on commercially licensed data.
5. Private beta with 20 users; interview them; watch where they drop off.
6. Public launch (Product Hunt, LinkedIn, university career centres).

## 4. Acquisition channels
- SEO pages: "common interview questions", "how to stop looking nervous on camera", "mock interview practice online".
- Short demo videos (screen recording of a report) on LinkedIn, TikTok, YouTube Shorts.
- Partnerships: bootcamps, student societies, career centres, coaches (offer a free Coach plan for referrals).
- Referral: one extra free week for each friend who completes a session.

## 5. Metrics
Activation (finish first session within 24h), week-2 retention, sessions per user, free-to-paid conversion (aim 2-5%), churn, cost per camera-minute (CPU server cost), waitlist-to-signup rate.

## 6. Costs to watch
Camera analysis is CPU time. Free tier limits and the per-user quota protect margin. Start on one small VPS; scale by adding workers. Check each host's current free limits.

## 7. Trust is the product
Keep the honest claims: expression, not confidence or ability. Consent first, video never stored, one-click delete. This is also your marketing edge against vague "AI interview coaches".

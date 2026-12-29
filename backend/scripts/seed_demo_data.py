"""Seed realistic demo data for the SDC Vibe Coding & Vibe Analysis Bootcamp platform."""
from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.ml.pipeline import run_ml_pipeline
from app.models.entities import AdminUser, Answer, Question, Response, Survey
from app.services.templates import DEFAULT_SDC_TEMPLATE_QUESTIONS

POS_COMMENTS_CODING = [
    "The live vibe coding demos were incredible! Seeing an app go from idea to working prototype in 30 minutes really clicked.",
    "Loved the cursor workflows and prompt engineering tips. I built my first interactive dashboard during the lab.",
    "Instructors explained complex coding concepts clearly and answered every Q&A question with patience.",
    "The hands-on capstone project gave me real confidence to use AI-assisted coding at work tomorrow.",
    "Great energy and practical examples throughout. Peer collaboration made debugging fun and fast.",
    "Best bootcamp session I've attended this year—clear, modern, and directly actionable.",
    "The starter template and prompt patterns saved me hours. Fantastic live coding walkthrough.",
    "شرح ممتاز وتطبيق عملي رائع! أحببت الجزء الخاص ببناء المواقع بسرعة.",
]

POS_COMMENTS_ANALYSIS = [
    "The Vibe Analysis data exploration lab was super insightful and immediately useful for my reporting workflow.",
    "Loved turning messy CSV data into clean charts and executive takeaways so quickly.",
    "Instructor clarity was top-notch. The visual storytelling examples made everything click.",
    "Great balance between statistics intuition and practical AI-assisted analysis.",
    "Mentor Q&A support during the cohort lab helped me validate my segmentation approach.",
    "Really appreciated the real-world dataset and how we compared baseline vs. ML models.",
    "Clear explanations of evaluation metrics beyond accuracy—loved the slice analysis demo.",
    "محتوى مفيد جدا والمدرب رائع وواضح في شرح تحليل البيانات.",
]

IMP_SETUP_PAIN = [
    "Environment setup took too long on Day 1. Several participants hit API key issues and dependency errors.",
    "Please share the installation guide and starter repo a day earlier; my local Python env kept failing during the first lab.",
    "Tool setup was frustrating and wasted time before we even started coding. A pre-bootcamp checklist would help a lot.",
    "API key configuration and Docker setup didn't work smoothly for Windows users. Needs a fallback browser sandbox.",
    "Some people fell behind because of broken package installs and missing repo access at the start.",
    "مشكلة في التثبيت وإعداد البيئة في بداية اليوم الأول، نحتاج دليل إعداد مسبق.",
]

IMP_PACING = [
    "The pacing was too fast during the second half of the live demo—hard to follow along and type simultaneously.",
    "Great material, though a bit rushed near the capstone. Adding 10-minute breaks and checkpoints would help us catch up.",
    "I felt overwhelmed during the rapid prompt-chaining demo. A slower pace or copy-paste checkpoint sheet would be great.",
    "Sometimes we moved too quick between concepts; couldn't keep up with the notebook cells while taking notes.",
    "Session felt slightly long without enough breaks. Please add timestamps to the recordings.",
    "الوتيرة كانت سريعة جدا في الجزء الثاني، أتمنى إضافة استراحة قصيرة ومراجعة.",
]

IMP_DEPTH_LABS = [
    "Would love more hands-on lab time and slightly fewer slides so we can practice independently.",
    "Adding optional advanced bonus exercises would help experienced participants go deeper.",
    "Please include more real-world debugging examples when the AI generates buggy code or hallucinated queries.",
    "Needs more structured mentor triage during breakout labs so blockers get resolved faster.",
    "Give us 15 more minutes on the capstone exercise—we ran out of time just as things got exciting.",
    "Would appreciate a curated cheat sheet of prompts and evaluation checklists after the cohort.",
]

IMP_MINOR_POLITE = [
    "Everything was strong overall! Maybe just upload the annotated slides a bit sooner.",
    "Loved the bootcamp. Minor suggestion: share the recording chapters on Slack after each session.",
    "Nothing major to complain about—maybe slightly longer Q&A office hours next cohort.",
    "",
    "",
]

MISMATCH_COMMENTS = [
    "Great instructors overall, but the API key setup kept failing and wasted time; it was really frustrating and rushed.",
    "Awesome community, though the lab pacing was too fast and hard to follow—we ran out of time and felt behind.",
    "Really enjoyed the demos, however the broken starter repo and missing installation steps didn't work on my laptop.",
]

HIGHLIGHT_OPTIONS = [
    "Live Vibe Coding Demos",
    "Data Analysis & Insights Labs",
    "Prompt Engineering Tips",
    "Mentor Q&A Support",
    "Real-World Capstone Project",
    "Peer Collaboration",
]


def _clamp_rating(val: float) -> float:
    return float(max(1, min(5, round(val))))


def _build_survey(
    db: Session,
    creator_id: str,
    title: str,
    slug: str,
    description: str,
    track: str,
    cohort: str,
    status: str,
) -> tuple[Survey, dict[str, Question]]:
    survey = Survey(
        created_by=creator_id,
        title=title,
        slug=slug,
        description=description,
        welcome_message="Welcome! This quick 2-minute anonymous survey helps SDC instructors make each bootcamp cohort even better.",
        thank_you_message="Thank you for your feedback! Your response has been recorded and analyzed to improve future cohorts.",
        track=track,
        cohort=cohort,
        status=status,
        is_anonymous=True,
        prevent_duplicates=True,
    )
    db.add(survey)
    db.flush()

    q_by_cat: dict[str, Question] = {}
    for qd in DEFAULT_SDC_TEMPLATE_QUESTIONS:
        q = Question(
            survey_id=survey.id,
            type=qd["type"],
            category=qd["category"],
            prompt=qd["prompt"],
            helper_text=qd["helper_text"],
            options=qd["options"],
            required=qd["required"],
            sort_order=qd["sort_order"],
            is_archived=False,
        )
        db.add(q)
        db.flush()
        q_by_cat[q.category] = q
    return survey, q_by_cat


def _add_synthetic_responses(
    db: Session,
    survey: Survey,
    q_by_cat: dict[str, Question],
    count: int,
    rng: random.Random,
    start_days_ago: int,
    span_days: int,
    session_labels: list[str],
    recent_dip: bool = False,
):
    now = datetime.now(timezone.utc)
    for i in range(count):
        progress = i / max(1, count - 1)
        day_offset = start_days_ago - (progress * span_days)
        submitted_at = now - timedelta(
            days=day_offset,
            hours=rng.randint(0, 12),
            minutes=rng.randint(0, 59),
        )

        # Track distribution
        roll = rng.random()
        if survey.track in ("Vibe Coding", "Vibe Analysis"):
            track_selected = survey.track
        elif roll < 0.44:
            track_selected = "Vibe Coding"
        elif roll < 0.82:
            track_selected = "Vibe Analysis"
        else:
            track_selected = "Both"

        sess = rng.choice(session_labels)
        if recent_dip and progress > 0.78:
            sess = session_labels[-1]

        # Base latent quality
        instructor = _clamp_rating(rng.gauss(4.45, 0.55))
        labs = _clamp_rating(rng.gauss(4.15, 0.7))
        content = _clamp_rating(rng.gauss(4.05, 0.65))

        # Intentional realistic pain points for ML advisor discovery:
        # 1) Vibe Coding has Tools & Setup friction
        if track_selected == "Vibe Coding":
            tools = _clamp_rating(rng.gauss(2.75, 0.85))
            pacing = _clamp_rating(rng.gauss(3.55, 0.75))
        elif track_selected == "Vibe Analysis":
            # 2) Vibe Analysis is slightly fast-paced
            tools = _clamp_rating(rng.gauss(3.95, 0.65))
            pacing = _clamp_rating(rng.gauss(3.10, 0.8))
        else:
            tools = _clamp_rating(rng.gauss(3.45, 0.75))
            pacing = _clamp_rating(rng.gauss(3.5, 0.75))

        # Recent dip in last batch to trigger anomaly detection
        if recent_dip and progress > 0.82:
            tools = _clamp_rating(tools - 0.9)
            pacing = _clamp_rating(pacing - 0.6)
            labs = _clamp_rating(labs - 0.5)

        weighted_avg = (
            0.22 * instructor
            + 0.24 * labs
            + 0.20 * tools
            + 0.18 * pacing
            + 0.16 * content
            + rng.gauss(0, 0.25)
        )
        overall = _clamp_rating(weighted_avg)

        nps_base = round(max(0, min(10, (overall - 1.0) * 2.3 + rng.gauss(0.6, 1.1))))
        if track_selected == "Vibe Coding" and tools <= 2:
            nps_base = max(0, min(7, nps_base - 2))

        # Intentional rating-sentiment mismatches (~8% of high ratings)
        is_mismatch = overall >= 4 and rng.random() < 0.09
        if is_mismatch:
            pos_txt = rng.choice(POS_COMMENTS_CODING if track_selected != "Vibe Analysis" else POS_COMMENTS_ANALYSIS)
            imp_txt = rng.choice(MISMATCH_COMMENTS)
        else:
            pos_txt = (
                ""
                if rng.random() < 0.1
                else rng.choice(POS_COMMENTS_CODING if track_selected != "Vibe Analysis" else POS_COMMENTS_ANALYSIS)
            )
            if tools <= 3 and rng.random() < 0.8:
                imp_txt = rng.choice(IMP_SETUP_PAIN)
            elif pacing <= 3 and rng.random() < 0.8:
                imp_txt = rng.choice(IMP_PACING)
            elif overall <= 3.5 or rng.random() < 0.48:
                imp_txt = rng.choice(IMP_DEPTH_LABS)
            else:
                imp_txt = rng.choice(IMP_MINOR_POLITE)

        # Pick 1-3 highlights
        n_hl = rng.randint(1, 3)
        chosen_hl = rng.sample(HIGHLIGHT_OPTIONS, k=n_hl)
        if track_selected == "Vibe Coding" and "Live Vibe Coding Demos" not in chosen_hl and rng.random() < 0.65:
            chosen_hl[0] = "Live Vibe Coding Demos"
        elif track_selected == "Vibe Analysis" and "Data Analysis & Insights Labs" not in chosen_hl and rng.random() < 0.65:
            chosen_hl[0] = "Data Analysis & Insights Labs"

        confident = 1.0 if (overall >= 4 or (overall == 3 and rng.random() < 0.55)) else 0.0

        resp = Response(
            survey_id=survey.id,
            track_selected=track_selected,
            session_label=sess,
            submission_token=f"seed-{survey.slug}-{i}",
            submitted_at=submitted_at,
        )
        db.add(resp)
        db.flush()

        # Occasional partial submission (missing one rating) to exercise missingness audit
        skip_content = rng.random() < 0.06
        skip_nps = rng.random() < 0.04

        answers = [
            Answer(response_id=resp.id, question_id=q_by_cat["Track"].id, text_value=track_selected),
            Answer(response_id=resp.id, question_id=q_by_cat["Overall"].id, numeric_value=overall),
            Answer(response_id=resp.id, question_id=q_by_cat["Instructor Clarity"].id, numeric_value=instructor),
            Answer(response_id=resp.id, question_id=q_by_cat["Hands-on Labs"].id, numeric_value=labs),
            Answer(response_id=resp.id, question_id=q_by_cat["Pacing"].id, numeric_value=pacing),
            Answer(response_id=resp.id, question_id=q_by_cat["Tools & Setup"].id, numeric_value=tools),
            Answer(response_id=resp.id, question_id=q_by_cat["Highlights"].id, json_value=chosen_hl),
            Answer(response_id=resp.id, question_id=q_by_cat["Readiness"].id, numeric_value=confident),
        ]
        if not skip_content:
            answers.append(Answer(response_id=resp.id, question_id=q_by_cat["Content Depth"].id, numeric_value=content))
        if not skip_nps:
            answers.append(Answer(response_id=resp.id, question_id=q_by_cat["NPS"].id, numeric_value=float(nps_base)))
        if pos_txt:
            answers.append(Answer(response_id=resp.id, question_id=q_by_cat["Qualitative Positive"].id, text_value=pos_txt))
        if imp_txt:
            answers.append(Answer(response_id=resp.id, question_id=q_by_cat["Qualitative Improvement"].id, text_value=imp_txt))

        db.add_all(answers)


def seed_database(db: Session, quiet: bool = False) -> None:
    rng = random.Random(42)

    # Create default accounts if absent
    admin = db.query(AdminUser).filter(AdminUser.email == "admin@sdcvibe.com").first()
    if not admin:
        admin = AdminUser(
            email="admin@sdcvibe.com",
            name="SDC Lead Organizer",
            password_hash=hash_password("admin123"),
            role="admin",
        )
        db.add(admin)

    viewer = db.query(AdminUser).filter(AdminUser.email == "mentor@sdcvibe.com").first()
    if not viewer:
        viewer = AdminUser(
            email="mentor@sdcvibe.com",
            name="SDC Track Mentor",
            password_hash=hash_password("mentor123"),
            role="viewer",
        )
        db.add(viewer)
    db.flush()

    if db.query(Survey.id).first() is not None:
        if not quiet:
            print("Database already contains surveys. Skipping demo survey seed.")
        return

    # Survey 1: Active main bootcamp feedback
    s1, q1 = _build_survey(
        db,
        admin.id,
        title="SDC Vibe Bootcamp — Cohort 3 Main Feedback",
        slug="sdc-vibe-cohort-3",
        description="End-of-week feedback covering both Vibe Coding and Vibe Analysis tracks, labs, pacing, and tools.",
        track="Both",
        cohort="Cohort 3",
        status="active",
    )
    _add_synthetic_responses(
        db,
        s1,
        q1,
        count=76,
        rng=rng,
        start_days_ago=18,
        span_days=17,
        session_labels=["Day 1 - Kickoff", "Day 2 - Core Labs", "Day 3 - Capstone"],
        recent_dip=True,
    )

    # Survey 2: Closed previous cohort (for multi-cohort comparison)
    s2, q2 = _build_survey(
        db,
        admin.id,
        title="SDC Vibe Bootcamp — Cohort 2 Wrap-Up",
        slug="sdc-vibe-cohort-2",
        description="Historical feedback from Cohort 2 participants used to track improvements over time.",
        track="Both",
        cohort="Cohort 2",
        status="closed",
    )
    _add_synthetic_responses(
        db,
        s2,
        q2,
        count=42,
        rng=rng,
        start_days_ago=46,
        span_days=14,
        session_labels=["Cohort 2 - Week 1", "Cohort 2 - Week 2"],
        recent_dip=False,
    )

    # Survey 3: Active Vibe Coding quick pulse check (small sample -> cold-start demo)
    s3, q3 = _build_survey(
        db,
        admin.id,
        title="Vibe Coding Day 1 Setup Pulse Check",
        slug="vibe-coding-pulse",
        description="Short mid-session check-in focused on environment setup and first demo pace.",
        track="Vibe Coding",
        cohort="Cohort 3 - Day 1",
        status="active",
    )
    _add_synthetic_responses(
        db,
        s3,
        q3,
        count=14,
        rng=rng,
        start_days_ago=5,
        span_days=4,
        session_labels=["Day 1 - Setup Lab"],
        recent_dip=False,
    )

    # Survey 4: Draft upcoming cohort survey
    _build_survey(
        db,
        admin.id,
        title="SDC Vibe Bootcamp — Cohort 4 Pre-Launch Draft",
        slug="sdc-vibe-cohort-4-draft",
        description="Upcoming cohort survey draft ready to customize and publish.",
        track="Both",
        cohort="Cohort 4",
        status="draft",
    )

    db.commit()

    # Run ML pipeline globally and for main active survey
    run_ml_pipeline(db, survey_id=None)
    run_ml_pipeline(db, survey_id=s1.id)
    run_ml_pipeline(db, survey_id=s3.id)

    if not quiet:
        total_r = db.query(Response.id).count()
        print(f"Seeded 2 accounts, 4 surveys, {total_r} responses, and initial ML runs.")
        print("Admin login:  admin@sdcvibe.com / admin123")
        print("Mentor login: mentor@sdcvibe.com / mentor123")


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, quiet=False)
    finally:
        db.close()


if __name__ == "__main__":
    main()

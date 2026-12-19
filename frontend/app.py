"""Streamlit frontend for the Job Hunting Multi-Agent AI System.

Provides a clean, beginner-friendly dashboard where users can upload a
PDF/DOCX resume, enter their preferred role and location, and view parsed
resume details, ranked job matches, and personalized learning roadmaps.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import streamlit as st

# Ensure the repository root is importable when launched via `streamlit run frontend/app.py`.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.agent import PipelineResult, RankedJobItem, run_job_hunting_pipeline  # noqa: E402
from shared.schemas import ResumeData, SkillGapResult  # noqa: E402


def _render_resume_overview(resume: ResumeData) -> None:
    """Render parsed candidate resume details."""
    st.subheader("A. Resume Overview")

    col1, col2, col3 = st.columns(3)
    col1.metric("Candidate", resume.name or "Not specified")
    col2.metric("Experience Level", resume.experience_level or "Not specified")
    years_label = (
        f"{resume.experience_years:g} yrs"
        if resume.experience_years is not None
        else "Not specified"
    )
    col3.metric("Experience Years", years_label)

    if resume.skills:
        st.markdown("**Extracted Skills:** " + ", ".join(f"`{s}`" for s in resume.skills))
    else:
        st.info("No technical skills were explicitly extracted from the resume.")

    with st.expander("Education, Projects, Work Experience & Certifications", expanded=False):
        if resume.education:
            st.markdown("**Education**")
            for edu in resume.education:
                parts = [p for p in (edu.degree, edu.field_of_study, edu.institution) if p]
                years = " - ".join(y for y in (edu.start_year, edu.end_year) if y)
                line = " | ".join(parts) if parts else "Education entry"
                st.write(f"- {line}" + (f" ({years})" if years else ""))
        else:
            st.write("**Education:** Not specified")

        if resume.work_experience:
            st.markdown("**Work Experience**")
            for exp in resume.work_experience:
                header = " — ".join(p for p in (exp.role, exp.company) if p) or "Role"
                st.write(f"- {header}" + (f" ({exp.duration})" if exp.duration else ""))
                for resp in exp.responsibilities[:3]:
                    st.write(f"  - {resp}")

        if resume.projects:
            st.markdown("**Projects**")
            for proj in resume.projects:
                techs = f" [{', '.join(proj.technologies)}]" if proj.technologies else ""
                desc = f": {proj.description}" if proj.description else ""
                st.write(f"- **{proj.name}**{techs}{desc}")

        if resume.certifications:
            st.markdown("**Certifications:** " + ", ".join(resume.certifications))


def _render_skill_gap(skill_gap: SkillGapResult) -> None:
    """Render prioritized missing skills, roadmap steps, and resources."""
    st.markdown("#### Skill-Gap Analysis & Learning Roadmap")

    if skill_gap.missing_skills:
        st.markdown(
            "**Missing / Unverified Skills (Priority Order):** "
            + ", ".join(f"`{s}`" for s in skill_gap.missing_skills)
        )
    else:
        st.success("All listed required skills for this role appear on your resume.")

    for rec in skill_gap.recommendations:
        st.write(f"- {rec}")

    if skill_gap.roadmap:
        st.markdown("**Personalized Learning Roadmap**")
        for step in skill_gap.roadmap:
            with st.container(border=True):
                st.markdown(f"**{step.phase}**")
                if step.focus_skills:
                    st.caption("Focus: " + ", ".join(step.focus_skills))
                for item in step.action_items:
                    st.write(f"- {item}")
                if step.suggested_project:
                    st.info(f"Suggested Mini-Project: {step.suggested_project}")

    if skill_gap.learning_resources:
        st.markdown("**Learning Resources**")
        for res in skill_gap.learning_resources:
            if res.url:
                st.markdown(f"- **{res.skill}**: [{res.title}]({res.url})")
            else:
                st.markdown(f"- **{res.skill}**: {res.title}")


def _render_job_card(rank: int, item: RankedJobItem) -> None:
    """Render an expandable job recommendation card with match details."""
    job = item.job
    match = item.match_result
    score_int = max(0, min(100, int(round(match.match_score))))

    card_title = f"#{rank} — {job.title} at {job.company} ({match.match_score:.1f}% Match)"
    with st.expander(card_title, expanded=(rank == 1)):
        st.progress(score_int, text=f"Match Score: {match.match_score:.1f}%")

        meta_cols = st.columns(4)
        meta_cols[0].write(f"**Company:** {job.company}")
        meta_cols[1].write(f"**Location:** {job.location or 'Not specified'}")
        meta_cols[2].write(f"**Salary:** {job.salary or 'Not specified'}")
        meta_cols[3].write(f"**Posted:** {job.posted_date or 'Not specified'}")

        if job.experience_requirements:
            st.caption(f"Experience requirement: {job.experience_requirements}")

        if job.apply_url:
            st.link_button("Apply on Employer Site", job.apply_url)

        skill_col1, skill_col2 = st.columns(2)
        with skill_col1:
            st.markdown("**Matching Skills**")
            if match.matching_skills:
                st.write(", ".join(f"`{s}`" for s in match.matching_skills))
            else:
                st.write("None matched")
        with skill_col2:
            st.markdown("**Missing / Unlisted Skills**")
            if match.missing_skills:
                st.write(", ".join(f"`{s}`" for s in match.missing_skills))
            else:
                st.write("None")

        if match.strengths:
            st.markdown("**Strengths**")
            for strength in match.strengths:
                st.write(f"- {strength}")

        if match.reasons:
            st.markdown("**Score Breakdown & Reasons**")
            for reason in match.reasons:
                st.write(f"- {reason}")

        with st.expander("Full Job Description", expanded=False):
            st.write(job.description)

        if item.skill_gap is not None:
            st.divider()
            _render_skill_gap(item.skill_gap)


def main() -> None:
    """Run the Streamlit Job Hunting Multi-Agent AI dashboard."""
    st.set_page_config(
        page_title="Job Hunting Multi-Agent AI",
        page_icon="💼",
        layout="wide",
    )

    st.title("Job Hunting Multi-Agent AI System")
    st.caption(
        "Upload your resume (PDF or DOCX), search real job openings, view transparent "
        "match percentages, and get a personalized learning roadmap."
    )

    with st.sidebar:
        st.header("Search Preferences")
        uploaded_file = st.file_uploader(
            "Upload Resume (PDF or DOCX)",
            type=["pdf", "docx"],
            help="Your resume is processed temporarily and never stored permanently.",
        )
        preferred_role = st.text_input(
            "Preferred Job Role",
            placeholder="e.g., Python Backend Developer",
        )
        preferred_location = st.text_input(
            "Preferred Location (optional)",
            placeholder="e.g., Bengaluru or Remote",
        )
        top_n = st.slider(
            "Number of Job Results",
            min_value=1,
            max_value=20,
            value=10,
        )
        use_llm = st.checkbox(
            "Use Gemini AI Explanations",
            value=True,
            help="Disable to run deterministic Python scoring & roadmap generation only.",
        )
        search_clicked = st.button(
            "Search & Match Jobs",
            type="primary",
            use_container_width=True,
        )

    if search_clicked:
        if uploaded_file is None:
            st.error("Please upload a PDF or DOCX resume before searching.")
        elif not preferred_role.strip():
            st.error("Please enter a preferred job role.")
        else:
            suffix = Path(uploaded_file.name).suffix or ".pdf"
            tmp_path: str | None = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
                    tmp_file.write(uploaded_file.getvalue())
                    tmp_path = tmp_file.name

                with st.spinner(
                    "Parsing resume, searching live jobs, scoring matches, and building roadmaps..."
                ):
                    result = run_job_hunting_pipeline(
                        file_path=tmp_path,
                        preferred_role=preferred_role.strip(),
                        preferred_location=preferred_location.strip(),
                        top_n=top_n,
                        use_llm=use_llm,
                    )
                st.session_state["pipeline_result"] = result
            except (FileNotFoundError, PermissionError, TimeoutError, ValueError, RuntimeError) as exc:
                st.error(str(exc))
            except Exception as exc:  # noqa: BLE001 — surface unexpected failure cleanly
                st.error(f"An unexpected error occurred: {exc}")
            finally:
                if tmp_path is not None:
                    Path(tmp_path).unlink(missing_ok=True)

    pipeline_result: PipelineResult | None = st.session_state.get("pipeline_result")
    if pipeline_result is None:
        st.info("Upload your resume and click **Search & Match Jobs** in the sidebar to begin.")
        return

    for warning in pipeline_result.warnings:
        st.warning(warning)
    for err in pipeline_result.errors:
        st.error(err)

    _render_resume_overview(pipeline_result.resume_data)
    st.divider()
    st.subheader(f"B. Ranked Job Recommendations ({len(pipeline_result.ranked_jobs)})")

    if not pipeline_result.ranked_jobs:
        st.info("No matching job listings were returned for this search.")
        return

    for rank, item in enumerate(pipeline_result.ranked_jobs, start=1):
        _render_job_card(rank, item)


if __name__ == "__main__":
    main()

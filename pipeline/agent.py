"""Sequential multi-agent pipeline orchestration using Google ADK.

Execution order:
    1. resume_parser_agent (Member 1)
    2. job_finder_agent (Member 2)
    3. match_scoring_agent (Member 1)
    4. skill_gap_agent (Member 2)
"""

# TODO: Wire all four agents into a Google ADK SequentialAgent once implemented.
root_agent = None

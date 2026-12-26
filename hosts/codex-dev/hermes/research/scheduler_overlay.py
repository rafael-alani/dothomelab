"""Generate one read-only scheduler bind from the pinned image on VM116."""
import hashlib
from pathlib import Path
import sys

UPSTREAM = "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d"
HOME = "/opt/data/profiles/researcher"


def render(raw):
    if hashlib.sha256(raw).hexdigest() != UPSTREAM:
        raise ValueError("Scheduler changed. Review Hermes cron, review lifecycle and tool controls before upgrading.")
    source = raw.decode()
    # Resolve the current tick's home, never the gateway process environment.
    replacements = [
        ("    scope = None\n    try:\n        early, prompt = _prepare_job_prompt",
         "    cycle = None\n    scope = None\n    try:\n        early, prompt = _prepare_job_prompt"),
        ("        _session_db = _open_cron_session_db(job)", f"""        _session_db = _open_cron_session_db(job)
        if _get_hermes_home().resolve() == Path("{HOME}"):
            import sys as _research_sys
            if "/opt/homelab" not in _research_sys.path:
                _research_sys.path.append("/opt/homelab")
            from research.flow import Cycle
            cycle = Cycle(job, _cron_session_id)
            if not cycle.begin(setup, _cfg):
                return True, "", SILENT_MARKER, None
            if cycle.grant and cycle.grant.route == "gemini":
                answer = cycle.gemini_result()
                cycle.finish(answer)
                return True, answer, answer, None
            prompt += cycle.context"""),
        ("        _audit = _FireAudit(job, job_id, model)", """        _audit = _FireAudit(job, job_id, model)
        if cycle:
            cycle.before_model(agent)"""),
        ("        from cron.scheduler_session_cleanup import finish_cron_run",
         """        if cycle:
            try:
                cycle.close()
            except Exception:
                logger.warning("Check the Research board for an interrupted run")
        from cron.scheduler_session_cleanup import finish_cron_run"""),
        ("    return AIAgent(\n        model=setup.model,",
         f"""    research = _get_hermes_home().resolve() == Path("{HOME}")
    agent = AIAgent(
        model=setup.model,"""),
        ("skip_background_review=True,  # Cron has no human-in-the-loop need for skill/memory review forks (~30K tok/event)",
         "skip_background_review=not research,"),
        ("\n\nclass _FireAudit:", """
    if research:
        # Cron creates a fresh agent per turn. Leave live-chat thresholds alone.
        agent._memory_nudge_interval = agent._skill_nudge_interval = 1
        allowed = {"research_library", "read_arxiv", "skills_list", "skill_view", "skill_manage",
                   "memory", "web_search", "web_extract", "delegate_task"}
        if not set(agent.valid_tool_names) <= allowed or not {"research_library", "read_arxiv",
                "memory", "skill_manage"} <= set(agent.valid_tool_names):
            agent.close()
            raise RuntimeError("Unexpected Researcher tools. Check the profile plugin and job toolsets.")
    return agent


class _FireAudit:"""),
        ("        final_response = _final_response_from_result(result, job_id, job_name, AIAgent)",
         """        # Cron teardown closes the parent and any outstanding review fork.
        review = getattr(agent, "_background_review_run", None) if not agent.skip_background_review else None
        if review is not None and not review.request_done.wait(timeout=180):
            logger.warning("Background review still pending after 180s for job %s", job_id)
        final_response = _final_response_from_result(result, job_id, job_name, AIAgent)
        if cycle:
            cycle.finish(final_response)"""),
    ]
    for before, after in replacements:
        if source.count(before) != 1:
            raise ValueError("Unexpected upstream scheduler structure")
        source = source.replace(before, after)
    compile(source, "scheduler.py", "exec")
    return source


if __name__ == "__main__":
    content = render(sys.stdin.buffer.read())
    output = Path("research-scheduler.py")
    if output.exists():
        if output.is_symlink() or output.read_text() != content:
            raise SystemExit("Unexpected overlay in release directory")
    else:
        with output.open("x") as f:
            f.write(content)

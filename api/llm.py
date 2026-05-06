import asyncio
from settings import PROJECT_ID, VERTEX_LOCATION

try:
    import vertexai
    from vertexai.generative_models import GenerativeModel
    vertexai.init(project=PROJECT_ID, location=VERTEX_LOCATION)
    _model = GenerativeModel("gemini-2.5-flash")
    _ENABLED = True
except Exception as e:
    print(f"[llm] Vertex AI init failed, using template fallback: {e}")
    _ENABLED = False


def _template(ctx: dict) -> str:
    if ctx["score"] >= 50:
        return (
            f"Strong call. {ctx['fan_bowler']} matched the moment — "
            f"{ctx['runs']} runs and {ctx['wickets']} wicket(s) that over."
        )
    if ctx["score"] >= 20:
        return (
            f"Decent read on the over. Captain went with {ctx['actual_bowler']}, "
            f"giving {ctx['runs']} runs and {ctx['wickets']} wicket(s)."
        )
    return (
        f"Tough over to call. {ctx['actual_bowler']} ended up with "
        f"{ctx['runs']} runs and {ctx['wickets']} wicket(s)."
    )


async def explain(ctx: dict) -> str:
    if not _ENABLED:
        return _template(ctx)
    prompt = (
        "You are a cricket tactical analyst. In 2 short sentences, tell the fan "
        "if their pick was good or bad and why.\n\n"
        f"Match: {ctx['team_a']} vs {ctx['team_b']}, over {ctx['over']}, "
        f"score {ctx['score_str']}.\n"
        f"Fan picked: {ctx['fan_bowler']} ({ctx['fan_archetype']}) "
        f"with {ctx['fan_field']} field.\n"
        f"Captain bowled: {ctx['actual_bowler']} ({ctx['actual_archetype']}).\n"
        f"That over conceded {ctx['runs']} runs, {ctx['wickets']} wicket(s).\n"
        f"Fan's tactical score: {ctx['score']}/70."
    )
    try:
        resp = await asyncio.wait_for(
            asyncio.to_thread(_model.generate_content, prompt),
            timeout=3.0,
        )
        text = (resp.text or "").strip()
        return text or _template(ctx)
    except Exception as e:
        print(f"[llm] generate failed, falling back: {e}")
        return _template(ctx)

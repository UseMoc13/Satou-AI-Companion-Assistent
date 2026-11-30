"""Optional isolated Pydantic AI deferred-tool smoke, synthetic model only.

Requires an independently installed compatible pydantic-ai version.
This is a framework feasibility test, NOT a model accuracy comparison.
"""
from __future__ import annotations
import json
from importlib.metadata import version
from typing import Literal
from satou.tools.ciae_tool_catalog_h40 import decode


def run_smoke():
    from pydantic_ai import Agent, DeferredToolRequests, ModelResponse, ToolCallPart
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai import models
    from unittest.mock import patch

    name="agent_desktop_launch"
    calls=0

    def fake_model(messages, info):
        nonlocal calls
        calls+=1
        if calls!=1:
            raise AssertionError("unexpected extra model request")
        return ModelResponse(parts=[ToolCallPart(name,{"app":"calculator"},"fixture-1")])

    agent=Agent(FunctionModel(fake_model),output_type=[str,DeferredToolRequests])

    @agent.tool_plain(requires_approval=True)
    def agent_desktop_launch(app: Literal["calculator","notepad","paint","file explorer"]) -> str:
        """Propose launch of a supported built-in app; never execute."""
        raise AssertionError("tool body must never be reached")

    with patch.object(models,"ALLOW_MODEL_REQUESTS",False):
        result=agent.run_sync("Buka Calculator")
    pending=result.output
    if not isinstance(pending,DeferredToolRequests) or pending.calls or len(pending.approvals)!=1:
        raise ValueError("expected_one_deferred_call")
    call=pending.approvals[0]
    if call.tool_name!=name or type(call.args) is not dict:
        raise ValueError("invalid_deferred_call")
    intent=decode(call.tool_name,call.args,(name,))
    if intent.args!=("calculator",):
        raise ValueError("wrong_fixture")
    return {"framework_version":version("pydantic-ai"),"fixture":"deferred_launch",
            "proposal_valid":True,"model_requests":calls,"external_requests":0,
            "execution_count":0,"accuracy_benchmark":False}


if __name__=="__main__":
    print(json.dumps(run_smoke(),indent=2))

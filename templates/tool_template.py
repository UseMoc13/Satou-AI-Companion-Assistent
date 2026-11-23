"""Starting point for a stateless local tool. This file is not registered."""
from pathlib import Path

from satou.tools.contracts import BaseTool, PermissionTier, ToolContract, ToolValidationError


class ExampleTextLength(BaseTool):
    contract = ToolContract(
        tool_id="example_text_length",
        description="Hitung karakter pada teks yang diberikan",
        category="text",
        permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema={
            "type": "object",
            "properties": {"text": {"type": "string", "maxLength": 500}},
            "required": ["text"],
            "additionalProperties": False,
        },
        result_schema={
            "type": "object",
            "properties": {"length": {"type": "integer", "minimum": 0}},
            "required": ["length"],
            "additionalProperties": False,
        },
        side_effects=(),
        parameter_summary="text (maksimum 500 karakter)",
    )

    def validate(self, args: dict) -> None:
        super().validate(args)
        if not isinstance(args["text"], str) or len(args["text"]) > 500:
            raise ToolValidationError("text harus berupa teks (maksimum 500 karakter)")

    def run(self, workspace: Path, args: dict) -> dict:
        return {"length": len(args["text"])}

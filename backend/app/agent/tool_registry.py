import enum
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field


class ActionClass(str, enum.Enum):
    READ_ONLY = "READ_ONLY"
    REVERSIBLE_WRITE = "REVERSIBLE_WRITE"
    SENSITIVE = "SENSITIVE"


class ToolResult(BaseModel):
    ok: bool
    data: Optional[Any] = None
    error: Optional[str] = None


class ToolDefinition(BaseModel):
    name: str
    description: str
    action_class: ActionClass
    allowed_roles: List[str]
    handler: Callable


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition):
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def execute(self, name: str, user, db, args: dict) -> ToolResult:
        tool = self.get(name)
        if not tool:
            return ToolResult(ok=False, error="Unknown tool")
        if tool.action_class != ActionClass.READ_ONLY:
            return ToolResult(ok=False, error="Write/sensitive tools not allowed in this phase")
        if user.role.value not in tool.allowed_roles:
            return ToolResult(ok=False, error="Permission denied")
        try:
            result = tool.handler(user, db, args or {})
            return ToolResult(ok=True, data=result)
        except Exception as e:
            return ToolResult(ok=False, error=str(e))


registry = ToolRegistry()

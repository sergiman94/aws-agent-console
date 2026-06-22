"""Tool registry that converts Python functions to OpenAI function calling format."""

from typing import Callable


_tools: dict[str, dict] = {}


def tool(name: str, description: str, parameters: dict):
    """Decorator to register a function as an agent tool."""
    def decorator(func: Callable):
        _tools[name] = {
            "definition": {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": {
                        "type": "object",
                        "properties": parameters,
                        "required": [k for k in parameters],
                    },
                },
            },
            "handler": func,
        }
        return func
    return decorator


def get_tool_definitions() -> list[dict]:
    """Get all tool definitions in OpenAI function calling format."""
    return [t["definition"] for t in _tools.values()]


def execute_tool(name: str, input_data: dict) -> str:
    """Execute a registered tool by name."""
    if name not in _tools:
        return f"Error: Unknown tool '{name}'"
    try:
        result = _tools[name]["handler"](**input_data)
        return str(result)
    except Exception as e:
        return f"Error executing {name}: {e}"

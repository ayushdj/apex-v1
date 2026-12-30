"""Keeps the layers apart: resources call services, and services call repositories.
Agents sit beside services, and may use them."""

import ast
from pathlib import Path

import pytest

from app.resources.errors import STATUS
from app.services.errors import Refused

APP = Path(__file__).parent.parent / "app"
# What each folder must not import.
OFF_LIMITS = {
    "resources": {"app.repositories", "app.commands", "app.main"},
    "services": {"app.resources", "app.commands", "app.main", "fastapi", "starlette"},
    "agents": {"app.resources", "app.commands", "app.main", "fastapi", "starlette"},
    "repositories": {"app.resources", "app.agents", "app.services", "app.commands", "app.main", "fastapi"},
    "models": {"app.resources", "app.agents", "app.services", "app.repositories", "app.commands", "fastapi"},
}


def imports(file):
    """The full name of everything a file imports."""
    package = ("app", *file.relative_to(APP).parent.parts)
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            start = package[: len(package) - node.level + 1] if node.level else ()
            module = ".".join([*start, *([node.module] if node.module else [])])
            yield from (f"{module}.{name.name}" for name in node.names)


@pytest.mark.parametrize("layer", OFF_LIMITS)
def test_a_layer_only_uses_the_ones_below_it(layer):
    files = list((APP / layer).rglob("*.py"))
    assert files
    wrong = [
        f"{file.relative_to(APP)} imports {name}"
        for file in files
        for name in imports(file)
        if any(f"{name}.".startswith(f"{banned}.") for banned in OFF_LIMITS[layer])
    ]
    assert not wrong


def test_every_refusal_has_a_status():
    assert set(Refused.__subclasses__()) == set(STATUS)

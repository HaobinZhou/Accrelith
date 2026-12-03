"""Project formats belong to the product that created them."""

import re
from typing import NamedTuple


class ProjectFormat(NamedTuple):
    governor: str
    version: int

    @property
    def marker(self):
        return f"<!-- {self.governor}:v{self.version} -->"

    def section(self, kind, boundary):
        return f"<!-- {self.governor}:{kind}:{boundary} -->"


ACCRELITH = ProjectFormat("accrelith", 1)
OPPENCOUNCIL = ProjectFormat("oppencouncil", 5)
FORMATS = {item.governor: item for item in (ACCRELITH, OPPENCOUNCIL)}
NAMESPACES = (".accrelith", ".oppen-project-steward")
REGISTRY_PATHS = ("project.md", *(name + "/registry.md" for name in NAMESPACES))
SUPPORTED_FORMATS = {"accrelith": [1], "oppencouncil": [5], "oppen-project-steward": [3, 4],
                     "stepwise-r-project": [3, 4]}


def format_in(text):
    """Return the shared project format, rejecting ambiguous or mismatched markers."""
    from .store import FreezeError

    markers = re.findall(r"^<!-- (accrelith|oppencouncil):v([0-9]+) -->\r?$", text, re.M)
    if not markers:
        return None
    governor, version = markers[0]
    if len(markers) != 1 or version != str(FORMATS[governor].version):
        raise FreezeError("Ambiguous or unsupported project governance marker")
    return FORMATS[governor]

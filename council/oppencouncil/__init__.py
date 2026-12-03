"""Resolve imports from before the Accrelith rename to the same live modules."""

import sys
from importlib import import_module
from importlib.abc import Loader, MetaPathFinder
from importlib.util import find_spec, spec_from_loader

from accrelith import __version__ as __version__


class _AliasLoader(Loader):
    def __init__(self, target):
        self.target = target

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        sys.modules[module.__name__] = import_module(self.target.name)

    def get_code(self, fullname):
        # python -m still uses the original invocation name for relative imports.
        return self.target.loader.get_code(self.target.name)


class _FormerPackage(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith("oppencouncil."):
            current = find_spec("accrelith." + fullname.removeprefix("oppencouncil."))
            if current is not None:
                return spec_from_loader(
                    fullname, _AliasLoader(current), origin=current.origin,
                    is_package=current.submodule_search_locations is not None,
                )
        return None


sys.meta_path.append(_FormerPackage())

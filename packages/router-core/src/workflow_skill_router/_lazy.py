"""延後載入 package 的公開名稱，讓 bridge 只付出實際用到的模組成本。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from importlib import import_module
import sys


def lazy_exports(
    package: str,
    exports: Mapping[str, tuple[str, ...]],
) -> tuple[Callable[[str], object], Callable[[], list[str]], list[str]]:
    """依 PEP 562 建立 `__getattr__`、`__dir__` 與 `__all__`。

    `exports` 以子模組名稱對應它公開的名稱。第一次取用後會寫回 package
    namespace，之後的存取不再經過這裡。
    """

    sources = {name: module for module, names in exports.items() for name in names}

    def resolve(name: str) -> object:
        module = sources.get(name)
        if module is None:
            raise AttributeError(f"module {package!r} has no attribute {name!r}")
        value = getattr(import_module(f"{package}.{module}"), name)
        setattr(sys.modules[package], name, value)
        return value

    def listing() -> list[str]:
        return sorted({*vars(sys.modules[package]), *sources})

    return resolve, listing, sorted(sources)

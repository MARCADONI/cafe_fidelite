from types import ModuleType


def copy_settings(namespace: dict[str, object], source: ModuleType) -> None:
    namespace.update(
        {name: value for name, value in vars(source).items() if name.isupper()},
    )

"""New output directories only; never overwrite input assets."""
from pathlib import Path


def output_path(value, source_roots=()):
    target = Path(value).expanduser().resolve()
    if target.exists():
        raise ValueError('Output must be a new directory')
    for source in source_roots:
        source = Path(source).resolve()
        if target == source or source in target.parents:
            raise ValueError('Output must be outside input directories')
    return target

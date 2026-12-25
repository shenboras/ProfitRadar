"""Stage all requested exports before publishing any finished report."""

import os
from contextlib import ExitStack
from pathlib import Path
from tempfile import NamedTemporaryFile

from .access import require
from .document import sections
from .i18n import InputError, translate
from .license_store import require_owner
from .reports import Results


def save_reports(results: Results, mode: str, lang: str, targets: dict[str, Path],
                 *, overwrite: bool = False, branded: bool = False) -> None:
    for kind in targets:
        require(kind)
    _write_reports(results, mode, lang, targets, overwrite=overwrite, branded=branded)


def _write_reports(results: Results, mode: str, lang: str, targets: dict[str, Path],
                   *, overwrite: bool = False, branded: bool = False) -> None:
    for kind, path in targets.items():
        if kind not in ("xlsx", "pdf") or path.suffix.lower() != "." + kind:
            raise InputError("suffix", "." + kind)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise InputError("unsafe_target", path.name)
        if not overwrite and path.exists():
            raise InputError("exists", path.name)
    owner = require_owner() if branded else None
    data = sections(results, mode, lang)
    if owner:
        for section in data:
            line = f"{translate(lang, 'license_holder')}: {owner}"
            section.note = "  •  ".join(filter(None, (section.note, line)))
    staged = {}
    with ExitStack() as stack:
        for kind, path in targets.items():
            with NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as temp:
                source = Path(temp.name)
            stack.callback(source.unlink, missing_ok=True)
            try:
                if kind == "xlsx":
                    from .excel import write_excel
                    write_excel(source, data)
                else:
                    from .pdf import write_pdf
                    write_pdf(source, data)
            except ImportError as error:
                raise InputError("dependency", error.name) from error
            staged[path] = source
        for path, source in staged.items():
            if overwrite:
                source.replace(path)
            else:
                os.link(source, path)

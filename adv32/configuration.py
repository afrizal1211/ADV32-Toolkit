"""Runtime configuration.

Precedence: command-line option, then environment variable, then built-in
default. Only values that actually vary between runs live here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ENV_PROFILE = "ADV32_PROFILE"
ENV_WORKSPACE = "ADV32_WORKSPACE"

DEFAULT_PROFILE = "dsif_adv32"
DEFAULT_INVENTORY_NAME = "inventory.json"


@dataclass
class Configuration:
    profile_id: str = DEFAULT_PROFILE
    workspace: Path | None = None
    profile_path: Path | None = None
    verbose: bool = False

    @classmethod
    def resolve(
        cls,
        *,
        profile_id: str | None = None,
        profile_path: str | Path | None = None,
        workspace: str | Path | None = None,
        verbose: bool = False,
    ) -> "Configuration":
        return cls(
            profile_id=profile_id or os.environ.get(ENV_PROFILE, DEFAULT_PROFILE),
            workspace=Path(workspace or os.environ[ENV_WORKSPACE]) if (workspace or os.environ.get(ENV_WORKSPACE)) else None,
            profile_path=Path(profile_path) if profile_path else None,
            verbose=verbose,
        )

    def load_profile(self):
        from .profiles.loader import load_profile, load_profile_file

        if self.profile_path is not None:
            return load_profile_file(self.profile_path)
        return load_profile(self.profile_id)

    def output_path(self, name: str, *, default_dir: Path | None = None) -> Path:
        directory = self.workspace or default_dir or Path.cwd()
        return directory / name

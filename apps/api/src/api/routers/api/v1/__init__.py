"""The app's own API, mounted at ``/api/v1``; child modules serve domain routes.

The access rule, cascading to every module here. Empty is the declaration, not an omission:
CroixCap is a personal app whose web UI calls these routes same-origin, so no caller credential
is required yet — the declaration stays explicit so a future auth dependency lands here and
cascades, instead of the subtree defaulting to public by accident.
"""

from fastapi import params

dependencies: tuple[params.Depends, ...] = ()

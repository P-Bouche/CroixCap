"""Le client Oblyk (API ouverte, https://github.com/oblyk/oblyk-api) pour le carnet de croix.

Deux sens : l'import initial (``lister_ascensions``) et le push auto d'une croix saisie
localement (``pousser_ascent``). Sans ``OBLYK_API_TOKEN``, le client est désactivé
(``configure`` à faux) et aucun appel sortant n'est tenté.

Mapping des réalisations : Oblyk connaît ``flash`` ; toute autre type d'ascension
(redpoint, projet réalisé…) retombe sur ``croix``, la distinction du glossaire.
"""

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import httpx
from env.oblyk import env as oblyk_env
from pydantic import BaseModel


class AscentOblyk(BaseModel):
    """Une ascension lue chez Oblyk, ramenée au vocabulaire du carnet de croix."""

    voie: str
    lieu: str = ""
    date: date
    realisation: str = "croix"  # croix | flash


class ClientOblyk:
    def __init__(
        self, *, base_url: str, token: str | None, client: httpx.AsyncClient | None = None
    ) -> None:
        self._token = token
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}"} if token else {},
        )

    @property
    def configure(self) -> bool:
        return bool(self._token)

    async def lister_ascensions(self) -> list[AscentOblyk]:
        reponse = await self._client.get("/ascent")
        reponse.raise_for_status()
        brut = reponse.json()
        items = brut.get("items", brut) if isinstance(brut, dict) else brut
        return [self._vers_entree(item) for item in items]

    async def pousser_ascent(self, entree: AscentOblyk) -> None:
        reponse = await self._client.post(
            "/ascent",
            json={
                "name": entree.voie,
                "crag": entree.lieu,
                "date": entree.date.isoformat(),
                "type": "flash" if entree.realisation == "flash" else "redpoint",
            },
        )
        reponse.raise_for_status()

    @staticmethod
    def _vers_entree(item: dict[str, Any]) -> AscentOblyk:
        crag = item.get("crag") or item.get("crag_name") or ""
        if isinstance(crag, dict):
            crag = crag.get("name", "")
        type_oblyk = str(item.get("type") or item.get("ascent_type") or "").lower()
        return AscentOblyk(
            voie=item["name"],
            lieu=crag,
            date=date.fromisoformat(str(item["date"])[:10]),
            realisation="flash" if type_oblyk == "flash" else "croix",
        )


async def get_oblyk_client() -> AsyncIterator[ClientOblyk]:
    """Dépendance FastAPI : le client Oblyk configuré, remplaçable dans les tests."""
    yield ClientOblyk(base_url=oblyk_env.oblyk_api_url, token=oblyk_env.oblyk_api_token)

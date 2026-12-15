"""La synchro Oblyk : URL de l'API et token du compte.

Sans token (``OBLYK_API_TOKEN`` vide), le client est désactivé : la synchro reste manuelle
depuis l'écran carnet, aucun appel sortant n'est tenté.
"""

from env._base import BaseEnv


class Env(BaseEnv):
    oblyk_api_url: str = "https://api.oblyk.fr/api/v1"
    oblyk_api_token: str | None = None


env = Env()

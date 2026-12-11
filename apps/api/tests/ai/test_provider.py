"""Tests du contrat de l'interface AiProvider et de ses trois implémentations.

Règle de structure testée (docs/PRODUCT.md, « Isolation de la couche modèle ») :
- toute la couche IA passe par une interface unique ;
- trois implémentations : cloud (défaut), local (stub), dégradé ;
- le choix du provider est un paramètre de configuration ;
- invariant : la validation explicite avant écriture s'applique à l'identique
  quel que soit le provider.
"""

import os
from unittest.mock import AsyncMock, MagicMock

import pytest

from api.ai.config import ai_provider_from_env
from api.ai.provider import AiProviderKind
from api.ai.provider import (
    AiProvider,
    CoachingComment,
    ParsedSession,
    SessionSignals,
    TextUnavailableError,
)
from api.ai.providers.cloud import CloudAiProvider
from api.ai.providers.degraded import DegradedAiProvider
from api.ai.providers.local import LocalAiProvider


class TestProviderInterface:
    """Les trois implémentations satisfont le même contrat d'interface."""

    @pytest.fixture(params=["cloud", "degraded", "local"])
    def provider(self, request, monkeypatch) -> AiProvider:
        monkeypatch.setenv("AI_PROVIDER", request.param)
        return ai_provider_from_env()

    def test_all_providers_implement_the_interface(self, provider: AiProvider) -> None:
        assert isinstance(provider, AiProvider)
        for method in ("parse_free_text_session", "extract_signals", "coaching_comment"):
            assert callable(getattr(provider, method))

    async def test_parse_free_text_session_contract(self, provider: AiProvider, monkeypatch) -> None:
        if isinstance(provider, CloudAiProvider):
            mock_client = MagicMock()
            mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
                choices=[MagicMock(message=MagicMock(content='{"type_seance": "4x4", "details": {"palier": "2"}}'))]
            ))
            monkeypatch.setattr(provider, "_client", mock_client)
            result = await provider.parse_free_text_session("j'ai fait 4x4 au palier 2")
            assert isinstance(result, ParsedSession)
        elif isinstance(provider, DegradedAiProvider):
            with pytest.raises(TextUnavailableError):
                await provider.parse_free_text_session("j'ai fait 4x4")
        else:
            with pytest.raises(NotImplementedError):
                await provider.parse_free_text_session("j'ai fait 4x4")

    async def test_extract_signals_contract(self, provider: AiProvider, monkeypatch) -> None:
        if isinstance(provider, CloudAiProvider):
            mock_client = MagicMock()
            mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
                choices=[MagicMock(message=MagicMock(content='{"signals": ["sur-grip"]}'))]
            ))
            monkeypatch.setattr(provider, "_client", mock_client)
            result = await provider.extract_signals("sur-grip dès la deuxième série")
            assert isinstance(result, SessionSignals)
        elif isinstance(provider, DegradedAiProvider):
            with pytest.raises(TextUnavailableError):
                await provider.extract_signals("sur-grip")
        else:
            with pytest.raises(NotImplementedError):
                await provider.extract_signals("sur-grip")

    async def test_coaching_comment_contract(self, provider: AiProvider, monkeypatch) -> None:
        if isinstance(provider, CloudAiProvider):
            mock_client = MagicMock()
            mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
                choices=[MagicMock(message=MagicMock(content="Bonne séance."))]
            ))
            monkeypatch.setattr(provider, "_client", mock_client)
            result = await provider.coaching_comment("séance 4x4 palier 2, pompe 7/10")
            assert isinstance(result, CoachingComment)
        elif isinstance(provider, DegradedAiProvider):
            result = await provider.coaching_comment("séance 4x4 palier 2, pompe 7/10")
            assert isinstance(result, CoachingComment)
            assert "texte indisponible hors ligne" in result.text
        else:
            with pytest.raises(NotImplementedError):
                await provider.coaching_comment("séance 4x4 palier 2, pompe 7/10")


class TestCloudProvider:
    """Cloud : la logique existante (appel Mistral), défaut."""

    def test_is_default_when_no_env(self, monkeypatch) -> None:
        monkeypatch.delenv("AI_PROVIDER", raising=False)
        provider = ai_provider_from_env()
        assert isinstance(provider, CloudAiProvider)
        assert provider.kind == AiProviderKind.CLOUD

    def test_explicit_cloud_selection(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "cloud")
        provider = ai_provider_from_env()
        assert isinstance(provider, CloudAiProvider)

    async def test_parse_free_text_session_delegates_to_mistral(self, monkeypatch) -> None:
        provider = CloudAiProvider()
        mock_client = MagicMock()
        mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
            choices=[MagicMock(message=MagicMock(content='{"palier": 2, "chutes_serie_1": 2, "type": "4x4"}'))]
        ))
        monkeypatch.setattr(provider, "_client", mock_client)

        result = await provider.parse_free_text_session("j'ai fait 4x4 palier 2 avec 2 chutes en série 1")

        assert isinstance(result, ParsedSession)
        mock_client.chat.complete_async.assert_called_once()

    async def test_extract_signals_delegates_to_mistral(self, monkeypatch) -> None:
        provider = CloudAiProvider()
        mock_client = MagicMock()
        mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
            choices=[MagicMock(message=MagicMock(content='{"signals": ["sur-grip", "pieds qui glissent"]}'))]
        ))
        monkeypatch.setattr(provider, "_client", mock_client)

        result = await provider.extract_signals("sur-grip et pieds qui glissent")

        assert isinstance(result, SessionSignals)
        assert "sur-grip" in result.signals

    async def test_coaching_comment_delegates_to_mistral(self, monkeypatch) -> None:
        provider = CloudAiProvider()
        mock_client = MagicMock()
        mock_client.chat.complete_async = AsyncMock(return_value=MagicMock(
            choices=[MagicMock(message=MagicMock(content="Bonne séance, le palier 2 tient."))]
        ))
        monkeypatch.setattr(provider, "_client", mock_client)

        result = await provider.coaching_comment("4x4 palier 2 sans chute")

        assert isinstance(result, CoachingComment)
        assert result.text == "Bonne séance, le palier 2 tient."


class TestDegradedProvider:
    """Dégradé : aucun texte généré, message honnête, la carte reste fonctionnelle."""

    def test_selected_by_config(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "degraded")
        provider = ai_provider_from_env()
        assert isinstance(provider, DegradedAiProvider)
        assert provider.kind == AiProviderKind.DEGRADED

    async def test_parse_free_text_session_raises_text_unavailable(self) -> None:
        provider = DegradedAiProvider()
        with pytest.raises(TextUnavailableError, match="texte indisponible hors ligne"):
            await provider.parse_free_text_session("j'ai fait 4x4")

    async def test_extract_signals_raises_text_unavailable(self) -> None:
        provider = DegradedAiProvider()
        with pytest.raises(TextUnavailableError, match="texte indisponible hors ligne"):
            await provider.extract_signals("sur-grip")

    async def test_coaching_comment_returns_honest_message(self) -> None:
        provider = DegradedAiProvider()
        result = await provider.coaching_comment("séance du jour")
        assert isinstance(result, CoachingComment)
        assert "texte indisponible hors ligne" in result.text

    def test_no_text_is_generated(self) -> None:
        """Le provider dégradé ne produit jamais de texte inventé."""
        provider = DegradedAiProvider()
        assert provider.generates_text is False


class TestLocalProvider:
    """Local : stub explicite, erreur claire, TODO référençant le contrat."""

    def test_selected_by_config(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "local")
        provider = ai_provider_from_env()
        assert isinstance(provider, LocalAiProvider)
        assert provider.kind == AiProviderKind.LOCAL

    async def test_all_methods_raise_not_implemented_with_contract_reference(self) -> None:
        provider = LocalAiProvider()
        with pytest.raises(NotImplementedError, match="Isolation de la couche modèle"):
            await provider.parse_free_text_session("texte")
        with pytest.raises(NotImplementedError, match="Isolation de la couche modèle"):
            await provider.extract_signals("texte")
        with pytest.raises(NotImplementedError, match="Isolation de la couche modèle"):
            await provider.coaching_comment("texte")

    def test_is_explicit_stub(self) -> None:
        provider = LocalAiProvider()
        assert provider.is_stub is True


class TestProviderConfiguration:
    """« Quel modèle, où » est une question de configuration, jamais une réécriture."""

    def test_unknown_provider_raises(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "inexistant")
        with pytest.raises(ValueError, match="AI_PROVIDER"):
            ai_provider_from_env()

    def test_provider_kind_is_stable_enum(self) -> None:
        assert AiProviderKind.CLOUD.value == "cloud"
        assert AiProviderKind.LOCAL.value == "local"
        assert AiProviderKind.DEGRADED.value == "degraded"

    def test_default_is_cloud(self, monkeypatch) -> None:
        monkeypatch.delenv("AI_PROVIDER", raising=False)
        provider = ai_provider_from_env()
        assert provider.kind == AiProviderKind.CLOUD


class TestValidationInvariant:
    """Invariant : la validation explicite avant écriture s'applique à l'identique
    quel que soit le provider. Un provider ne peut jamais écrire dans le protocole
    sans validation (décisions 6 et 7 du contrat)."""

    @pytest.fixture(params=["cloud", "degraded", "local"])
    def provider(self, request, monkeypatch) -> AiProvider:
        monkeypatch.setenv("AI_PROVIDER", request.param)
        return ai_provider_from_env()

    async def test_provider_cannot_write_protocol_without_validation(self, provider: AiProvider) -> None:
        """Aucun provider n'expose de méthode d'écriture directe dans le protocole."""
        for forbidden in ("write_protocol", "write_seance", "apply_to_protocol", "commit"):
            assert not hasattr(provider, forbidden), (
                f"{provider.kind} expose '{forbidden}' : un provider ne doit jamais écrire "
                "dans le protocole sans validation explicite"
            )

    async def test_all_providers_require_explicit_validation_flag(self, provider: AiProvider) -> None:
        """Même signature, même exigence : le résultat d'un provider est toujours un
        objet à valider, jamais une écriture directe."""
        # Le contrat : ce que retourne le provider est une proposition, pas un effet de bord.
        assert hasattr(provider, "parse_free_text_session")
        assert hasattr(provider, "extract_signals")
        assert hasattr(provider, "coaching_comment")
        # Aucune de ces méthodes ne prend un paramètre 'validate' ou 'auto_apply' :
        # la validation est toujours explicite, côté appelant.
        import inspect
        for method_name in ("parse_free_text_session", "extract_signals", "coaching_comment"):
            sig = inspect.signature(getattr(provider, method_name))
            for param in sig.parameters:
                assert param not in ("validate", "auto_apply", "skip_validation"), (
                    f"{method_name} accepte '{param}' : la validation doit rester explicite"
                )

"""Tests de l'isolation de la couche modèle (docs/PRODUCT.md, « Isolation de la couche modèle »).

Couvre :
- le contrat de l'interface AiProvider et ses trois implémentations ;
- la sélection du provider par configuration (cloud par défaut) ;
- la migration : ``api.chat._appel_llm`` passe par l'interface, sans changement de
  comportement observable en cloud ;
- l'invariant : la validation explicite avant écriture s'applique à l'identique
  quel que soit le provider.
"""

import inspect
from unittest.mock import MagicMock

import pytest

from api.ai import AiProvider, AiProviderKind, TextUnavailableError, ai_provider_from_env
from api.ai.providers.cloud import CloudAiProvider
from api.ai.providers.degraded import DegradedAiProvider
from api.ai.providers.local import LocalAiProvider

MESSAGES = [{"role": "system", "content": "sys"}, {"role": "user", "content": "salut"}]


class TestProviderInterface:
    """Les trois implémentations satisfont le même contrat d'interface."""

    @pytest.fixture(params=["cloud", "degraded", "local"])
    def provider(self, request, monkeypatch) -> AiProvider:
        monkeypatch.setenv("AI_PROVIDER", request.param)
        return ai_provider_from_env()

    def test_all_providers_implement_the_interface(self, provider: AiProvider) -> None:
        assert isinstance(provider, AiProvider)
        assert callable(provider.complete_chat)

    def test_complete_chat_contract(self, provider: AiProvider) -> None:
        sig = inspect.signature(provider.complete_chat)
        assert list(sig.parameters) == ["messages", "model"]


class TestCloudProvider:
    """Cloud : la logique existante (appel Mistral), défaut. Comportement identique à l'appel direct."""

    def test_is_default_when_no_env(self, monkeypatch) -> None:
        monkeypatch.delenv("AI_PROVIDER", raising=False)
        provider = ai_provider_from_env()
        assert isinstance(provider, CloudAiProvider)
        assert provider.kind == AiProviderKind.CLOUD

    def test_explicit_cloud_selection(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "cloud")
        assert isinstance(ai_provider_from_env(), CloudAiProvider)

    def test_complete_chat_delegates_to_mistral_client(self, monkeypatch) -> None:
        provider = CloudAiProvider()
        mock_client = MagicMock()
        mock_client.chat.complete.return_value = MagicMock(
            choices=[MagicMock(message=MagicMock(content="réponse du modèle"))]
        )
        monkeypatch.setattr(provider, "_client", mock_client)

        result = provider.complete_chat(MESSAGES, model="mistral-small-latest")

        assert result == "réponse du modèle"
        mock_client.chat.complete.assert_called_once_with(model="mistral-small-latest", messages=MESSAGES)

    def test_complete_chat_joins_text_parts(self, monkeypatch) -> None:
        provider = CloudAiProvider()
        part1 = MagicMock(type="text", text="partie ")
        part2 = MagicMock(type="text", text="unie")
        mock_client = MagicMock()
        mock_client.chat.complete.return_value = MagicMock(choices=[MagicMock(message=MagicMock(content=[part1, part2]))])
        monkeypatch.setattr(provider, "_client", mock_client)

        assert provider.complete_chat(MESSAGES, model="m") == "partie unie"

    def test_generates_text_and_not_stub(self) -> None:
        provider = CloudAiProvider()
        assert provider.generates_text is True
        assert provider.is_stub is False


class TestDegradedProvider:
    """Dégradé : aucun texte généré, message honnête « texte indisponible hors ligne »."""

    def test_selected_by_config(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "degraded")
        provider = ai_provider_from_env()
        assert isinstance(provider, DegradedAiProvider)
        assert provider.kind == AiProviderKind.DEGRADED

    def test_complete_chat_raises_text_unavailable(self) -> None:
        provider = DegradedAiProvider()
        with pytest.raises(TextUnavailableError, match="texte indisponible hors ligne"):
            provider.complete_chat(MESSAGES, model="m")

    def test_no_text_is_generated(self) -> None:
        provider = DegradedAiProvider()
        assert provider.generates_text is False
        assert provider.is_stub is False


class TestLocalProvider:
    """Local : stub explicite, erreur claire référençant le contrat. WebLLM non implémenté."""

    def test_selected_by_config(self, monkeypatch) -> None:
        monkeypatch.setenv("AI_PROVIDER", "local")
        provider = ai_provider_from_env()
        assert isinstance(provider, LocalAiProvider)
        assert provider.kind == AiProviderKind.LOCAL

    def test_complete_chat_raises_not_implemented_with_contract_reference(self) -> None:
        provider = LocalAiProvider()
        with pytest.raises(NotImplementedError, match="Isolation de la couche modèle"):
            provider.complete_chat(MESSAGES, model="m")

    def test_is_explicit_stub(self) -> None:
        assert LocalAiProvider().is_stub is True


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
        assert ai_provider_from_env().kind == AiProviderKind.CLOUD


class TestChatMigration:
    """Migration : ``api.chat._appel_llm`` passe par l'interface AiProvider.

    Aucun changement de comportement observable en cloud : mêmes messages, même
    modèle, même retour.
    """

    def test_appel_llm_uses_the_provider_interface(self, monkeypatch) -> None:
        from api import chat

        # Ticket #93 : sans AI_CHAT_MODEL, le modèle transmis reste le repli mistral-small-latest
        # (le test épingle la valeur littérale, plus la constante devenue repli).
        monkeypatch.delenv("AI_CHAT_MODEL", raising=False)
        fake_provider = MagicMock(spec=AiProvider)
        fake_provider.complete_chat.return_value = "réponse"
        monkeypatch.setattr("api.ai.ai_provider_from_env", lambda: fake_provider)

        result = chat._appel_llm(MESSAGES)

        assert result == "réponse"
        fake_provider.complete_chat.assert_called_once_with(MESSAGES, model="mistral-small-latest")

    def test_appel_llm_default_provider_is_cloud(self, monkeypatch) -> None:
        monkeypatch.delenv("AI_PROVIDER", raising=False)
        from api.ai.config import ai_provider_from_env

        assert isinstance(ai_provider_from_env(), CloudAiProvider)


class TestValidationInvariant:
    """Invariant : la validation explicite avant écriture s'applique à l'identique
    quel que soit le provider. Un provider ne peut jamais écrire dans le protocole
    sans validation (décisions 6 et 7 du contrat)."""

    @pytest.fixture(params=["cloud", "degraded", "local"])
    def provider(self, request, monkeypatch) -> AiProvider:
        monkeypatch.setenv("AI_PROVIDER", request.param)
        return ai_provider_from_env()

    def test_provider_cannot_write_protocol_without_validation(self, provider: AiProvider) -> None:
        """Aucun provider n'expose de méthode d'écriture directe dans le protocole."""
        for forbidden in ("write_protocol", "write_seance", "apply_to_protocol", "commit", "persist"):
            assert not hasattr(provider, forbidden), (
                f"{provider.kind} expose '{forbidden}' : un provider ne doit jamais écrire "
                "dans le protocole sans validation explicite"
            )

    def test_complete_chat_has_no_auto_apply_parameter(self, provider: AiProvider) -> None:
        """La signature de complete_chat n'accepte aucun contournement de la validation."""
        sig = inspect.signature(provider.complete_chat)
        for param in sig.parameters:
            assert param not in ("validate", "auto_apply", "skip_validation", "persist"), (
                f"complete_chat accepte '{param}' : la validation doit rester explicite, côté appelant"
            )

"""Configurable external adapters with honest unconfigured failure handling."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict


class AdapterNotConfiguredError(RuntimeError):
    """Raised when an external AI/GPU adapter is requested without configuration."""


@dataclass
class AdapterStatus:
    name: str
    provider: str
    configured: bool
    details: str


class ExternalAI3DAssetAdapter:
    """Adapter interface for importing external AI-generated 3D meshes/textures."""

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider or os.environ.get("AI_3D_PROVIDER", "none")
        self.endpoint = os.environ.get("AI_3D_ENDPOINT", "")
        self.api_key = os.environ.get("AI_3D_API_KEY", "")

    def status(self) -> AdapterStatus:
        configured = (
            self.provider.lower() not in ("", "none")
            and bool(self.endpoint)
            and bool(self.api_key)
        )
        details = (
            f"Configured for provider '{self.provider}' at {self.endpoint}"
            if configured
            else "Unconfigured. Set AI_3D_PROVIDER, AI_3D_ENDPOINT, and AI_3D_API_KEY, "
            "or use built-in procedural Blender/mesh assets."
        )
        return AdapterStatus("ai_3d_asset", self.provider, configured, details)

    def fetch_asset(self, prompt: str, output_path: str) -> Dict[str, Any]:
        st = self.status()
        if not st.configured:
            raise AdapterNotConfiguredError(
                f"AI 3D asset adapter is not configured ({st.details}). "
                "Cannot generate external 3D asset without an explicit provider."
            )
        raise NotImplementedError(
            f"Provider '{self.provider}' HTTP transport must be implemented for your chosen vendor SDK."
        )


class ExternalGPURenderAdapter:
    """Adapter interface for remote GPU Blender rendering providers."""

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider or os.environ.get("EXTERNAL_GPU_PROVIDER", "none")
        self.endpoint = os.environ.get("EXTERNAL_GPU_ENDPOINT", "")
        self.api_key = os.environ.get("EXTERNAL_GPU_API_KEY", "")

    def status(self) -> AdapterStatus:
        configured = (
            self.provider.lower() not in ("", "none")
            and bool(self.endpoint)
            and bool(self.api_key)
        )
        details = (
            f"Configured for GPU provider '{self.provider}' at {self.endpoint}"
            if configured
            else "Unconfigured. Set EXTERNAL_GPU_PROVIDER, EXTERNAL_GPU_ENDPOINT, "
            "and EXTERNAL_GPU_API_KEY via environment or GitHub Secrets."
        )
        return AdapterStatus("external_gpu_render", self.provider, configured, details)

    def submit_render_job(self, scene_file: str, settings: Dict[str, Any]) -> Dict[str, Any]:
        st = self.status()
        if not st.configured:
            raise AdapterNotConfiguredError(
                f"External GPU rendering backend is not configured. {st.details}"
            )
        raise NotImplementedError(
            f"Remote GPU submission for '{self.provider}' requires vendor-specific API integration."
        )


class ExternalLLMAdapter:
    """Optional LLM enrichment adapter; defaults to deterministic local templates when disabled."""

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider or os.environ.get("LLM_PROVIDER", "none")
        self.api_key = (
            os.environ.get("OPENAI_API_KEY", "")
            or os.environ.get("ANTHROPIC_API_KEY", "")
        )

    def status(self) -> AdapterStatus:
        configured = self.provider.lower() not in ("", "none") and bool(self.api_key)
        details = (
            f"Configured for LLM provider '{self.provider}'"
            if configured
            else "Disabled (using deterministic offline topic & script engine)."
        )
        return AdapterStatus("llm", self.provider, configured, details)

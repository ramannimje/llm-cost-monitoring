"""LLM client wrappers with automatic instrumentation."""

import hashlib
import time
import uuid
from typing import Any, Dict, List, Optional

import openai
from openai import OpenAI

from .config import load_config
from .metrics import metrics_collector
from .storage import Storage
from .tracing import LLMSpan, get_tracer


class OpenAIClient:
    """OpenAI client with automatic metrics collection."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o",
        storage: Optional[Storage] = None,
        track_cache: bool = False,
    ):
        config = load_config()
        self.api_key = api_key or config.get("llm", "providers", "openai", "api_key") or ""
        self.default_model = model
        self.storage = storage or Storage()
        self.track_cache = track_cache

        if self.api_key:
            self.client = OpenAI(api_key=self.api_key)
        else:
            self.client = None

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        """Calculate request cost based on token usage."""
        config = load_config()
        provider_config = config.get("llm", "providers", "openai", default={})

        cost_per_1k_input = provider_config.get("cost_per_1k_input", 0.00225)
        cost_per_1k_output = provider_config.get("cost_per_1k_output", 0.009)

        input_cost = (prompt_tokens / 1000) * cost_per_1k_input
        output_cost = (completion_tokens / 1000) * cost_per_1k_output

        return input_cost + output_cost

    def _get_cache_key(self, messages: List[Dict], model: str) -> str:
        """Generate a cache key for the request."""
        content = str(messages) + model
        return hashlib.sha256(content.encode()).hexdigest()

    def call(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Make an instrumented OpenAI API call."""
        if not self.client:
            raise ValueError("OpenAI API key not configured")

        model = model or self.default_model
        request_id = str(uuid.uuid4())
        start_time = time.time()

        span = LLMSpan(
            name=f"openai.{model}",
            provider="openai",
            model=model,
            attributes={
                "request.id": request_id,
                "messages.count": len(messages),
            },
        )

        try:
            with span:
                if system_prompt:
                    messages = [{"role": "system", "content": system_prompt}] + messages

                # Check cache
                cache_key = self._get_cache_key(messages, model) if self.track_cache else None
                if cache_key:
                    cached = self.storage.cache_lookup(cache_key)
                    if cached:
                        span.set_attribute("cache.hit", True)
                        metrics_collector.record_cache_hit("openai")
                        return {"cached": True, "response": cached}

                    span.set_attribute("cache.hit", False)
                    metrics_collector.record_cache_miss("openai")

                metrics_collector.set_active_requests("openai", 1)

                response = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

                duration = time.time() - start_time

                # Extract response data
                usage = response.usage
                prompt_tokens = usage.prompt_tokens if usage else 0
                completion_tokens = usage.completion_tokens if usage else 0
                total_tokens = usage.total_tokens if usage else 0

                cost = self._calculate_cost(model, prompt_tokens, completion_tokens)

                # Record metrics
                metrics_collector.record_request(
                    model=model,
                    provider="openai",
                    status="success",
                    duration=duration,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost=cost,
                )

                span.set_status("ok")
                span.set_attribute("llm.prompt_tokens", prompt_tokens)
                span.set_attribute("llm.completion_tokens", completion_tokens)
                span.set_attribute("llm.cost", cost)
                span.set_attribute("llm.duration_ms", duration * 1000)

                result = {
                    "request_id": request_id,
                    "model": model,
                    "provider": "openai",
                    "status": "success",
                    "response": response.model_dump() if hasattr(response, "model_dump") else str(response),
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                    "cost_usd": cost,
                    "duration_ms": duration * 1000,
                    "trace_id": None,
                }

                # Store request
                self.storage.insert_request(result)

                # Update cache if tracking
                if cache_key:
                    self.storage.cache_insert(cache_key, "openai", cost)

                return result

        except openai.RateLimitError as e:
            metrics_collector.record_rate_limit("openai")
            metrics_collector.set_active_requests("openai", 0)

            duration = time.time() - start_time
            metrics_collector.record_request(
                model=model,
                provider="openai",
                status="rate_limit",
                duration=duration,
                error_type="rate_limit",
            )

            span.set_status("error", str(e))
            raise ValueError(f"OpenAI rate limit exceeded: {e}")

        except openai.APIError as e:
            metrics_collector.set_active_requests("openai", 0)

            duration = time.time() - start_time
            metrics_collector.record_request(
                model=model,
                provider="openai",
                status="error",
                duration=duration,
                error_type="api_error",
            )

            span.set_status("error", str(e))
            raise ValueError(f"OpenAI API error: {e}")

        finally:
            metrics_collector.set_active_requests("openai", 0)

    def embeddings(self, text: str, model: str = "text-embedding-3-small", **kwargs) -> Dict[str, Any]:
        """Create embeddings with instrumentation."""
        if not self.client:
            raise ValueError("OpenAI API key not configured")

        request_id = str(uuid.uuid4())
        start_time = time.time()

        try:
            response = self.client.embeddings.create(input=text, model=model, **kwargs)
            duration = time.time() - start_time

            metrics_collector.record_request(
                model=model,
                provider="openai",
                status="success",
                duration=duration,
                prompt_tokens=0,
                completion_tokens=0,
                cost=0.0,  # Embeddings pricing is separate
            )

            return {
                "request_id": request_id,
                "model": model,
                "provider": "openai",
                "embedding": response.data[0].embedding if response.data else [],
                "duration_ms": duration * 1000,
            }
        except Exception as e:
            duration = time.time() - start_time
            metrics_collector.record_request(
                model=model,
                provider="openai",
                status="error",
                duration=duration,
                error_type="embedding_error",
            )
            raise


class AnthropicClient:
    """Anthropic client with automatic metrics collection."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-3-5-sonnet-20241022",
        storage: Optional[Storage] = None,
    ):
        config = load_config()
        self.api_key = api_key or config.get("llm", "providers", "anthropic", "api_key") or ""
        self.default_model = model
        self.storage = storage or Storage()

        try:
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.api_key) if self.api_key else None
        except ImportError:
            self.client = None

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        """Calculate request cost based on token usage."""
        config = load_config()
        provider_config = config.get("llm", "providers", "anthropic", default={})

        cost_per_1k_input = provider_config.get("cost_per_1k_input", 0.003)
        cost_per_1k_output = provider_config.get("cost_per_1k_output", 0.015)

        input_cost = (prompt_tokens / 1000) * cost_per_1k_input
        output_cost = (completion_tokens / 1000) * cost_per_1k_output

        return input_cost + output_cost

    def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> Dict[str, Any]:
        """Make an instrumented Anthropic API call."""
        if not self.client:
            raise ValueError("Anthropic API key not configured")

        model = model or self.default_model
        request_id = str(uuid.uuid4())
        start_time = time.time()

        span = LLMSpan(
            name=f"anthropic.{model}",
            provider="anthropic",
            model=model,
            attributes={"request.id": request_id},
        )

        try:
            with span:
                metrics_collector.set_active_requests("anthropic", 1)

                messages = [{"role": "user", "content": prompt}]
                extra_kwargs = {"max_tokens": max_tokens, "temperature": temperature}
                if system_prompt:
                    extra_kwargs["system"] = system_prompt

                response = self.client.messages.create(
                    model=model,
                    messages=messages,
                    **extra_kwargs,
                    **kwargs,
                )

                duration = time.time() - start_time

                # Extract response data
                usage = response.usage
                prompt_tokens = usage.input_tokens if usage else 0
                completion_tokens = usage.output_tokens if usage else 0

                cost = self._calculate_cost(model, prompt_tokens, completion_tokens)

                # Record metrics
                metrics_collector.record_request(
                    model=model,
                    provider="anthropic",
                    status="success",
                    duration=duration,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost=cost,
                )

                span.set_status("ok")
                span.set_attribute("llm.prompt_tokens", prompt_tokens)
                span.set_attribute("llm.completion_tokens", completion_tokens)
                span.set_attribute("llm.cost", cost)

                result = {
                    "request_id": request_id,
                    "model": model,
                    "provider": "anthropic",
                    "status": "success",
                    "response": response.content[0].text if response.content else "",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                    "cost_usd": cost,
                    "duration_ms": duration * 1000,
                }

                # Store request
                self.storage.insert_request(result)

                return result

        except Exception as e:
            metrics_collector.set_active_requests("anthropic", 0)

            duration = time.time() - start_time
            metrics_collector.record_request(
                model=model,
                provider="anthropic",
                status="error",
                duration=duration,
                error_type="api_error",
            )

            span.set_status("error", str(e))
            raise ValueError(f"Anthropic API error: {e}")

        finally:
            metrics_collector.set_active_requests("anthropic", 0)


class LLMMonitor:
    """Unified LLM monitoring client."""

    def __init__(
        self,
        storage: Optional[Storage] = None,
        openai_api_key: Optional[str] = None,
        anthropic_api_key: Optional[str] = None,
    ):
        self.storage = storage or Storage()

        self.openai = OpenAIClient(
            api_key=openai_api_key,
            storage=self.storage,
        )
        self.anthropic = AnthropicClient(
            api_key=anthropic_api_key,
            storage=self.storage,
        )

    def call(
        self,
        provider: str,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Make an instrumented LLM call."""
        if provider == "openai":
            if messages:
                return self.openai.call(messages, model=model, system_prompt=system_prompt, **kwargs)
            return self.openai.call(
                [{"role": "user", "content": prompt}],
                model=model,
                system_prompt=system_prompt,
                **kwargs,
            )
        elif provider == "anthropic":
            return self.anthropic.call(
                prompt,
                system_prompt=system_prompt,
                model=model,
                **kwargs,
            )
        else:
            raise ValueError(f"Unknown provider: {provider}")
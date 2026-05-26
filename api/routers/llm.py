"""LLM proxy router with instrumentation."""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from llm_monitor import LLMMonitor

router = APIRouter(prefix="/llm", tags=["llm"])


class Message(BaseModel):
    """Chat message model."""
    role: str = Field(..., description="Role: system, user, or assistant")
    content: str = Field(..., description="Message content")


class OpenAIRequest(BaseModel):
    """OpenAI chat completion request."""
    messages: List[Message]
    model: Optional[str] = Field(None, description="Model to use (default: gpt-4o)")
    temperature: Optional[float] = Field(0.7, ge=0, le=2, description="Temperature")
    max_tokens: Optional[int] = Field(None, description="Max tokens")


class AnthropicRequest(BaseModel):
    """Anthropic message request."""
    prompt: str = Field(..., description="Prompt text")
    system_prompt: Optional[str] = Field(None, description="System prompt")
    model: Optional[str] = Field(None, description="Model to use")
    temperature: Optional[float] = Field(0.7, ge=0, le=1, description="Temperature")
    max_tokens: int = Field(4096, description="Max tokens to generate")


class GenericLLMRequest(BaseModel):
    """Generic LLM request."""
    provider: str = Field(..., description="Provider: openai or anthropic")
    prompt: Optional[str] = Field(None, description="Prompt text")
    messages: Optional[List[Message]] = Field(None, description="Chat messages")
    system_prompt: Optional[str] = Field(None, description="System prompt")
    model: Optional[str] = Field(None, description="Model to use")
    temperature: Optional[float] = Field(0.7, description="Temperature")
    max_tokens: Optional[int] = Field(None, description="Max tokens")


@router.post("/openai")
async def call_openai(request: OpenAIRequest):
    """Make an instrumented OpenAI API call."""
    monitor = LLMMonitor()

    try:
        messages = [m.model_dump() for m in request.messages]
        result = monitor.openai.call(
            messages=messages,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )

        return {
            "success": True,
            "data": {
                "response": result.get("response"),
                "model": result.get("model"),
                "usage": {
                    "prompt_tokens": result.get("prompt_tokens", 0),
                    "completion_tokens": result.get("completion_tokens", 0),
                    "total_tokens": result.get("total_tokens", 0),
                },
                "cost_usd": result.get("cost_usd", 0),
                "duration_ms": result.get("duration_ms", 0),
                "request_id": result.get("request_id"),
            },
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/anthropic")
async def call_anthropic(request: AnthropicRequest):
    """Make an instrumented Anthropic API call."""
    monitor = LLMMonitor()

    try:
        result = monitor.anthropic.call(
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )

        return {
            "success": True,
            "data": {
                "response": result.get("response"),
                "model": result.get("model"),
                "usage": {
                    "prompt_tokens": result.get("prompt_tokens", 0),
                    "completion_tokens": result.get("completion_tokens", 0),
                    "total_tokens": result.get("total_tokens", 0),
                },
                "cost_usd": result.get("cost_usd", 0),
                "duration_ms": result.get("duration_ms", 0),
                "request_id": result.get("request_id"),
            },
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/call")
async def call_generic(request: GenericLLMRequest):
    """Make an instrumented LLM call to any provider."""
    monitor = LLMMonitor()

    try:
        if request.provider not in ("openai", "anthropic"):
            raise HTTPException(status_code=400, detail=f"Unknown provider: {request.provider}")

        if request.provider == "openai" and request.messages:
            messages = [m.model_dump() for m in request.messages]
            result = monitor.openai.call(
                messages=messages,
                model=request.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
        else:
            prompt = request.prompt or (request.messages[-1].content if request.messages else "")
            if request.provider == "openai":
                messages = [m.model_dump() for m in request.messages] if request.messages else [{"role": "user", "content": prompt}]
                result = monitor.openai.call(
                    messages=messages,
                    model=request.model,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    system_prompt=request.system_prompt,
                )
            else:
                result = monitor.anthropic.call(
                    prompt=prompt,
                    system_prompt=request.system_prompt,
                    model=request.model,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens or 4096,
                )

        return {
            "success": True,
            "provider": request.provider,
            "data": {
                "response": result.get("response"),
                "model": result.get("model"),
                "usage": {
                    "prompt_tokens": result.get("prompt_tokens", 0),
                    "completion_tokens": result.get("completion_tokens", 0),
                    "total_tokens": result.get("total_tokens", 0),
                },
                "cost_usd": result.get("cost_usd", 0),
                "duration_ms": result.get("duration_ms", 0),
                "request_id": result.get("request_id"),
            },
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
import ast
import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any
import httpx

from app.core.config import settings


@dataclass
class LLMConfig:
    base_url: str
    api_key: str
    model: str

    @property
    def configured(self) -> bool:
        return bool(self.base_url.strip() and self.model.strip() and (self.api_key.strip() or "localhost" in self.base_url or "127.0.0.1" in self.base_url))


def _mask_key(key: str) -> str:
    k = key.strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "*" * len(k)
    return f"{k[:4]}...{k[-4:]}"


def extract_json_payload(raw_text: str) -> Any:
    """Parse JSON from an LLM response, tolerating markdown fences, trailing commas, and minor syntax quirks."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    # Locate outermost JSON object or array if surrounded by prose
    start_obj = text.find("{")
    start_arr = text.find("[")
    starts = [i for i in (start_obj, start_arr) if i != -1]
    if starts:
        start = min(starts)
        end = max(text.rfind("}"), text.rfind("]"))
        if end > start:
            text = text[start : end + 1]

    # Remove trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", text)

    for candidate in (text, cleaned):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Fallback: Python literal dict/list (e.g. single quotes)
    try:
        parsed = ast.literal_eval(cleaned)
        if isinstance(parsed, (dict, list)):
            return parsed
    except Exception:
        pass

    raise json.JSONDecodeError("Unable to parse LLM JSON response", cleaned, 0)


class LLMService:
    """Universal OpenAI-compatible chat completion client (supports Gemini, DeepSeek, OpenAI, Ollama, etc.)."""

    def load_config(self) -> LLMConfig:
        cfg_file = settings.llm_config_file
        if cfg_file.exists():
            try:
                data = json.loads(cfg_file.read_text(encoding="utf-8"))
                return LLMConfig(
                    base_url=str(data.get("base_url", "")).strip(),
                    api_key=str(data.get("api_key", "")).strip(),
                    model=str(data.get("model", "")).strip(),
                )
            except Exception:
                pass
        return LLMConfig(
            base_url=settings.llm_base_url.strip(),
            api_key=settings.llm_api_key.strip(),
            model=settings.llm_model.strip(),
        )

    def save_config(self, base_url: str, model: str, api_key: str | None = None) -> LLMConfig:
        existing = self.load_config()
        resolved_key = existing.api_key if (api_key is None or not api_key.strip()) else api_key.strip()
        cfg = LLMConfig(
            base_url=base_url.strip().rstrip("/"),
            api_key=resolved_key,
            model=model.strip(),
        )
        cfg_file = settings.llm_config_file
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps(
                {
                    "base_url": cfg.base_url,
                    "api_key": cfg.api_key,
                    "model": cfg.model,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return cfg

    def get_public_config(self) -> dict[str, Any]:
        cfg = self.load_config()
        return {
            "configured": cfg.configured,
            "base_url": cfg.base_url,
            "model": cfg.model,
            "api_key_masked": _mask_key(cfg.api_key),
        }

    async def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> Any:
        last_err: Exception | None = None
        for attempt in range(2):
            text = await self.chat_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
            )
            try:
                return extract_json_payload(text)
            except json.JSONDecodeError as exc:
                last_err = exc
                if attempt == 0:
                    await asyncio.sleep(1.0)
        raise last_err or RuntimeError("LLM returned invalid JSON")

    async def chat_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> str:
        cfg = self.load_config()
        if not cfg.configured:
            raise RuntimeError("大模型 API 尚未配置，请先在“云盘与设置”页面填写 Base URL、模型名和 API Key。")

        endpoint = cfg.base_url
        if not endpoint.endswith("/chat/completions"):
            endpoint = f"{endpoint}/chat/completions"

        headers = {"Content-Type": "application/json"}
        if cfg.api_key:
            headers["Authorization"] = f"Bearer {cfg.api_key}"

        payload = {
            "model": cfg.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        max_attempts = 5
        last_error = ""
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            for attempt in range(max_attempts):
                try:
                    resp = await client.post(endpoint, headers=headers, json=payload)
                except httpx.HTTPError as exc:
                    err_name = type(exc).__name__
                    err_detail = str(exc).strip()
                    last_error = f"{err_name}: {err_detail}" if err_detail else err_name
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(min(25.0, 3.0 * (2**attempt)))
                        continue
                    raise RuntimeError(f"LLM API 网络/超时错误 ({last_error})") from exc

                if resp.status_code == 429 or resp.status_code >= 500:
                    last_error = f"HTTP {resp.status_code}: {resp.text[:400]}"
                    if attempt < max_attempts - 1:
                        retry_after = resp.headers.get("Retry-After", "").strip()
                        try:
                            wait_sec = min(30.0, max(2.0, float(retry_after)))
                        except ValueError:
                            wait_sec = min(25.0, 3.0 * (2**attempt))
                        await asyncio.sleep(wait_sec)
                        continue
                    raise RuntimeError(f"LLM API 请求失败 ({last_error})")
                if resp.status_code >= 400:
                    raise RuntimeError(f"LLM API 请求失败 (HTTP {resp.status_code}): {resp.text[:400]}")
                data = resp.json()
                break

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("LLM API 未返回有效内容。")
        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return str(content).strip()

    async def test_connection(self) -> dict[str, Any]:
        cfg = self.load_config()
        try:
            reply = await self.chat_text(
                system_prompt="You are a concise assistant.",
                user_prompt="Reply with exactly: OK",
                temperature=0.0,
            )
            return {"ok": True, "model": cfg.model, "reply": reply[:120], "error": ""}
        except Exception as exc:
            return {"ok": False, "model": cfg.model, "reply": "", "error": str(exc)[:400]}


llm_service = LLMService()

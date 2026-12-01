import json

import httpx

from backend.app.config import Settings
from backend.app.llm import DeepSeekProvider, make_provider, provider_name


def _settings(**kw):
    return Settings(_env_file=None, deepseek_api_key="k", gemini_api_key=None, **kw)


def test_deepseek_por_defecto_con_clave():
    assert provider_name(_settings()) == "deepseek"


def test_deepseek_json_y_texto():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append(body)
        content = '{"a": 1}' if body.get("response_format") else "hola"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": "stop"}]})

    llm = make_provider(_settings(), httpx.MockTransport(handler))
    assert isinstance(llm, DeepSeekProvider)
    assert llm.generate("sys", [{"role": "user", "content": "x"}]) == "hola"
    assert llm.generate("sys", [{"role": "user", "content": "x"}], schema={"type": "object"}) == {"a": 1}
    assert seen[0]["model"] == "deepseek-chat" and "JSON" in seen[1]["messages"][0]["content"]

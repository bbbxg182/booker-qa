"""Allure 报告辅助：把 HTTP 交互作为附件挂到用例上。

目的是让报告本身成为证据——点开 DEF-002 那条用例，能直接看到
服务端返回的 `0NaN-aN-aN`，而不是只看到一句断言失败的提示。
"""

import json

import allure


def _truncate(value, limit=2000):
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... (已截断，原始长度 {len(text)} 字符)"


def attach_exchange(method, path, payload, response):
    """记录一次请求/响应交互。"""
    request_dump = {"method": method, "path": path, "payload": payload}
    response_dump = {
        "status": response.status_code,
        "body": _safe_json(response),
    }

    allure.attach(
        _truncate(request_dump),
        name=f"{method} {path} — 请求",
        attachment_type=allure.attachment_type.JSON,
    )
    allure.attach(
        _truncate(response_dump),
        name=f"{method} {path} — 实际响应 (status={response.status_code})",
        attachment_type=allure.attachment_type.JSON,
    )


def _safe_json(response):
    try:
        return response.json()
    except Exception:
        return response.text[:500]


def attach_expectation(text):
    """记录期望行为，与上面两条实际交互并排显示。"""
    allure.attach(
        text,
        name="期望行为",
        attachment_type=allure.attachment_type.TEXT,
    )

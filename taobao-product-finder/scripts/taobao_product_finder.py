#!/usr/bin/env python3
"""按购买需求查找并对比淘宝/天猫商品。"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime as dt
import hashlib
import hmac
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Iterable


TOP_ENDPOINT = "https://eco.taobao.com/router/rest"
TAOBAO_SEARCH_URL = "https://s.taobao.com/search"
JUSTONE_BASE_URL = "https://api.justoneapi.com"
DETAIL_FIELDS = "item,price,delivery,skuBase,skuCore,trade,feature,props"


def get_env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value:
        return value
    if os.environ.get("TAOBAO_PRODUCT_FINDER_DISABLE_USER_ENV", "").lower() in {"1", "true", "yes"}:
        return default
    if os.name != "nt":
        return default
    try:
        import winreg
    except ImportError:
        return default
    locations = [
        (winreg.HKEY_CURRENT_USER, "Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    ]
    for root, path in locations:
        try:
            with winreg.OpenKey(root, path) as key:
                value, _ = winreg.QueryValueEx(key, name)
                if value:
                    return str(value)
        except OSError:
            continue
    return default


class ProviderUnavailable(RuntimeError):
    def __init__(self, provider: str, message: str, missing: list[str] | None = None):
        super().__init__(message)
        self.provider = provider
        self.missing = missing or []


@dataclass
class QueryCriteria:
    query: str
    keyword: str
    terms: list[str] = field(default_factory=list)
    item_ids: list[str] = field(default_factory=list)
    min_price: float | None = None
    max_price: float | None = None
    tmall_only: bool = False
    need_free_shipment: bool = False
    sort: str = "relevance"


@dataclass
class ProductCandidate:
    item_id: str = ""
    title: str = ""
    price: float | None = None
    original_price: float | None = None
    volume: int | None = None
    shop_title: str = ""
    seller_id: str = ""
    location: str = ""
    item_url: str = ""
    image_url: str = ""
    small_images: list[str] = field(default_factory=list)
    is_tmall: bool = False
    source: str = ""
    matched_terms: list[str] = field(default_factory=list)
    missing_terms: list[str] = field(default_factory=list)
    score: float = 0.0
    recommendation: str = ""
    warnings: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def public_dict(self, include_raw: bool = False) -> dict[str, Any]:
        data = dataclasses.asdict(self)
        if not include_raw:
            data.pop("raw", None)
        return data


@dataclass
class SearchReport:
    query: str
    criteria: QueryCriteria
    provider: str
    products: list[ProductCandidate]
    warnings: list[str] = field(default_factory=list)
    fallback_url: str = ""


@dataclass
class BomItem:
    index: int
    raw_text: str
    name: str
    spec: str = ""
    quantity: float = 1.0
    unit: str = ""
    priority: str = ""
    note: str = ""


@dataclass
class BomLine:
    item: BomItem
    report: SearchReport
    selected: ProductCandidate | None = None
    subtotal: float | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class BomReport:
    source: str
    items: list[BomItem]
    lines: list[BomLine]
    warnings: list[str] = field(default_factory=list)

    @property
    def total_known(self) -> float:
        return round(sum(line.subtotal or 0 for line in self.lines), 2)

    @property
    def unknown_count(self) -> int:
        return sum(1 for line in self.lines if line.subtotal is None)


def extract_item_ids(text: str) -> list[str]:
    ids: list[str] = []
    patterns = [
        r"(?:[?&](?:id|item_id|itemId|num_iid)=)(\d{8,})",
        r"(?:item_id|itemId|num_iid|id)\s*[:=]\s*(\d{8,})",
        r"(?:item|detail)[^\d]{0,12}(\d{8,})",
    ]
    for pattern in patterns:
        ids.extend(re.findall(pattern, text, flags=re.I))
    if re.fullmatch(r"\s*\d{8,}\s*", text):
        ids.append(text.strip())
    return list(dict.fromkeys(ids))


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"\d+(?:\.\d+)?", str(value).replace(",", ""))
    return float(match.group(0)) if match else None


def parse_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value).replace(",", "").strip()
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None
    num = float(match.group(0))
    if "万" in text:
        num *= 10000
    elif re.search(r"\bk\b", text, flags=re.I):
        num *= 1000
    return int(num)


def parse_requirement(
    query: str,
    min_price: float | None = None,
    max_price: float | None = None,
    tmall_only: bool = False,
    need_free_shipment: bool = False,
    sort: str = "relevance",
) -> QueryCriteria:
    text = query.strip()
    inferred_min, inferred_max = min_price, max_price

    range_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|~|到|至)\s*(\d+(?:\.\d+)?)\s*(?:元|块|rmb|RMB|¥)?", text)
    if range_match:
        inferred_min = inferred_min if inferred_min is not None else float(range_match.group(1))
        inferred_max = inferred_max if inferred_max is not None else float(range_match.group(2))

    max_patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:元|块|rmb|RMB|¥)?\s*(?:以内|以下|内|封顶)",
        r"(?:不超过|低于|小于|<=|under|below|max)\s*¥?\s*(\d+(?:\.\d+)?)",
    ]
    for pattern in max_patterns:
        match = re.search(pattern, text, flags=re.I)
        if match and inferred_max is None:
            inferred_max = float(match.group(1))

    min_patterns = [
        r"(?:大于|高于|>=|over|above|min)\s*¥?\s*(\d+(?:\.\d+)?)",
        r"(\d+(?:\.\d+)?)\s*(?:元|块|rmb|RMB|¥)?\s*(?:以上|起)",
    ]
    for pattern in min_patterns:
        match = re.search(pattern, text, flags=re.I)
        if match and inferred_min is None:
            inferred_min = float(match.group(1))

    inferred_tmall = tmall_only or bool(re.search(r"天猫|旗舰店|tmall", text, flags=re.I))
    inferred_free_ship = need_free_shipment or bool(re.search(r"包邮|免邮|free\s*shipping", text, flags=re.I))
    item_ids = extract_item_ids(text)

    keyword = build_keyword(text)
    terms = extract_terms(keyword)
    if not keyword and item_ids:
        keyword = item_ids[0]

    return QueryCriteria(
        query=query,
        keyword=keyword,
        terms=terms,
        item_ids=item_ids,
        min_price=inferred_min,
        max_price=inferred_max,
        tmall_only=inferred_tmall,
        need_free_shipment=inferred_free_ship,
        sort=sort,
    )


def build_keyword(text: str) -> str:
    cleaned = re.sub(r"https?://\S+", " ", text)
    cleaned = re.sub(r"(?:[?&](?:id|item_id|itemId|num_iid)=)\d{8,}", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\d+(?:\.\d+)?\s*(?:元|块|rmb|RMB|¥)\s*(?:以内|以下|以上|内|封顶|起)?", " ", cleaned)
    cleaned = re.sub(r"(?:不超过|低于|小于|大于|高于|<=|>=|under|below|max|min)\s*¥?\s*\d+(?:\.\d+)?", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(?:帮我|我要|我想买|找|搜索|淘宝|天猫|商品|优先|最好|对比|推荐)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"(?:帮我|我要|我想买|找一下|找|搜索|淘宝|天猫|商品|优先|最好|对比|推荐|包邮|免邮)", " ", cleaned)
    cleaned = re.sub(r"[，。；;,!！?？()\[\]{}<>]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_terms(keyword: str) -> list[str]:
    lowered = keyword.lower()
    terms: list[str] = []
    terms.extend(re.findall(r"\d+(?:\.\d+)?\s*(?:v|a|w|mah|ah|mm|cm|kg|g|hz|mhz|ghz|gb|tb)", lowered))
    terms.extend(re.findall(r"[a-z][a-z0-9+\-.]{1,}", lowered))
    terms.extend(re.findall(r"[\u4e00-\u9fff]{2,}", keyword))
    stop = {"包邮", "优先", "以内", "以下", "以上", "一个", "一款", "模块", "商品"}
    normalized = []
    for term in terms:
        compact = re.sub(r"\s+", "", term.lower())
        if compact and compact not in stop and compact not in normalized:
            normalized.append(compact)
    return normalized[:12]


def browser_search_url(criteria: QueryCriteria) -> str:
    if criteria.item_ids and (not criteria.keyword or criteria.keyword == criteria.item_ids[0]):
        return f"https://item.taobao.com/item.htm?id={criteria.item_ids[0]}"
    query = criteria.keyword or criteria.query
    return TAOBAO_SEARCH_URL + "?" + urllib.parse.urlencode({"q": query})


def parse_bom_items(text: str) -> list[BomItem]:
    items: list[BomItem] = []
    for raw_line in text.splitlines():
        cleaned = clean_bom_line(raw_line)
        if not cleaned:
            continue
        item = parse_bom_item(cleaned, len(items) + 1)
        if item.name:
            items.append(item)
    if not items and text.strip():
        items.append(parse_bom_item(text.strip(), 1))
    return items


def clean_bom_line(line: str) -> str:
    text = line.strip()
    if not text or text.startswith("```"):
        return ""
    if re.fullmatch(r"[-:| ]+", text):
        return ""
    if text.startswith("#"):
        return ""
    if re.search(r"(清单|BOM|用途|备注|先搜这个|建议买)[:：]\s*$", text, flags=re.I):
        return ""
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)、]|[（(]\d+[）)])\s*", "", text)
    text = re.sub(r"^\[[ xX]\]\s*", "", text)
    return text.strip()


def parse_bom_item(text: str, index: int) -> BomItem:
    body, quantity, unit = split_bom_quantity(text)
    priority = ""
    priority_match = re.search(r"(优先[^，,；;。]+)", body)
    if priority_match:
        priority = priority_match.group(1).strip()
        body = (body[: priority_match.start()] + body[priority_match.end() :]).strip()
    body = re.sub(r"[，,；;。]+$", "", body).strip()
    spec = extract_bom_spec(body)
    return BomItem(
        index=index,
        raw_text=text,
        name=body or text,
        spec=spec,
        quantity=quantity,
        unit=unit,
        priority=priority,
        note="" if body == text else text,
    )


def split_bom_quantity(text: str) -> tuple[str, float, str]:
    patterns = [
        r"^(?P<body>.+?)\s*(?:[xX×*]\s*)(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>对|个|件|只|套|米|m|根|条|片|包|卷|盒|pcs|PCS)?\s*$",
        r"^(?P<body>.+?)\s+(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>对|个|件|只|套|米|m|根|条|片|包|卷|盒|pcs|PCS)\s*$",
        r"^(?P<body>.+?)\s+数量[:：]?\s*(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>对|个|件|只|套|米|m|根|条|片|包|卷|盒|pcs|PCS)?\s*$",
    ]
    for pattern in patterns:
        match = re.match(pattern, text, flags=re.I)
        if match:
            return match.group("body").strip(), float(match.group("qty")), match.group("unit") or ""
    return text.strip(), 1.0, ""


def extract_bom_spec(text: str) -> str:
    patterns = [
        r"\bJST\b",
        r"\bPH\d+(?:\.\d+)?\b",
        r"\b\d+(?:\.\d+)?\s*(?:AWG|V|A|W|P|mm|cm|mAh|Ah)\b",
        r"\b(?:Type-C|USB-C|DC-DC|LM\d+|MP\d+)\b",
    ]
    specs: list[str] = []
    for pattern in patterns:
        for match in re.findall(pattern, text, flags=re.I):
            value = re.sub(r"\s+", "", str(match))
            if value and value not in specs:
                specs.append(value)
    return " ".join(specs)


def format_quantity(value: float, unit: str = "") -> str:
    number = f"{value:g}"
    return f"{number}{unit}" if unit else number


class BaseProvider:
    name = "base"

    def search(self, criteria: QueryCriteria, limit: int) -> tuple[list[ProductCandidate], list[str]]:
        raise NotImplementedError


class OfficialProvider(BaseProvider):
    name = "official"

    def __init__(
        self,
        app_key: str | None = None,
        app_secret: str | None = None,
        adzone_id: str | None = None,
        endpoint: str = TOP_ENDPOINT,
        timeout: int = 30,
        detail_limit: int = 5,
        sign_method: str = "hmac",
    ):
        self.app_key = app_key or get_env("TAOBAO_APP_KEY")
        self.app_secret = app_secret or get_env("TAOBAO_APP_SECRET")
        self.adzone_id = adzone_id or get_env("TAOBAO_ADZONE_ID")
        self.endpoint = endpoint
        self.timeout = timeout
        self.detail_limit = max(0, detail_limit)
        self.sign_method = sign_method

    def missing_for_search(self) -> list[str]:
        missing = []
        if not self.app_key:
            missing.append("TAOBAO_APP_KEY")
        if not self.app_secret:
            missing.append("TAOBAO_APP_SECRET")
        if not self.adzone_id:
            missing.append("TAOBAO_ADZONE_ID")
        return missing

    def missing_for_detail(self) -> list[str]:
        missing = []
        if not self.app_key:
            missing.append("TAOBAO_APP_KEY")
        if not self.app_secret:
            missing.append("TAOBAO_APP_SECRET")
        return missing

    def can_search(self, criteria: QueryCriteria) -> bool:
        if criteria.item_ids and not criteria.keyword:
            return not self.missing_for_detail()
        return not self.missing_for_search()

    def search(self, criteria: QueryCriteria, limit: int) -> tuple[list[ProductCandidate], list[str]]:
        warnings: list[str] = []
        candidates: list[ProductCandidate] = []

        if criteria.keyword:
            missing = self.missing_for_search()
            if missing:
                raise ProviderUnavailable(self.name, "官方物料搜索凭证缺失。", missing)
            payload = self._material_search(criteria, limit)
            candidates = self._normalize_material_response(payload)
        elif criteria.item_ids:
            missing = self.missing_for_detail()
            if missing:
                raise ProviderUnavailable(self.name, "官方详情接口凭证缺失。", missing)

        if criteria.item_ids:
            existing_ids = {candidate.item_id for candidate in candidates if candidate.item_id}
            for item_id in criteria.item_ids:
                if item_id in existing_ids:
                    continue
                detail = self._safe_detail(item_id, warnings)
                if detail:
                    candidates.append(detail)

        for candidate in candidates[: self.detail_limit]:
            if not candidate.item_id:
                continue
            detail = self._safe_detail(candidate.item_id, warnings)
            if detail:
                merge_candidate(candidate, detail)

        return candidates, warnings

    def _material_search(self, criteria: QueryCriteria, limit: int) -> dict[str, Any]:
        params: dict[str, Any] = {
            "page_size": max(1, min(limit, 100)),
            "page_no": 1,
            "platform": 1,
            "adzone_id": self.adzone_id,
            "material_id": 2836,
            "q": criteria.keyword,
        }
        if criteria.min_price is not None:
            params["start_price"] = criteria.min_price
        if criteria.max_price is not None:
            params["end_price"] = criteria.max_price
        if criteria.tmall_only:
            params["is_tmall"] = "true"
        if criteria.need_free_shipment:
            params["need_free_shipment"] = "true"
        sort_value = official_sort(criteria.sort)
        if sort_value:
            params["sort"] = sort_value
        return self._call_top("taobao.tbk.dg.material.optional", params)

    def _safe_detail(self, item_id: str, warnings: list[str]) -> ProductCandidate | None:
        try:
            payload = self._call_top(
                "taobao.item.detail.get",
                {"item_id": item_id, "fields": DETAIL_FIELDS},
            )
            return self._normalize_detail_response(payload, item_id)
        except Exception as exc:  # noqa: BLE001 - keep API errors as warnings in reports.
            warnings.append(f"Detail lookup failed for {item_id}: {exc}")
            return None

    def _call_top(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        common: dict[str, Any] = {
            "method": method,
            "app_key": self.app_key,
            "timestamp": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S"),
            "format": "json",
            "v": "2.0",
            "sign_method": self.sign_method,
        }
        request_params = {**common, **{k: v for k, v in params.items() if v is not None}}
        request_params["sign"] = top_sign(request_params, self.app_secret, self.sign_method)
        data = urllib.parse.urlencode(request_params).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code}: {detail[:300]}") from exc
        payload = json.loads(body)
        if "error_response" in payload:
            error = payload["error_response"]
            raise RuntimeError(f"{error.get('sub_code') or error.get('code')}: {error.get('sub_msg') or error.get('msg')}")
        return payload

    def _normalize_material_response(self, payload: dict[str, Any]) -> list[ProductCandidate]:
        root = payload.get("tbk_dg_material_optional_response", payload)
        items = first_list(root, ["map_data", "result_list", "results", "items", "item"])
        return [candidate_from_mapping(item, self.name) for item in items if isinstance(item, dict)]

    def _normalize_detail_response(self, payload: dict[str, Any], item_id: str) -> ProductCandidate:
        root = payload.get("item_detail_get_response", payload)
        data = root.get("data", root)
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                data = {"detail_text": data}
        candidate = candidate_from_mapping(data if isinstance(data, dict) else {}, self.name)
        candidate.item_id = candidate.item_id or item_id
        candidate.item_url = candidate.item_url or f"https://item.taobao.com/item.htm?id={item_id}"
        return candidate


class JustOneApiProvider(BaseProvider):
    name = "justoneapi"

    def __init__(self, token: str | None = None, base_url: str | None = None, timeout: int = 60):
        self.token = token or get_env("JUSTONEAPI_TOKEN")
        self.base_url = (base_url or get_env("JUSTONEAPI_BASE_URL") or JUSTONE_BASE_URL).rstrip("/")
        self.timeout = timeout

    def search(self, criteria: QueryCriteria, limit: int) -> tuple[list[ProductCandidate], list[str]]:
        if not self.token:
            raise ProviderUnavailable(self.name, "Just One API token 缺失。", ["JUSTONEAPI_TOKEN"])
        if criteria.item_ids and (not criteria.keyword or criteria.keyword in criteria.item_ids):
            products = []
            for item_id in criteria.item_ids[:limit]:
                detail = self._detail(item_id)
                if detail:
                    products.append(detail)
            return products, []
        params: dict[str, Any] = {
            "token": self.token,
            "keyword": criteria.keyword or criteria.query,
            "page": 1,
        }
        if criteria.tmall_only:
            params["tmall"] = "true"
        if criteria.min_price is not None:
            params["startPrice"] = str(criteria.min_price)
        if criteria.max_price is not None:
            params["endPrice"] = str(criteria.max_price)
        sort_value = justone_sort(criteria.sort)
        if sort_value:
            params["sort"] = sort_value
        payload = self._get("/api/taobao/search-item-list/v1", params)
        warnings = business_warnings(payload)
        items = first_list(payload.get("data", payload), ["items", "itemList", "list", "result", "results", "data"])
        products = [candidate_from_mapping(item, self.name) for item in items[:limit] if isinstance(item, dict)]

        if not products and criteria.item_ids:
            for item_id in criteria.item_ids[:limit]:
                detail = self._detail(item_id)
                if detail:
                    products.append(detail)
        return products, warnings

    def _detail(self, item_id: str) -> ProductCandidate | None:
        payload = self._get("/api/taobao/get-item-detail/v4", {"token": self.token, "itemId": item_id})
        data = payload.get("data", payload)
        candidate = candidate_from_mapping(data if isinstance(data, dict) else {}, self.name)
        candidate.item_id = candidate.item_id or item_id
        candidate.item_url = candidate.item_url or f"https://item.taobao.com/item.htm?id={item_id}"
        return candidate

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = self.base_url + path + "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"User-Agent": "taobao-product-finder/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Just One API HTTP {exc.code}: {detail[:300]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Just One API connection failed: {exc.reason}") from exc
        code = payload.get("code")
        if code not in (None, 0, "0"):
            raise RuntimeError(f"Just One API code {code}: {payload.get('message') or payload.get('msg')}")
        return payload


class OneboundProvider(BaseProvider):
    name = "onebound"

    def search(self, criteria: QueryCriteria, limit: int) -> tuple[list[ProductCandidate], list[str]]:
        missing = []
        if not get_env("ONEBOUND_KEY"):
            missing.append("ONEBOUND_KEY")
        if not get_env("ONEBOUND_ENDPOINT"):
            missing.append("ONEBOUND_ENDPOINT")
        raise ProviderUnavailable(
            self.name,
            "Onebound provider 已预留；拿到账户专属 endpoint 文档后再启用。",
            missing,
        )


class BrowserAssistProvider(BaseProvider):
    name = "browser_assist"

    def search(self, criteria: QueryCriteria, limit: int) -> tuple[list[ProductCandidate], list[str]]:
        return [], ["API 搜索不可用。请打开浏览器备用链接，并人工确认页面可见商品信息。"]


def top_sign(params: dict[str, Any], secret: str, sign_method: str = "hmac") -> str:
    sign_params = {k: v for k, v in params.items() if k != "sign" and v is not None}
    payload = "".join(f"{key}{sign_params[key]}" for key in sorted(sign_params))
    method = sign_method.lower()
    if method == "hmac":
        return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.md5).hexdigest().upper()
    if method == "md5":
        return hashlib.md5((secret + payload + secret).encode("utf-8")).hexdigest().upper()
    raise ValueError(f"Unsupported sign method: {sign_method}")


def official_sort(sort: str) -> str:
    return {
        "sales_desc": "total_sales_des",
        "price_asc": "price_asc",
        "price_desc": "price_des",
        "match": "match",
        "relevance": "match",
    }.get(sort, "match")


def justone_sort(sort: str) -> str:
    return {
        "sales_desc": "_sale",
        "price_asc": "bid",
        "price_desc": "_bid",
        "match": "_coefp",
        "relevance": "_coefp",
    }.get(sort, "_coefp")


def first_list(data: Any, preferred_keys: list[str]) -> list[Any]:
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    for key in preferred_keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = first_list(value, preferred_keys)
            if nested:
                return nested
    for value in data.values():
        nested = first_list(value, preferred_keys)
        if nested:
            return nested
    return []


def pick(mapping: dict[str, Any], keys: Iterable[str]) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    lowered = {str(k).lower(): v for k, v in mapping.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value not in (None, ""):
            return value
    return None


def candidate_from_mapping(mapping: dict[str, Any], source: str) -> ProductCandidate:
    flat = flatten_mapping(mapping)
    item_id = str(pick(flat, ["item_id", "itemId", "num_iid", "numIid", "id"]) or "")
    url = str(pick(flat, ["item_url", "itemUrl", "url", "detail_url", "detailUrl", "auctionUrl"]) or "")
    if not url and item_id:
        url = f"https://item.taobao.com/item.htm?id={item_id}"
    small_images = pick(flat, ["small_images", "smallImages", "images", "image_urls"]) or []
    if isinstance(small_images, str):
        small_images = [part for part in re.split(r"[,;\s]+", small_images) if part.startswith("http")]
    user_type = str(pick(flat, ["user_type", "userType", "shop_type", "shopType"]) or "")
    title = str(pick(flat, ["title", "name", "itemName", "item_name", "item_title", "itemTitle", "short_title"]) or "")
    candidate = ProductCandidate(
        item_id=item_id,
        title=title,
        price=parse_float(pick(flat, ["zk_final_price", "zkFinalPrice", "priceZKYuanDouble", "discntPriceYuan", "price", "sale_price", "salePrice", "actual_price"])),
        original_price=parse_float(pick(flat, ["reserve_price", "reservePrice", "original_price", "orig_price", "originPrice"])),
        volume=parse_int(pick(flat, ["volume", "sales", "sale", "sold", "orderPayUV", "total_sales", "totalSales"])),
        shop_title=str(pick(flat, ["shop_title", "shopTitle", "shop_name", "shopName", "nick", "seller_nick"]) or ""),
        seller_id=str(pick(flat, ["seller_id", "sellerId", "sellerIdStr"]) or ""),
        location=str(pick(flat, ["provcity", "itemLoc", "itemloc", "location", "area"]) or ""),
        item_url=url,
        image_url=str(pick(flat, ["pict_url", "pic_url", "picUrlFull", "picUrl", "image", "image_url", "mainPic", "white_image"]) or ""),
        small_images=small_images if isinstance(small_images, list) else [],
        is_tmall=user_type == "1" or "天猫" in title or "tmall" in url.lower(),
        source=source,
        raw=mapping,
    )
    if not candidate.title:
        candidate.warnings.append("Missing title")
    if candidate.price is None:
        candidate.warnings.append("Missing price")
    return candidate


def flatten_mapping(mapping: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}

    def walk(prefix: str, value: Any) -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                walk(str(child_key), child_value)
        elif prefix not in flat:
            flat[prefix] = value

    walk("", mapping)
    return flat


def merge_candidate(base: ProductCandidate, detail: ProductCandidate) -> None:
    for field_name in [
        "title",
        "price",
        "original_price",
        "volume",
        "shop_title",
        "seller_id",
        "location",
        "item_url",
        "image_url",
        "small_images",
    ]:
        if not getattr(base, field_name) and getattr(detail, field_name):
            setattr(base, field_name, getattr(detail, field_name))
    base.raw.setdefault("detail", detail.raw)
    base.warnings = list(dict.fromkeys(base.warnings + detail.warnings))


def rank_products(criteria: QueryCriteria, products: list[ProductCandidate], limit: int) -> list[ProductCandidate]:
    max_volume = max([product.volume or 0 for product in products] or [0])
    for product in products:
        title_text = (product.title or "").lower().replace(" ", "")
        product.matched_terms = [term for term in criteria.terms if term in title_text]
        product.missing_terms = [term for term in criteria.terms if term not in title_text]
        match_score = len(product.matched_terms) / max(len(criteria.terms), 1)
        price_score = price_fit_score(product.price, criteria)
        volume_score = 0.0
        if product.volume and max_volume:
            volume_score = math.log1p(product.volume) / math.log1p(max_volume)
        shop_score = 1.0 if product.is_tmall else 0.6 if product.shop_title else 0.2
        info_fields = [product.title, product.price, product.shop_title, product.item_url, product.image_url]
        info_score = sum(1 for value in info_fields if value) / len(info_fields)
        product.score = round((match_score * 45) + (price_score * 20) + (volume_score * 15) + (shop_score * 15) + (info_score * 5), 2)
        product.recommendation = recommendation_for(product, criteria)
    return sorted(products, key=lambda item: item.score, reverse=True)[:limit]


def price_fit_score(price: float | None, criteria: QueryCriteria) -> float:
    if price is None:
        return 0.2
    if criteria.min_price is not None and price < criteria.min_price:
        return 0.4
    if criteria.max_price is not None:
        if price <= criteria.max_price:
            return 1.0
        over = price - criteria.max_price
        return max(0.0, 1.0 - (over / max(criteria.max_price, 1.0)))
    return 0.7


def recommendation_for(product: ProductCandidate, criteria: QueryCriteria) -> str:
    notes = []
    if product.matched_terms:
        notes.append("匹配 " + ", ".join(product.matched_terms[:4]))
    if criteria.max_price is not None and product.price is not None:
        notes.append("符合预算" if product.price <= criteria.max_price else "超出预算")
    if product.is_tmall:
        notes.append("天猫店铺信号")
    if product.volume:
        notes.append(f"销量/付款人数 {product.volume}")
    return "；".join(notes) or "需要人工确认"


def business_warnings(payload: dict[str, Any]) -> list[str]:
    warnings = []
    code = payload.get("code")
    if code not in (None, 0, "0"):
        warnings.append(f"Provider 业务码 {code}: {payload.get('message') or payload.get('msg')}")
    return warnings


def select_provider(name: str, criteria: QueryCriteria, timeout: int, detail_limit: int, sign_method: str) -> BaseProvider:
    if name == "thirdparty":
        return JustOneApiProvider(timeout=timeout)
    if name == "official":
        return OfficialProvider(timeout=timeout, detail_limit=detail_limit, sign_method=sign_method)
    if name == "justoneapi":
        return JustOneApiProvider(timeout=timeout)
    if name == "onebound":
        return OneboundProvider()
    if name == "browser_assist":
        return BrowserAssistProvider()

    preferred = get_env("TAOBAO_PRODUCT_PROVIDER").lower()
    if preferred in {"justoneapi", "thirdparty"}:
        return JustOneApiProvider(timeout=timeout)
    if preferred == "browser_assist":
        return BrowserAssistProvider()
    if preferred == "official":
        return OfficialProvider(timeout=timeout, detail_limit=detail_limit, sign_method=sign_method)

    official = OfficialProvider(timeout=timeout, detail_limit=detail_limit, sign_method=sign_method)
    if official.can_search(criteria):
        return official
    if get_env("JUSTONEAPI_TOKEN"):
        return JustOneApiProvider(timeout=timeout)
    return BrowserAssistProvider()


def run_pipeline(args: argparse.Namespace) -> SearchReport:
    criteria = parse_requirement(
        args.query,
        min_price=args.min_price,
        max_price=args.max_price,
        tmall_only=args.tmall_only,
        need_free_shipment=args.need_free_shipment,
        sort=args.sort,
    )
    provider = select_provider(args.provider, criteria, args.timeout, args.detail_limit, args.sign_method)
    warnings: list[str] = []
    fallback_url = browser_search_url(criteria)
    try:
        products, provider_warnings = provider.search(criteria, args.top_n)
        warnings.extend(provider_warnings)
    except ProviderUnavailable as exc:
        warnings.append(str(exc))
        if exc.missing:
            warnings.append("缺少配置：" + ", ".join(exc.missing))
        provider = BrowserAssistProvider()
        products, provider_warnings = provider.search(criteria, args.top_n)
        warnings.extend(provider_warnings)

    ranked = rank_products(criteria, products, args.top_n)
    if not ranked:
        warnings.append("没有返回可归一化的商品；请使用备用链接人工确认。")
    return SearchReport(
        query=args.query,
        criteria=criteria,
        provider=provider.name,
        products=ranked,
        warnings=list(dict.fromkeys(warnings)),
        fallback_url=fallback_url,
    )


def read_bom_source(args: argparse.Namespace) -> str:
    parts: list[str] = []
    if getattr(args, "input_path", None):
        with open(args.input_path, "r", encoding="utf-8") as handle:
            parts.append(handle.read())
    if getattr(args, "items", None):
        parts.append(args.items)
    return "\n".join(part for part in parts if part.strip())


def run_bom_pipeline(args: argparse.Namespace) -> BomReport:
    source = read_bom_source(args)
    items = parse_bom_items(source)
    lines: list[BomLine] = []
    warnings: list[str] = []
    if not items:
        warnings.append("没有解析到 BOM 物料项；请用换行、序号或 Markdown 列表输入。")
        return BomReport(source=source, items=[], lines=[], warnings=warnings)

    for item in items:
        query = " ".join(part for part in [item.name, item.priority] if part).strip()
        search_args = argparse.Namespace(
            query=query,
            min_price=args.min_price,
            max_price=args.max_price,
            tmall_only=args.tmall_only,
            need_free_shipment=args.need_free_shipment,
            sort=args.sort,
            provider=args.provider,
            timeout=args.timeout,
            detail_limit=args.detail_limit,
            sign_method=args.sign_method,
            top_n=args.top_n,
        )
        report = run_pipeline(search_args)
        selected = report.products[0] if report.products else None
        subtotal = round(selected.price * item.quantity, 2) if selected and selected.price is not None else None
        line_warnings = list(report.warnings)
        if not selected:
            line_warnings.append("未选出可自动计算的候选商品，需人工确认。")
        elif selected.price is None:
            line_warnings.append("候选商品缺少价格，无法计算小计。")
        lines.append(BomLine(item=item, report=report, selected=selected, subtotal=subtotal, warnings=list(dict.fromkeys(line_warnings))))
    return BomReport(source=source, items=items, lines=lines, warnings=warnings)


def format_markdown(report: SearchReport) -> str:
    lines = [
        "# 淘宝商品查找结果",
        "",
        f"- 需求：{report.query}",
        f"- 数据源：{report.provider}",
        f"- 关键词：{report.criteria.keyword or report.criteria.query}",
    ]
    if report.criteria.max_price is not None:
        lines.append(f"- 最高价：{report.criteria.max_price:g}")
    if report.criteria.min_price is not None:
        lines.append(f"- 最低价：{report.criteria.min_price:g}")
    if report.fallback_url:
        lines.append(f"- 浏览器备用链接：{report.fallback_url}")
    if report.warnings:
        lines.append("")
        lines.append("## 风险提示")
        for warning in report.warnings:
            lines.append(f"- {warning}")
    if not report.products:
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "",
            "## 候选商品",
            "",
            "| 排名 | 评分 | 标题 | 价格 | 销量/付款人数 | 店铺 | 地区 | 链接 |",
            "| ---: | ---: | --- | ---: | ---: | --- | --- | --- |",
        ]
    )
    for index, product in enumerate(report.products, start=1):
        lines.append(
            "| {rank} | {score:.2f} | {title} | {price} | {volume} | {shop} | {location} | {link} |".format(
                rank=index,
                score=product.score,
                title=md_cell(product.title or "(缺少标题)"),
                price="" if product.price is None else f"{product.price:g}",
                volume="" if product.volume is None else str(product.volume),
                shop=md_cell(product.shop_title),
                location=md_cell(product.location),
                link=f"[打开]({product.item_url})" if product.item_url else "",
            )
        )
    lines.append("")
    lines.append("## 推荐理由")
    for index, product in enumerate(report.products, start=1):
        missing = ", ".join(product.missing_terms[:5]) if product.missing_terms else "无"
        lines.append(f"- #{index}：{product.recommendation}。缺失关键词：{missing}。")
    return "\n".join(lines) + "\n"


def md_cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def report_to_dict(report: SearchReport, include_raw: bool = False) -> dict[str, Any]:
    return {
        "query": report.query,
        "criteria": dataclasses.asdict(report.criteria),
        "provider": report.provider,
        "warnings": report.warnings,
        "fallback_url": report.fallback_url,
        "products": [product.public_dict(include_raw=include_raw) for product in report.products],
    }


def format_json(report: SearchReport, include_raw: bool = False) -> str:
    return json.dumps(report_to_dict(report, include_raw=include_raw), ensure_ascii=False, indent=2) + "\n"


def format_bom_markdown(report: BomReport) -> str:
    lines = [
        "# BOM 商品候选表",
        "",
        f"- 物料项：{len(report.items)}",
        f"- 已知小计合计：{report.total_known:g}",
        f"- 需人工确认：{report.unknown_count}",
        "",
        "| 序号 | 物料 | 规格 | 数量 | 推荐商品 | 单价 | 小计 | 数据源 | 链接 | 风险提示 |",
        "| ---: | --- | --- | ---: | --- | ---: | ---: | --- | --- | --- |",
    ]
    for line in report.lines:
        item = line.item
        product = line.selected
        title = product.title if product else "需人工确认"
        unit_price = "" if not product or product.price is None else f"{product.price:g}"
        subtotal = "" if line.subtotal is None else f"{line.subtotal:g}"
        link_url = product.item_url if product and product.item_url else line.report.fallback_url
        link = f"[打开]({link_url})" if link_url else ""
        warning_text = "；".join(line.warnings[:3])
        lines.append(
            "| {index} | {name} | {spec} | {quantity} | {title} | {unit_price} | {subtotal} | {provider} | {link} | {warnings} |".format(
                index=item.index,
                name=md_cell(item.name),
                spec=md_cell(item.spec),
                quantity=format_quantity(item.quantity, item.unit),
                title=md_cell(title),
                unit_price=unit_price,
                subtotal=subtotal,
                provider=line.report.provider,
                link=link,
                warnings=md_cell(warning_text),
            )
        )
    if report.warnings:
        lines.append("")
        lines.append("## 全局提示")
        for warning in report.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    lines.append("## 后续处理")
    lines.append("- 小计为空的物料需要人工打开链接确认价格、规格或 SKU。")
    lines.append("- 优惠券、跨店满减和运费不在 BOM V1 自动计算范围内。")
    return "\n".join(lines) + "\n"


def write_csv(report: SearchReport, path: str | None) -> str:
    fields = [
        "rank",
        "score",
        "item_id",
        "title",
        "price",
        "original_price",
        "volume",
        "shop_title",
        "location",
        "item_url",
        "image_url",
        "source",
        "matched_terms",
        "missing_terms",
        "recommendation",
    ]
    output = sys.stdout if not path else open(path, "w", newline="", encoding="utf-8-sig")
    try:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for rank, product in enumerate(report.products, start=1):
            row = product.public_dict(include_raw=False)
            row["rank"] = rank
            row["matched_terms"] = ",".join(product.matched_terms)
            row["missing_terms"] = ",".join(product.missing_terms)
            writer.writerow({field: row.get(field, "") for field in fields})
    finally:
        if path:
            output.close()
    return "" if path else ""


def write_bom_csv(report: BomReport, path: str | None) -> str:
    fields = [
        "line",
        "material",
        "spec",
        "quantity",
        "unit",
        "selected_title",
        "unit_price",
        "subtotal",
        "provider",
        "item_url",
        "fallback_url",
        "warnings",
    ]
    output = sys.stdout if not path else open(path, "w", newline="", encoding="utf-8-sig")
    try:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for line in report.lines:
            product = line.selected
            writer.writerow(
                {
                    "line": line.item.index,
                    "material": line.item.name,
                    "spec": line.item.spec,
                    "quantity": f"{line.item.quantity:g}",
                    "unit": line.item.unit,
                    "selected_title": product.title if product else "",
                    "unit_price": "" if not product or product.price is None else f"{product.price:g}",
                    "subtotal": "" if line.subtotal is None else f"{line.subtotal:g}",
                    "provider": line.report.provider,
                    "item_url": product.item_url if product else "",
                    "fallback_url": line.report.fallback_url,
                    "warnings": "；".join(line.warnings),
                }
            )
    finally:
        if path:
            output.close()
    return "" if path else ""


def add_provider_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", choices=["auto", "official", "justoneapi", "thirdparty", "onebound", "browser_assist"], default="auto")
    parser.add_argument("--min-price", type=float)
    parser.add_argument("--max-price", type=float)
    parser.add_argument("--tmall-only", action="store_true")
    parser.add_argument("--need-free-shipment", action="store_true")
    parser.add_argument("--sort", choices=["relevance", "match", "sales_desc", "price_asc", "price_desc"], default="relevance")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--detail-limit", type=int, default=5, help="使用官方详情 API 补全的前 N 个候选商品数量。")
    parser.add_argument("--sign-method", choices=["hmac", "md5"], default="hmac")


def add_search_arguments(parser: argparse.ArgumentParser, query_required: bool) -> None:
    parser.add_argument("--query", required=query_required, help="自然语言购买需求、商品链接或商品 ID。")
    parser.add_argument("--top-n", type=int, default=10, help="最多返回的商品数量。")
    parser.add_argument("--format", choices=["md", "json", "csv"], default="md", help="输出格式。")
    parser.add_argument("--out", help="输出文件路径。CSV 未指定时写到 stdout。")
    add_provider_arguments(parser)
    parser.add_argument("--include-raw", action="store_true", help="在 JSON 输出中包含 provider 原始 payload。")


def add_bom_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--items", help="内联 BOM 清单文本。支持换行、序号和 Markdown 列表。")
    parser.add_argument("--in", dest="input_path", help="读取 BOM 清单的 UTF-8 文本文件路径。")
    parser.add_argument("--top-n", type=int, default=3, help="每个物料保留的候选商品数量。")
    parser.add_argument("--format", choices=["md", "csv"], default="md", help="BOM 输出格式。")
    parser.add_argument("--out", help="输出文件路径。CSV 未指定时写到 stdout。")
    add_provider_arguments(parser)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="安全检索和对比淘宝/天猫商品，并支持 BOM 清单生成。")
    add_search_arguments(parser, query_required=False)
    subparsers = parser.add_subparsers(dest="command")

    search_parser = subparsers.add_parser("search", help="按购买需求搜索淘宝/天猫商品。")
    add_search_arguments(search_parser, query_required=True)

    bom_parser = subparsers.add_parser("bom", help="把物料清单转换成淘宝/天猫候选 BOM 表。")
    add_bom_arguments(bom_parser)
    return parser


def run_search_command(args: argparse.Namespace) -> int:
    args.top_n = max(1, args.top_n)
    report = run_pipeline(args)
    if args.format == "json":
        output = format_json(report, include_raw=args.include_raw)
    elif args.format == "csv":
        if args.out:
            write_csv(report, args.out)
            return 0
        output = write_csv(report, None)
    else:
        output = format_markdown(report)
    if args.out and args.format != "csv":
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output)
    else:
        sys.stdout.write(output)
    return 0


def run_bom_command(args: argparse.Namespace) -> int:
    if not args.items and not args.input_path:
        raise ValueError("BOM 模式需要 --items 或 --in。")
    args.top_n = max(1, args.top_n)
    report = run_bom_pipeline(args)
    if args.format == "csv":
        if args.out:
            write_bom_csv(report, args.out)
            return 0
        write_bom_csv(report, None)
        return 0
    output = format_bom_markdown(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output)
    else:
        sys.stdout.write(output)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "bom":
            return run_bom_command(args)
        if not args.query:
            parser.error("search 模式需要 --query，或使用 bom --items/--in。")
        return run_search_command(args)
    except Exception as exc:  # noqa: BLE001 - CLI should report concise failures.
        print(f"taobao-product-finder 执行失败：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

import argparse
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import taobao_product_finder as finder  # noqa: E402
import install_skill  # noqa: E402


class TaobaoProductFinderTests(unittest.TestCase):
    def test_extract_item_ids_from_url(self):
        text = "https://item.taobao.com/item.htm?id=123456789012&sku=1"
        self.assertEqual(finder.extract_item_ids(text), ["123456789012"])

    def test_parse_requirement_extracts_filters(self):
        criteria = finder.parse_requirement("找 12V 转 5V 3A 电源模块 20元内 优先包邮 天猫")
        self.assertEqual(criteria.max_price, 20)
        self.assertTrue(criteria.tmall_only)
        self.assertTrue(criteria.need_free_shipment)
        self.assertIn("12v", criteria.terms)
        self.assertIn("5v", criteria.terms)
        self.assertIn("3a", criteria.terms)

    def test_parse_requirement_preserves_decimal_specs(self):
        criteria = finder.parse_requirement("JST PH2.0 2P plug cable")
        self.assertIn("PH2.0", criteria.keyword)
        self.assertIn("ph2.0", criteria.terms)

    def test_ranking_prefers_matching_budget_candidate(self):
        criteria = finder.parse_requirement("12V 5V 3A 电源模块 20元内")
        products = [
            finder.ProductCandidate(title="普通电源模块", price=9, volume=10, shop_title="A店", item_url="https://a"),
            finder.ProductCandidate(title="12V转5V 3A 电源模块", price=15, volume=100, shop_title="B旗舰店", item_url="https://b", is_tmall=True),
        ]
        ranked = finder.rank_products(criteria, products, 2)
        self.assertEqual(ranked[0].title, "12V转5V 3A 电源模块")
        self.assertGreater(ranked[0].score, ranked[1].score)

    def test_markdown_fallback_without_credentials(self):
        args = argparse.Namespace(
            query="电源模块 12V 5V 3A",
            min_price=None,
            max_price=None,
            tmall_only=False,
            need_free_shipment=False,
            sort="relevance",
            provider="auto",
            timeout=1,
            detail_limit=0,
            sign_method="hmac",
            top_n=5,
        )
        with patch.dict(os.environ, {"TAOBAO_PRODUCT_FINDER_DISABLE_USER_ENV": "1"}, clear=True):
            report = finder.run_pipeline(args)
        markdown = finder.format_markdown(report)
        self.assertEqual(report.provider, "browser_assist")
        self.assertIn("浏览器备用链接", markdown)
        self.assertIn("风险提示", markdown)
        self.assertIn("s.taobao.com", markdown)

    def test_item_id_fallback_opens_item_page(self):
        criteria = finder.parse_requirement("https://item.taobao.com/item.htm?id=123456789012")
        self.assertEqual(
            finder.browser_search_url(criteria),
            "https://item.taobao.com/item.htm?id=123456789012",
        )

    def test_candidate_normalization(self):
        product = finder.candidate_from_mapping(
            {
                "item_id": "123456789",
                "title": "12V转5V模块",
                "zk_final_price": "12.80",
                "volume": "1.2万",
                "shop_title": "测试店",
                "pict_url": "https://img.example/test.jpg",
            },
            "mock",
        )
        self.assertEqual(product.item_id, "123456789")
        self.assertEqual(product.price, 12.8)
        self.assertEqual(product.volume, 12000)
        self.assertEqual(product.item_url, "https://item.taobao.com/item.htm?id=123456789")

    def test_json_output_excludes_raw_by_default(self):
        criteria = finder.parse_requirement("电源模块")
        product = finder.ProductCandidate(title="x", raw={"secret": "not included"})
        report = finder.SearchReport("电源模块", criteria, "mock", [product])
        data = json.loads(finder.format_json(report))
        self.assertNotIn("raw", data["products"][0])

    def test_csv_output_columns(self):
        criteria = finder.parse_requirement("电源模块")
        report = finder.SearchReport("电源模块", criteria, "mock", [finder.ProductCandidate(title="x", price=1)])
        buffer = io.StringIO()
        with patch.object(sys, "stdout", buffer):
            finder.write_csv(report, None)
        rows = list(csv.DictReader(io.StringIO(buffer.getvalue())))
        self.assertEqual(rows[0]["title"], "x")
        self.assertEqual(rows[0]["price"], "1")

    def test_parse_bom_items_from_markdown_list(self):
        items = finder.parse_bom_items(
            """
            # 下一组买
            1. JST PH2.0 2P 公母插头带线 x10对
            - 30AWG 硅胶软线 2米
            """
        )
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].name, "JST PH2.0 2P 公母插头带线")
        self.assertEqual(items[0].quantity, 10)
        self.assertEqual(items[0].unit, "对")
        self.assertIn("PH2.0", items[0].spec)
        self.assertEqual(items[1].name, "30AWG 硅胶软线")
        self.assertEqual(items[1].quantity, 2)
        self.assertEqual(items[1].unit, "米")

    def test_bom_pipeline_uses_search_per_item_and_calculates_subtotal(self):
        args = argparse.Namespace(
            items="JST PH2.0 2P 公母插头带线 x10对\n30AWG 硅胶软线 2米",
            input_path=None,
            provider="mock",
            top_n=2,
            min_price=None,
            max_price=None,
            tmall_only=False,
            need_free_shipment=False,
            sort="relevance",
            timeout=1,
            detail_limit=0,
            sign_method="hmac",
        )

        def fake_run(search_args):
            price = 0.5 if "JST" in search_args.query else 2.0
            product = finder.ProductCandidate(title=search_args.query + " 推荐", price=price, item_url="https://item.example")
            return finder.SearchReport(search_args.query, finder.parse_requirement(search_args.query), "mock", [product])

        with patch.object(finder, "run_pipeline", side_effect=fake_run):
            report = finder.run_bom_pipeline(args)

        self.assertEqual(len(report.lines), 2)
        self.assertEqual(report.lines[0].subtotal, 5.0)
        self.assertEqual(report.lines[1].subtotal, 4.0)
        self.assertEqual(report.total_known, 9.0)
        markdown = finder.format_bom_markdown(report)
        self.assertIn("BOM 商品候选表", markdown)
        self.assertIn("已知小计合计：9", markdown)

    def test_bom_csv_output_columns(self):
        item = finder.BomItem(index=1, raw_text="JST x2", name="JST", quantity=2)
        product = finder.ProductCandidate(title="JST 推荐", price=1.5, item_url="https://item.example")
        search_report = finder.SearchReport("JST", finder.parse_requirement("JST"), "mock", [product], fallback_url="https://fallback.example")
        report = finder.BomReport("JST x2", [item], [finder.BomLine(item, search_report, product, 3.0)])
        buffer = io.StringIO()
        with patch.object(sys, "stdout", buffer):
            finder.write_bom_csv(report, None)
        rows = list(csv.DictReader(io.StringIO(buffer.getvalue())))
        self.assertEqual(rows[0]["material"], "JST")
        self.assertEqual(rows[0]["quantity"], "2")
        self.assertEqual(rows[0]["subtotal"], "3")

    def test_bom_browser_assist_fallback_keeps_manual_links(self):
        args = argparse.Namespace(
            items="JST PH2.0 2P 公母插头带线 x10对",
            input_path=None,
            provider="browser_assist",
            top_n=2,
            min_price=None,
            max_price=None,
            tmall_only=False,
            need_free_shipment=False,
            sort="relevance",
            timeout=1,
            detail_limit=0,
            sign_method="hmac",
        )
        report = finder.run_bom_pipeline(args)
        self.assertEqual(report.unknown_count, 1)
        self.assertIn("s.taobao.com", report.lines[0].report.fallback_url)
        self.assertIn("未选出可自动计算", "；".join(report.lines[0].warnings))

    def test_cli_supports_legacy_search_and_subcommands(self):
        parser = finder.build_parser()
        legacy = parser.parse_args(["--query", "电源模块"])
        self.assertIsNone(legacy.command)
        search = parser.parse_args(["search", "--query", "电源模块"])
        self.assertEqual(search.command, "search")
        bom = parser.parse_args(["bom", "--items", "JST x2"])
        self.assertEqual(bom.command, "bom")

    def test_auto_selects_justoneapi_when_token_exists(self):
        criteria = finder.parse_requirement("power module")
        with patch.dict(os.environ, {"JUSTONEAPI_TOKEN": "DUMMY_ENV_TOKEN"}, clear=True):
            provider = finder.select_provider("auto", criteria, timeout=1, detail_limit=0, sign_method="hmac")
        self.assertIsInstance(provider, finder.JustOneApiProvider)

    def test_provider_env_forces_justoneapi(self):
        criteria = finder.parse_requirement("power module")
        env = {
            "TAOBAO_PRODUCT_PROVIDER": "justoneapi",
            "TAOBAO_APP_KEY": "app",
            "TAOBAO_APP_SECRET": "DUMMY_APP_SECRET",
            "TAOBAO_ADZONE_ID": "123",
        }
        with patch.dict(os.environ, env, clear=True):
            provider = finder.select_provider("auto", criteria, timeout=1, detail_limit=0, sign_method="hmac")
        self.assertIsInstance(provider, finder.JustOneApiProvider)

    def test_thirdparty_alias_selects_justoneapi(self):
        criteria = finder.parse_requirement("power module")
        provider = finder.select_provider("thirdparty", criteria, timeout=1, detail_limit=0, sign_method="hmac")
        self.assertIsInstance(provider, finder.JustOneApiProvider)

    def test_justone_search_normalizes_mock_response(self):
        provider = finder.JustOneApiProvider(token="DUMMY_TEST_TOKEN")
        criteria = finder.parse_requirement("12V 5V module under 20")
        payload = {
            "code": 0,
            "data": {
                "items": [
                    {
                        "itemId": "123456789",
                        "itemName": "12V to 5V module",
                        "priceZKYuanDouble": "12.5",
                        "orderPayUV": "1000+",
                        "shopName": "Test Shop",
                        "itemLoc": "Guangdong Shantou",
                        "picUrlFull": "https://img.example/a.png",
                    }
                ]
            },
        }
        with patch.object(provider, "_get", return_value=payload):
            products, warnings = provider.search(criteria, 5)
        self.assertEqual(warnings, [])
        self.assertEqual(products[0].item_id, "123456789")
        self.assertEqual(products[0].price, 12.5)
        self.assertEqual(products[0].volume, 1000)
        self.assertEqual(products[0].location, "Guangdong Shantou")
        self.assertEqual(products[0].image_url, "https://img.example/a.png")
        self.assertEqual(products[0].source, "justoneapi")

    def test_justone_item_id_uses_detail_directly(self):
        provider = finder.JustOneApiProvider(token="DUMMY_TEST_TOKEN")
        criteria = finder.parse_requirement("https://item.taobao.com/item.htm?id=123456789")
        detail = finder.ProductCandidate(item_id="123456789", title="detail product", source="justoneapi")
        with patch.object(provider, "_detail", return_value=detail) as detail_mock:
            products, warnings = provider.search(criteria, 5)
        detail_mock.assert_called_once_with("123456789")
        self.assertEqual(warnings, [])
        self.assertEqual(products[0].title, "detail product")

    def test_justone_http_error_does_not_leak_token(self):
        provider = finder.JustOneApiProvider(token="DUMMY_TEST_TOKEN")
        body = io.BytesIO(b'{"code":100,"message":"bad token"}')
        url_with_dummy_token = (
            "https://api.justoneapi.com/api/taobao/search-item-list/v1"
            "?token"
            "=DUMMY_TEST_TOKEN"
        )
        error = urllib.error.HTTPError(
            url=url_with_dummy_token,
            code=403,
            msg="Forbidden",
            hdrs={},
            fp=body,
        )
        with patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(RuntimeError) as ctx:
                provider._get("/api/taobao/search-item-list/v1", {"token": "DUMMY_TEST_TOKEN", "keyword": "x"})
        self.assertNotIn("DUMMY_TEST_TOKEN", str(ctx.exception))

    def test_install_skill_excludes_tests_and_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest_root = Path(tmp) / "skills"
            copied = install_skill.copy_skill(ROOT, dest_root / "taobao-product-finder", force=True)
            self.assertTrue((dest_root / "taobao-product-finder" / "SKILL.md").exists())
            self.assertFalse((dest_root / "taobao-product-finder" / "tests").exists())
            self.assertTrue(any(path.name == "taobao_product_finder.py" for path in copied))

    def test_install_dry_run_allows_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "skills" / "taobao-product-finder"
            dest.mkdir(parents=True)
            copied = install_skill.copy_skill(ROOT, dest, dry_run=True)
            self.assertTrue(any(path.name == "SKILL.md" for path in copied))


if __name__ == "__main__":
    unittest.main()

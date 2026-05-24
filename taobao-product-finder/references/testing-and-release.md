# 测试与发布

## 发布目标

交付一个可用的 `taobao-product-finder` skill，能够从自然语言购买需求安全地对比淘宝/天猫候选商品。

发布层级：

- 离线发布：无 API 凭证时，解析、排序、formatter、安装流程和 `browser_assist` fallback 通过。
- 第三方 API 发布：使用者用自己的 Just One API token 跑低频 smoke query，并返回候选商品或清晰业务错误。
- 官方 API 发布：淘宝开放平台凭证可用后，官方 provider 通过 smoke query。

## 必跑本地检查

在仓库根目录运行：

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

如果本机有 Codex skill 校验脚本，校验源码 skill：

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

校验已安装副本：

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  "%USERPROFILE%\.codex\skills\taobao-product-finder"
```

## 离线验收

Markdown fallback：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V 转 5V 3A 电源模块 20 元内" `
  --provider browser_assist `
  --top-n 3 `
  --format md
```

商品 URL fallback：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "https://item.taobao.com/item.htm?id=EXAMPLE_ITEM_ID" `
  --provider browser_assist `
  --format json
```

通过标准：

- CLI 退出码为 0。
- 不打印凭证。
- 不生成假商品数据。
- 关键词查询生成 `s.taobao.com/search` fallback URL。
- 商品 URL 生成 `item.taobao.com/item.htm?id=...` fallback URL。

## BOM V1 验收

Markdown BOM fallback：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py bom `
  --items "JST PH2.0 2P 公母插头带线 x10对`n30AWG 硅胶软线 2米" `
  --provider browser_assist `
  --format md
```

CSV BOM fallback：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py bom `
  --items "JST PH2.0 2P 公母插头带线 x10对`n30AWG 硅胶软线 2米" `
  --provider browser_assist `
  --format csv
```

通过标准：

- 每行物料能解析出名称、规格、数量和单位。
- API 无凭证时，每个物料都有 `s.taobao.com/search` fallback URL。
- Markdown 输出包含已知小计合计、需人工确认数量、风险提示。
- CSV 输出包含 `material`、`quantity`、`subtotal`、`fallback_url` 字段。
- 优惠券和运费只提示不自动计算。

## Just One API Smoke Test

前置条件：

- 在自己的环境中设置 `JUSTONEAPI_TOKEN`。
- 可选设置 `TAOBAO_PRODUCT_PROVIDER=justoneapi`。
- 可选设置 `JUSTONEAPI_BASE_URL=https://api.justoneapi.com`。

运行一次低频查询：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V 转 5V 3A 电源模块 20 元内" `
  --provider thirdparty `
  --top-n 3 `
  --format json `
  --timeout 60
```

通过标准：

- 查询返回至少一个归一化候选商品，或返回清晰 provider 业务错误。
- 成功候选包含标题和商品 URL。
- provider 返回价格、店铺、图片 URL、销量/付款人数时，归一化结果保留这些字段。
- 凭证不会被打印或保存。
- 除非显式使用 `--include-raw`，否则不包含原始 provider payload。

## 安装验收

```powershell
python .\taobao-product-finder\scripts\install_skill.py --dry-run
python .\taobao-product-finder\scripts\install_skill.py --force
```

通过标准：

- 目标安装目录已存在时，dry-run 也能正常工作。
- 安装副本排除 `tests/`、cache、生成导出和本地密钥。
- 安装副本通过 skill validation。

## 安全检查

```powershell
rg -n "JUSTONEAPI_TOKEN|TAOBAO_APP_SECRET|ONEBOUND_KEY|Cookie|LocalStorage|SessionStorage|DUMMY_TEST_TOKEN" .\taobao-product-finder
git status --short --ignored
```

允许命中：

- 文档和代码中的环境变量名。
- `.env.example` 中的占位值。
- 测试用 dummy token，例如 `DUMMY_TEST_TOKEN`。
- 安全规则说明。

不允许：

- 真实 token 或 API secret。
- Cookie、浏览器 profile、LocalStorage、SessionStorage 或原始导出。
- cache 文件进入 commit。

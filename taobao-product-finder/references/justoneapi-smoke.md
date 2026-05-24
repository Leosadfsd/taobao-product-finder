# Just One API Smoke Test 模板

这是公开模板，故意不包含真实商品 ID、店铺名、价格、账户余额、额度数值或原始 API payload。

## 前置条件

- 在你自己的环境中设置 `JUSTONEAPI_TOKEN`。
- 可选设置 `TAOBAO_PRODUCT_PROVIDER=justoneapi`，方便 auto 模式自动选择。
- 可选设置 `JUSTONEAPI_BASE_URL`，默认值是 `https://api.justoneapi.com`。

## 搜索 Smoke

命令形态：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V 转 5V 3A 电源模块 20 元内" `
  --provider thirdparty `
  --top-n 3 `
  --format json `
  --timeout 60
```

通过标准：

- 选择的 provider 是 `justoneapi`。
- 输出中不包含任何凭证。
- 至少返回一个归一化候选商品，或返回清晰的 provider 业务错误。
- 成功候选应保留标题和商品 URL。
- provider 返回价格、销量/付款人数、店铺、地区、图片 URL 时，归一化结果应保留这些字段。

公开示例行格式：

| Rank | Item ID | Title | Price | Volume | Shop | Location |
| ---: | --- | --- | ---: | ---: | --- | --- |
| 1 | `EXAMPLE_ITEM_ID` | Example product title | 0.00 | 0 | Example shop | Example location |

## 详情 Smoke

命令形态：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "https://item.taobao.com/item.htm?id=EXAMPLE_ITEM_ID" `
  --provider thirdparty `
  --top-n 1 `
  --format json `
  --timeout 60
```

通过标准：

- 详情查询返回归一化商品身份字段，或返回清晰的 provider 业务错误。
- 缺失字段保持为空并提示，不要编造。
- token 不会被打印或写入磁盘。

## 说明

搜索结果通常更适合作为商品对比表来源。详情查询更适合确认商品 URL/ID，并为后续 SKU 能力做准备。

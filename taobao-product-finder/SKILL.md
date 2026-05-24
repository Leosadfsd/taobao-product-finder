---
name: taobao-product-finder
description: 按自然语言购买需求或 BOM 物料清单检索和对比淘宝/天猫商品。用户要求搜索淘宝或天猫、比较候选商品、生成 BOM 候选表、收集标题/价格/店铺/图片/链接/SKU 可见信息、评估购买选项，或把商品链接/ID 转成结构化商品信息时使用。优先使用官方 API，允许已配置的第三方 API provider，仅在用户授权下使用浏览器辅助人工确认；不得绕过登录、验证码、风控、频控、robots 规则或访问限制。
---

# Taobao Product Finder

## 概览

使用这个 skill 将购买需求或 BOM 物料清单整理成结构化淘宝/天猫候选商品，并输出简洁对比。默认流程会在凭证可用时使用 API provider；快速上手时优先使用 Just One API，API 不可用时退回安全的浏览器人工确认链接。

## 安全规则

- 不要绕过登录、验证码、风控、设备指纹、频控、robots 规则或账号限制。
- 不要保存或提交真实 API key、Cookie、LocalStorage、SessionStorage、浏览器 profile、原始大批量导出或账号数据。
- 优先使用官方 API 或低频第三方 API；字段缺失时明确标记缺失，不要编造。
- 浏览器辅助只用于用户可手动访问的页面，只提取任务所需的可见商品信息。
- 默认不下载商品图片，只保留图片 URL。

## 快速开始

在仓库目录或安装后的 skill 目录运行 CLI：

```powershell
python .\scripts\taobao_product_finder.py `
  --query "JST PH2.0 2P 公母插头带线，优先便宜" `
  --top-n 10 `
  --format md
```

生成 BOM 候选表：

```powershell
python .\scripts\taobao_product_finder.py bom `
  --items "JST PH2.0 2P 公母插头带线 x10对`n30AWG 硅胶软线 2米" `
  --provider browser_assist `
  --format md
```

API 搜索从环境变量读取凭证：

```powershell
$env:TAOBAO_APP_KEY="..."
$env:TAOBAO_APP_SECRET="..."
$env:TAOBAO_ADZONE_ID="..."
```

第三方 provider 快速配置：

```powershell
[Environment]::SetEnvironmentVariable("JUSTONEAPI_TOKEN", "...", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_PRODUCT_PROVIDER", "justoneapi", "User")
```

更多 provider 和凭证说明见 `references/api-providers.md`。

## 工作流程

1. 用 `parse_requirement` 从自然语言中提取关键词、价格过滤、平台偏好和商品 ID；BOM 模式先用 `parse_bom_items` 拆成多条物料。
2. 选择 provider：
   - `justoneapi`：配置了 `JUSTONEAPI_TOKEN`，或设置 `TAOBAO_PRODUCT_PROVIDER=justoneapi`。
   - `official`：配置了淘宝开放平台凭证。
   - `onebound`：预留实现，只有拿到账户专属文档后再启用。
   - `browser_assist`：API 不可用，或用户要求人工浏览器确认。
3. 获取候选商品，归一化字段，并保留来源 provider 便于追踪。
4. 按参数匹配、价格匹配、销量/付款人数、店铺信号和信息完整度评分排序。
5. 默认输出 Markdown；用户需要机器可读结果时输出 JSON 或 CSV。BOM V1 输出 Markdown 或 CSV。

## 常用命令

生成 Markdown 对比：

```powershell
python .\scripts\taobao_product_finder.py `
  --query "Type-C 输入 5V 2A 升压模块 15 元内" `
  --top-n 8 `
  --format md
```

导出 CSV：

```powershell
python .\scripts\taobao_product_finder.py `
  --query "降压模块 12V 5V 3A" `
  --format csv `
  --out ".\outputs\power-modules.csv"
```

强制使用浏览器备用链接：

```powershell
python .\scripts\taobao_product_finder.py `
  --query "电源模块 12V 5V 3A" `
  --provider browser_assist
```

强制使用第三方 API：

```powershell
python .\scripts\taobao_product_finder.py `
  --query "电源模块 12V 5V 3A" `
  --provider thirdparty
```

从文本文件读取 BOM：

```powershell
python .\scripts\taobao_product_finder.py bom `
  --in .\bom.txt `
  --format csv `
  --out .\outputs\bom.csv
```

安装或刷新 Codex 可发现的 skill 副本：

```powershell
python .\scripts\install_skill.py --force
```

## 输出预期

Markdown 输出应包含：

- 需求摘要和实际使用的 provider。
- API 不可用时的浏览器备用链接。
- 候选商品表：标题、价格、销量/付款人数、店铺、地区、评分和链接。
- 推荐理由、缺失字段和人工确认提醒。
- BOM 输出包含物料、规格、数量、推荐商品、单价、小计、链接、风险提示和需人工确认项。

JSON/CSV 保持归一化字段结构，方便后续价格监控、HTML 报告或表格分析复用。

优惠券、跨店满减和运费不在 BOM V1 自动计算范围内；后续应作为 `coupon` 子命令或 BOM 可选后处理扩展。

## 参考文档

- 修改 provider 或凭证行为前，阅读 `references/api-providers.md`。
- 增加 provider、排序逻辑、formatter、价格历史或跨平台支持前，阅读 `references/extension-points.md`。

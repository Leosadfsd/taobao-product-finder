# taobao-product-finder

`taobao-product-finder` 是一个 Codex skill 和命令行工具，用来把自然语言购买需求或 BOM 物料清单整理成淘宝/天猫商品候选列表。

它适合低频、用户授权的商品检索和对比，例如：

```text
找 JST PH2.0 2P 公母插头带线，优先便宜，给我前 10 个候选
```

默认数据源顺序：

1. 配好 `JUSTONEAPI_TOKEN` 时，优先用 Just One API。
2. 配好淘宝开放平台凭证时，可走官方 API。
3. 没有 API 凭证时，退回 `browser_assist`，只生成手动确认用的淘宝搜索链接。

本项目不实现绕过登录、验证码、风控、频控、robots 规则或平台访问限制的能力。

## 安装

克隆仓库后，在仓库根目录运行：

```powershell
python .\taobao-product-finder\scripts\install_skill.py --force
```

默认安装到：

```text
%USERPROFILE%\.codex\skills\taobao-product-finder
```

安装后 Codex 就可以自动发现这个 skill。

## 配置

`.env.example` 只放变量名，不要把真实 token 提交到 Git：

```powershell
Copy-Item .\taobao-product-finder\.env.example .\taobao-product-finder\.env
```

推荐先配置 Just One API：

```powershell
[Environment]::SetEnvironmentVariable("JUSTONEAPI_TOKEN", "your_token_here", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_PRODUCT_PROVIDER", "justoneapi", "User")
```

如果你有淘宝开放平台权限，也可以配置：

```powershell
[Environment]::SetEnvironmentVariable("TAOBAO_APP_KEY", "your_app_key", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_APP_SECRET", "your_app_secret", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_ADZONE_ID", "your_adzone_id", "User")
```

设置用户级环境变量后，重启 Codex 或终端再运行。

## 命令行使用

### 搜索单个需求

旧版写法仍然可用：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "JST PH2.0 2P 公母插头带线，优先便宜" `
  --provider thirdparty `
  --top-n 10 `
  --format md
```

也可以显式使用 `search` 子命令：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py search `
  --query "JST PH2.0 2P 公母插头带线，优先便宜" `
  --provider thirdparty `
  --top-n 10 `
  --format md
```

### 生成 BOM 候选表

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py bom `
  --items "JST PH2.0 2P 公母插头带线 x10对`n30AWG 硅胶软线 2米" `
  --provider browser_assist `
  --format md
```

BOM 模式会逐项解析物料名称、规格、数量和单位，并为每一项生成候选商品或淘宝备用搜索链接。CSV 输出适合后续放进表格继续处理：

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py bom `
  --in .\bom.txt `
  --format csv `
  --out .\outputs\bom.csv
```

常用参数：

```text
--query              购买需求、商品链接或商品 ID。
--provider           auto | official | thirdparty | justoneapi | browser_assist。
--top-n              保留多少个候选商品。
--format             md | json | csv。
--out                可选输出文件路径。
--min-price          最低价过滤。
--max-price          最高价过滤。
--tmall-only         优先或限定天猫商品。
--need-free-shipment 优先或限定包邮商品。
--sort               relevance | match | sales_desc | price_asc | price_desc。
```

BOM 专用参数：

```text
--items              内联 BOM 清单文本。
--in                 UTF-8 文本清单文件路径。
```

## 在 Codex 中调用

安装后直接用自然语言说需求即可，例如：

```text
用 taobao-product-finder 帮我找 JST PH2.0 2P 公母插头带线，前 10 个，优先便宜。
```

期望输出包括：商品对比表、链接、价格、销量/付款人数、店铺、地区、推荐理由、风险提示，以及字段缺失时的人工确认提醒。

BOM 需求也可以直接说：

```text
用 taobao-product-finder 把这份物料清单生成 BOM 候选表：JST PH2.0 2P 公母插头带线 x10 对；30AWG 硅胶软线 2 米。
```

## 测试

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

如果本机安装了 Codex skill 校验脚本：

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

## 安全提醒

不要提交 `.env`、API token、app secret、Cookie、LocalStorage、SessionStorage、浏览器 profile、原始 API 响应、大批量导出结果或账号数据。

如果凭证意外暴露，先去对应平台后台旋转或删除 token，再继续开发。

## 商标免责声明

本项目不是淘宝、天猫、阿里巴巴或 Just One API 的官方项目，也未获得其赞助或背书。Taobao、Tmall、Alibaba、Just One API 等名称仅用于说明兼容的数据源和配置方式。使用者需要自行遵守 API 服务条款、平台规则和适用法律。

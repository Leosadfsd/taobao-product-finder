# API Provider 说明

## 淘宝开放平台官方 API

拿到官方凭证时优先使用这个 provider。

- 搜索 API：`taobao.tbk.dg.material.optional`
- 详情 API：`taobao.item.detail.get`
- Endpoint：`https://eco.taobao.com/router/rest`
- 凭证：
  - `TAOBAO_APP_KEY`
  - `TAOBAO_APP_SECRET`
  - `TAOBAO_ADZONE_ID`，用于物料搜索
- 常用搜索入参：
  - `q`：关键词
  - `start_price`、`end_price`：价格区间
  - `is_tmall`：只看天猫
  - `need_free_shipment`：包邮过滤
  - `sort`：`total_sales_des`、`price_asc`、`price_des`、`match`
- 常用详情模块：
  - `item`
  - `price`
  - `delivery`
  - `skuBase`
  - `skuCore`
  - `trade`
  - `feature`
  - `props`

官方 API 需要 TOP 签名请求。不要打印、保存或提交 `TAOBAO_APP_SECRET`。

## Just One API

当淘宝开放平台应用创建或资质暂时受限时，使用 Just One API 作为首选第三方 provider。

- 搜索 API：`/api/taobao/search-item-list/v1`
- 详情 API：`/api/taobao/get-item-detail/v4`
- 凭证：
  - `JUSTONEAPI_TOKEN`
  - 可选 `JUSTONEAPI_BASE_URL`，默认 `https://api.justoneapi.com`
  - 可选 `TAOBAO_PRODUCT_PROVIDER=justoneapi`，用于在 auto 模式下强制走 Just One API
- 搜索入参：
  - `keyword`
  - `sort`：`_sale`、`_bid`、`bid`、`_coefp`
  - `tmall`
  - `startPrice`
  - `endPrice`
  - `page`
  - 中国大陆备用 base URL：`http://47.117.133.51:30015`

这是付费/第三方数据源。需要尊重额度、余额、权限和频控错误。常见业务错误包括 token 无效、采集失败、频率限制、日额度不足、权限不足和余额不足。

## Onebound

这个 provider 预留给后续实现，因为不同账户的 endpoint 和部署方式可能不同。

- 凭证：
  - `ONEBOUND_KEY`
  - `ONEBOUND_ENDPOINT`
- 计划能力：
  - 关键词搜索
  - 商品详情
  - SKU 详情
  - 店铺商品列表

不要猜 endpoint 路径。只有拿到账户对应的准确文档后再实现。

## Browser Assist

`browser_assist` 是安全 fallback，不是反爬浏览器。

- 根据解析后的需求生成淘宝搜索 URL。
- 需要登录或验证时，让用户手动完成。
- 只提取任务所需的可见商品信息。
- 不在仓库里保存 Cookie、LocalStorage、SessionStorage 或浏览器 profile。

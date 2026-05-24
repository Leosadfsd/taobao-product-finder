# 公开版测试报告

日期：2026-05-24

分支：`codex/taobao-product-finder-public`

## 结论

`taobao-product-finder` 已整理为适合公开分享的源码版。

公开版保留可运行的 skill、CLI、测试、安装脚本、扩展点和示例配置；移除了私有 smoke test 细节，例如真实商品 ID、店铺名、价格、账户余额、额度数量、本机用户路径和原始 provider 输出。

## 当前能力

- 解析自然语言购买需求。
- 配置 `JUSTONEAPI_TOKEN` 后选择 Just One API。
- API 凭证缺失时安全退回浏览器备用链接。
- 当 provider 返回字段时，归一化标题、价格、销量/付款人数、店铺、地区、商品 URL、图片 URL、评分、推荐理由和 warning。
- 安装到 `%USERPROFILE%\.codex\skills\taobao-product-finder`。

## 必跑测试

在仓库根目录运行：

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

可选 Codex skill 校验：

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

## 最近一次本地校验

2026-05-24 完成：

- `py_compile`：通过。
- 单元测试：22 个通过，包含 BOM V1 解析、mock 小计、CSV 输出和 fallback。
- 源码 skill validation：通过。
- 安装 dry-run：通过。
- 无凭证 Markdown smoke：通过，输出中文风险提示和浏览器备用链接。
- 真实 Just One API token 在公开文件中命中：0。

## Live API Smoke 建议

Live smoke test 需要每个使用者用自己的 provider 账户和凭证执行。建议只跑一次低频查询，只取第一页，并确认：

- provider 至少返回一个归一化候选商品，或返回清晰的业务错误。
- CLI 输出不会打印凭证。
- 除非用户显式使用 raw 输出，否则不保存原始 provider payload。
- 不把 Cookie、浏览器状态、账号截图或额度报告加入 Git。

## 公开安全结果

公开分支应满足：

- 没有真实 API token。
- 没有提交 `.env` 文件。
- 没有账户余额或额度数值。
- 没有真实 live smoke 商品行。
- 没有个人联系方式。
- 没有浏览器 profile、Cookie、LocalStorage 或 SessionStorage。

# 扩展点

## Provider 接口

Provider 暴露 `search(criteria, limit)` 方法，并返回归一化后的 `ProductCandidate` 列表。

新增 provider 时遵守这些约定：

- 用环境变量做凭证检查。
- 把数据源字段归一化到共享商品模型。
- 保留 provider 名和商品 URL，方便追踪来源。
- 配置缺失时抛出 provider-unavailable 错误，不要把原始堆栈直接暴露给用户。

当前 provider：

- `official`：淘宝开放平台。
- `justoneapi`：可选第三方搜索/详情 provider。
- `onebound`：预留占位。
- `browser_assist`：人工确认用 URL fallback。

## Pipeline 阶段

保持这些阶段分离：

1. `parse_requirement`：自然语言需求转 `QueryCriteria`。
2. `provider.search`：获取候选商品。
3. `normalize`：把 provider payload 转成 `ProductCandidate`。
4. `rank_products`：评分和排序。
5. `format_report`：输出 Markdown、JSON 或 CSV。

后续功能应挂到某一个明确阶段，不要把解析、获取、排序和格式化混在一起。

## 排序

默认分数由这些信号组成：

- 参数/标题匹配
- 价格匹配
- 销量或付款人数信号
- 店铺信号
- 信息完整度

新增垂直领域排序时采用叠加方式。例如电子元器件可以增加电压、电流、接口规格匹配器，但不要替换通用评分器。

## Formatter

Markdown、JSON、CSV 彼此独立。HTML 报告或表格导出应作为新的 formatter 增加。

Formatter 规则：

- 不输出 API secret 或 Cookie。
- 明确展示缺失字段。
- 保留 provider 和获取过程中的 warning。
- 保留商品 URL，方便用户人工核对。

## 后续可扩展功能

安全的扩展方向：

- 价格历史缓存，存放在 Git 外部
- 定时价格监控
- HTML 对比报告
- 1688 provider
- SKU 详情视图
- 电子元器件规格解析器

避免实现：

- 反检测浏览器自动化
- 凭证或 Cookie 持久化
- 大规模抓取模式
- 未验证字段的编造填充

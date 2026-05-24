# 安全策略

## 不要提交的内容

请不要把以下内容提交到 Git：

- `.env` 文件，或包含凭证的本地 shell 配置。
- API token、app key、app secret、adzone ID。
- Cookie、LocalStorage、SessionStorage、浏览器 profile、storage state。
- 原始 API 响应、大批量导出结果、账户余额截图、额度报告。

`.env.example` 只能保留变量名和安全占位值。如果凭证已经暴露，先到对应服务后台旋转或删除凭证，再继续使用。

## 使用边界

本项目只用于低频、用户授权的商品对比。数据来源应是已配置的 API，或用户可手动访问页面上的可见信息。

不要把本项目扩展成绕过登录、验证码、风控、设备指纹、频控、robots 规则或平台访问限制的工具。

## 问题反馈

安全问题请私下联系仓库维护者。不要在公开 issue 里贴真实凭证、原始 API 响应或账号相关数据。

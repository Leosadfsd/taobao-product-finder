# 已安装 Skill 校验

日期：2026-05-24

安装路径：

```text
%USERPROFILE%\.codex\skills\taobao-product-finder
```

## 需要检查的结果

- `install_skill.py --dry-run`：通过。
- `install_skill.py --force`：通过。
- 已安装 skill validation：通过。
- 无凭证时，已安装 CLI 的 `browser_assist` smoke test：通过。

## 应包含的安装文件

安装后的副本应包含运行时文件：

- `SKILL.md`
- `.env.example`
- `agents/openai.yaml`
- `assets/logo-200.png`
- `assets/logo-200-small.png`
- `references/api-providers.md`
- `references/extension-points.md`
- `references/justoneapi-smoke.md`
- `references/testing-and-release.md`
- `scripts/install_skill.py`
- `scripts/taobao_product_finder.py`

安装副本应排除 tests、Python cache、导出结果、报告、`.env`、Cookie、浏览器状态和原始生成数据。

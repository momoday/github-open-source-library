# AGENTS.md — 给 Codex / 其他 AI 编程助手的说明

这是一个纯静态网站：GitHub 开源项目选题工作台。没有构建步骤，没有后端，没有依赖。

## 怎么跑

```bash
python3 -m http.server 8000   # 然后打开 http://localhost:8000
```

不要双击 index.html，浏览器会拦 data.json 的读取。

## 文件

- `index.html` 页面结构
- `style.css` 样式（深色科幻风，手机自适应）
- `app.js` 全部前端逻辑：标签页、搜索（中英文关键词映射在 ZH_EN）、行业/判断/维护筛选、排序、卡片展开、协议红绿灯、爆款标题模板、复制写全文指令、localStorage 标记（key: ghol-marks）
- `data.json` 数据快照，结构：{generatedAt, libraryNote, trending[], latest[], picks[], library[]}
- `data/overrides.json` 人工大白话/判断覆盖，key 是 fullName，刷新数据时合并进去，不会被冲掉
- `scripts/update-data.py` 抓 GitHub 公开 API + trending 页刷新 data.json：5000 星以上全量（约一万三千个，按星星区间分段绕过搜索 1000 条上限）+ 稀缺行业低门槛补充；可选环境变量 GITHUB_TOKEN 提高限额
- `.github/workflows/update-data.yml` 每天自动跑脚本刷新 data.json 并提交

## 数据字段（每条项目）

fullName, url, description, plain（大白话说明，可空，空时页面显示 description）, industry（10 个行业之一）, verdict（变现文案/纯分享/避坑）, verdictReason, stars, forks, language, license（SPDX id，可空）, topics[], createdAt, pushedAt, rank（榜单名次）, starsToday, reason（仅 picks）

10 个行业固定：AI工具、电商/跨境、找工作/职场、财务/记账、内容创作/自媒体、软件开发、教育/学习、医疗健康、本地生活/门店、其他/新奇。每个项目只归一个行业，按「谁会为它付钱」分。

## 改的时候注意

- 保持纯静态、无构建、GitHub Pages 能直接部署；不要引入需要编译的框架
- 数据只用 GitHub 公开数据，不要编造星星数、协议、功能；判断（verdict）是规则粗筛，文案里要保留「以仓库 LICENSE 为准」的提醒
- 避坑类项目（破解/绕过限制/成人/盗版）只能给警告式标题，绝不能包装成能卖钱
- 标记存 localStorage，不要改成上传服务器；不要收集用户信息
- 不要把任何 token、账号、密钥写进仓库
- 改完起本地服务器实际打开检查：首屏、搜索、筛选、标记、选题池

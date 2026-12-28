# GitHub 开源项目库

把 GitHub 上的热门开源项目按行业分好，帮你挑选题、找能卖钱的项目。

不用注册，不用装软件，浏览器打开就能用。Codex、Claude Code 也能直接打开这个仓库帮你改。

## 这是什么

做 AI 分享、写公众号、发 X 的人，每天最头疼的是：今天写哪个项目？

这个工作台把项目先筛了一遍：

- **今日最值得分享 TOP5**：从热榜里挑出最值得写的 5 个，还告诉你为什么
- **今日热榜**：GitHub 当天最热的项目
- **最新开源**：最近 7 天刚发布、星星涨得最快的项目
- **项目库**：按 10 个行业分好的项目快照，可以搜、可以筛
- **我的选题池**：你点收藏、待写的项目都收在这里

每个项目都标了判断：**能卖钱**（能装给商家/团队收服务费）、**纯分享**（适合涨粉）、**避坑**（碰了容易出事，别带货）。协议旁边有红绿灯，点一下就知道能不能商用。

还能一键生成爆款标题，一键复制「写全文指令」，粘贴给你的 AI 就能写成文章。

## 怎么打开用

最简单：部署到 GitHub Pages（下面有步骤），打开网址就能用，手机电脑都行。

在自己电脑上看：

```bash
git clone https://github.com/momoday/github-open-source-library.git
cd github-open-source-library
python3 -m http.server 8000
```

然后浏览器打开 `http://localhost:8000`。

注意：不要双击 `index.html` 直接打开，浏览器不让它读数据文件，会显示加载失败。用上面的命令起个小服务器就行，或者用 `npx serve .`。

收藏、待写这些标记只存在你自己浏览器里，不上传、不共享。换浏览器或清缓存会没，重要选题记得自己备份。

## 怎么部署到 GitHub Pages

1. 把这个仓库 Fork 到你自己账号，或者下载后传到你自己的新仓库
2. 打开仓库的 Settings → Pages
3. Source 选 Deploy from a branch，Branch 选 main，文件夹选 / (root)，保存
4. 等一两分钟，页面上会给出网址，打开就是你的项目库

## 数据怎么更新

仓库里带了一份现成数据快照（`data.json`），打开就能看。

想刷新成最新数据，跑一句：

```bash
python3 scripts/update-data.py
```

它会去抓 GitHub 公开数据：今日热榜、最新开源、10 个行业各取头部项目，重新生成 `data.json`。不需要任何账号。

抓得太频繁会被 GitHub 限流。想提高限额，可以配一个自己的 GitHub token：

```bash
GITHUB_TOKEN=你的token python3 scripts/update-data.py
```

token 在 GitHub 的 Settings → Developer settings → Personal access tokens 里生成，只需要只读权限。别把 token 写进代码或传到仓库里。

想让它每天自动更新，可以用 GitHub Actions 定时跑这个脚本再提交，自己加个 workflow 就行，或者让你的 AI 帮你加。

## 怎么让 Codex / Claude Code 改

把仓库地址发给 Codex 或 Claude Code，或者在仓库目录里打开它们，直接说人话就行，比如：

- 「帮我把项目库扩到每个行业 200 个」
- 「搜索框加上按星星数筛选」
- 「把界面改成浅色」
- 「给每个项目补上大白话说明，写进 data/overrides.json」

仓库里有 `AGENTS.md` 和 `CLAUDE.md`，它们打开就知道这个项目怎么跑、数据长什么样、改的时候注意什么。

## 10 个行业怎么分的

按「谁会为它付钱」分，每个项目只进一个行业：

AI工具、电商/跨境、找工作/职场、财务/记账、内容创作/自媒体、软件开发、教育/学习、医疗健康、本地生活/门店、其他/新奇。

判断标准：

- **能卖钱**：能部署给商家或团队解决具体问题，收部署、培训、维护费的
- **纯分享**：清单、文档、提示词库、技能包、个人小工具，适合分享涨粉，卖不了钱
- **避坑**：涉及破解、绕过限制、成人内容、盗版仿冒的，碰了容易封号

判断是规则粗筛，只作选题参考。协议能不能商用、项目到底能不能卖，写之前自己去仓库页核实星星和 LICENSE，别照抄。

## 文件说明

- `index.html` / `style.css` / `app.js`：页面本身，纯静态，无构建步骤
- `data.json`：项目数据快照
- `data/overrides.json`：人工补的大白话说明和判断，刷新数据时不会被冲掉
- `scripts/update-data.py`：刷新数据的脚本
- `AGENTS.md` / `CLAUDE.md`：给 AI 编程助手看的说明

## 协议

MIT，随便用、随便改、随便商用，保留版权声明就行。

# gfm-intel
构网型变流器与储能控制软件技术情报监控系统。

- 在线入口：[构网观察](https://fxg1913.github.io/gfm-intel/)
- 自动更新：每天北京时间 08:17、14:17、20:17（GitHub Actions 调度可能延迟）。
- 健康提示：首页在最近一次构建超过 24 小时后显示红色异常提示。
- 历史去重：每次成功构建后将 `history.json` 持久化提交到仓库，不再只依赖会被回收的 Actions 缓存。
- 周报归档：每周五北京时间 20:17，将周报复制到 `reports/` 并更新 `heartbeat.md`，形成可追溯的仓库活动。
- 新闻日期：按信源发布时间判断；报道时间不等同于事件发生时间。证书状态仍需回查官方证书数据库。
- 收藏与已读：仅保存在当前手机/浏览器的本地存储，不会跨设备同步。

## 本地构建
Python 3.10+，安装 `requests feedparser pyyaml pillow` 后执行 `python build.py`，静态输出目录为 `public/`。

## GitHub Pages
仓库 Settings → Pages → Build and deployment → Source 选择 GitHub Actions。工作流需要 `contents: write`、`pages: write` 和 `id-token: write` 权限，用于保存去重历史、周报归档和发布静态站点。

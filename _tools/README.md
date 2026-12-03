# 总链接维护说明

**线上地址**：<https://jnzs666.github.io/files/>
**本机仓库**：`D:\个人知识库\03_输出报告\_github_pages`（GitHub `jnzs666/files`，master）

## 谁决定页面长什么样

| 文件 | 作用 | 能不能手改 |
|---|---|---|
| `manifest.json` | **唯一数据源**：板块 → 子目录 → 文件 | 可以，改完跑 `build.py` |
| `template.html` | 页面骨架（CSS / JS / 主题切换 / 搜索 / 复制） | 可以，改完跑 `build.py` |
| `index.html` | **生成物** | ❌ 不要手改，会被覆盖 |
| `_tools/*.py` | 工具 | — |

## 日常只需要一条命令

```powershell
$env:PYTHONIOENCODING='utf-8'
python "D:\个人知识库\03_输出报告\_github_pages\_tools\publish.py" "D:\某个\新报告.html" --board 抖音运营 --group 内容营销 --title "标题"
```

它会：算 id（原文件名 md5 前 10 位）→ 复制成 `<id>.html` → 更新 manifest → 重建 index
→ commit → push → 打印直链。

- 同一份文件重生成：**文件名别改**，同 id 会原地覆盖，不会出现两个版本。
- 想换板块/子目录：再跑一次 publish 指定新的即可（会自动从旧位置移走）。
- 只看不改：加 `--dry-run`；只改本地不提交：加 `--no-git`。

## 其他命令

```powershell
python _tools\build.py      # 只重建 index.html
python _tools\report.py     # 列出还没进总链接的 HTML（按时间倒序 + 建议板块）
```

## 板块 / 子目录

- 经营管理：战略与规划 · 经营分析 · 会议主持 · 法务与合规
- 人力资源：招聘 · 薪酬与绩效 · 简历与人才 · 培训与分享
- 抖音运营：抖音项目 · 达人数据 · 内容营销
- 产品开发：产品线与品类
- 供应链：库存与看板
- 其他：工具与技能 · 未分类

要加板块/子目录：改 `manifest.json` 里的 `boards` 结构（id 依次 `b0..bn`、子目录 `sN-M`），再 `build.py`。

## 推送失败

GitHub 偶尔连不上（`Recv failure: Connection was reset`）。本地提交不会丢，网络好了补推：

```powershell
git -C "D:\个人知识库\03_输出报告\_github_pages" -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push origin master
```

## 历史

- 2026-12-03：加 `manifest.json` + `template.html` + `_tools/`，首页从「手改 HTML」改成「脚本生成」；
  同时补齐 11/08–12/03 漏掉的 23 份成品。此前首页是逐个手改的，换个对话框就没人知道要归档。

# 小红书笔记工坊 · XHS Note Studio

从参考笔记里拆解结构，再用自己的材料写一篇新笔记。适合想在本机整理素材、比较互动数据和做封面的小团队与个人创作者。

**[快速开始](#快速开始) · [数据边界](#数据边界) · [English](#english) · [反馈建议](https://github.com/werrqqf33-byte/XHS-Note-Studio/issues)**

这是从本地小红书运营项目中提取的独立离线版，与小红书官方无关联。它保留原项目的统计、选题排序、文本相似度、措辞检查和构图规则，另配轻量的网页工作区。所有示例均为虚构。初稿采用规则模板，程序不会登录平台、采集网页、调用云端模型或替你发帖。

## 快速开始

1. 点击仓库的 **Code → Download ZIP**，解压整个目录。准备 Python 3.11 或更新版本，写作和分析只需标准库。
2. Windows 可双击 `start.cmd`。也可以在项目目录运行下方命令。macOS 或 Linux 若使用 `python3`，请相应替换命令中的 `python`。
3. 浏览器将自动打开本机页面。保持终端运行，结束前导出工作区，然后在终端按 **Ctrl+C**。直接双击 HTML 文件无法启动计算功能。

```sh
python -B studio.py
```

如需导出封面，先在同一个 Python 环境安装可选依赖。安装时可能需要联网，使用时可断网。中文排版建议使用微软雅黑、苹方或思源黑体。缺少可用字体时会提示哪些字符可能未绘制。

```sh
python -m pip install -r requirements.txt
```

## 试写一篇笔记

选 **体验虚构示例 → 生成初稿**。参考是一篇窗台绿植笔记，新主题是桌面理线。对照两者，可以看到程序怎样沿用开头提问和分段结构，再用自己的要点组织正文。示例和个人工作区分开，退出示例后不会合并修改。

| 工作区 | 可以做什么 |
| --- | --- |
| 笔记创作 | 粘贴有权使用的参考，填写新主题和事实，生成五个备选标题、初稿、结构说明和可编辑的提示词。检查草稿后复制全文或下载 TXT。 |
| 素材分析 | 在创作页点击「收入素材库」，在素材页补充点赞、收藏、评论。可以比较篇幅、点赞中位数、高频词与样本内排名。 |
| 封面排版 | 使用自有照片或无图排版。自动模式按局部对比度寻找文字留白，支持手动切换位置，输出 900 × 1200 PNG。 |
| 发布清单 | 保存不同版本的文字快照，填写本地计划时间，完成后手动标记。仅记录计划，没有后台通知。 |

- 统计时，互动指标按样本内百分位加权。点赞、收藏、评论依次占 40%、40%、20%，缺失项按剩余比例换算。请区分“未知”和“零”。
- 草稿检查涵盖当前参考及库中笔记，最多 50 篇，单篇正文最多 12,000 字，参考正文合计不超过 120,000 字。相似度结合标题、连续重合片段、四字片段和词频。分数只供编辑参考，不能证明原创或预测推荐量。
- 写作提示词默认只提供结构和待填位置。发送给其他工具前请自行核实分享范围。请在发布前补齐占位内容，核对价格、个人经历和效果描述。
- 单张静态 JPG、PNG 或 WebP 最大 8 MiB、1600 万像素，最长边 8192 像素。导出时重新编码，图片中的可见内容仍需自行检查。

## 数据边界

计算服务只监听本机回环地址，页面仅向当前本机服务提交计算请求。程序不建立账号、不写访问日志、不使用浏览器持久存储。**刷新、关闭页面或终止程序前，务必先导出并确认备份已保存。**

工作区 JSON 包含参考素材、填写的事实、提示词、草稿和清单，未加密。导入会在确认后替换工作区。原图、封面预览和分析结果不随 JSON 保存，请单独下载封面。把导出文件放在代码目录之外的私人位置。

如需[报告问题或提建议](https://github.com/werrqqf33-byte/XHS-Note-Studio/issues)，请附上系统环境、复现步骤、预期和实际结果。公开反馈仅用自己编写的虚构例子，勿上传真实笔记、带账号信息的截图或个人工作区文件。

## 开发

- `analysis.py` 实现样本统计、互动排序、文本相似度与文风提示。
- `writing.py` 处理结构提取、选题排序、初稿与事实提醒。
- `visuals.py` 处理本地构图、文字适配与 PNG 输出。
- `studio.py` 提供本机页面与计算入口。可用 `--no-browser` 禁止自动打开浏览器，也可用 `--port` 指定本机端口。

在根目录运行以下命令。未安装 Pillow 时会跳过图像测试。

```sh
python -B -m unittest discover -v
```

## English

XHS Note Studio is an independent local writing tool for Chinese-language notes. Analyze a small collection, build an outline from an authorized reference, draft from your own facts, check text overlap and lay out a portrait cover. Drafting uses local rules. There is no platform login, scraping, cloud inference or automatic publishing.

Run `python -B studio.py` with Python 3.11 or newer. On Windows, you can also run `start.cmd`. Install Pillow with `python -m pip install -r requirements.txt` for optional PNG rendering. Use a CJK font for Chinese covers. The interface is in Chinese.

Export the workspace before closing or refreshing. Keep unencrypted backups private. Images are excluded from backups. Use fictional examples in public issues.

[MIT License](LICENSE)

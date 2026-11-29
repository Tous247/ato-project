"""把 docs/项目书.md 转成 Word 报告骨架（封面 + 目录域 + 表格 + 代码块）。

用法：
    python docs/make_report_docx.py
输出：
    docs/报告骨架_学号_姓名_学卡AI.docx

生成后请：
1. 重命名为「学号_姓名_项目名称.docx」；
2. 在 Word 中右键目录 → 更新域，生成带页码的目录；
3. 按 docs/证据索引.md 的编号，在「图X-XX」出现的位置插入截图。
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

DOCS = Path(__file__).resolve().parent
SRC = DOCS / "报告正文.md"
OUT = DOCS / "学号_姓名_学卡AI智能学习卡片系统.docx"
IMAGES = DOCS / "evidence" / "ui"

INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
CENTER = WD_ALIGN_PARAGRAPH.CENTER


def _cjk(run, font: str) -> None:
    """同时设置西文与中文字体。"""
    run.font.name = font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font)
    rfonts.set(qn("w:ascii"), font)
    rfonts.set(qn("w:hAnsi"), font)


def add_inline(par, text: str, *, size: float | None = None, bold_all: bool = False) -> None:
    """渲染 **粗体** 与 `行内代码`。"""
    for token in INLINE_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = par.add_run(token[2:-2])
            run.bold = True
            _cjk(run, "宋体")
        elif token.startswith("`") and token.endswith("`"):
            run = par.add_run(token[1:-1])
            _cjk(run, "Consolas")
            run.font.size = Pt(9)
        else:
            run = par.add_run(token)
            if bold_all:
                run.bold = True
            _cjk(run, "宋体")
        if size:
            run.font.size = Pt(size)


def shade_cell(cell, fill: str = "F2F2F2") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def shade_par(par, fill: str = "F7F7F7") -> None:
    p_pr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    p_pr.append(shd)


def add_table(doc, rows: list[list[str]], *, font_size: float = 9) -> None:
    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(cols):
            cell = table.cell(i, j)
            cell.text = ""
            add_inline(cell.paragraphs[0], row[j] if j < len(row) else "", size=font_size, bold_all=(i == 0))
            if i == 0:
                shade_cell(cell)
    doc.add_paragraph()


def add_heading(doc, text: str, level: int) -> None:
    par = doc.add_heading(level=level)
    add_inline(par, text)
    for run in par.runs:
        _cjk(run, "微软雅黑")


def add_code(doc, block: list[str]) -> None:
    par = doc.add_paragraph()
    par.paragraph_format.left_indent = Cm(0.4)
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.space_after = Pt(4)
    run = par.add_run("\n".join(block))
    _cjk(run, "Consolas")
    run.font.size = Pt(8.5)
    shade_par(par)


def build_cover(doc: Document) -> None:
    for _ in range(4):
        doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = CENTER
    run = title.add_run("学卡 AI")
    run.bold = True
    run.font.size = Pt(30)
    _cjk(run, "微软雅黑")

    sub = doc.add_paragraph()
    sub.alignment = CENTER
    run = sub.add_run("智能学习卡片生成与记忆系统")
    run.font.size = Pt(16)
    _cjk(run, "微软雅黑")

    desc = doc.add_paragraph()
    desc.alignment = CENTER
    run = desc.add_run("—— 生成式人工智能应用基础二 · 课程作业 ——")
    run.font.size = Pt(12)
    _cjk(run, "宋体")

    for _ in range(3):
        doc.add_paragraph()

    info = [
        ["项目名称", "学卡 AI（StudyCard AI）"],
        ["学号", "（请填写）"],
        ["姓名", "（请填写）"],
        ["班级", "（请填写）"],
        ["指导教师", "（请填写）"],
        ["提交日期", "（请填写）"],
        ["项目版本", "v1.0（Git tag v1.0）"],
        ["代码仓库", "（请填写 Gitee 链接）"],
    ]
    add_table(doc, info, font_size=11)

    note = doc.add_paragraph()
    note.alignment = CENTER
    run = note.add_run(
        "本报告由 docs/make_report_docx.py 依据 docs/报告正文.md 生成，插图取自 docs/evidence/ui/ 的真实运行截图；"
        "封面信息与 Gitee 链接请在提交前补填。"
    )
    run.font.size = Pt(9)
    run.italic = True
    _cjk(run, "宋体")
    doc.add_page_break()


def add_picture(doc: Document, alt: str, target: Path) -> None:
    """插入截图并居中，图注放在图下方（Word/WPS 均可直接显示）。"""
    if not target.exists():
        par = doc.add_paragraph()
        add_inline(par, f"【待补图】{alt}（未找到文件 {target.name}）")
        return
    width = Cm(7.2) if "窄屏" in target.name else Cm(14.5)
    doc.add_picture(str(target), width=width)
    doc.paragraphs[-1].alignment = CENTER
    caption = doc.add_paragraph()
    caption.alignment = CENTER
    add_inline(caption, alt, size=9)


def add_placeholder(doc: Document, lines: list[str]) -> None:
    """渲染"插图位"说明框：黄色底、带边框，方便本人手工粘图。"""
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    shade_cell(cell, "FFF7E6")
    cell.text = ""
    first = True
    for index, line in enumerate(lines):
        par = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        par.paragraph_format.space_after = Pt(2)
        add_inline(par, line, size=9.5)
        if index == 0:
            for run in par.runs:
                run.bold = True
    doc.add_paragraph()


def build_converter(doc: Document) -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        image = re.match(r"^!\[(.*?)\]\((.+?)\)\s*$", line)
        if image:
            alt, rel = image.group(1), image.group(2)
            add_picture(doc, alt, (SRC.parent / rel).resolve())
            i += 1
            continue

        if line.startswith("【插图位"):
            block = [line]
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].startswith("【插图位"):
                block.append(lines[i].strip())
                i += 1
            add_placeholder(doc, block)
            continue

        if line.startswith("```"):
            block: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            add_code(doc, block)
            i += 1
            continue

        if line.startswith("|"):
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                raw = lines[i].strip().strip("|")
                if not re.fullmatch(r"[\s:\-|]+", raw):
                    rows.append([c.strip() for c in raw.split("|")])
                i += 1
            if rows:
                add_table(doc, rows)
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            if level >= 2:
                add_heading(doc, text, min(level - 1, 4))
            i += 1
            continue

        if line.strip() in ("", "---"):
            i += 1
            continue

        if line.startswith("> "):
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Cm(0.6)
            add_inline(par, line[2:], size=9)
            for run in par.runs:
                run.italic = True
            i += 1
            continue

        bullet = re.match(r"^[-*]\s+(.*)$", line)
        if bullet:
            par = doc.add_paragraph(style="List Bullet")
            add_inline(par, bullet.group(1))
            i += 1
            continue

        numbered = re.match(r"^\d+\.\s+(.*)$", line)
        if numbered:
            par = doc.add_paragraph(style="List Number")
            add_inline(par, numbered.group(1))
            i += 1
            continue

        par = doc.add_paragraph()
        add_inline(par, line.strip())
        i += 1


def collect_entries() -> list[tuple[int, str]]:
    """从报告正文中抽取章节标题（## → 一级，### → 二级）。"""
    entries: list[tuple[int, str]] = []
    for line in SRC.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(#{2,3})\s+(.*)$", line.strip())
        if not m:
            continue
        level, text = len(m.group(1)) - 1, m.group(2).strip()
        entries.append((level, text))
    return entries


def _toc_entry(par, level: int, text: str) -> None:
    par.paragraph_format.space_after = Pt(3)
    par.paragraph_format.left_indent = Cm(0 if level == 1 else 0.75)
    run = par.add_run(text)
    run.font.size = Pt(11 if level == 1 else 10)
    run.bold = level == 1
    _cjk(run, "微软雅黑" if level == 1 else "宋体")


def add_toc(doc: Document, entries: list[tuple[int, str]]) -> None:
    """插入 Word 自动目录域，并预置静态条目（打开即可见，更新后带页码）。"""
    hint = doc.add_paragraph()
    hint.paragraph_format.space_after = Pt(6)
    run = hint.add_run("（自动目录：在 WPS 中右键此处 → 更新目录，即可生成页码；条目已预置，可直接使用）")
    run.font.size = Pt(9)
    run.italic = True
    _cjk(run, "宋体")

    first = doc.add_paragraph()
    head = first.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = r'TOC \o "1-3" \h \z \u'
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    for node in (begin, instr, sep):
        head._r.append(node)

    level0, text0 = entries[0]
    _toc_entry(first, level0, text0)

    for level, text in entries[1:]:
        par = doc.add_paragraph()
        _toc_entry(par, level, text)

    tail = doc.add_paragraph()
    end_run = tail.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def build_appendix(doc: Document) -> None:
    doc.add_page_break()
    add_heading(doc, "附录 A　截图插入清单（按编号补图）", 1)
    add_table(
        doc,
        [
            ["编号", "内容", "对应验收/问题"],
            ["图1-01~1-06", "首次需求、追加要求、验收标准讨论", "需求分析阶段"],
            ["图2-01~2-08", "技术选型、表结构、SM-2 伪代码讨论", "方案设计阶段"],
            ["图3-01~3-15", "脚手架生成、模块实现、首次跑通", "初始实现阶段"],
            ["图4-01~4-20", "复习队列、AI 生成、统计、CSV", "功能迭代阶段"],
            ["图5-01~5-12", "报错界面、失败单测、修复后验证", "问题 P1~P6"],
            ["图6-01", "登录 / 注册页", "US-01"],
            ["图6-02", "我的卡组（待复习角标、AI 状态徽标）", "AC-01 / AC-03"],
            ["图6-03", "空正面校验红字提示", "AC-02"],
            ["图6-04", "AI 面板与降级提示", "AC-07"],
            ["图6-05", "AI 生成结果可编辑表格", "AC-06"],
            ["图6-06", "卡片列表（来源 / 间隔 / EF / 到期）", "AC-05"],
            ["图6-07", "复习页翻面前后 + 4 档按钮", "AC-05"],
            ["图6-08", "本轮复习小结", "AC-09"],
            ["图6-09", "统计页（柱状图与掌握度）", "AC-11"],
            ["图6-10", "375×667 窄屏复习页", "AC-12"],
            ["图6-11", "/docs 接口文档", "工具证据"],
            ["图6-12", "pytest 48 passed", "验证证据"],
            ["图6-13", "/api/ai/status 掩码", "安全要求"],
            ["图6-14", "数据库卡片与复习记录", "AC-09 / AC-11"],
        ],
        font_size=9,
    )

    add_heading(doc, "附录 B　原始运行证据（docs/evidence/logs/）", 1)
    add_table(
        doc,
        [
            ["文件", "内容", "对应问题"],
            ["05-01-pytest首次失败_1failed47passed.log", "真实 pytest 失败输出", "P3"],
            ["05-02-pytest修复后48passed.log", "修复后全部通过", "P3 验证"],
            ["04-01-npm安装EPERM报错.log", "npm 缓存目录不可写", "P2"],
            ["05-03-冒烟脚本GBK编码崩溃traceback.log", "UnicodeEncodeError", "P5"],
            ["05-04-冒烟脚本修复后14项全PASS.log", "14 项 PASS", "P5 验证"],
        ],
        font_size=9,
    )

    add_heading(doc, "附录 C　开发与运行环境", 1)
    add_table(
        doc,
        [
            ["项", "版本 / 说明"],
            ["操作系统", "Windows"],
            ["Python", "3.13.15（要求 3.11+）"],
            ["后端依赖", "fastapi 0.165.0 / uvicorn 0.54.0 / SQLAlchemy 2.1.9 / pydantic 2.14.4 / httpx 0.28.1"],
            ["前端", "Vue 3.5 + Vue Router 4.5 + Vite 6.4.6（Node v26.13.1）"],
            ["数据库", "SQLite（首次启动自动建表）"],
            ["AI 服务", "DeepSeek deepseek-chat（未配置 Key 时降级为本地规则）"],
            ["测试", "pytest 48 例 + 端到端冒烟 14 步"],
        ],
        font_size=9,
    )


def main() -> None:
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2.4)
        section.bottom_margin = Cm(2.4)
        section.left_margin = Cm(2.6)
        section.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.size = Pt(10.5)
    normal.font.name = "宋体"
    try:
        rpr = normal.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        rfonts.set(qn("w:eastAsia"), "宋体")
    except Exception:
        pass
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(4)

    build_cover(doc)
    add_heading(doc, "目　录", 1)
    add_toc(doc, collect_entries())
    doc.add_page_break()

    build_converter(doc)

    candidates = [
        OUT,
        OUT.with_name(OUT.stem + "_new" + OUT.suffix),
        OUT.with_name(OUT.stem + "_最新" + OUT.suffix),
    ]
    for target in candidates:
        try:
            doc.save(target)
            print(f"已生成：{target}")
            if target != OUT:
                print("原文件被 Word/WPS 占用，已另存；关闭文档后请用它替换正式文件名。")
            break
        except PermissionError:
            continue
    else:
        print("保存失败：所有候选文件名都被占用，请关闭 Word/WPS 后重试。")
    print("下一步：重命名为「学号_姓名_项目名称.docx」→ 更新目录域 → 按编号插入截图 → 补写第 7 章个人总结。")


if __name__ == "__main__":
    main()

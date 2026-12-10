"""
设计系统回归测试

规格：docs/specs/2026-12-10-frontend-design-refresh-design.md

锁定三件事：
  1. 令牌是唯一的颜色来源：除 tokens.css 的基础层外，其它 CSS 不得出现裸十六进制色值
  2. 可访问性：语义色的对比度达到 WCAG 2.2 AA（正文 4.5:1）
  3. 页面确实加载了令牌，并且有动效降级与可见焦点

运行：
  python -m pytest tests/test_design_system.py -v
"""

import os
import re
import sys

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

CSS_DIR = os.path.join(PROJECT_ROOT, "static", "css")
TOKENS_FILE = os.path.join(CSS_DIR, "tokens.css")
DASHBOARD = os.path.join(PROJECT_ROOT, "templates", "dashboard.html")

# tokens.css 自身允许写基础色板（它就是色值的唯一定义处）
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _token_map(css_text):
    """解析 :root 里的 --name: value; 声明。"""
    return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", css_text))


# ==================== 1. 令牌是唯一颜色来源 ====================


def test_tokens_file_exists_with_core_tokens():
    """tokens.css 必须定义核心语义令牌。"""
    assert os.path.exists(TOKENS_FILE), "缺少 static/css/tokens.css"
    tokens = _token_map(_read(TOKENS_FILE))

    required = [
        "--color-primary", "--color-accent", "--color-bg", "--color-surface",
        "--color-text", "--color-text-muted", "--color-border",
        "--color-success", "--color-danger", "--color-focus",
        "--font-heading", "--font-body",
        "--r-sm", "--r-md", "--shadow-sm",
        "--dur-fast", "--dur-base",
    ]
    missing = [name for name in required if name not in tokens]
    assert not missing, f"tokens.css 缺少令牌：{missing}"


def test_no_raw_hex_outside_tokens():
    """除 tokens.css 外，任何 CSS 都不得出现裸十六进制色值。"""
    offenders = []
    for name in sorted(os.listdir(CSS_DIR)):
        if not name.endswith(".css") or name == "tokens.css":
            continue
        path = os.path.join(CSS_DIR, name)
        for lineno, line in enumerate(_read(path).splitlines(), start=1):
            if HEX.search(line):
                offenders.append(f"{name}:{lineno}: {line.strip()[:80]}")

    assert not offenders, (
        "以下位置直接写死了颜色，应改为引用设计令牌：\n  " + "\n  ".join(offenders)
    )


# ==================== 2. 对比度 ====================


def _relative_luminance(hex_color):
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]

    def linear(channel):
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(c) for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    """WCAG 2.x 对比度公式。"""
    l1, l2 = _relative_luminance(fg), _relative_luminance(bg)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _resolve(tokens, name, depth=0):
    """把 var(--x) 链解析成最终色值。"""
    value = tokens[name].strip()
    match = re.fullmatch(r"var\((--[\w-]+)\)", value)
    if match and depth < 10:
        return _resolve(tokens, match.group(1), depth + 1)
    return value


@pytest.mark.parametrize("text_token, bg_token", [
    ("--color-text", "--color-surface"),
    ("--color-text", "--color-bg"),
    ("--color-text-muted", "--color-surface"),
    ("--color-text-muted", "--color-bg"),
    ("--color-primary", "--color-surface"),
    ("--color-success", "--color-surface"),
    ("--color-danger", "--color-surface"),
    ("--color-on-primary", "--color-primary"),
])
def test_semantic_color_contrast_meets_aa(text_token, bg_token):
    """语义色组合的对比度必须达到 AA 的 4.5:1。"""
    tokens = _token_map(_read(TOKENS_FILE))
    fg = _resolve(tokens, text_token)
    bg = _resolve(tokens, bg_token)

    assert HEX.fullmatch(fg), f"{text_token} 未解析为色值：{fg}"
    assert HEX.fullmatch(bg), f"{bg_token} 未解析为色值：{bg}"

    ratio = contrast_ratio(fg, bg)
    assert ratio >= 4.5, f"{text_token} 在 {bg_token} 上对比度只有 {ratio:.2f}:1"


# ==================== 3. 页面接线与可访问性 ====================


def test_dashboard_loads_tokens_first():
    """tokens.css 必须是最先加载的样式表。"""
    html = _read(DASHBOARD)
    css_links = re.findall(r'<link[^>]+href="(/static/css/[^"]+)"', html)
    assert css_links, "未找到样式表引用"
    assert css_links[0].endswith("tokens.css"), (
        f"第一个样式表应为 tokens.css，实际是 {css_links[0]}"
    )


def test_reduced_motion_fallback_exists():
    """必须有 prefers-reduced-motion 降级。"""
    tokens_css = _read(TOKENS_FILE)
    assert "prefers-reduced-motion" in tokens_css, "tokens.css 未处理减少动效"


def test_focus_is_visible():
    """不得出现去掉焦点样式又没有替代的规则。"""
    offenders = []
    for name in sorted(os.listdir(CSS_DIR)):
        if not name.endswith(".css"):
            continue
        text = _read(os.path.join(CSS_DIR, name))
        for match in re.finditer(r"outline\s*:\s*none", text):
            start = max(0, match.start() - 300)
            window = text[start:match.end() + 300]
            if "focus-visible" not in window and "box-shadow" not in window:
                offenders.append(f"{name}: {match.group(0)} 附近没有替代焦点样式")
    assert not offenders, "\n".join(offenders)


# ==================== 4. 字号阶梯 ====================

FONT_SIZE_SCALE = {"12px", "14px", "16px", "20px", "24px", "32px", "40px"}

FONT_SIZE = re.compile(r"font-size:\s*([^;]+);")


def _font_sizes_outside_tokens():
    """收集 tokens.css 之外所有字号声明。"""
    found = []
    for name in sorted(os.listdir(CSS_DIR)):
        if not name.endswith(".css") or name == "tokens.css":
            continue
        for lineno, line in enumerate(_read(os.path.join(CSS_DIR, name)).splitlines(), start=1):
            for match in FONT_SIZE.finditer(line):
                found.append((name, lineno, match.group(1).strip()))
    return found


def test_font_sizes_come_from_the_scale():
    """每个字号都必须来自 7 档阶梯（不允许 12.5px、13px、72px 之类的散值）。

    允许两种写法：阶梯内的字面量，或引用 --text-* 令牌。
    """
    allowed_tokens = {"var(--text-xs)", "var(--text-sm)", "var(--text-md)",
                      "var(--text-lg)", "var(--text-xl)", "var(--text-2xl)",
                      "var(--text-3xl)"}

    offenders = []
    for name, lineno, value in _font_sizes_outside_tokens():
        base = value.replace(" !important", "").strip()
        if base in FONT_SIZE_SCALE or base in allowed_tokens:
            continue
        offenders.append(f"{name}:{lineno}: {value}")
    assert not offenders, (
        "以下字号不在阶梯内：\n  " + "\n  ".join(offenders)
    )


def test_no_half_pixel_font_sizes():
    """明确禁止半像素字号（12.5px / 13.5px / 14.5px）。"""
    offenders = [
        f"{name}:{lineno}: {value}"
        for name, lineno, value in _font_sizes_outside_tokens()
        if re.match(r"^\d+\.\d+px", value)
    ]
    assert not offenders, "存在半像素字号：\n  " + "\n  ".join(offenders)


def test_tokens_define_the_scale():
    """tokens.css 必须定义完整的字号阶梯。"""
    tokens = _token_map(_read(TOKENS_FILE))
    for name in ("--text-xs", "--text-sm", "--text-md", "--text-lg",
                 "--text-xl", "--text-2xl", "--text-3xl"):
        assert name in tokens, f"tokens.css 缺少 {name}"


# ==================== 5. 标题语义 ====================

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def test_card_titles_use_heading_semantics():
    """卡片标题必须有语义标签，而不是纯 div（屏幕阅读器要能按标题导航）。

    允许的写法：标题元素本身（如 <h2 class="card-title">），
    或 div 上带 role="heading" + aria-level。
    """
    html = _read(DASHBOARD)
    offenders = []
    for match in re.finditer(r'<(div|span|p)[^>]*class="[^"]*\b(card-title|card-header-title)\b[^"]*"[^>]*>', html):
        tag = match.group(0)
        if 'role="heading"' in tag:
            continue
        offenders.append(tag[:100])
    assert not offenders, (
        "以下卡片标题缺少语义（应使用标题标签或 role=\"heading\"）：\n  "
        + "\n  ".join(offenders)
    )


# ==================== 6. 间距栅格与断点 ====================

# 规格：docs/specs/2026-12-10-layout-grid-refresh-design.md
SPACING_PROP = re.compile(r"\b(?:padding|margin|gap)(?:-[a-z]+)?:\s*([^;]+);")
ALLOWED_BREAKPOINTS = {375, 768, 1024, 1440}
BREAKPOINT_TOLERANCE = 1


def _spacing_px_values():
    """收集 padding/margin/gap 声明中的 px 字面量。"""
    found = []
    for name in sorted(os.listdir(CSS_DIR)):
        if not name.endswith(".css") or name == "tokens.css":
            continue
        for lineno, line in enumerate(_read(os.path.join(CSS_DIR, name)).splitlines(), start=1):
            for match in SPACING_PROP.finditer(line):
                for part in match.group(1).split():
                    if re.fullmatch(r"\d+(?:\.\d+)?px", part):
                        found.append((name, lineno, part))
    return found


def test_spacing_sits_on_4px_grid():
    """间距字面量必须是 4 的倍数（规格第 5 节）。"""
    offenders = [
        f"{name}:{lineno}: {value}"
        for name, lineno, value in _spacing_px_values()
        if float(value[:-2]) % 4 != 0
    ]
    assert not offenders, (
        "以下间距不在 4px 栅格上：\n  " + "\n  ".join(offenders[:40])
    )


def test_breakpoints_are_from_the_fixed_set():
    """媒体查询断点只允许 375 / 768 / 1024 / 1440（±1）。"""
    widths = set()
    for name in sorted(os.listdir(CSS_DIR)):
        if not name.endswith(".css"):
            continue
        for match in re.finditer(r"@media[^{]*?(\d+)px", _read(os.path.join(CSS_DIR, name))):
            widths.add(int(match.group(1)))

    offenders = sorted(
        w for w in widths
        if not any(abs(w - allowed) <= BREAKPOINT_TOLERANCE for allowed in ALLOWED_BREAKPOINTS)
    )
    assert not offenders, f"出现了非约定断点：{offenders}（允许 {sorted(ALLOWED_BREAKPOINTS)}）"


def test_spacing_tokens_exist():
    """tokens.css 必须定义完整的间距与密度令牌。"""
    tokens = _token_map(_read(TOKENS_FILE))
    required = [
        "--space-1", "--space-2", "--space-3", "--space-4", "--space-5",
        "--space-6", "--space-8", "--space-12",
        "--card-padding", "--card-padding-compact", "--stack-gap", "--section-gap",
    ]
    missing = [name for name in required if name not in tokens]
    assert not missing, f"tokens.css 缺少：{missing}"


# ==================== 7. 数据容器必须有渲染逻辑 ====================

# 成长页里由 JS 填充的容器
GROWTH_DATA_CONTAINERS = [
    "subject-progress-list",
    "week-stars-grid",
    "timeline-list",
]


def test_data_containers_are_rendered_by_js():
    """数据容器的 id 必须同时出现在 HTML 与 dashboard.js 中。

    背景：截图里的成长页有两个卡片永远显示占位文案，
    因为 subject-progress-list / timeline-list 在 JS 中零引用。
    """
    html = _read(DASHBOARD)
    js = _read(os.path.join(PROJECT_ROOT, "static", "js", "dashboard.js"))

    missing_html = [i for i in GROWTH_DATA_CONTAINERS if f'id="{i}"' not in html]
    missing_js = [i for i in GROWTH_DATA_CONTAINERS if i not in js]

    assert not missing_html, f"HTML 缺少容器：{missing_html}"
    assert not missing_js, f"dashboard.js 从未引用这些容器（永远不会渲染）：{missing_js}"


def test_empty_states_offer_an_action():
    """空状态必须给出可点的下一步，而不是只有一句占位文字。

    页面级空状态（模板内静态渲染的）统一检查；
    动态渲染的空状态由 test_data_containers_are_rendered_by_js 与
    test_inline_empty_states_offer_an_action 覆盖。
    """
    html = _read(DASHBOARD)
    blocks = re.findall(r'<div class="empty-state">(.*?)</div>\s*</div>', html, re.S)
    assert blocks, "模板里没有任何空状态"
    offenders = [b[:80] for b in blocks if "<button" not in b]
    assert not offenders, f"空状态缺少行动按钮：{offenders}"


def test_inline_empty_states_offer_an_action():
    """JS 里拼出来的空状态同样必须带按钮。"""
    js = _read(os.path.join(PROJECT_ROOT, "static", "js", "dashboard.js"))
    blocks = re.findall(r"'<div class=\"empty-state\">'(.*?)'</div>'", js, re.S)
    assert blocks, "JS 中没有空状态模板"
    offenders = [b[:80] for b in blocks if "<button" not in b]
    assert not offenders, f"JS 空状态缺少行动按钮：{offenders}"


# ==================== 8. 指标卡规范 ====================

STAT_ICON = re.compile(r'<div class="stat-icon">(.*?)</div>', re.S)


def test_stat_card_icons_are_svg():
    """指标卡图标必须是 SVG，而不是 emoji（设计库明确要求）。"""
    html = _read(DASHBOARD)
    icons = STAT_ICON.findall(html)
    assert icons, "模板里没有指标卡图标"

    offenders = [icon[:40] for icon in icons if "<svg" not in icon]
    assert not offenders, (
        f"仍有 {len(offenders)} 个指标卡用 emoji 当图标：{offenders[:6]}"
    )


def test_stat_values_have_units():
    """指标卡的数值单位要单独成元素，便于排版与读屏。"""
    html = _read(DASHBOARD)
    values = re.findall(r'<div class="stat-value" id="([^"]+)">([^<]*)</div>', html)
    assert values, "模板里没有指标卡数值"

    # 纯数字类指标（时长/个数/天数）应带 .stat-unit，百分比可以不拆
    offenders = []
    for element_id, content in values:
        text = content.strip()
        if text.endswith("%"):
            continue
        if re.search(r"[A-Za-z\u4e00-\u9fff]", text) and "stat-unit" not in content:
            offenders.append(f"{element_id}: {text}")
    assert not offenders, f"数值未拆分单位：{offenders}"






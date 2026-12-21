"""Formatação das exportações elite (txt, html, xlsx). Não altera dados gravados."""
import io
import json
import re

import xlsxwriter


def parse_numbers(raw):
    if raw is None:
        return []
    if isinstance(raw, float) and str(raw) == "nan":
        return []
    if isinstance(raw, (list, tuple)):
        out = []
        for n in raw:
            if isinstance(n, (list, tuple)):
                out.extend(int(x) for x in n if str(x).strip() != "")
            elif str(n).strip() != "":
                out.append(int(n))
        return out
    s = str(raw).strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            return parse_numbers(json.loads(s))
        except Exception:
            pass
    tokens = re.split(r"[,;|\s]+", s)
    nums = []
    for t in tokens:
        t = t.strip()
        if re.fullmatch(r"-?\d+", t):
            nums.append(int(t))
    return nums


def pad2(n):
    return f"{int(n):02d}"


def format_dezenas(raw, sep=" "):
    return sep.join(pad2(n) for n in parse_numbers(raw))


_MONTH_ABBR = {
    "janeiro": "Jan",
    "fevereiro": "Fev",
    "março": "Mar",
    "marco": "Mar",
    "abril": "Abr",
    "maio": "Mai",
    "junho": "Jun",
    "julho": "Jul",
    "agosto": "Ago",
    "setembro": "Set",
    "outubro": "Out",
    "novembro": "Nov",
    "dezembro": "Dez",
}


def month_abbr(raw):
    s = str(raw or "").strip()
    if not s:
        return ""
    found = _MONTH_ABBR.get(s.lower())
    if found:
        return found
    if len(s) <= 3:
        return s[:1].upper() + s[1:].lower()
    return s[:3].title()


def format_combo_line(raw_nums, mes=""):
    line = format_dezenas(raw_nums, sep=" ")
    abbr = month_abbr(mes)
    if abbr:
        return f"{line} {abbr}"
    return line


def xlsx_bytes(pairs, extra_headers, header_color, sheet_name="Elite", currency_extra=None):
    """
    pairs: lista de (nums, extra_values)
    extra_headers: títulos das colunas após as dezenas
    currency_extra: índices (0-based) em extra_values que são moeda
    """
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    ws = workbook.add_worksheet(sheet_name[:31])

    header_fmt = workbook.add_format({
        "bold": True,
        "bg_color": header_color,
        "font_color": "white",
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True,
    })
    cell_fmt = workbook.add_format({
        "border": 1,
        "align": "center",
        "valign": "vcenter",
    })
    text_fmt = workbook.add_format({
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "num_format": "@",
    })
    currency_fmt = workbook.add_format({
        "num_format": "R$ #,##0.00",
        "border": 1,
        "align": "center",
        "valign": "vcenter",
    })

    extra_headers = list(extra_headers or [])
    currency_extra = set(currency_extra or [])
    max_nums = max((len(p[0]) for p in pairs), default=0)
    n_extra = len(extra_headers)
    total_cols = max_nums + n_extra
    widths = [5] * total_cols

    def bump(col, value):
        if col < 0 or col >= len(widths):
            return
        text = "" if value is None else str(value)
        widths[col] = max(widths[col], min(len(text) + 2, 28))

    if max_nums == 1:
        ws.write(0, 0, "Dezenas", header_fmt)
        bump(0, "Dezenas")
    elif max_nums > 1:
        ws.merge_range(0, 0, 0, max_nums - 1, "Dezenas", header_fmt)
        for c in range(max_nums):
            bump(c, "00")

    for i, h in enumerate(extra_headers):
        col = max_nums + i
        ws.write(0, col, h, header_fmt)
        bump(col, h)

    for r, (nums, extra) in enumerate(pairs, start=1):
        for c, n in enumerate(nums):
            text = pad2(n)
            ws.write_string(r, c, text, text_fmt)
            bump(c, text)
        extra = list(extra or [])
        for i, val in enumerate(extra):
            col = max_nums + i
            fmt = currency_fmt if i in currency_extra else cell_fmt
            if isinstance(val, str):
                ws.write_string(r, col, val, text_fmt if i not in currency_extra else fmt)
            else:
                ws.write(r, col, val, fmt)
            bump(col, val)

    for i, w in enumerate(widths):
        ws.set_column(i, i, max(w, 5))

    workbook.close()
    output.seek(0)
    return output

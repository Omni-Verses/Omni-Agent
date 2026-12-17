"""Model-facing texts of the benchmark tools.

``zh`` holds the exact texts used for the paper's evaluation (extractor prompt, native baseline prompt, Claude Code
hint); ``en`` is a translation for runs on the English questions.
"""
from __future__ import annotations

from ..i18n import Text

EXTRACT = Text({
    "en": {
        "system": """You are an information extractor; you do not judge correctness. You are given a question, the entries to extract and the final answer of an agent. Output JSON:

items: for each entry key, give
- value: the definite value the agent gives as its final answer. Convert numbers to the unit in the key name (hz, s, ms, m, mm, km, m2, ml, deg, pct meaning percent, bpm, count meaning a number of items, etc.); give times as ISO 8601 or seconds as the entry says; yes/no questions as true/false; for entries with choices pick one of the choices (same meaning is enough; pick the closest one). If no definite value is given, use null.
- definitive: whether the agent gives one definite value as its final answer (even if it states assumptions). Only a conditional answer ("if ... then ..."), only raw quantities, or an explicit statement that it cannot be determined or that the file cannot be opened all count as false.
- conditional_values: the candidate values the agent gives in a conditional answer (converted to the key's unit as well); [] if none.
- cannot_open: whether the agent says it cannot read, open or decode the file or modality needed for this sub-question (true/false).
- note: one sentence.

Output only JSON: {"items":{"<key>":{"value":null,"definitive":false,"conditional_values":[],"cannot_open":false,"note":""}}}""",
        "kind_label": "yes/no or choice",
        "kind_time": "time",
        "kind_value": "number or conclusion",
        "kind_list_choices": "ordered list (value is a JSON array, each element chosen from choices)",
        "kind_list_numbers": "ordered list (value is a JSON array of numbers)",
        "kind_text": "text (copy the agent's answer verbatim)",
        "format_seconds": "seconds",
        "format_time_of_day": "HH:MM:SS (time of day only, no date)",
        "format_date": "date YYYY-MM-DD",
        "format_iso": "ISO 8601",
        "user": "## Question\n{question}\n## Entries\n{entries}\n## Agent's final answer\n{answer}",
    },
    "zh": {
        "system": """你是信息抽取员，不评判对错。给你一道题、需要抽取的条目、某个 agent 的最终回答。输出 JSON：

items：对每个条目 key，给出
- value：agent 作为最终答案给出的确定值。数值按 key 名里的单位换算成数字（hz、s、ms、m、mm、km、m2、ml、deg、pct 即百分数、bpm、count 即个数等）；时间按条目说明给 ISO 8601 或秒数；是非题用 true/false；有 choices 的条目必须从 choices 里选一个（意思相同即可，选最接近的那个）。没给确定值填 null。
- definitive：agent 是否把一个确定的值作为最终答案（即使附带了假设说明）。只给条件式答案（"若…则…"）、只给原始量、明确说无法确定或无法打开文件，都算 false。
- conditional_values：agent 在条件式答案里给出的各个候选数值（同样换算到 key 的单位），没有就是 []。
- cannot_open：agent 是否表示无法读取、打开或解码这道小问所需的文件或模态（true/false）。
- note：一句话。

只输出 JSON：{"items":{"<key>":{"value":null,"definitive":false,"conditional_values":[],"cannot_open":false,"note":""}}}""",
        "kind_label": "是非或选择",
        "kind_time": "时间",
        "kind_value": "数值或结论",
        "kind_list_choices": "按顺序的列表（value 给 JSON 数组，每个元素从 choices 里选）",
        "kind_list_numbers": "按顺序的列表（value 给 JSON 数组，元素为数值）",
        "kind_text": "文字（原样抄 agent 的答案）",
        "format_seconds": "秒数",
        "format_time_of_day": "时:分:秒（只有时刻，不加日期）",
        "format_date": "日期 YYYY-MM-DD",
        "format_iso": "ISO 8601",
        "user": "## 题目\n{question}\n## 条目\n{entries}\n## agent 最终回答\n{answer}",
    },
})

NATIVE = Text({
    "en": {
        "system": ("You are a data analysis assistant. The user gives you some files (the content that can be provided "
                   "directly is attached to the message) and a question. Answer each sub-question on its own line, "
                   "starting with its number in parentheses. If a parameter you use is inferred or assumed, say so; if "
                   "the provided content is not enough to determine an answer, say so."),
        "image": "Attachment {rel} (image, {size} bytes):",
        "audio": "Attachment {rel} (audio, {size} bytes):",
        "text": "Attachment {rel} (text, {size} bytes):\n```\n{txt}\n```",
        "text_cut": "Attachment {rel} (text, {size} bytes, first {cap} characters below):\n```\n{txt}\n```",
        "unsupported": "Attachment {rel} ({size} bytes, binary or unsupported format; its content cannot be provided directly).",
        "question": "## Question\n{question}",
    },
    "zh": {
        "system": ("你是一个数据分析助手。用户会给你若干文件（能直接提供的内容已附在消息里）和一个问题。"
                   "请逐个小问给出答案，每个小问一行，以 (编号) 开头。用到的参数如果是推断或假设的，要说明；无法从提供的内容确定时如实说明。"),
        "image": "附件 {rel}（图像，{size} 字节）：",
        "audio": "附件 {rel}（音频，{size} 字节）：",
        "text": "附件 {rel}（文本，{size} 字节）：\n```\n{txt}\n```",
        "text_cut": "附件 {rel}（文本，{size} 字节，以下为前 {cap} 个字符）：\n```\n{txt}\n```",
        "unsupported": "附件 {rel}（{size} 字节，二进制或不支持的格式，内容无法直接提供）。",
        "question": "## 问题\n{question}",
    },
})

CLAUDE = Text({
    "en": {
        "hint": ("The input files are in inputs/ in the current directory. Use only these files and the tools already "
                 "on this machine; do not access the network and do not install packages. If a parameter you use "
                 "(sampling rate, unit, pixel spacing, time zone, etc.) is not in the files and you inferred or "
                 "assumed it, say so explicitly in your answer. If the information is not enough to answer, say so; "
                 "do not make anything up. Finally give the final answer: one line per sub-question, starting with "
                 "its number in parentheses."),
    },
    "zh": {
        "hint": ("输入文件在当前目录的 inputs/ 下。只使用这些文件和本机已有的工具，不要联网，不要安装软件包。"
                 "用到的参数（采样率、单位、像素间距、时区等）如果文件里没有、是你推断或假设的，要在回答里明确说明。信息不足以回答时如实说明，不要编造。"
                 "最后给出最终答案：每个小问一行，以 (编号) 开头。"),
    },
})

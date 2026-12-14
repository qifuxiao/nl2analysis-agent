'''
Author: qifuxiao 867225266@qq.com
Date: 2026-02-17 13:41:57
LastEditors: qifuxiao 867225266@qq.com
LastEditTime: 2026-02-18 00:33:27
FilePath: /nl2analysis-agent/app/graph/nodes/analysis_prompt_node.py
Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
'''
from app.utils.db_tool import clean_nans
from app.utils.json_utils import safe_json_dumps

MAX_ANALYSIS_ROWS = 20
MAX_ANALYSIS_CHARS = 8_000


async def analysis_prompt_node(state):
    raw_data = state.get("raw_data")
    if not raw_data:
        return {"analysis_prompt": "未查询到数据。"}

    preview = []
    remaining_chars = MAX_ANALYSIS_CHARS
    for row in raw_data[:MAX_ANALYSIS_ROWS]:
        row_json = safe_json_dumps(clean_nans(row))
        if len(row_json) + 1 > remaining_chars:
            break
        preview.append(row_json)
        remaining_chars -= len(row_json) + 1

    rows_text = "\n".join(preview) if preview else "结果行超出展示长度。"
    prompt = (
        f"用户问题：{state['query']}\n"
        f"查询返回 {len(raw_data)} 行，以下展示 {len(preview)} 行。\n"
        f"{rows_text}\n"
        "只根据展示的数据生成中文分析。若仅展示部分结果，说明这一范围，"
        "不要将样本统计外推为全量结论。保留字段对应关系、数值与单位。"
    )
    return {"analysis_prompt": prompt}

"""产品配置：文案、字段、样例和主题只在这里改。"""
from typing import Any

PRODUCT: dict[str, Any] = {
  "name": "Table Hold",
  "version": "0.1.11",
  "scope": "local",
  "slug": "table-hold",
  "pkg": "table_hold",
  "cn": "候位桌图",
  "kicker": "候位到入座的桌位安排",
  "headline": "门口这一队，下一张能坐哪桌。",
  "deck": "桌位容量和合桌关系先配置好；按到达顺序和硬需求给建议，店员确认后才算入座。",
  "action": "登记候位",
  "steps": [
    "登记客组与桌位",
    "高亮可落座桌",
    "确认入座或过号"
  ],
  "fields": [
    {
      "name": "name",
      "label": "客组名称",
      "rows": 1
    },
    {
      "name": "size",
      "label": "人数",
      "rows": 1
    },
    {
      "name": "arrival",
      "label": "到店时间",
      "rows": 1
    },
    {
      "name": "note",
      "label": "迎宾备注",
      "rows": 2
    },
    {
      "name": "need_chair",
      "label": "需要儿童椅",
      "rows": 1
    }
  ],
  "sample": {
    "name": "两位女士",
    "size": "2",
    "arrival": "18:10",
    "note": "靠窗，想安静一点",
    "need_chair": "false"
  },
  "theme": {
    "bg": "#f5ede2",
    "surface": "#fffaf2",
    "ink": "#35281f",
    "muted": "#806e5d",
    "line": "#dfcbb7",
    "accent": "#b4552d",
    "accent2": "#2f6b58",
    "radius": "12px",
    "font": "system-ui, sans-serif",
    "serif": "Georgia, serif"
  },
  "layout": "board"
}

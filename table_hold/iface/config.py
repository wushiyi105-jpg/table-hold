"""产品配置：文案、字段、样例和主题只在这里改。"""

PRODUCT = {
  "name": "Table Hold",
  "version": "0.1.2",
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
      "name": "tables",
      "label": "桌位（table,seats,chair,combo）",
      "rows": 7
    },
    {
      "name": "parties",
      "label": "客组（party,size,arrival,need）",
      "rows": 5
    }
  ],
  "sample": {
    "tables": "table,seats,chair,combo\nT1,2,N,T1+T2\nT2,2,N,T1+T2\nT3,4,Y,\nT4,4,N,\nT5,6,N,\nT6,8,Y,",
    "parties": "party,size,arrival,need\nP1,2,18:10,\nP2,4,18:15,儿童椅\nP3,3,18:18,\nP4,6,18:24,"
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

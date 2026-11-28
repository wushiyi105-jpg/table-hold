"""CLI 入口：python -m table_hold web / demo。"""
import json

import typer
import uvicorn

from table_hold.adapters.db import init_db
from table_hold.app.service import sample_result

app = typer.Typer(help="Table Hold：候位桌图")


@app.command()
def web(host: str = "127.0.0.1", port: int = 8000) -> None:
    """启动 Web 工作台。"""
    init_db()
    uvicorn.run("table_hold.iface.web:app", host=host, port=port, reload=False)


@app.command()
def demo(json_out: bool = False) -> None:
    """用内置样例跑一次，输出结果。"""
    data = sample_result()
    if json_out:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2))
        return
    typer.echo(data["summary"])
    for section in data["sections"]:
        typer.echo(f"\n## {section['heading']}")
        if section.get("type") == "table":
            for row in section["rows"]:
                typer.echo(" | ".join(str(v) for v in row))
        elif section.get("type") == "list":
            for item in section["items"]:
                typer.echo(f"- {item}")


if __name__ == "__main__":
    app()

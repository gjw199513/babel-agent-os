import click
from flask.cli import with_appcontext


@click.group(name="knowledge-base")
def knowledge_base_cli() -> None:
    """Knowledge-base maintenance commands."""


@knowledge_base_cli.command("reset")
@click.option("--confirm", is_flag=True, help="确认清理全部知识库数据。")
@with_appcontext
def reset_knowledge_bases(confirm: bool) -> None:
    """Remove KB SQL/vector data while preserving accounts and other modules."""
    if not confirm:
        raise click.ClickException("请添加 --confirm 确认清理全部知识库数据")
    from app.http.module import injector
    from internal.service import IndexingService

    service = injector.get(IndexingService)
    summary = service.knowledge_base_summary()
    click.echo(
        "Knowledge-base reset plan: "
        + ", ".join(f"{key}={value}" for key, value in summary.items())
    )
    result = service.reset_knowledge_bases()
    click.echo(
        "Knowledge-base reset completed: "
        f"datasets={result['datasets']}, documents={result['documents']}, segments={result['segments']}, "
        f"upload_files={result['upload_files']}, cache_entries={result['cache_entries']}"
    )

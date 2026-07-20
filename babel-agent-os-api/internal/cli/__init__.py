from flask import Flask

from .account_cli import account_cli
from .local_cli import local_cli
from .knowledge_base_cli import knowledge_base_cli


def register_cli(app: Flask) -> None:
    """注册项目内部CLI命令。"""
    app.cli.add_command(account_cli)
    app.cli.add_command(local_cli)
    app.cli.add_command(knowledge_base_cli)

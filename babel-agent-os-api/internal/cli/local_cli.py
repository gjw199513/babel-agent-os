#!/usr/bin/env python
# -*- coding: utf-8 -*-
import click
from flask.cli import with_appcontext
from flask import current_app
from pathlib import Path

from internal.extension.database_extension import db
from internal.model import Account, LocalBootstrapState, UserRuntimeConfig
from internal.service.runtime_service import LOCAL_REGISTRATION_KEY


@click.group(name="local")
def local_cli() -> None:
    """本地模式维护命令。"""


@local_cli.command("registration-status")
@with_appcontext
def registration_status() -> None:
    """查看本地首次注册状态。"""
    account_count = db.session.query(Account).count()
    state = db.session.query(LocalBootstrapState).filter(
        LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
    ).one_or_none()
    click.echo(f"accounts={account_count}")
    click.echo(f"registration_lock={bool(state)}")
    lock_path = Path(current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"))
    click.echo(f"local_account_lock={lock_path.exists()}")


@local_cli.command("reset-registration")
@click.option("--email", required=True, help="需要清理的本地注册账号邮箱。")
@click.option("--confirm", is_flag=True, help="确认执行本地注册重置。")
@with_appcontext
def reset_registration(email: str, confirm: bool) -> None:
    """开发用途：重置本地首次注册状态。"""
    if not confirm:
        raise click.ClickException("请添加 --confirm 确认执行")

    account = db.session.query(Account).filter(Account.email == email).one_or_none()
    if account is None:
        raise click.ClickException(f"账号不存在: {email}")

    state = db.session.query(LocalBootstrapState).filter(
        LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
    ).one_or_none()
    configs = db.session.query(UserRuntimeConfig).filter(
        UserRuntimeConfig.account_id == account.id,
    ).all()

    with db.auto_commit():
        for config in configs:
            db.session.delete(config)
        db.session.delete(account)
        if state is not None:
            db.session.delete(state)
    lock_path = Path(current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"))
    if lock_path.exists():
        lock_path.unlink()

    click.echo(f"Reset local registration for: {email}")
    click.echo("TODO: 后续补充用户隐私验证、忘记密码、关联业务数据清理边界。")

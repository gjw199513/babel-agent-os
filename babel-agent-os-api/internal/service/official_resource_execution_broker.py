#!/usr/bin/env python
"""Single execution gate for resources projected from a signed package."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from injector import inject

from internal.exception import NotFoundException
from internal.model import PackageProjectionBinding, ToolProvider
from pkg.sqlalchemy import SQLAlchemy

from .official_package_service import OfficialPackageService


@inject
@dataclass
class OfficialResourceExecutionBroker:
    """Resolve official bindings and re-check the signed package at execution."""

    db: SQLAlchemy
    package_service: OfficialPackageService

    def authorize_package(self, package_install_id: Any, account_id: Any) -> dict[str, Any]:
        return self.package_service.assert_can_execute(package_install_id, account_id)

    def authorize_component(self, package_install_id: Any, component_id: str, account_id: Any) -> PackageProjectionBinding:
        self.authorize_package(package_install_id, account_id)
        binding = self.db.session.query(PackageProjectionBinding).filter(
            PackageProjectionBinding.package_install_id == package_install_id,
            PackageProjectionBinding.component_id == component_id,
            PackageProjectionBinding.state == "active",
        ).one_or_none()
        if binding is None:
            raise NotFoundException("官方资源组件不存在")
        return binding

    def authorize_provider(self, provider: ToolProvider, account_id: Any) -> None:
        if provider.account_id != account_id:
            raise NotFoundException("协议工具不存在")
        config = provider.config if isinstance(provider.config, dict) else {}
        package_install_id = config.get("official_package_install_id")
        component_id = config.get("official_component_id")
        if not package_install_id or not component_id:
            return
        self.authorize_component(package_install_id, str(component_id), account_id)

    def execution_scope(self, package_install_id: Any, account_id: Any):
        return self.package_service.execution_scope(package_install_id, account_id)

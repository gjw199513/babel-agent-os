#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Persistent projection for signed Babel packages installed locally."""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Index, PrimaryKeyConstraint, String, Text, UniqueConstraint

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class InstalledPackage(db.Model):
    """An atomically installed package and its signed entitlement snapshot.

    The database is intentionally only a projection.  Runtime authorization
    revalidates the package on disk and its signature before execution.
    """

    __tablename__ = "installed_package"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_installed_package_id"),
        UniqueConstraint("account_id", "package_id", "version", name="uq_installed_package_coordinate"),
        Index("installed_package_state_idx", "state"),
        Index("installed_package_expires_idx", "expires_at"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    publisher = Column(String(128), nullable=False, default="babel-official")
    package_id = Column(String(255), nullable=False, default="")
    stable_coordinate = Column(String(511), nullable=False, default="")
    version = Column(String(64), nullable=False, default="")
    digest = Column(String(64), nullable=False, default="")
    package_path = Column(String(2048), nullable=False, default="")
    state = Column(String(32), nullable=False, default="installed")
    install_status = Column(String(32), nullable=False, default="installed")
    entitlement_type = Column(String(32), nullable=False, default="permanent")
    claim_id = Column(String(255), nullable=False, default="")
    signature_status = Column(String(32), nullable=False, default="signed")
    protection_mode = Column(String(32), nullable=False, default="none")
    valid_from = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    entrypoints = Column(JSONB, nullable=False, default=dict, server_default="{}")
    compatibility = Column(JSONB, nullable=False, default=dict, server_default="{}")
    export_policy = Column(String(32), nullable=False, default="restricted")
    installation_signing_key_hash = Column(String(128), nullable=True)
    installation_encryption_key_hash = Column(String(128), nullable=True)
    source = Column(String(32), nullable=False, default="official")
    manifest = Column(JSONB, nullable=False, default=dict, server_default="{}")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class InstalledPackageComponent(db.Model):
    """Signed component descriptors projected into the local registry."""

    __tablename__ = "installed_package_component"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_installed_package_component_id"),
        UniqueConstraint("package_install_id", "component_id", name="uq_installed_package_component_id"),
        Index("installed_package_component_type_idx", "component_type"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    package_install_id = Column(UUID, nullable=False)
    publisher = Column(String(128), nullable=False, default="babel-official")
    component_id = Column(String(255), nullable=False, default="")
    stable_coordinate = Column(String(511), nullable=False, default="")
    component_type = Column(String(32), nullable=False, default="")
    component_version = Column(String(64), nullable=False, default="")
    entry_path = Column(String(2048), nullable=False, default="")
    visibility = Column(String(32), nullable=False, default="public")
    scope = Column(String(32), nullable=False, default="package")
    content_digest = Column(String(64), nullable=False, default="")
    projection_type = Column(String(64), nullable=False, default="")
    projection_id = Column(String(255), nullable=True)
    state = Column(String(32), nullable=False, default="installed")
    component_metadata = Column("metadata", JSONB, nullable=False, default=dict, server_default="{}")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class InstalledPackageDependency(db.Model):
    """Dependency DAG edges captured from the signed package manifest."""

    __tablename__ = "installed_package_dependency"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_installed_package_dependency_id"),
        UniqueConstraint("package_install_id", "component_id", "dependency_coordinate", name="uq_installed_package_dependency"),
        Index("installed_package_dependency_component_idx", "package_install_id", "component_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    package_install_id = Column(UUID, nullable=False)
    component_id = Column(String(255), nullable=False, default="")
    dependency_coordinate = Column(String(511), nullable=False, default="")
    version_range = Column(String(255), nullable=False, default="")
    scope = Column(String(32), nullable=False, default="package")
    state = Column(String(32), nullable=False, default="installed")
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class PackageInstallJob(db.Model):
    """Recoverable install state machine projection."""

    __tablename__ = "package_install_job"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_package_install_job_id"),
        Index("package_install_job_account_idx", "account_id", "created_at"),
        Index("package_install_job_package_idx", "package_id", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    package_id = Column(String(255), nullable=False, default="")
    version = Column(String(64), nullable=False, default="")
    digest = Column(String(64), nullable=False, default="")
    status = Column(String(32), nullable=False, default="redeeming")
    stage = Column(String(32), nullable=False, default="redeeming")
    error_code = Column(String(64), nullable=False, default="")
    error_message = Column(Text, nullable=False, default="")
    recovery_token_hash = Column(String(128), nullable=True)
    job_metadata = Column("metadata", JSONB, nullable=False, default=dict, server_default="{}")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class PackageProjectionBinding(db.Model):
    """Binding between a signed component and an existing business object."""

    __tablename__ = "package_projection_binding"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_package_projection_binding_id"),
        UniqueConstraint("package_install_id", "component_id", "projection_type", name="uq_package_projection_binding"),
        Index("package_projection_binding_projection_idx", "projection_type", "projection_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    package_install_id = Column(UUID, nullable=False)
    component_id = Column(String(255), nullable=False, default="")
    projection_type = Column(String(64), nullable=False, default="")
    projection_id = Column(String(255), nullable=False, default="")
    state = Column(String(32), nullable=False, default="active")
    read_only = Column(Boolean, nullable=False, default=True)
    binding_metadata = Column("metadata", JSONB, nullable=False, default=dict, server_default="{}")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

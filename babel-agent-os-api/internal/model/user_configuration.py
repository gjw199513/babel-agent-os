#!/usr/bin/env python
# pyright: reportCallIssue=false, reportAttributeAccessIssue=false, reportArgumentType=false, reportGeneralTypeIssues=false, reportOperatorIssue=false
# -*- coding: utf-8 -*-
"""User-scoped, schema-driven configuration and local file artifacts."""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Index, Integer, PrimaryKeyConstraint, String, Text, UniqueConstraint

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class ConfigurationTemplate(db.Model):
    """A versioned configuration contract supplied by a built-in integration."""

    __tablename__ = "configuration_template"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_configuration_template_id"),
        UniqueConstraint("namespace", "version", name="uq_configuration_template_namespace_version"),
        Index("configuration_template_namespace_idx", "namespace"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    namespace = Column(String(100), nullable=False, default="")
    version = Column(Integer, nullable=False, default=1)
    display_name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    documentation_url = Column(String(1024), nullable=False, default="")
    owner_type = Column(String(50), nullable=False, default="builtin_tool")
    owner_key = Column(String(255), nullable=False, default="")
    status = Column(String(50), nullable=False, default="active")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class ConfigurationFieldDefinition(db.Model):
    """One field of a configuration template. Definitions never hold user data."""

    __tablename__ = "configuration_field_definition"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_configuration_field_definition_id"),
        UniqueConstraint("template_id", "field_key", name="uq_configuration_field_definition_template_key"),
        Index("configuration_field_definition_template_id_idx", "template_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    template_id = Column(UUID, nullable=False)
    field_key = Column(String(100), nullable=False, default="")
    display_name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    value_type = Column(String(50), nullable=False, default="string")
    input_type = Column(String(50), nullable=False, default="text")
    required = Column(Boolean, nullable=False, default=False)
    sensitive = Column(Boolean, nullable=False, default=False)
    default_value = Column(JSONB, nullable=False, default=dict)
    validation = Column(JSONB, nullable=False, default=dict)
    placeholder = Column(String(1024), nullable=False, default="")
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class UserConfigurationProfile(db.Model):
    """A named configuration instance owned by exactly one account."""

    __tablename__ = "user_configuration_profile"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_user_configuration_profile_id"),
        UniqueConstraint("account_id", "template_id", "display_name", name="uq_user_configuration_profile_name"),
        Index("user_configuration_profile_account_id_idx", "account_id"),
        Index("user_configuration_profile_template_id_idx", "template_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    template_id = Column(UUID, nullable=False)
    template_version = Column(Integer, nullable=False, default=1)
    display_name = Column(String(255), nullable=False, default="")
    enabled = Column(Boolean, nullable=False, default=True)
    profile_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class UserConfigurationValue(db.Model):
    """Key/value row for a user configuration profile.

    Sensitive values are only stored in ``encrypted_value``.  Non-sensitive
    structured values use ``value`` so tools can retain booleans and lists.
    """

    __tablename__ = "user_configuration_value"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_user_configuration_value_id"),
        UniqueConstraint("profile_id", "field_key", name="uq_user_configuration_value_profile_key"),
        Index("user_configuration_value_account_id_idx", "account_id"),
        Index("user_configuration_value_profile_id_idx", "profile_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    profile_id = Column(UUID, nullable=False)
    field_key = Column(String(100), nullable=False, default="")
    value = Column(JSONB, nullable=False, default=dict)
    encrypted_value = Column(Text, nullable=False, default="")
    sensitive = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class FileArtifact(db.Model):
    """A user-owned file exposed through an authenticated download URL."""

    __tablename__ = "file_artifact"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_file_artifact_id"),
        UniqueConstraint("storage_key", name="uq_file_artifact_storage_key"),
        Index("file_artifact_account_id_idx", "account_id"),
        Index("file_artifact_source_idx", "source_type", "source_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    storage_key = Column(String(1024), nullable=False, default="")
    name = Column(String(255), nullable=False, default="")
    mime_type = Column(String(255), nullable=False, default="application/octet-stream")
    size = Column(Integer, nullable=False, default=0)
    source_type = Column(String(100), nullable=False, default="local_file")
    source_id = Column(UUID, nullable=True)
    artifact_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    status = Column(String(50), nullable=False, default="active")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class SystemConfigurationValue(db.Model):
    """Hidden initialization values managed only by runtime deployment tooling."""

    __tablename__ = "system_configuration_value"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_system_configuration_value_id"),
        UniqueConstraint("namespace", "config_key", name="uq_system_configuration_value_namespace_key"),
        Index("system_configuration_value_namespace_idx", "namespace"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    namespace = Column(String(100), nullable=False, default="")
    config_key = Column(String(100), nullable=False, default="")
    value = Column(JSONB, nullable=False, default=dict)
    visibility = Column(String(50), nullable=False, default="hidden")
    editable_scope = Column(String(50), nullable=False, default="system")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

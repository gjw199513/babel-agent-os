#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/21 17:35
@Author  : Open Source Contributors
@File    : base_service.py
"""
from typing import Any, Optional

from internal.exception import FailException
from internal.lib.helper import sanitize_string_for_json
from pkg.sqlalchemy import SQLAlchemy
from pkg.sqlalchemy.types import is_json_type


class BaseService:
    """基础服务，完善数据库的基础增删改查功能，简化代码"""
    db: SQLAlchemy

    def create(self, model: Any, **kwargs) -> Any:
        """根据传递的模型类+键值对信息创建数据库记录"""
        with self.db.auto_commit():
            model_instance = model(**kwargs)
            self.db.session.add(model_instance)
        return model_instance

    def delete(self, model_instance: Any) -> Any:
        """根据传递的模型实例删除数据库记录"""
        with self.db.auto_commit():
            self.db.session.delete(model_instance)
        return model_instance

    def update(self, model_instance: Any, **kwargs) -> Any:
        """根据传递的模型实例+键值对信息更新数据库记录"""
        # 预处理JSONB字段的数据，清除可能存在的空字符
        for key, value in kwargs.items():
            if hasattr(model_instance.__table__.columns, key):
                column_type = model_instance.__table__.columns[key].type
                if is_json_type(column_type) and value is not None:
                    if isinstance(value, str):
                        kwargs[key] = sanitize_string_for_json(value)
                    elif isinstance(value, list):
                        for i, item in enumerate(value):
                            if isinstance(item, dict):
                                for k, v in item.items():
                                    if isinstance(v, str):
                                        item[k] = sanitize_string_for_json(v)
                            elif isinstance(item, str):
                                value[i] = sanitize_string_for_json(item)
                    elif isinstance(value, dict):
                        for k, v in value.items():
                            if isinstance(v, str):
                                value[k] = sanitize_string_for_json(v)

        with self.db.auto_commit():
            for field, value in kwargs.items():
                if hasattr(model_instance, field):
                    setattr(model_instance, field, value)
                else:
                    raise FailException("更新数据失败")
        return model_instance

    def get(self, model: Any, primary_key: Any) -> Optional[Any]:
        """根据传递的模型类+主键的信息获取唯一数据"""
        return self.db.session.query(model).get(primary_key)

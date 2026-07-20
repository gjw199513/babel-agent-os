#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/1 20:02
@Author  : Open Source Contributors
@File    : FeishuUtil.py
"""
import json
import re
from typing import Optional, Dict, List, Union, Tuple

import httpx


class FeishuAPI:
    """飞书API封装类"""
    # 飞书 API 基础 URL
    FEISHU_API_BASE_URL = "https://open.feishu.cn/open-apis"
    # 有效的用户ID类型
    VALID_USER_ID_TYPES = ["user_id", "union_id", "open_id"]

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._tenant_access_token = None

    @property
    def tenant_access_token(self):
        """获取租户访问令牌"""
        if not self._tenant_access_token:
            self._tenant_access_token = self._get_tenant_access_token()
        return self._tenant_access_token

    def _send_request(
            self,
            url: str,
            method: str = "post",
            require_token: bool = True,
            payload: Optional[dict] = None,
            params: Optional[dict] = None,
            content_type: str = "application/json",
    ):
        """通用的请求发送方法

        Args:
            url: 请求的URL
            method: 请求方法，默认为post
            require_token: 是否需要授权令牌
            payload: 请求体数据
            params: 查询参数
            content_type: 内容类型，默认为application/json

        Returns:
            API响应的JSON数据
        """
        # 处理URL前缀
        if not url.startswith("http"):
            url = f"{self.FEISHU_API_BASE_URL}{url}" if url.startswith("/") else f"{self.FEISHU_API_BASE_URL}/{url}"

        headers = {
            "Content-Type": content_type,
            "user-agent": "Babel-Agent-OS",
        }

        if require_token:
            token = self.tenant_access_token
            headers["Authorization"] = f"Bearer {token}"

        response = httpx.request(
            method=method,
            url=url,
            headers=headers,
            json=payload,
            params=params,
            timeout=30
        )

        res = response.json()

        # 检查响应中是否包含错误信息，即使HTTP状态码是200
        if res.get("code") != 0:
            # 特别处理RecordIdNotFound错误
            if res.get("code") == 1254043 or res.get("msg") == "RecordIdNotFound":
                # 包装错误信息，使其更友好
                error_msg = "记录ID不存在"
                if "/records/" in url and not url.endswith("/records/list") and not url.endswith(
                        "/records/batch_create"):
                    # 从URL中提取记录ID
                    record_id = url.split("/records/")[-1].split("?")[0]
                    error_msg = f"记录ID不存在: {record_id}"

                error = {
                    "code": res.get("code"),
                    "msg": error_msg,
                    "error": res.get("error", {})
                }
                raise Exception(error)
            else:
                # 其他错误直接抛出
                raise Exception(res)

        return res

    def _get_tenant_access_token(self) -> str:
        """从飞书获取租户访问令牌"""
        url = "/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}

        res = self._send_request(url, require_token=False, payload=payload)
        return res.get("tenant_access_token")

    @staticmethod
    def parse_base_url(url: str) -> Tuple[str, str]:
        """解析飞书多维表格URL，提取app_token和table_id

        Args:
            url: 飞书多维表格URL，如 https://example.feishu.cn/base/app_token?table=table_id

        Returns:
            提取的app_token和table_id
        """
        # 尝试匹配URL中的app_token
        app_token_match = re.search(r'/base/([^/?]+)', url)
        app_token = app_token_match.group(1) if app_token_match else ""

        # 尝试匹配URL中的table_id
        table_id_match = re.search(r'[?&]table=([^&]+)', url)
        table_id = table_id_match.group(1) if table_id_match else ""

        return app_token, table_id

    def _validate_user_id_type(self, user_id_type: str) -> str:
        """验证用户ID类型参数

        Args:
            user_id_type: 用户ID类型

        Returns:
            有效的用户ID类型

        Raises:
            ValueError: 当用户ID类型无效时抛出
        """
        # 如果为空字符串，则使用默认值"open_id"
        if not user_id_type:
            return "open_id"

        if user_id_type not in self.VALID_USER_ID_TYPES:
            raise ValueError(f"user_id_type参数无效，必须是以下值之一: {', '.join(self.VALID_USER_ID_TYPES)}")

        return user_id_type

    def _parse_json_parameter(self, param, param_name: str = "参数"):
        """解析JSON参数，支持字符串或列表/字典类型

        Args:
            param: 要解析的参数，可以是JSON字符串、列表或字典
            param_name: 参数名称，用于错误消息

        Returns:
            解析后的对象

        Raises:
            ValueError: 当参数格式无效时抛出
        """
        if not param:
            return []

        if not isinstance(param, str):
            return param

        try:
            # 处理可能包含单引号的JSON字符串
            if "'" in param:
                try:
                    import ast
                    parsed_data = ast.literal_eval(param)
                except (SyntaxError, ValueError):
                    # 如果ast模块失败，尝试替换单引号
                    param_str = param.replace("'", '"')
                    parsed_data = json.loads(param_str)
            else:
                parsed_data = json.loads(param)

            return parsed_data

        except (json.JSONDecodeError, SyntaxError) as e:
            raise ValueError(f"{param_name}格式无效，不是有效的JSON: {str(e)}")

    def _process_app_and_table_id(self, app_token: str, table_id: str = "") -> Tuple[str, str]:
        """处理app_token和table_id参数

        Args:
            app_token: 多维表格的app_token，可以是token字符串或者带有app_token的URL
            table_id: 表格ID，可以为空如果是从app_token URL中提取

        Returns:
            处理后的app_token和table_id

        Raises:
            ValueError: 当必要参数缺失时抛出
        """
        # 处理app_token是否为URL的情况
        if app_token and app_token.startswith("http"):
            parsed_app_token, parsed_table_id = self.parse_base_url(app_token)
            app_token = parsed_app_token
            if not table_id and parsed_table_id:
                table_id = parsed_table_id

        if not app_token:
            raise ValueError("app_token不能为空")

        return app_token, table_id

    def _handle_api_exception(self, e: Exception, context: str = "API调用") -> dict:
        """统一处理API异常

        Args:
            e: 捕获的异常
            context: 上下文描述，用于错误消息

        Returns:
            标准格式的错误响应
        """
        # 如果异常对象包含详细的错误信息，则返回它
        if hasattr(e, 'args') and len(e.args) > 0 and isinstance(e.args[0], dict):
            error_info = e.args[0]
            return error_info

        # 否则构造标准格式的错误响应
        return {
            "code": -1,
            "msg": str(e),
            "error": {"details": f"{context}时发生异常"}
        }

    # 多维表格相关方法
    def create_base(self, name: str, folder_token: str = "") -> dict:
        """创建多维表格"""
        # 使用标准飞书API
        url = "/bitable/v1/apps"
        payload = {
            "name": name,
            "folder_token": folder_token,
        }

        res = self._send_request(url, payload=payload)
        return res.get("data", {})

    def get_base_info(self, app_token: str) -> dict:
        """获取多维表格元数据"""
        # 处理app_token是否为URL的情况
        app_token, _ = self._process_app_and_table_id(app_token)

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}"

        res = self._send_request(url, method="GET")
        return res.get("data", {})

    def list_tables(self, app_token: str, page_token: str = "", page_size: int = 20) -> dict:
        """列出多维表格下的全部数据表"""
        # 处理app_token是否为URL的情况
        app_token, _ = self._process_app_and_table_id(app_token)

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}/tables"
        params = {
            "page_token": page_token,
            "page_size": page_size,
        }

        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def create_table(self, app_token: str, table_name: str, default_view_name: str = "",
                     fields: Union[str, List] = "") -> dict:
        """新增一个数据表"""
        # 处理app_token是否为URL的情况
        app_token, _ = self._process_app_and_table_id(app_token)

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}/tables"

        # 解析fields参数
        fields_list = self._parse_json_parameter(fields, "字段")

        payload = {
            "name": table_name,
            "fields": fields_list,
        }
        if default_view_name:
            payload["default_view_name"] = default_view_name

        res = self._send_request(url, payload=payload)
        return res.get("data", {})

    def delete_tables(self, app_token: str, table_ids: Union[str, List] = "",
                      table_names: Union[str, List] = "") -> dict:
        """删除多个数据表"""
        # 处理app_token是否为URL的情况
        app_token, _ = self._process_app_and_table_id(app_token)

        # 解析table_ids参数
        table_id_list = self._parse_json_parameter(table_ids, "表ID")

        # 如果提供了table_ids就用table_ids，否则根据table_names查询对应的table_ids
        results = []
        if table_id_list:
            for table_id in table_id_list:
                url = f"/bitable/v1/apps/{app_token}/tables/{table_id}"
                response = self._send_request(url, method="DELETE")
                results.append(response)
        elif table_names:
            # 解析table_names参数
            table_name_list = self._parse_json_parameter(table_names, "表名")

            tables = self.list_tables(app_token)
            table_id_to_delete = []

            for table in tables.get("items", []):
                if table.get("name") in table_name_list:
                    table_id_to_delete.append(table.get("table_id"))

            for table_id in table_id_to_delete:
                url = f"/bitable/v1/apps/{app_token}/tables/{table_id}"
                response = self._send_request(url, method="DELETE")
                results.append(response)

        return {"results": results}

    def add_records(self, app_token: str, table_id: str, table_name: str = "", records: Union[str, List] = None,
                    user_id_type: str = "open_id") -> dict:
        """新增多条记录

        Args:
            app_token: 多维表格的app_token，可以是token字符串或者带有app_token的URL
            table_id: 表格ID，可以为空如果是从app_token URL中提取
            table_name: 表格名称，可选
            records: 记录数据，可以是JSON字符串或者列表对象
            user_id_type: 用户ID类型

        Returns:
            API响应数据
        """
        # 处理app_token和table_id
        app_token, table_id = self._process_app_and_table_id(app_token, table_id)
        if not table_id:
            raise ValueError("table_id不能为空")

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_create"

        try:
            # 解析records参数
            records_data = self._parse_json_parameter(records, "记录数据")

            if not isinstance(records_data, list):
                raise ValueError("记录数据必须是列表格式")

            # 按照标准飞书API格式构造请求体
            payload = {
                "records": records_data
            }

            # 发送请求
            return self._send_request(url, payload=payload)

        except Exception as e:
            if isinstance(e, ValueError):
                raise
            return self._handle_api_exception(e, "添加记录")

    def update_records(self, app_token: str, table_id: str, table_name: str = "", records: Union[str, List] = None,
                       user_id_type: str = "open_id") -> dict:
        """更新多条记录"""
        # 处理app_token和table_id
        app_token, table_id = self._process_app_and_table_id(app_token, table_id)
        if not table_id:
            raise ValueError("table_id不能为空")

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_update"

        try:
            # 解析records参数
            records_data = self._parse_json_parameter(records, "记录数据")

            if not isinstance(records_data, list):
                raise ValueError("记录数据必须是列表格式")

            # 按照标准飞书API格式处理记录
            payload = {
                "records": records_data
            }

            # 发送请求
            return self._send_request(url, payload=payload)

        except Exception as e:
            if isinstance(e, ValueError):
                raise
            return self._handle_api_exception(e, "更新记录")

    def delete_records(self, app_token: str, table_id: str, table_name: str = "",
                       record_ids: Union[str, List] = None) -> dict:
        """删除多条记录"""
        # 处理app_token和table_id
        app_token, table_id = self._process_app_and_table_id(app_token, table_id)
        if not table_id:
            raise ValueError("table_id不能为空")

        # 使用标准飞书API
        url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_delete"

        try:
            # 解析record_ids参数
            record_id_list = self._parse_json_parameter(record_ids, "记录ID")

            payload = {
                "records": record_id_list,
            }

            # 发送请求
            return self._send_request(url, payload=payload)

        except Exception as e:
            if isinstance(e, ValueError):
                raise
            return self._handle_api_exception(e, "删除记录")

    def search_record(self, app_token: str, table_id: str, table_name: str = "", view_id: str = "",
                      field_names: Union[str, List] = "", sort: Union[str, List] = "", filters: Union[str, Dict] = "",
                      page_token: str = "", automatic_fields: bool = False,
                      user_id_type: str = "open_id", page_size: int = 20) -> dict:
        """查询记录"""
        # 处理app_token和table_id
        app_token, table_id = self._process_app_and_table_id(app_token, table_id)
        if not table_id:
            raise ValueError("table_id不能为空")

        # 验证user_id_type参数
        user_id_type = self._validate_user_id_type(user_id_type)

        # 当没有filters参数时，使用list接口而不是search接口
        if not filters:
            url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/list"
            method = "GET"
        else:
            url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/search"
            method = "POST"

        # 处理page_size参数，确保是整数
        try:
            if isinstance(page_size, str):
                if page_size.strip() == "":
                    page_size = 20  # 默认值
                else:
                    page_size = int(page_size)
        except (ValueError, TypeError):
            page_size = 20  # 转换失败时使用默认值

        params = {
            "user_id_type": user_id_type,
            "page_token": page_token or "",
            "page_size": page_size,
        }

        if view_id:
            params["view_id"] = view_id

        # 处理可选参数
        payload = {}

        # 处理field_names
        if field_names:
            field_name_list = self._parse_json_parameter(field_names, "字段名")
            payload["field_names"] = field_name_list

        # 处理sort
        if sort:
            sort_list = self._parse_json_parameter(sort, "排序")
            payload["sort"] = sort_list

        # 处理filters
        if filters:
            filter_dict = self._parse_json_parameter(filters, "过滤器")
            payload["filter"] = filter_dict

        # 处理automatic_fields，确保是布尔值
        if isinstance(automatic_fields, str):
            if automatic_fields.lower() in ["true", "1", "yes"]:
                automatic_fields = True
            elif automatic_fields.lower() in ["false", "0", "no", ""]:
                automatic_fields = False
            else:
                # 无效值，使用默认值
                automatic_fields = False

        # 只在为True时添加到payload
        if automatic_fields:
            payload["automatic_fields"] = automatic_fields

        try:
            # 根据是否有payload及选择的方法来发送请求
            if method == "GET":
                response = self._send_request(url, method=method, params=params)
            else:
                response = self._send_request(url, method=method, params=params, payload=payload)

            return response

        except Exception as e:
            error_info = self._handle_api_exception(e, "查询记录")

            # 特别处理RecordIdNotFound错误，可能表示表格为空或过滤条件没有匹配项
            if (error_info.get("msg") == "RecordIdNotFound" or error_info.get("code") == 1254043):
                # 为查询接口提供更友好的错误信息
                return {
                    "code": error_info.get("code"),
                    "msg": "未找到符合条件的记录",
                    "error": error_info.get("error", {}),
                    "data": {"items": []}  # 返回空列表，便于上层处理
                }

            return error_info

    def read_records(self, app_token: str, table_id: str, table_name: str = "", record_ids: Union[str, List] = None,
                     user_id_type: str = "open_id") -> dict:
        """读取多条记录，使用飞书API的batch_get接口"""
        # 处理app_token和table_id
        app_token, table_id = self._process_app_and_table_id(app_token, table_id)
        if not table_id:
            raise ValueError("table_id不能为空")

        # 验证user_id_type参数
        user_id_type = self._validate_user_id_type(user_id_type)

        # 解析record_ids参数
        record_id_list = self._parse_json_parameter(record_ids, "记录ID")

        # 使用batch_get API批量获取记录
        try:
            if not record_id_list:
                # 如果记录ID列表为空，返回空结果
                return {
                    "code": 0,
                    "msg": "success",
                    "data": {"items": []}
                }

            # 构建请求URL
            url = f"/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_get"

            # 构建请求参数
            params = {
                "user_id_type": user_id_type,
            }

            # 构建请求体
            payload = {
                "records": [{"record_id": record_id} for record_id in record_id_list]
            }

            # 发送请求
            response = self._send_request(url, method="POST", params=params, payload=payload)

            # 处理结果
            results = response.get("data", {}).get("records", [])

            # 返回标准格式响应
            return {
                "code": 0,
                "msg": "success",
                "data": {"items": results}
            }

        except Exception as e:
            error_info = self._handle_api_exception(e, "批量读取记录")

            # 特别处理记录不存在的错误，提供更友好的错误信息
            if error_info.get("msg") == "RecordIdNotFound" or error_info.get("code") == 1254043:
                return {
                    "code": error_info.get("code"),
                    "msg": "部分或全部记录ID不存在",
                    "error": error_info.get("error", {})
                }

            return error_info

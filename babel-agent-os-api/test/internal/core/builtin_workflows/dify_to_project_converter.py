import yaml
import uuid
import re
import os
import json
import requests
from typing import Dict, List, Any, Optional

# 尝试加载.env文件中的环境变量
try:
    from dotenv import load_dotenv
    # 尝试从当前目录加载.env文件
    load_dotenv()
    # 也尝试从项目根目录加载
    load_dotenv(os.path.join(os.path.dirname(__file__), "../../../../../.env"))
except ImportError:
    pass  # 如果没有安装python-dotenv，则忽略


class DifyToProjectConverter:
    """将Dify工作流配置文件转换为项目工作流配置文件的工具类"""

    def __init__(self, default_model="deepseek-chat", default_provider="deepseek"):
        """
        初始化转换器

        Args:
            default_model: 默认使用的模型
            default_provider: 默认提供商
        """
        self.default_model = default_model
        self.default_provider = default_provider

        # 从环境变量中读取智谱API配置（尝试多种可能的环境变量名）
        self.glm_api_key = os.environ.get("ZHIPUAI_API_KEY", "") or \
                          os.environ.get("GLM_API_KEY", "") or \
                          os.environ.get("OPENAI_API_KEY", "")

        self.glm_api_url = os.environ.get("ZHIPUAI_API_BASE", "") or \
                          os.environ.get("GLM_API_URL", "") or \
                          os.environ.get("OPENAI_API_BASE", "https://open.bigmodel.cn/api/paas/v4/chat/completions")

        self.translation_enabled = bool(self.glm_api_key)

        if self.translation_enabled:
            print(f"智谱翻译服务已启用 (API URL: {self.glm_api_url})")
        else:
            print("警告: 未配置智谱API密钥环境变量，将使用预定义映射和哈希值作为备选")

    def convert(self, dify_file_path: str, output_file_path: str) -> str:
        """
        将Dify工作流转换为项目工作流

        Args:
            dify_file_path: Dify工作流YAML文件路径
            output_file_path: 输出的项目工作流YAML文件路径

        Returns:
            生成的项目工作流YAML文件路径
        """
        # 加载Dify工作流YAML
        with open(dify_file_path, 'r', encoding='utf-8') as f:
            dify_config = yaml.safe_load(f)

        # 检查是否存在工作流配置
        if 'workflow' not in dify_config:
            raise ValueError("该配置无工作流无法转换")

        # 创建项目工作流
        project_config = self._convert_config(dify_config)

        # 写入项目工作流YAML
        with open(output_file_path, 'w', encoding='utf-8') as f:
            yaml.dump(project_config, f, allow_unicode=True, sort_keys=False)

        return output_file_path

    def _replace_and_collect_vars(self, text):
        """
        替换{{#xxxx.var#}}为{{var}}，并收集所有var
        """
        vars_found = set()
        def replacer(match):
            var = match.group(2)
            vars_found.add(var)
            return '{{' + var + '}}'
        new_text = re.sub(r'\{\{#.*?\.([\w_]+)#\}\}', replacer, text)
        return new_text, vars_found

    def _update_inputs_with_vars(self, node, vars_set):
        """
        将vars_set中的变量补充到node的inputs，并设置ref_var_name
        """
        if 'inputs' not in node:
            node['inputs'] = []
        existing_names = {inp.get('name') for inp in node['inputs']}
        for var in vars_set:
            found = False
            for inp in node['inputs']:
                if inp.get('name') == var:
                    # 补充ref_var_name
                    if inp.get('value', {}).get('type') == 'ref':
                        inp['value']['content']['ref_var_name'] = var
                    found = True
            if not found:
                # 新增input
                node['inputs'].append({
                    'meta': {},
                    'name': var,
                    'type': 'string',
                    'value': {
                        'type': 'ref',
                        'content': {
                            'ref_node_id': '',  # 需后续补充正确的ref_node_id
                            'ref_var_name': var
                        }
                    },
                    'required': False,
                    'description': f'自动补充的变量: {var}'
                })

    def _convert_config(self, dify_config: Dict) -> Dict:
        """转换Dify配置到项目配置"""
        # 提取应用信息
        app_info = dify_config.get('app', {})
        name = app_info.get('name', 'Converted Workflow')
        description = app_info.get('description', '由Dify工作流转换而来')

        # 提取工作流信息
        workflow_data = dify_config.get('workflow', {})
        nodes_data = workflow_data.get('nodes', [])
        edges_data = workflow_data.get('edges', [])

        # 创建节点和边映射
        nodes = []
        edges = []
        node_id_map = {}  # Dify节点ID到项目节点ID的映射

        # 创建标准输入输出节点
        start_node_id = str(uuid.uuid4())
        node_id_map['start'] = start_node_id

        end_node_id = str(uuid.uuid4())
        node_id_map['end'] = end_node_id

        # 提取预设提示词
        pre_prompt = dify_config.get('model_config', {}).get('pre_prompt', '')

        # 创建工具调用名称（确保只包含英文和下划线）
        tool_call_name = self._generate_tool_call_name(name)

        # 获取模型信息
        model_config = dify_config.get('model_config', {}).get('model', {})
        provider_full = model_config.get('provider', '')
        provider_parts = provider_full.split('/')
        provider = provider_parts[-1] if len(provider_parts) > 0 else self.default_provider
        model_name = model_config.get('name', self.default_model)
        completion_params = model_config.get('completion_params', {})
        max_tokens = completion_params.get('max_tokens', 4000)

        # 确定实际使用的模型和提供商
        if not provider or provider in ['tongyi', 'volcengine_maas']:
            provider = self.default_provider

        # 如果模型是deepseek-v3，改为deepseek-chat
        if not model_name or model_name in ['qwen-max-latest', 'deepseek-v3-250324', 'deepseek-v3']:
            model_name = "deepseek-chat"

        # 添加开始节点
        nodes.append({
            'id': start_node_id,
            'title': '开始节点',
            'inputs': [
                {
                    'meta': {},
                    'name': 'message',
                    'type': 'string',
                    'value': {
                        'type': 'literal',
                        'content': ''
                    },
                    'required': True,
                    'description': '用户输入'
                }
            ],
            'position': {
                'x': 100,
                'y': 200
            },
            'node_type': 'start',
            'description': '工作流的起点节点，支持定义工作流的起点输入等信息'
        })

        # 处理Dify工作流节点
        x_position = 400  # 节点水平位置初始值
        y_position = 200  # 节点垂直位置初始值
        y_offset = 250    # 垂直方向偏移量

        # 收集所有LLM节点的提示词
        prompt_templates = []
        if pre_prompt:
            prompt_templates.append(pre_prompt)

        # 参数映射，用于prompt中的变量替换
        param_mapping = {}

        # 首先创建LLM节点（如果没有其他节点的话）
        llm_node_id = str(uuid.uuid4())
        node_id_map['llm'] = llm_node_id

        # 如果Dify中有节点，则处理这些节点
        if nodes_data:
            # 第一遍：收集所有节点的提示词和参数
            for dify_node in nodes_data:
                node_type = dify_node.get('type', '')
                node_data = dify_node.get('data', {})

                if node_type == 'llm':
                    # 收集LLM节点的提示词
                    prompt_template = node_data.get('prompt_template', '')
                    if prompt_template:
                        prompt_templates.append(prompt_template)

                    # 收集参数
                    inputs = node_data.get('inputs', [])
                    for input_item in inputs:
                        param_name = input_item.get('name', '')
                        if param_name:
                            param_mapping[param_name] = '{{' + param_name + '}}'

            # 合并所有提示词
            combined_prompt = "\n\n".join(prompt_templates)

            # 替换变量
            for param_name, param_placeholder in param_mapping.items():
                # 对Dify的变量格式 {{name}} 进行替换
                combined_prompt = combined_prompt.replace('{{' + param_name + '}}', param_placeholder)

            # 第二遍：创建节点
            for dify_node in nodes_data:
                node_id = str(uuid.uuid4())
                dify_node_id = dify_node.get('id')
                node_id_map[dify_node_id] = node_id
                node_type = dify_node.get('type', '')
                node_data = dify_node.get('data', {})

                # 处理不同类型的节点
                if node_type == 'llm':
                    # LLM节点
                    llm_node_id = node_id  # 更新LLM节点ID
                    llm_config = node_data.get('llm_config', {})
                    # 变量替换与收集
                    prompt_vars = set()
                    prompt_text = ''
                    if 'prompt_template' in node_data:
                        # 拼接所有prompt_template.text
                        texts = []
                        for template in node_data['prompt_template']:
                            t = template.get('text', '')
                            new_t, found_vars = self._replace_and_collect_vars(t)
                            texts.append(new_t)
                            prompt_vars.update(found_vars)
                        prompt_text = '\n\n\n'.join(texts)
                    # 构建inputs，补充变量
                    inputs = [
                        {
                            'meta': {},
                            'name': 'message',
                            'type': 'string',
                            'value': {
                                'type': 'ref',
                                'content': {
                                    'ref_node_id': start_node_id,
                                    'ref_var_name': 'message'
                                }
                            },
                            'required': True,
                            'description': '用户输入'
                        }
                    ]
                    # 自动补充变量inputs
                    for var in prompt_vars:
                        inputs.append({
                            'meta': {},
                            'name': var,
                            'type': 'string',
                            'value': {
                                'type': 'ref',
                                'content': {
                                    'ref_node_id': '',  # 需后续补充正确的ref_node_id
                                    'ref_var_name': var
                                }
                            },
                            'required': False,
                            'description': f'自动补充的变量: {var}'
                        })
                    llm_node = {
                        'id': node_id,
                        'title': node_data.get('title', node_data.get('name', 'LLM节点')),
                        'inputs': inputs,
                        'outputs': [
                            {
                                'meta': {},
                                'name': 'output',
                                'type': 'string',
                                'value': {
                                    'type': 'generated',
                                    'content': None
                                },
                                'required': True,
                                'description': 'LLM生成的输出'
                            }
                        ],
                        'prompt': prompt_text,
                        'position': {
                            'x': x_position,
                            'y': y_position
                        },
                        'node_type': 'llm',
                        'description': '调用大语言模型，根据输入参数和提示词生成回复。',
                        'language_model_config': {
                            'model': model_name,
                            'provider': provider,
                            'parameters': {
                                'max_tokens': max_tokens
                            }
                        }
                    }
                    nodes.append(llm_node)

                elif node_type == 'code':
                    # 代码节点
                    code_content = node_data.get('code', '')
                    code_language = node_data.get('language', 'python')

                    code_node = {
                        'id': node_id,
                        'title': node_data.get('name', '代码节点'),
                        'inputs': [],  # 将在处理边时添加输入
                        'outputs': [
                            {
                                'meta': {},
                                'name': 'result',
                                'type': 'any',
                                'value': {
                                    'type': 'generated',
                                    'content': None
                                },
                                'required': True,
                                'description': '代码执行结果'
                            }
                        ],
                        'position': {
                            'x': x_position,
                            'y': y_position + y_offset
                        },
                        'node_type': 'code',
                        'description': '执行自定义代码处理数据',
                        'code': code_content,
                        'language': code_language
                    }
                    nodes.append(code_node)
                    y_position += y_offset  # 更新节点位置

                elif node_type == 'template_transform':
                    # 处理模板节点
                    template = node_data.get('template', '')
                    new_template, template_vars = self._replace_and_collect_vars(template)
                    # 构建inputs，补充变量
                    inputs = []
                    for var in template_vars:
                        inputs.append({
                            'meta': {},
                            'name': var,
                            'type': 'string',
                            'value': {
                                'type': 'ref',
                                'content': {
                                    'ref_node_id': '',  # 需后续补充正确的ref_node_id
                                    'ref_var_name': var
                                }
                            },
                            'required': False,
                            'description': f'自动补充的变量: {var}'
                        })
                    template_node = {
                        'id': node_id,
                        'title': node_data.get('title', node_data.get('name', '模板节点')),
                        'inputs': inputs,
                        'outputs': [
                            {
                                'meta': {},
                                'name': 'output',
                                'type': 'string',
                                'value': {
                                    'type': 'generated',
                                    'content': None
                                },
                                'required': True,
                                'description': '模板处理输出'
                            }
                        ],
                        'template': new_template,
                        'position': {
                            'x': x_position,
                            'y': y_position
                        },
                        'node_type': 'template_transform',
                        'description': '对多个字符串变量的格式进行处理'
                    }
                    nodes.append(template_node)

                # 可以根据需要添加其他类型节点的处理

            # 处理边
            for dify_edge in edges_data:
                edge_id = str(uuid.uuid4())
                source_id = dify_edge.get('source', '')
                target_id = dify_edge.get('target', '')

                # 转换源节点和目标节点ID
                if source_id in node_id_map and target_id in node_id_map:
                    edge = {
                        'id': edge_id,
                        'source': node_id_map[source_id],
                        'target': node_id_map[target_id],
                        'source_type': 'output',  # 默认类型，根据实际情况调整
                        'target_type': 'input',   # 默认类型，根据实际情况调整
                        'source_handle_id': None
                    }
                    edges.append(edge)
        else:
            # 如果没有节点，创建默认LLM节点
            llm_node = {
                'id': llm_node_id,
                'title': name,
                'inputs': [
                    {
                        'meta': {},
                        'name': 'message',
                        'type': 'string',
                        'value': {
                            'type': 'ref',
                            'content': {
                                'ref_node_id': start_node_id,
                                'ref_var_name': 'message'
                            }
                        },
                        'required': True,
                        'description': '用户输入'
                    },
                    {
                        'meta': {},
                        'name': 'prompt',
                        'type': 'string',
                        'value': {
                            'type': 'literal',
                            'content': pre_prompt
                        },
                        'required': False,
                        'description': '提示词'
                    }
                ],
                'prompt': pre_prompt,
                'outputs': [
                    {
                        'meta': {},
                        'name': 'output',
                        'type': 'string',
                        'value': {
                            'type': 'generated',
                            'content': None
                        },
                        'required': True,
                        'description': 'LLM生成的输出'
                    }
                ],
                'position': {
                    'x': x_position,
                    'y': y_position
                },
                'node_type': 'llm',
                'description': '调用大语言模型，根据输入参数和提示词生成回复。',
                'language_model_config': {
                    'model': model_name,
                    'provider': provider,
                    'parameters': {
                        'max_tokens': max_tokens
                    }
                }
            }
            nodes.append(llm_node)

            # 添加Start -> LLM的边
            start_to_llm_edge = {
                'id': str(uuid.uuid4()),
                'source': start_node_id,
                'target': llm_node_id,
                'source_type': 'start',
                'target_type': 'llm',
                'source_handle_id': None
            }
            edges.append(start_to_llm_edge)

        # 添加结束节点
        end_node = {
            'id': end_node_id,
            'title': '结束节点',
            'outputs': [
                {
                    'meta': {},
                    'name': 'result',
                    'type': 'string',
                    'value': {
                        'type': 'ref',
                        'content': {
                            'ref_node_id': llm_node_id,
                            'ref_var_name': 'output'
                        }
                    },
                    'required': True,
                    'description': '工作流最终输出结果'
                }
            ],
            'position': {
                'x': x_position + 400,
                'y': 200
            },
            'node_type': 'end',
            'description': '工作流的结束节点，支持定义工作流最终输出的变量等信息'
        }
        nodes.append(end_node)

        # 如果没有LLM -> End的边，添加一个
        llm_to_end_edge_exists = False
        for edge in edges:
            if edge['source'] == llm_node_id and edge['target'] == end_node_id:
                llm_to_end_edge_exists = True
                break

        if not llm_to_end_edge_exists:
            llm_to_end_edge = {
                'id': str(uuid.uuid4()),
                'source': llm_node_id,
                'target': end_node_id,
                'source_type': 'llm',
                'target_type': 'end',
                'source_handle_id': None
            }
            edges.append(llm_to_end_edge)

        # 构建项目工作流配置
        project_config = {
            'id': str(uuid.uuid4()),
            'name': name,
            'tool_call_name': tool_call_name,
            'description': description,
            'nodes': nodes,
            'edges': edges
        }

        return project_config

    def _generate_tool_call_name(self, name: str) -> str:
        """
        基于工作流名称生成工具调用名称，确保只包含英文和下划线

        Args:
            name: 原始名称（可能包含中文）

        Returns:
            符合规范的工具调用名称（只包含英文和下划线）
        """
        # 检测名称是否包含中文，如果包含则翻译
        if self._contains_chinese(name):
            english_name = self._translate_chinese_to_english(name)
            if english_name:
                tool_call_name = english_name
            else:
                # 如果翻译失败，使用预定义映射
                tool_call_name = self._fallback_translation(name)
        else:
            tool_call_name = name

        # 处理名称：只保留字母、数字和下划线，其他字符替换为下划线
        tool_call_name = re.sub(r'[^a-zA-Z0-9_]', '_', tool_call_name)

        # 确保首字符不是数字
        if tool_call_name and tool_call_name[0].isdigit():
            tool_call_name = 'w_' + tool_call_name

        # 转为小写并限制长度
        tool_call_name = tool_call_name.lower()

        # 确保不为空
        if not tool_call_name:
            tool_call_name = "workflow"

        # 限制长度
        return tool_call_name[:50]

    def _contains_chinese(self, text: str) -> bool:
        """检查文本是否包含中文字符"""
        for char in text:
            if '\u4e00' <= char <= '\u9fff':
                return True
        return False

    def _translate_chinese_to_english(self, chinese_text: str) -> str:
        """
        使用LangChainOpenAI包通过智谱GLM4-flash模型将中文翻译为英文

        Args:
            chinese_text: 需要翻译的中文文本

        Returns:
            翻译后的英文文本，如果翻译失败则返回空字符串
        """
        # 如果没有API密钥，则跳过翻译
        if not self.translation_enabled:
            return ""

        try:
            # 使用LangChainOpenAI包调用智谱GLM4-flash
            from langchain_openai import ChatOpenAI

            # 初始化ChatOpenAI客户端，配置为使用智谱GLM4-flash
            chat_kwargs = {
                "api_key": self.glm_api_key,
                "model_name": "glm-4-flash"
            }

            # 只有当API地址不是默认的OpenAI地址时才设置base_url
            if "openai.com" not in self.glm_api_url:
                chat_kwargs["base_url"] = self.glm_api_url

            chat = ChatOpenAI(**chat_kwargs)

            # 构建提示消息
            from langchain_core.messages import HumanMessage, SystemMessage

            # 发送翻译请求
            messages = [
                SystemMessage(content="你是一个精确的中英文翻译助手。请将中文名称翻译成英文，只需要给出翻译结果，不要有任何解释或前后缀。结果应该是小写字母加下划线格式的英文单词，适合作为编程变量名使用。例如'文字排版大师'应翻译为'text_formatting_master'。"),
                HumanMessage(content=chinese_text)
            ]

            # 获取响应
            response = chat.invoke(messages)
            translated_text = response.content.strip()

            # 如果翻译成功，处理结果（去除引号等）
            if translated_text:
                # 移除可能的引号
                translated_text = translated_text.strip('"\'')
                # 将空格替换为下划线
                translated_text = translated_text.replace(' ', '_')
                # 只保留字母、数字和下划线
                translated_text = re.sub(r'[^a-zA-Z0-9_]', '_', translated_text)
                print(f"翻译结果: '{chinese_text}' -> '{translated_text}'")
                return translated_text
            return ""
        except Exception as e:
            print(f"翻译失败: {str(e)}")
            return ""

    def _fallback_translation(self, chinese_text: str) -> str:
        """
        使用预定义映射和备选方案翻译中文

        Args:
            chinese_text: 中文文本

        Returns:
            翻译后的英文文本或基于哈希的标识符
        """
        # 常用中文工作流名称映射
        common_translations = {
            '文字排版大师': 'text_typography_master',
            '小红书文案助手': 'xiaohongshu_copywriting_assistant',
            '精准拆解政策文件': 'policy_document_analysis',
            '智能图谱生成': 'intelligent_graph_generator',
            '工作流': 'workflow',
            '内容审核': 'content_review',
            '知识库问答': 'knowledge_base_qa',
            '智能客服': 'smart_customer_service',
            '数据分析': 'data_analysis',
            '文本摘要': 'text_summarization'
        }

        # 检查是否在常见翻译中
        for cn, en in common_translations.items():
            if cn in chinese_text:
                return en

        # 使用更有意义的备选方案：workflow_前缀加哈希值
        # 使用稳定的哈希算法确保相同输入产生相同输出
        import hashlib
        hash_obj = hashlib.md5(chinese_text.encode('utf-8'))
        hash_hex = hash_obj.hexdigest()[:8]  # 使用前8位十六进制作为后缀

        return f"workflow_{hash_hex}"


if __name__ == "__main__":
    # 示例代码
    converter = DifyToProjectConverter()

    # 定义输入和输出文件路径
    dify_file = "Awesome-Dify-Workflow/庆祝300分享/文字排版大师.yml"
    output_file = "文字排版大师_converted.yaml"

    # 执行转换
    if os.path.exists(dify_file):
        try:
            result_file = converter.convert(dify_file, output_file)
            print(f"转换完成，输出文件: {result_file}")
        except ValueError as e:
            print(f"错误: {str(e)}")
    else:
        print(f"错误：找不到输入文件 {dify_file}")
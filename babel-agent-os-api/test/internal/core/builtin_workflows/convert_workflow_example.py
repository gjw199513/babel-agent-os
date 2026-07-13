#!/usr/bin/env python
# -*- coding: utf-8 -*-

import argparse
import os
import sys
from pathlib import Path

import yaml

# 尝试加载环境变量
try:
    from dotenv import load_dotenv

    # 尝试从当前目录加载.env文件
    load_dotenv()
    # 也尝试从项目根目录加载
    load_dotenv(os.path.join(os.path.dirname(__file__), "../../../../../.env"))
except ImportError:
    print("警告: 未安装dotenv包，无法从.env文件加载环境变量")
    print("建议运行: pip install python-dotenv")

# 导入转换器类
try:
    from dify_to_project_converter import DifyToProjectConverter
except ImportError:
    # 如果在当前目录找不到，尝试从test目录导入
    sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
    try:
        from test.dify_to_project_converter import DifyToProjectConverter
    except ImportError:
        print("错误: 无法导入DifyToProjectConverter类，请确保dify_to_project_converter.py文件存在于当前目录或test目录中")
        sys.exit(1)

# 检查必要的依赖包
try:
    import langchain_openai
except ImportError:
    print("警告: 未安装langchain_openai包，翻译功能可能无法正常工作")
    print("请使用pip安装: pip install langchain_openai")


def extract_dify_prompt(dify_content):
    """
    从Dify配置文件中提取提示词，保留原始格式，并在不同prompt_template元素之间用三个换行符连接

    Args:
        dify_content: Dify配置文件内容

    Returns:
        提取的提示词字符串，如果没有找到则返回None
    """
    try:
        # 提取提示词
        llm_nodes = []

        # 尝试从workflow.graph.nodes中找到LLM节点
        if 'workflow' in dify_content and 'graph' in dify_content['workflow'] and 'nodes' in dify_content['workflow']['graph']:
            for node in dify_content['workflow']['graph']['nodes']:
                if 'data' in node and 'type' in node['data'] and node['data']['type'] == 'llm':
                    llm_nodes.append(node['data'])

        # 从LLM节点中提取提示词
        for llm_node in llm_nodes:
            if 'prompt_template' in llm_node:
                # 收集所有提示模板的text字段内容
                result = []
                prompt_templates = llm_node['prompt_template']

                for template in prompt_templates:
                    if 'text' in template:
                        # 只添加text字段的内容
                        result.append(template.get('text', ''))

                # 如果找到了text内容，用三个换行符连接不同的template
                if result:
                    return '\n\n\n'.join(result)

        return None
    except Exception as e:
        print(f"提取Dify提示词时出错: {str(e)}")
        return None


def convert_workflow(
    input_file,
    output_file=None,
    fixed_output_file=None,
    apply_fixes=True,
    model="deepseek-chat",
    provider="deepseek",
    verbose=False
):
    """
    转换Dify工作流并应用特定修复

    Args:
        input_file: 输入的Dify工作流YAML文件路径
        output_file: 输出的项目工作流YAML文件路径（默认为输入文件名+'_converted.yaml'）
        fixed_output_file: 已废弃参数，保留仅为兼容性
        apply_fixes: 是否应用从原始Dify配置中提取的提示词
        model: 默认使用的LLM模型
        provider: 默认使用的LLM提供商
        verbose: 是否启用详细日志输出

    Returns:
        生成的项目工作流YAML文件路径
    """
    # 检查输入文件是否存在
    input_path = Path(input_file)
    if not input_path.exists():
        raise FileNotFoundError(f"输入文件不存在: {input_file}")

    # 确保使用绝对路径
    input_path = input_path.absolute()

    # 确定输出文件名（完全使用用户指定的路径）
    if not output_file:
        # 如果没有指定输出文件，才使用默认路径
        output_file = str(input_path.parent / f"{input_path.stem}_converted.yaml")

    if verbose:
        print("=" * 60)
        print(f"开始转换Dify工作流")
        print(f"- 输入文件: {input_path}")
        print(f"- 输出文件: {output_file}")
        print(f"- 使用模型: {model}")
        print(f"- 提供商: {provider}")
        print("=" * 60)

    # 确保输出目录存在
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)

    # 加载原始Dify配置文件内容
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            original_dify_content = yaml.safe_load(f)
    except Exception as e:
        if verbose:
            print(f"警告: 无法加载原始Dify配置文件: {str(e)}")
        original_dify_content = None

    # 创建转换器实例
    converter = DifyToProjectConverter(
        default_model=model,
        default_provider=provider
    )

    # 执行基础转换
    converter.convert(str(input_path), output_file)

    # 如果需要应用从原始Dify配置提取的提示词，直接修改输出文件
    if apply_fixes and original_dify_content:
        # 读取转换后的文件
        with open(output_file, 'r', encoding='utf-8') as f:
            project_config = yaml.safe_load(f)

        # 从原始Dify内容中提取提示词
        dify_prompt = extract_dify_prompt(original_dify_content)

        # 如果成功提取到提示词，应用到工作流中
        if dify_prompt:
            for node in project_config.get('nodes', []):
                if node.get('node_type') == 'llm':
                    node['prompt'] = dify_prompt
                    # 确保使用合适的模型
                    if 'language_model_config' in node:
                        node['language_model_config']['model'] = model
                        node['language_model_config']['provider'] = provider

            # 直接更新原输出文件
            with open(output_file, 'w', encoding='utf-8') as f:
                yaml.dump(project_config, f, allow_unicode=True, sort_keys=False)

            if verbose:
                print(f"已应用从原始Dify配置提取的提示词")

    if verbose:
        # 读取生成的YAML文件并输出一些信息
        with open(output_file, 'r', encoding='utf-8') as f:
            project_config = yaml.safe_load(f)

            # 显示生成的工作流基本信息
            print("\n生成的工作流信息:")
            print(f"- 名称: {project_config.get('name', '未知')}")
            print(f"- 工具调用名称: {project_config.get('tool_call_name', '未知')}")
            print(f"- 节点数量: {len(project_config.get('nodes', []))}")
            print(f"- 边数量: {len(project_config.get('edges', []))}")

            # 输出节点类型统计
            node_types = {}
            for node in project_config.get('nodes', []):
                node_type = node.get('node_type')
                if node_type in node_types:
                    node_types[node_type] += 1
                else:
                    node_types[node_type] = 1

            print("- 节点类型:")
            for node_type, count in node_types.items():
                print(f"  - {node_type}: {count}个")

    return output_file


def main():
    """
    主函数：解析命令行参数并执行转换和修复
    """
    # 创建参数解析器
    parser = argparse.ArgumentParser(
        description="Dify工作流转换工具 - 将Dify平台的工作流配置转换为项目格式并应用提取的提示词"
    )

    # 添加参数
    parser.add_argument(
        "input_file",
        help="输入的Dify工作流YAML文件路径"
    )
    parser.add_argument(
        "-o", "--output",
        help="输出的项目工作流YAML文件路径（默认为输入文件名+'_converted.yaml'）"
    )
    parser.add_argument(
        "-f", "--fixed-output",
        help="[已废弃]应用提示词后的输出文件路径，保留仅为兼容性"
    )
    parser.add_argument(
        "--no-fixes",
        action="store_true",
        help="不应用从原始Dify配置中提取的提示词"
    )
    parser.add_argument(
        "-m", "--model",
        default="deepseek-chat",
        help="默认使用的LLM模型（默认为'deepseek-chat'）"
    )
    parser.add_argument(
        "-p", "--provider",
        default="deepseek",
        help="默认使用的LLM提供商（默认为'deepseek'）"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="启用详细日志输出"
    )
    parser.add_argument(
        "--set-glm-key",
        help="设置智谱翻译API密钥（会同时存入环境变量）"
    )
    parser.add_argument(
        "--set-glm-url",
        help="设置智谱翻译API地址（默认为官方地址）"
    )
    parser.add_argument(
        "--env-file",
        help="指定.env文件路径（用于加载环境变量）"
    )

    # 解析参数
    args = parser.parse_args()

    # 如果指定了env文件，尝试加载
    if args.env_file:
        try:
            from dotenv import load_dotenv
            if load_dotenv(args.env_file):
                if args.verbose:
                    print(f"已从 {args.env_file} 加载环境变量")
            else:
                print(f"警告: 无法从 {args.env_file} 加载环境变量，文件可能不存在或为空")
        except ImportError:
            print("警告: 未安装dotenv包，无法加载指定的.env文件")

    # 如果提供了智谱API密钥，则设置环境变量
    if args.set_glm_key:
        os.environ["ZHIPUAI_API_KEY"] = args.set_glm_key
        os.environ["OPENAI_API_KEY"] = args.set_glm_key  # 同时设置OpenAI格式的密钥
        if args.verbose:
            print(f"已设置ZHIPUAI_API_KEY和OPENAI_API_KEY环境变量")

    # 如果提供了智谱API地址，则设置环境变量
    if args.set_glm_url:
        os.environ["ZHIPUAI_API_BASE"] = args.set_glm_url
        os.environ["OPENAI_API_BASE"] = args.set_glm_url  # 同时设置OpenAI格式的地址
        if args.verbose:
            print(f"已设置ZHIPUAI_API_BASE和OPENAI_API_BASE环境变量: {args.set_glm_url}")

    # 执行转换
    try:
        # 调用转换函数
        result_file = convert_workflow(
            input_file=args.input_file,
            output_file=args.output,
            fixed_output_file=args.fixed_output,
            apply_fixes=not args.no_fixes,
            model=args.model,
            provider=args.provider,
            verbose=args.verbose
        )

        print(f"✅ 转换成功: {result_file}")

    except FileNotFoundError as e:
        print(f"❌ 文件错误: {str(e)}")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ 转换失败: {str(e)}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 转换过程中出现异常: {str(e)}")
        sys.exit(1)


# 作为模块导入时提供API函数
__all__ = ['convert_workflow', 'extract_dify_prompt']

# 作为脚本执行时调用main函数
if __name__ == "__main__":
    main()

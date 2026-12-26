from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'Babel-AgentOS-平台能力展示.docx'


FEATURES = [
    {
        'group': '项目与工作台',
        'group_intro': '先从项目入口查看当前工作区中的服务、流程与资产。',
        'title': '项目与资产总览',
        'image': '07-平台项目与资产总览.png',
        'context': '平台以项目为入口，集中呈现不同类型的内容。',
        'bullets': ['项目下可汇集服务、工作流和资产。', '常用内容可作为工作入口快速查看。'],
    },
    {
        'group': '工作流与多 Agent',
        'group_intro': '流程画布与多 Agent 协作是当前平台中可组合、可管理的能力。',
        'title': '工作流能力总览',
        'image': '01-工作流能力总览.png',
        'context': '工作流页面集中管理已建立的流程资产。',
        'bullets': ['流程以卡片方式查看与进入。', '不同业务流程可以独立维护。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '复杂工作流画布',
        'image': '02-复杂工作流画布.png',
        'context': '画布用于展示一个流程内的节点关系和走向。',
        'bullets': ['多个节点可在同一画布中组合。', '可在画布内查看整体执行结构。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '复杂流程的局部结构',
        'image': '03-复杂工作流局部结构.png',
        'context': '局部放大后可以查看流程中的分支和处理环节。',
        'bullets': ['节点间连接关系清晰可见。', '可按流程需要调整具体步骤。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '工作流调试界面',
        'image': '04-工作流调试界面.png',
        'context': '流程编辑之外，也可在页面内查看调试输入和运行结果。',
        'bullets': ['输入、执行过程和结果可在同一处查看。', '便于在正式使用前确认流程状态。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '多 Agent 编排总览',
        'image': '08-多Agent编排总览.png',
        'context': '多 Agent 编排以独立资产的形式进入工作区管理。',
        'bullets': ['可查看不同协作编排。', '编排内容与其他服务资产并列管理。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '分层协作画布与运行看板',
        'image': '09-多Agent分层协作画布与运行看板.png',
        'context': '页面把 Agent 职责、连线关系和运行信息放在同一视图中。',
        'bullets': ['可查看多个 Agent 的协作层级。', '运行看板用于了解当前处理状态。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '运行轨迹与结果面板',
        'image': '10-多Agent运行轨迹与结果面板.png',
        'context': '多 Agent 执行后，页面保留过程与结果的查看入口。',
        'bullets': ['可追踪执行过程中的关键步骤。', '结果面板和历史信息便于回看。'],
    },
    {
        'group': '工作流与多 Agent',
        'title': '多 Agent 模板广场',
        'image': '11-多Agent模板广场.png',
        'context': '模板广场展示流水线、主管调度、分层协作等不同协作方式。',
        'bullets': ['模板可作为新建编排的起点。', '不同协作结构可以按场景选择。'],
    },
    {
        'group': '对话服务与工具调用',
        'group_intro': '对话服务将服务说明、工具、Skill 和工作流组合到同一个可运行页面。',
        'title': '对话式服务资产总览',
        'image': '12-对话式服务资产总览.png',
        'context': '对话式服务以单独资产的方式维护。',
        'bullets': ['可查看不同服务的卡片和基本信息。', '服务可作为后续组合与运行的入口。'],
    },
    {
        'group': '对话服务与工具调用',
        'title': '服务编排与工具、Skill 绑定',
        'image': '13-对话服务编排与工具Skill绑定.png',
        'context': '服务编辑页同时展示服务说明、工具、工作流、Skill 和预览调试区。',
        'bullets': ['多个工具可以被绑定到同一个服务。', 'Skill 和工作流可作为服务运行时的组成部分。'],
    },
    {
        'group': '对话服务与工具调用',
        'title': '对话服务执行过程',
        'image': '14-对话服务执行结果与交付物.png',
        'context': '预览调试区展示请求内容、执行摘要和工具调用后的结果。',
        'bullets': ['执行步骤可以在对话中直接查看。', '结果内容以正常的表格和文本形式呈现。'],
    },
    {
        'group': '对话服务与工具调用',
        'title': '对话服务交付结果',
        'image': '15-对话服务多格式交付结果.png',
        'context': '服务结果可以呈现为摘要、行动项和不同格式的交付内容。',
        'bullets': ['对话内可保留本次处理的结果说明。', '不同输出形式可在页面中一并查看。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'group_intro': 'Skill、知识库和数据资产为服务与编排提供可管理的上下文和业务信息。',
        'title': 'Skill 资产管理总览',
        'image': '05-Skill资产管理总览.png',
        'context': 'Skill 以资产形式统一管理，便于在不同服务中使用。',
        'bullets': ['可按列表查看已有 Skill。', 'Skill 可作为可复用的业务步骤。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'title': 'Skill 文件与版本管理',
        'image': '06-Skill文件版本管理详情.png',
        'context': 'Skill 的说明文件、内容和版本信息可以在详情页查看。',
        'bullets': ['文件内容可直接进入编辑或阅读。', '版本与状态信息可用于管理变化。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'title': '知识库资产总览',
        'image': '16-知识库资产总览.png',
        'context': '知识库页面用于管理文档、检索配置和知识分组。',
        'bullets': ['知识库可以按分类组织。', '服务和编排可将知识库作为上下文来源。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'title': '知识库文档与召回测试',
        'image': '17-知识库文档与召回测试.png',
        'context': '知识库详情中提供文档列表与召回测试入口。',
        'bullets': ['可输入查询内容进行召回测试。', '查询记录可作为后续调整时的参考。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'title': '数据资产管理总览',
        'image': '18-数据资产管理总览.png',
        'context': '数据资产以业务数据表为单位进行管理。',
        'bullets': ['可查看数据表及字段数量。', '不同场景的数据资产可独立维护。'],
    },
    {
        'group': 'Skill、知识与数据资产',
        'title': '数据字段与业务记录',
        'image': '19-数据资产字段与业务记录.png',
        'context': '数据详情页呈现字段结构和具体记录。',
        'bullets': ['字段配置与数据记录可结合查看。', '便于让服务、流程使用同一份业务数据。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'group_intro': '平台还将工具、Prompt、模板和结构化服务作为可维护的能力单元。',
        'title': '工具资产管理',
        'image': '20-工具资产管理总览.png',
        'context': '工具列表集中展示本地工具、OpenAPI 工具和其他可调用能力。',
        'bullets': ['工具可以按资产方式查看和维护。', '服务与编排可以在需要时绑定对应工具。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': '工具详情与 OpenAPI 插件',
        'image': '21-工具详情与OpenAPI插件编排.png',
        'context': '工具详情页呈现工具的提供方、插件和可用操作。',
        'bullets': ['工具能力以插件和操作项形式展示。', '页面可作为服务绑定工具前的查看入口。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': '工具广场与可复用能力',
        'image': '26-工具广场与可复用能力.png',
        'context': '工具广场展示当前可用的搜索、计算、内容处理等工具。',
        'bullets': ['可从广场浏览不同提供方的工具。', '工具可作为服务或流程中的可选能力。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': 'Prompt 资产管理',
        'image': '22-Prompt资产管理总览.png',
        'context': 'Prompt 以可维护资产的方式存在于工作区内。',
        'bullets': ['可查看不同 Prompt 的用途与归类。', 'Prompt 可与服务或业务流程配合使用。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': '模板与解决方案资产',
        'image': '23-模板与解决方案资产.png',
        'context': '模板与方案页用于沉淀可参考的内容结构。',
        'bullets': ['可从已有模板查看场景化组织方式。', '可按项目需要继续调整内容。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': '结构化服务总览',
        'image': '24-结构化服务总览.png',
        'context': '结构化服务用于组织表单式输入和结构化结果。',
        'bullets': ['不同结构化服务可独立管理。', '适合将固定字段和结果展示放在同一服务内。'],
    },
    {
        'group': '工具、Prompt、模板与结构化服务',
        'title': '结构化服务字段编排',
        'image': '25-结构化服务多类型字段编排.png',
        'context': '服务详情中可以查看输入字段、显示配置和结果预览。',
        'bullets': ['可组合不同类型的字段。', '字段配置可随具体业务场景调整。'],
    },
]


def set_east_asian_font(run, font_name='PingFang SC'):
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)


def set_run_style(run, *, size, bold=False):
    set_east_asian_font(run)
    run.font.size = Pt(size)
    run.bold = bold


def add_text(document, text, *, size=10, bold=False, space_after=6):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.2
    run = paragraph.add_run(text)
    set_run_style(run, size=size, bold=bold)
    return paragraph


def add_feature(document, feature, show_group):
    if show_group:
        group = document.add_paragraph()
        group.paragraph_format.space_before = Pt(12)
        group.paragraph_format.space_after = Pt(3)
        group.paragraph_format.keep_with_next = True
        group_run = group.add_run(feature['group'])
        set_run_style(group_run, size=14, bold=True)
        group_intro = feature.get('group_intro')
        if group_intro:
            intro = add_text(document, group_intro, size=10, space_after=6)
            intro.paragraph_format.keep_with_next = True

    heading = document.add_paragraph()
    heading.paragraph_format.space_before = Pt(5)
    heading.paragraph_format.space_after = Pt(2)
    heading.paragraph_format.keep_with_next = True
    heading_run = heading.add_run(feature['title'])
    set_run_style(heading_run, size=11, bold=True)

    context = add_text(document, feature['context'], size=10, space_after=4)
    context.paragraph_format.keep_with_next = True

    image_paragraph = document.add_paragraph()
    image_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image_paragraph.paragraph_format.space_after = Pt(8)
    image_run = image_paragraph.add_run()
    image_run.add_picture(str(ROOT / feature['image']), width=Inches(6.25))


def build_document():
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.62)
    section.left_margin = Inches(0.72)
    section.right_margin = Inches(0.72)

    normal = document.styles['Normal']
    normal.font.name = 'PingFang SC'
    normal._element.rPr.rFonts.set(qn('w:eastAsia'), 'PingFang SC')
    normal.font.size = Pt(10)

    document.core_properties.title = 'Babel Agent OS 平台能力展示'
    document.core_properties.subject = '平台功能画面展示'
    document.core_properties.author = 'Babel Agent OS'

    title = document.add_paragraph()
    title.paragraph_format.space_after = Pt(8)
    title_run = title.add_run('Babel Agent OS 平台能力展示')
    set_run_style(title_run, size=18, bold=True)

    add_text(document, '以下为平台的部分功能页面和简单说明，后续可按项目需要继续调整。', size=10, space_after=6)

    previous_group = None
    for feature in FEATURES:
        add_feature(document, feature, feature['group'] != previous_group)
        previous_group = feature['group']

    document.save(OUTPUT)
    print(f'created: {OUTPUT}')
    print(f'features: {len(FEATURES)}')


if __name__ == '__main__':
    build_document()

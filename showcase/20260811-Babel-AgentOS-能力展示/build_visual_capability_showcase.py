from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


ROOT = Path(__file__).resolve().parent
CAPTURES = ROOT / "current-captures"
OUTPUT = ROOT / "Babel-AgentOS-平台功能展示-画面版.docx"


SECTIONS = [
    (
        "工作台与流程编排",
        [
            ("项目工作台", "项目、资产与常用入口在同一个工作区中呈现。", "01-首页-项目与收藏.png"),
            ("工作流清单", "当前工作区已沉淀多类业务流程，并保留不同状态。", "02-工作流-流程列表.png"),
            ("复杂工作流画布", "流程内的节点、分支和整体路径可以在同一画布中查看。", "03-工作流-复杂流程画布.png"),
            ("流程节点能力", "模型、知识、工具、文档、HTTP、代码等组件都在节点面板中呈现。", "04-工作流-节点配置面板.png"),
        ],
    ),
    (
        "多 Agent 与 Skill 管理",
        [
            ("Skill 管理", "可复用能力以列表、版本和状态的方式统一管理。", "06-Skill管理-能力列表.png"),
            ("多 Agent 编排", "流程协同、主管调度、分层协同和群体协作等编排内容集中展示。", "08-多Agent编排-协作方案列表.png"),
            ("多 Agent 分层协作画布", "多个 Agent 的角色、上下级关系和协同链路在画布中清晰呈现。", "20-多Agent-分层协作画布.png"),
            ("模板与方案", "可复用业务方案和流程模板作为平台内容的一部分持续沉淀。", "21-模板与方案-内容列表.png"),
        ],
    ),
    (
        "对话与结构化服务",
        [
            ("对话服务编排与结果", "角色、工具、Skill、知识与对话结果被放在同一个服务页面中管理。", "10-对话式服务-编排与结果展示.png"),
            ("对话服务渠道概览", "网页和常见协作平台的渠道配置统一呈现。", "09-对话式服务-发布渠道概览.png"),
            ("结构化服务执行", "页面保留业务服务的调用统计和执行记录。", "11-结构化服务-执行统计与历史.png"),
            ("结构化服务表单", "输入字段、显示配置和业务预览可以在一页中查看。", "13-结构化服务-表单编排与预览.png"),
        ],
    ),
    (
        "知识与可复用资产",
        [
            ("知识库总览", "多个业务资料库并行维护，内容范围清晰可见。", "14-知识库-资料库内容列表.png"),
            ("知识文档", "资料库内以文档清单方式组织业务内容。", "15-知识库-文档清单.png"),
            ("知识内容片段", "文档内容以可管理的知识片段方式呈现。", "16-知识库-文档片段内容.png"),
            ("工具资产", "本地工具、OpenAPI 和受控服务工具集中展示。", "17-工具-工具资产列表.png"),
            ("Prompt 策略", "常用提示策略以版本化资产方式维护。", "18-Prompt管理-策略列表.png"),
        ],
    ),
]


def set_east_asian_font(run, font_name="PingFang SC"):
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)


def style_run(run, size, bold=False):
    set_east_asian_font(run)
    run.font.size = Pt(size)
    run.bold = bold


def add_text(document, value, *, size=10, bold=False, space_after=4, keep_with_next=False):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.18
    paragraph.paragraph_format.keep_with_next = keep_with_next
    run = paragraph.add_run(value)
    style_run(run, size=size, bold=bold)
    return paragraph


def add_figure(document, title, description, image_name):
    label = add_text(document, title, size=10.5, bold=True, space_after=2, keep_with_next=True)
    label.paragraph_format.space_before = Pt(3)

    image = document.add_paragraph()
    image.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image.paragraph_format.space_after = Pt(2)
    image.paragraph_format.keep_with_next = True
    image.add_run().add_picture(str(CAPTURES / image_name), width=Inches(6.72))

    add_text(document, description, size=9.5, space_after=7)


def build_document():
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.72)
    section.right_margin = Inches(0.72)

    normal = document.styles["Normal"]
    normal.font.name = "PingFang SC"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
    normal.font.size = Pt(10)

    document.core_properties.title = "Babel Agent OS 平台功能展示"
    document.core_properties.subject = "平台功能页面展示"
    document.core_properties.author = "Babel Agent OS"

    title = document.add_paragraph()
    title.paragraph_format.space_after = Pt(5)
    title.paragraph_format.keep_with_next = True
    title_run = title.add_run("Babel Agent OS 平台功能展示")
    style_run(title_run, size=18, bold=True)

    add_text(
        document,
        "以下以实际功能页面截图为主，简单展示当前工作区中已经沉淀的流程、服务与资产内容。",
        size=10,
        space_after=10,
        keep_with_next=True,
    )

    for section_index, (section_name, figures) in enumerate(SECTIONS):
        if section_index:
            document.add_page_break()

        heading = add_text(document, section_name, size=13, bold=True, space_after=6, keep_with_next=True)
        heading.paragraph_format.space_before = Pt(3)

        for figure_index, figure in enumerate(figures):
            add_figure(document, *figure)
            if figure_index % 2 == 1 and figure_index + 1 < len(figures):
                document.add_page_break()

    document.add_page_break()
    add_text(document, "说明", size=13, bold=True, space_after=6)
    add_text(
        document,
        "以上为当前平台的部分功能页面。后续可结合具体业务场景，对流程、Skill、服务、知识和工具资产进行组合与适配。",
        size=10,
        space_after=0,
    )

    document.save(OUTPUT)
    print(f"created: {OUTPUT}")
    print(f"screenshots: {sum(len(figures) for _, figures in SECTIONS)}")


if __name__ == "__main__":
    build_document()

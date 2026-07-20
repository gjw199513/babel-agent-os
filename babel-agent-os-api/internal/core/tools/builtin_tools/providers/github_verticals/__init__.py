"""Compatibility facade for the project-isolated GitHub tool packages."""

from .antvis_infographic import github_infographic_render
from .antvis_mcp_server_chart import github_antv_chart_generate
from .axtonliu_smart_illustrator import github_illustration_plan
from .bubkoo_html_to_image import github_html_to_image
from .cursortouch_macos_mcp import github_macos_action_plan
from .d4vinci_scrapling import github_scrapling_extract
from .excalidraw_mcp import github_excalidraw_diagram
from .firecrawl_firecrawl import github_firecrawl_extract
from .harehare_mq import github_mq_transform
from .iamgio_quarkdown import github_quarkdown_render
from .krisk_fuse import github_fuzzy_search
from .linshenkx_prompt_optimizer import github_prompt_optimize
from .microsoft_markitdown import github_markitdown_convert
from .nvidia_skillspector import github_skillspector_scan
from .pdfmathtranslate import github_pdf_translate
from .runllama_liteparse import github_liteparse_document
from .vibium import github_vibium_browser_check
from .vue_office import github_office_preview
from .yamadashy_repomix import github_codebase_pack
from .yshavit_mdq import github_markdown_query

# Keep the old flat attribute names available to persisted integrations.
codebase_pack = github_codebase_pack
infographic_render = github_infographic_render
markdown_query = github_markdown_query
markitdown_convert = github_markitdown_convert
skillspector_scan = github_skillspector_scan
liteparse_document = github_liteparse_document
firecrawl_extract = github_firecrawl_extract
antv_chart_generate = github_antv_chart_generate
mq_transform = github_mq_transform
prompt_optimize = github_prompt_optimize
excalidraw_diagram = github_excalidraw_diagram
vibium_browser_check = github_vibium_browser_check
html_to_image = github_html_to_image
illustration_plan = github_illustration_plan
macos_action_plan = github_macos_action_plan
scrapling_extract = github_scrapling_extract
quarkdown_render = github_quarkdown_render
fuzzy_search = github_fuzzy_search
pdf_translate = github_pdf_translate
office_preview = github_office_preview

__all__ = [
    "github_codebase_pack",
    "github_infographic_render",
    "github_markdown_query",
    "github_markitdown_convert",
    "github_skillspector_scan",
    "github_liteparse_document",
    "github_firecrawl_extract",
    "github_antv_chart_generate",
    "github_mq_transform",
    "github_prompt_optimize",
    "github_excalidraw_diagram",
    "github_vibium_browser_check",
    "github_html_to_image",
    "github_illustration_plan",
    "github_macos_action_plan",
    "github_scrapling_extract",
    "github_quarkdown_render",
    "github_fuzzy_search",
    "github_pdf_translate",
    "github_office_preview",
]

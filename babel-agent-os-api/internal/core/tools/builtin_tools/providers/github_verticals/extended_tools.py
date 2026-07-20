"""Backward-compatible imports for the former flat GitHub adapter module.

New code must import from the upstream-project package that owns the tool.
This facade stays only for existing integrations and tests.
"""

from .antvis_mcp_server_chart.tool import AntVChartTool
from .axtonliu_smart_illustrator.tool import IllustrationPlanTool
from .bubkoo_html_to_image.tool import HtmlToImageTool
from .cursortouch_macos_mcp.tool import MacOSActionTool
from .d4vinci_scrapling.tool import ScraplingTool
from .excalidraw_mcp.tool import ExcalidrawTool
from .firecrawl_firecrawl.tool import FirecrawlTool
from .harehare_mq.tool import MqTool
from .iamgio_quarkdown.tool import QuarkdownTool
from .krisk_fuse.tool import FuseTool
from .linshenkx_prompt_optimizer.tool import PromptOptimizerTool
from .nvidia_skillspector.tool import SkillSpectorTool
from .runllama_liteparse.tool import LiteParseTool
from .vibium.tool import VibiumTool
from .vue_office.tool import OfficePreviewTool

__all__ = [
    "AntVChartTool",
    "ExcalidrawTool",
    "FirecrawlTool",
    "FuseTool",
    "HtmlToImageTool",
    "IllustrationPlanTool",
    "LiteParseTool",
    "MacOSActionTool",
    "MqTool",
    "OfficePreviewTool",
    "PromptOptimizerTool",
    "QuarkdownTool",
    "ScraplingTool",
    "SkillSpectorTool",
    "VibiumTool",
]

import os
import logging

from livekit.agents import mcp
from company_config import COMPANY_CONFIG

logger = logging.getLogger("hvac-mcp")


def build_n8n_mcp_toolset() -> mcp.MCPToolset | None:
    """
    Connect to the single n8n MCP server and expose
    only the approved database, booking, and operations tools.
    """

    mcp_cfg = COMPANY_CONFIG.get("mcp", {})

    if not mcp_cfg.get("n8n_enabled", True):
        logger.info("n8n MCP integration is disabled.")
        return None

    url_env = mcp_cfg.get("n8n_url_env", "N8N_MCP_URL")
    token_env = mcp_cfg.get("n8n_token_env", "N8N_MCP_TOKEN")

    url = os.getenv(url_env)
    token = os.getenv(token_env)

    if not url:
        raise RuntimeError(
            f"Missing environment variable: {url_env}"
        )

    if not token:
        raise RuntimeError(
            f"Missing environment variable: {token_env}"
        )

    headers = {
        "Authorization": f"Bearer {token}"
    }

    allowed_tools = mcp_cfg.get("allowed_n8n_tools")

    server = mcp.MCPServerHTTP(
        url=url,
        headers=headers,
        allowed_tools=allowed_tools,
    )

    toolset = mcp.MCPToolset(
        id="hvac-n8n",
        mcp_server=server,
    )

    logger.info("n8n MCP toolset configured successfully.")

    return toolset
